#!/usr/bin/env python3
import os
import queue
import threading
import time
from typing import Optional

import grpc
import rclpy
from rclpy.executors import MultiThreadedExecutor

from parametric_arm.control.v1 import control_task_pb2 as bridge_pb2
from parametric_arm.control.v1 import control_task_pb2_grpc as bridge_pb2_grpc
from .ros_control_adapter import RosControlAdapter, RosTaskCancelledError
from .control_task_context_store import ControlTaskContextStore, TaskContext
from .control_bridge_mapper import ControlBridgeMapper

CHANNEL_OPTIONS = [
    ("grpc.keepalive_time_ms", 30000),
    ("grpc.keepalive_timeout_ms", 10000),
    ("grpc.keepalive_permit_without_calls", 1),
    ("grpc.max_receive_message_length", -1),
    ("grpc.max_send_message_length", -1),
]


def _as_bool(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


class GrpcSpringBridgeClient:
    def __init__(self):
        # We need a dummy ROS node to read parameters before the adapter is created if needed,
        # but the adapter itself is a Node.
        self.ros_node = rclpy.create_node("grpc_spring_bridge_node")
        
        self.spring_host = self.ros_node.declare_parameter(
            "spring_grpc_host",
            "k14a208.p.ssafy.io:443",
        ).value
        self.robot_id = self.ros_node.declare_parameter("robot_id", "ROBOT-01").value
        self.reconnect_max_delay_sec = float(self.ros_node.declare_parameter("reconnect_max_delay_sec", 30.0).value)
        self.use_secure_channel = _as_bool(
            self.ros_node.declare_parameter("use_secure_channel", True).value
        )
        self.control_pc_grpc_token = os.environ.get("CONTROL_PC_GRPC_TOKEN", "").strip()
        self.context_store = ControlTaskContextStore()
        self.adapter = RosControlAdapter(on_event_callback=self._handle_ros_event)
        
        self.outbound_queue = queue.Queue()
        self._stop_event = threading.Event()
        self._connected = False
        self._active_task_id: Optional[str] = None
        self._task_lock = threading.Lock()

    def _handle_ros_event(self, ros_event):
        context = self.context_store.find_by_ros_request_id(ros_event.request_id)
        if context:
            spring_event = ControlBridgeMapper.ros_event_to_spring(ros_event, context)
            msg = bridge_pb2.ControlPcMessage(task_event=spring_event)
            self.outbound_queue.put(msg)

    def _send_connect_message(self):
        conn = bridge_pb2.ConnectMessage(robot_id=self.robot_id)
        msg = bridge_pb2.ControlPcMessage(connect=conn)
        self.outbound_queue.put(msg)
        self.ros_node.get_logger().info(f"Sent ConnectMessage for {self.robot_id}")

    def _outbound_iterator(self):
        while not self._stop_event.is_set():
            try:
                msg = self.outbound_queue.get(timeout=1.0)
                yield msg
            except queue.Empty:
                continue

    def _create_channel(self):
        if self.use_secure_channel:
            credentials = grpc.ssl_channel_credentials()
            return grpc.secure_channel(self.spring_host, credentials, options=CHANNEL_OPTIONS)
        return grpc.insecure_channel(self.spring_host, options=CHANNEL_OPTIONS)

    def _build_metadata(self):
        if not self.control_pc_grpc_token:
            return None
        return (("authorization", f"Bearer {self.control_pc_grpc_token}"),)

    def run(self):
        delay = 1.0
        while not self._stop_event.is_set():
            channel = None
            try:
                metadata = self._build_metadata()
                secure_label = "secure" if self.use_secure_channel else "insecure"
                token_label = "present" if metadata else "missing"
                self.ros_node.get_logger().info(
                    f"Connecting to Spring at {self.spring_host} ({secure_label}, token={token_label})..."
                )

                if self.use_secure_channel and metadata is None:
                    self.ros_node.get_logger().error(
                        "CONTROL_PC_GRPC_TOKEN is required for secure Spring gRPC connection. "
                        "Skipping connection attempt."
                    )
                    raise RuntimeError("missing CONTROL_PC_GRPC_TOKEN")
                
                channel = self._create_channel()
                stub = bridge_pb2_grpc.ControlBridgeServiceStub(channel)
                
                responses = stub.OpenControlChannel(self._outbound_iterator(), metadata=metadata)
                
                # Immediately send connect message
                self._send_connect_message()
                self._connected = True
                delay = 1.0
                
                for response in responses:
                    if response.HasField("submit_task"):
                        self._handle_submit_task(response.submit_task)
                
                self.ros_node.get_logger().warn("Stream closed by server.")
            except grpc.RpcError as e:
                code = e.code()
                details = e.details()
                self.ros_node.get_logger().error(f"gRPC stream error: code={code}, details={details}")
                if code == grpc.StatusCode.UNAUTHENTICATED:
                    self.ros_node.get_logger().error(
                        "Spring rejected gRPC authentication. Check CONTROL_PC_GRPC_TOKEN."
                    )
            except Exception as e:
                self.ros_node.get_logger().error(f"gRPC bridge error: {e}")
            finally:
                self._connected = False
                self._cleanup_active_task_on_stream_end()
                if channel is not None:
                    channel.close()
            
            if not self._stop_event.is_set():
                self.ros_node.get_logger().info(f"Reconnecting in {delay:.1f}s...")
                time.sleep(delay)
                delay = min(self.reconnect_max_delay_sec, delay * 1.5)

    def _handle_submit_task(self, request):
        cid = request.control_request_id
        mid = request.mission_id
        tt = request.task_type
        
        self.ros_node.get_logger().info(f"Received task: {tt} ({cid})")

        if not cid:
            self.ros_node.get_logger().error("Received task without control_request_id. Ignoring request.")
            return

        # Official supported types check
        if tt not in ["PICK_AND_DELIVER", "RETURN_HOME", "EMERGENCY_STOP"]:
            self.ros_node.get_logger().error(f"Unsupported task_type: {tt}")
            self._send_error(cid, mid, tt, "UNSUPPORTED_TASK", f"Task type {tt} is not supported by this bridge.")
            self._cleanup_task(cid)
            return

        with self._task_lock:
            if tt != "EMERGENCY_STOP" and self._active_task_id is not None:
                self.ros_node.get_logger().warn(f"Robot busy with {self._active_task_id}. Rejecting {cid}.")
                self._send_error(cid, mid, tt, "ROBOT_NOT_READY", "Another task is already running.")
                return
            
            if tt != "EMERGENCY_STOP":
                self._active_task_id = cid

        # Create Context
        context = TaskContext(
            control_request_id=cid,
            mission_id=mid,
            request_id=request.request_id,
            session_id=request.session_id,
            robot_id=self.robot_id,
            task_type=tt,
            ros_request_id=cid, # Mapping CID to ROS RID
            ros_session_id=str(request.session_id)
        )
        self.context_store.save(context)

        # ROS Call
        try:
            ros_req = ControlBridgeMapper.spring_to_ros_request(request)
        except Exception as error:
            self.ros_node.get_logger().error(f"Failed to map Spring task to ROS request: {error}")
            self._send_error(
                cid,
                mid,
                tt,
                "MAPPING_FAILED",
                f"Failed to map Spring task to ROS request: {error}",
            )
            self._cleanup_task(cid)
            return
        
        try:
            service_ready = self.adapter.wait_for_service()
        except Exception as error:
            self.ros_node.get_logger().error(f"Failed while waiting for ROS /control_task service: {error}")
            self._send_error(
                cid,
                mid,
                tt,
                "SERVICE_WAIT_FAILED",
                f"Failed while waiting for ROS /control_task service: {error}",
                task_status="HW_ERROR",
            )
            self._cleanup_task(cid)
            return

        if not service_ready:
            self._send_error(
                cid,
                mid,
                tt,
                "SERVICE_UNAVAILABLE",
                "ROS /control_task service not available.",
                task_status="HW_ERROR",
            )
            self._cleanup_task(cid)
            return

        def on_done(ros_res):
            try:
                self.ros_node.get_logger().info(f"Task finished: {cid}, status: {ros_res.task_status}")
                spring_event = ControlBridgeMapper.ros_response_to_spring_event(ros_res, context)
                self.outbound_queue.put(bridge_pb2.ControlPcMessage(task_event=spring_event))
            except Exception as error:
                self.ros_node.get_logger().error(f"Failed to publish ROS task result to Spring: {error}")
                self._send_error(
                    cid,
                    mid,
                    tt,
                    "RESULT_MAPPING_FAILED",
                    f"Failed to publish ROS task result to Spring: {error}",
                )
            finally:
                self._cleanup_task(cid)

        def on_error(error):
            if isinstance(error, RosTaskCancelledError):
                status = "CANCELED"
                code = "ROS_TASK_CANCELED"
            else:
                status = "HW_ERROR"
                code = "ROS_TASK_EXCEPTION"

            self._send_error(
                cid,
                mid,
                tt,
                code,
                f"ROS /control_task call failed: {error}",
                task_status=status,
            )
            self._cleanup_task(cid)

        try:
            self.adapter.call_task_async(ros_req, on_done, on_error)
        except Exception as error:
            self.ros_node.get_logger().error(f"Failed to call ROS /control_task service: {error}")
            self._send_error(
                cid,
                mid,
                tt,
                "ROS_CALL_FAILED",
                f"Failed to call ROS /control_task service: {error}",
                task_status="HW_ERROR",
            )
            self._cleanup_task(cid)

    def _clear_active_task(self, cid):
        with self._task_lock:
            if self._active_task_id == cid:
                self._active_task_id = None

    def _cleanup_task(self, cid):
        try:
            self._clear_active_task(cid)
            self.context_store.remove_by_control_request_id(cid)
        except Exception as error:
            self.ros_node.get_logger().error(f"Task cleanup failed for {cid}: {error}")

    def _cleanup_active_task_on_stream_end(self):
        with self._task_lock:
            cid = self._active_task_id

        if not cid:
            return

        self.ros_node.get_logger().warn(
            f"Spring stream ended while task {cid} was active. Clearing bridge task state."
        )
        self._cleanup_task(cid)

    def _send_error(self, cid, mid, tt, code, msg, task_status="FAILED"):
        if not cid:
            self.ros_node.get_logger().error(f"Cannot send task_event without control_request_id: {code} {msg}")
            return
        err_event = ControlBridgeMapper.internal_error_to_spring_event(
            cid,
            mid,
            self.robot_id,
            tt,
            code,
            msg,
            task_status=task_status,
        )
        self.outbound_queue.put(bridge_pb2.ControlPcMessage(task_event=err_event))

    def stop(self):
        self._stop_event.set()
        self.ros_node.destroy_node()
        self.adapter.destroy_node()

def main(args=None):
    rclpy.init(args=args)
    client = GrpcSpringBridgeClient()
    
    executor = MultiThreadedExecutor()
    executor.add_node(client.adapter)
    
    bridge_thread = threading.Thread(target=client.run, daemon=True)
    bridge_thread.start()
    
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        client.stop()
        executor.shutdown()
        rclpy.shutdown()

if __name__ == "__main__":
    main()
