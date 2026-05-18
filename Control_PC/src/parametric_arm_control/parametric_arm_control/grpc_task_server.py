#!/usr/bin/env python3
import queue
import threading
from concurrent import futures
from typing import Optional

import rclpy
from geometry_msgs.msg import Point as RosPoint
from parametric_arm_interfaces.msg import ControlTaskEvent as RosControlTaskEvent
from parametric_arm_interfaces.srv import ControlTask
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node

from parametric_arm_control import grpc_control_task_proto as proto
from parametric_arm_control.task_types import ErrorCode


class GrpcControlTaskServer(Node):
    def __init__(self):
        super().__init__("grpc_control_task_server")
        self.callback_group = ReentrantCallbackGroup()

        self.host = self.declare_parameter("host", "0.0.0.0").value
        self.port = int(self.declare_parameter("port", 50051).value)
        self.max_workers = int(self.declare_parameter("max_workers", 10).value)
        self.control_task_service = self.declare_parameter(
            "control_task_service", "/control_task"
        ).value
        self.event_topic = self.declare_parameter(
            "event_topic", "/control_task_events"
        ).value
        self.wait_for_service_timeout_sec = float(
            self.declare_parameter("wait_for_service_timeout_sec", 2.0).value
        )
        self.response_timeout_margin_sec = float(
            self.declare_parameter("response_timeout_margin_sec", 15.0).value
        )
        self.min_response_timeout_sec = float(
            self.declare_parameter("min_response_timeout_sec", 180.0).value
        )
        self.event_queue_size = int(self.declare_parameter("event_queue_size", 100).value)

        self.control_task_client = self.create_client(
            ControlTask,
            self.control_task_service,
            callback_group=self.callback_group,
        )
        self.create_subscription(
            RosControlTaskEvent,
            self.event_topic,
            self._handle_task_event,
            10,
            callback_group=self.callback_group,
        )

        self._stream_lock = threading.Lock()
        self._stream_queues = []
        self._grpc = None
        self._server = None

    def start_grpc(self, grpc_module) -> None:
        self._grpc = grpc_module
        self._server = grpc_module.server(
            futures.ThreadPoolExecutor(max_workers=max(1, self.max_workers))
        )
        handler = grpc_module.method_handlers_generic_handler(
            proto.SERVICE_NAME,
            {
                "SubmitTask": grpc_module.unary_unary_rpc_method_handler(
                    self.submit_task,
                    request_deserializer=proto.ControlTaskRequest.FromString,
                    response_serializer=lambda message: message.SerializeToString(),
                ),
                "StreamTaskEvents": grpc_module.unary_stream_rpc_method_handler(
                    self.stream_task_events,
                    request_deserializer=proto.TaskEventFilter.FromString,
                    response_serializer=lambda message: message.SerializeToString(),
                ),
                "Health": grpc_module.unary_unary_rpc_method_handler(
                    self.health,
                    request_deserializer=proto.HealthRequest.FromString,
                    response_serializer=lambda message: message.SerializeToString(),
                ),
            },
        )
        self._server.add_generic_rpc_handlers((handler,))
        bound_port = self._server.add_insecure_port(f"{self.host}:{self.port}")
        if bound_port == 0:
            raise RuntimeError(f"Failed to bind gRPC server on {self.host}:{self.port}")
        self._server.start()
        self.get_logger().info(
            f"gRPC ControlTaskService listening on {self.host}:{bound_port}; "
            f"ROS service={self.control_task_service}, events={self.event_topic}"
        )

    def stop_grpc(self) -> None:
        if self._server is not None:
            self._server.stop(grace=1.0)
            self._server = None

    def submit_task(self, request, context):
        validation_error = self._validate_request(request)
        if validation_error is not None:
            error_code, message = validation_error
            return self._failure_response(error_code, message)

        if not self.control_task_client.wait_for_service(
            timeout_sec=self.wait_for_service_timeout_sec
        ):
            return self._failure_response(
                ErrorCode.SERVICE_UNAVAILABLE.value,
                f"ROS service is not available: {self.control_task_service}",
            )

        ros_request = ControlTask.Request()
        ros_request.request_id = request.request_id
        ros_request.session_id = request.session_id
        ros_request.task_type = request.task_type
        ros_request.target_item = request.target_item
        ros_request.delivery_zone = request.delivery_zone
        ros_request.delivery_position = self._point_to_ros(request.delivery_position)
        ros_request.delivery_z_is_surface = bool(request.delivery_z_is_surface)
        ros_request.timeout_sec = float(request.timeout_sec)
        ros_request.max_retries = int(request.max_retries)
        ros_request.execute = bool(request.execute)

        done = threading.Event()
        future = self.control_task_client.call_async(ros_request)
        future.add_done_callback(lambda _future: done.set())
        request_timeout_sec = (
            float(request.timeout_sec) + self.response_timeout_margin_sec
            if request.timeout_sec > 0.0
            else self.response_timeout_margin_sec
        )
        timeout_sec = max(0.1, self.min_response_timeout_sec, request_timeout_sec)
        if not done.wait(timeout=timeout_sec):
            return self._failure_response(
                ErrorCode.CONTROL_TIMEOUT.value,
                f"Timed out waiting for ROS /control_task response after {timeout_sec:.1f}s.",
            )
        try:
            return self._ros_response_to_grpc(future.result())
        except Exception as error:
            return self._failure_response(ErrorCode.ROS_ERROR.value, str(error))

    def stream_task_events(self, request, context):
        event_queue = queue.Queue(maxsize=max(1, self.event_queue_size))
        with self._stream_lock:
            self._stream_queues.append((event_queue, request.request_id, request.session_id))
        self.get_logger().info(
            "gRPC event stream opened "
            f"request_id={request.request_id or '*'} session_id={request.session_id or '*'}"
        )
        try:
            while context.is_active():
                try:
                    yield event_queue.get(timeout=0.5)
                except queue.Empty:
                    continue
        finally:
            with self._stream_lock:
                self._stream_queues = [
                    item for item in self._stream_queues if item[0] is not event_queue
                ]
            self.get_logger().info("gRPC event stream closed")

    def health(self, request, context):
        ready = self.control_task_client.service_is_ready()
        return proto.HealthResponse(
            ready=ready,
            message=(
                f"ready: {self.control_task_service}"
                if ready
                else f"waiting for ROS service: {self.control_task_service}"
            ),
        )

    @staticmethod
    def _validate_request(request):
        request_id = request.request_id.strip()
        session_id = request.session_id.strip()
        task_type = request.task_type.strip().upper()
        target_item = request.target_item.strip()
        delivery_zone = request.delivery_zone.strip()
        has_delivery_position = (
            abs(float(request.delivery_position.x)) > 1e-9
            or abs(float(request.delivery_position.y)) > 1e-9
            or abs(float(request.delivery_position.z)) > 1e-9
        )

        if not request_id:
            return ErrorCode.INVALID_REQUEST.value, "request_id is required."
        if not session_id:
            return ErrorCode.INVALID_REQUEST.value, "session_id is required."
        if not task_type:
            return ErrorCode.INVALID_REQUEST.value, "task_type is required."
        if task_type not in {
            "PICK_AND_DELIVER",
            "RETURN_OBJECT_TO_ORIGIN",
            "RETURN_HOME",
            "EMERGENCY_STOP",
            "RECOVER_FROM_ESTOP",
        }:
            return ErrorCode.UNSUPPORTED_TASK.value, f"Unsupported task_type: {request.task_type}."
        if request.max_retries < 0:
            return ErrorCode.INVALID_REQUEST.value, "max_retries must be >= 0."
        if task_type == "PICK_AND_DELIVER":
            if not target_item:
                return ErrorCode.INVALID_REQUEST.value, "target_item is required for PICK_AND_DELIVER."
            if not delivery_zone and not has_delivery_position:
                return (
                    ErrorCode.INVALID_REQUEST.value,
                    "delivery_zone or delivery_position is required for PICK_AND_DELIVER.",
                )
        if task_type == "RETURN_OBJECT_TO_ORIGIN":
            if not target_item:
                return (
                    ErrorCode.INVALID_REQUEST.value,
                    "target_item is required for RETURN_OBJECT_TO_ORIGIN.",
                )
        return None

    def _handle_task_event(self, event: RosControlTaskEvent) -> None:
        grpc_event = self._ros_event_to_grpc(event)
        with self._stream_lock:
            streams = list(self._stream_queues)
        for event_queue, request_id, session_id in streams:
            if request_id and request_id != event.request_id:
                continue
            if session_id and session_id != event.session_id:
                continue
            try:
                event_queue.put_nowait(grpc_event)
            except queue.Full:
                try:
                    event_queue.get_nowait()
                    event_queue.put_nowait(grpc_event)
                except queue.Empty:
                    pass

    @staticmethod
    def _point_to_ros(point) -> RosPoint:
        ros_point = RosPoint()
        ros_point.x = float(point.x)
        ros_point.y = float(point.y)
        ros_point.z = float(point.z)
        return ros_point

    @staticmethod
    def _point_to_grpc(point):
        return proto.Point(x=float(point.x), y=float(point.y), z=float(point.z))

    def _ros_response_to_grpc(self, response):
        return proto.ControlTaskResponse(
            success=bool(response.success),
            result=response.result,
            task_status=response.task_status,
            error_code=response.error_code,
            message=response.message,
            selected_label=response.selected_label,
            selected_score=float(response.selected_score),
            selected_position=self._point_to_grpc(response.selected_position),
            snapshot_path=response.snapshot_path,
            retry_count=int(response.retry_count),
            execution_time_ms=int(response.execution_time_ms),
            selected_grasp_type=response.selected_grasp_type,
            selected_grasp_quality=float(response.selected_grasp_quality),
            selected_grasp_source=response.selected_grasp_source,
            plan_mode=response.plan_mode,
        )

    def _ros_event_to_grpc(self, event: RosControlTaskEvent):
        timestamp_unix_ms = int(event.header.stamp.sec * 1000 + event.header.stamp.nanosec / 1e6)
        return proto.ControlTaskEvent(
            timestamp_unix_ms=timestamp_unix_ms,
            request_id=event.request_id,
            session_id=event.session_id,
            task_type=event.task_type,
            task_status=event.task_status,
            current_step=event.current_step,
            progress_percent=float(event.progress_percent),
            message=event.message,
            error_code=event.error_code,
            selected_label=event.selected_label,
            selected_score=float(event.selected_score),
            selected_position=self._point_to_grpc(event.selected_position),
            snapshot_path=event.snapshot_path,
            retry_count=int(event.retry_count),
            selected_grasp_type=event.selected_grasp_type,
            selected_grasp_quality=float(event.selected_grasp_quality),
            selected_grasp_source=event.selected_grasp_source,
            plan_mode=event.plan_mode,
        )

    @staticmethod
    def _failure_response(error_code: str, message: str):
        return proto.ControlTaskResponse(
            success=False,
            result="FAIL",
            task_status="FAILED",
            error_code=error_code,
            message=message,
        )


def main(args: Optional[list[str]] = None) -> int:
    try:
        import grpc
    except ImportError:
        print(
            "grpcio is not installed. Install it on the control PC with:\n"
            "  sudo apt install python3-grpcio\n"
            "or use a compatible Python environment that provides grpcio.",
            flush=True,
        )
        return 2

    rclpy.init(args=args)
    node = GrpcControlTaskServer()
    executor = MultiThreadedExecutor(num_threads=4)
    executor.add_node(node)
    try:
        node.start_grpc(grpc)
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node.stop_grpc()
        executor.remove_node(node)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
