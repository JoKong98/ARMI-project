#!/usr/bin/env python3
from collections import OrderedDict
import json
import os
import queue
import threading
import time
from typing import Optional

import grpc
import rclpy
from rclpy.executors import MultiThreadedExecutor
from std_msgs.msg import String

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


SUPPORTED_TASK_TYPES = {
    "PICK_AND_DELIVER",
    "RETURN_OBJECT_TO_ORIGIN",
    "RETURN_HOME",
    "EMERGENCY_STOP",
}


TERMINAL_TASK_STATUSES = {
    "COMPLETED",
    "SUCCESS",
    "SUCCEEDED",
    "FAILED",
    "HW_ERROR",
    "CANCELED",
    "SAFETY_STOP",
}


def _as_bool(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _now_ms() -> int:
    return int(time.time() * 1000)


class GrpcSpringBridgeClient:
    def __init__(self):
        # Dummy ROS node for bridge params/subscriptions.
        # RosControlAdapter itself is also a Node and is spun by the executor.
        self.ros_node = rclpy.create_node("grpc_spring_bridge_node")

        self.spring_host = self.ros_node.declare_parameter(
            "spring_grpc_host",
            "k14a208.p.ssafy.io:443",
        ).value
        self.robot_id = self.ros_node.declare_parameter(
            "robot_id",
            "ROB-001",
        ).value
        self.reconnect_max_delay_sec = float(
            self.ros_node.declare_parameter("reconnect_max_delay_sec", 30.0).value
        )
        self.startup_health_timeout_sec = float(
            self.ros_node.declare_parameter("startup_health_timeout_sec", 20.0).value
        )
        self.status_heartbeat_interval_sec = float(
            self.ros_node.declare_parameter("idle_heartbeat_interval_sec", 0.1).value
        )
        self.drop_heartbeat_when_backlogged = _as_bool(
            self.ros_node.declare_parameter(
                "drop_heartbeat_when_backlogged", True
            ).value
        )
        self.outbound_backlog_warn_size = int(
            self.ros_node.declare_parameter("outbound_backlog_warn_size", 20).value
        )
        self.spring_event_log_path = str(
            self.ros_node.declare_parameter(
                "spring_event_log_path",
                "/home/ascroid/robot_ws/task_logs/spring_bridge_events.jsonl",
            ).value
        )
        self.idle_after_terminal_delay_sec = float(
            self.ros_node.declare_parameter("idle_after_terminal_delay_sec", 5.0).value
        )
        self.use_secure_channel = _as_bool(
            self.ros_node.declare_parameter("use_secure_channel", True).value
        )

        self.health_topic = self.ros_node.declare_parameter(
            "health_topic",
            "/robot_health",
        ).value
        self.dedupe_cache_size = int(
            self.ros_node.declare_parameter("dedupe_cache_size", 200).value
        )

        self.control_pc_grpc_token = os.environ.get("CONTROL_PC_GRPC_TOKEN", "").strip()

        self.context_store = ControlTaskContextStore()
        self.adapter = RosControlAdapter(on_event_callback=self._handle_ros_event)

        self.outbound_queue = queue.Queue()
        self._stop_event = threading.Event()
        self._connected = False
        self._started_at = time.monotonic()

        self._active_task_id: Optional[str] = None
        self._task_lock = threading.Lock()

        # Completed request cache to prevent duplicate execution after reconnect.
        # key: control_request_id, value: monotonic timestamp.
        self._completed_request_ids = OrderedDict()

        # Robot health state received from /robot_health.
        self._health_lock = threading.Lock()
        self._last_health_status = ""
        self._last_health_code = ""
        self._last_health_message = ""
        self._last_health_ready = False
        self._last_health_event_time = 0.0

        # Prevent sending the same robot status event repeatedly.
        self._last_sent_robot_status_key = ""
        self._idle_suppressed_until_monotonic = 0.0
        self._last_task_event_lock = threading.Lock()
        self._last_task_event: Optional[bridge_pb2.ControlTaskEvent] = None
        self._last_task_event_source = ""
        self._last_heartbeat_log_monotonic = 0.0
        self._last_backlog_warn_monotonic = 0.0
        self._spring_event_log_lock = threading.Lock()
        self._spring_event_log_ready = False

        self.ros_node.create_subscription(
            String,
            self.health_topic,
            self._handle_robot_health,
            10,
        )
        if self.status_heartbeat_interval_sec > 0.0:
            self.ros_node.create_timer(
                self.status_heartbeat_interval_sec,
                self._send_status_heartbeat_if_available,
            )

        self.ros_node.get_logger().info(
            f"grpc_spring_bridge_client initialized: host={self.spring_host}, "
            f"robot_id={self.robot_id}, health_topic={self.health_topic}, "
            f"status_heartbeat_interval_sec={self.status_heartbeat_interval_sec}, "
            f"drop_heartbeat_when_backlogged={self.drop_heartbeat_when_backlogged}, "
            f"idle_after_terminal_delay_sec={self.idle_after_terminal_delay_sec}, "
            f"spring_event_log_path={self.spring_event_log_path or '<disabled>'}"
        )

    # -------------------------------------------------------------------------
    # Spring stream / outbound queue
    # -------------------------------------------------------------------------

    def _handle_ros_event(self, ros_event):
        context = self.context_store.find_by_ros_request_id(ros_event.request_id)
        if not context:
            self.ros_node.get_logger().warn(
                "Dropping ROS task event without Spring context: "
                f"request_id={getattr(ros_event, 'request_id', '')}, "
                f"status={getattr(ros_event, 'task_status', '')}, "
                f"step={getattr(ros_event, 'current_step', '')}",
                throttle_duration_sec=5.0,
            )
            return

        spring_event = ControlBridgeMapper.ros_event_to_spring(ros_event, context)
        self._queue_task_event(spring_event, source="ros_event")
        self._suppress_idle_after_terminal_status(
            getattr(ros_event, "task_status", ""),
            reason="ros_event",
        )

    def _send_connect_message(self):
        conn = bridge_pb2.ConnectMessage(robot_id=self.robot_id)
        msg = bridge_pb2.ControlPcMessage(connect=conn)
        self.outbound_queue.put(msg)
        self.ros_node.get_logger().info(f"Sent ConnectMessage for {self.robot_id}")

    def _outbound_iterator(self):
        while not self._stop_event.is_set():
            try:
                msg = self.outbound_queue.get(timeout=1.0)
                if msg.HasField("task_event"):
                    self._append_spring_task_event_log(
                        msg.task_event,
                        source="outbound_iterator",
                        phase="dequeued",
                        queue_size=self.outbound_queue.qsize(),
                    )
                yield msg
            except queue.Empty:
                continue

    def _create_channel(self):
        if self.use_secure_channel:
            credentials = grpc.ssl_channel_credentials()
            return grpc.secure_channel(
                self.spring_host,
                credentials,
                options=CHANNEL_OPTIONS,
            )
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
                    f"Connecting to Spring at {self.spring_host} "
                    f"({secure_label}, token={token_label})..."
                )

                if self.use_secure_channel and metadata is None:
                    self.ros_node.get_logger().error(
                        "CONTROL_PC_GRPC_TOKEN is required for secure Spring gRPC "
                        "connection. Skipping connection attempt."
                    )
                    raise RuntimeError("missing CONTROL_PC_GRPC_TOKEN")

                channel = self._create_channel()
                stub = bridge_pb2_grpc.ControlBridgeServiceStub(channel)

                responses = stub.OpenControlChannel(
                    self._outbound_iterator(),
                    metadata=metadata,
                )

                self._connected = True
                self._send_connect_message()
                self._emit_current_robot_health(force=True)
                delay = 1.0

                # Do not send IDLE immediately here.
                # /robot_health will publish OK after startup checks pass,
                # then _handle_robot_health() will send IDLE.

                for response in responses:
                    if response.HasField("submit_task"):
                        self._handle_submit_task(response.submit_task)

                self.ros_node.get_logger().warn("Stream closed by server.")

            except grpc.RpcError as error:
                code = error.code()
                details = error.details()
                self.ros_node.get_logger().error(
                    f"gRPC stream error: code={code}, details={details}"
                )
                if code == grpc.StatusCode.UNAUTHENTICATED:
                    self.ros_node.get_logger().error(
                        "Spring rejected gRPC authentication. "
                        "Check CONTROL_PC_GRPC_TOKEN."
                    )

            except Exception as error:
                self.ros_node.get_logger().error(f"gRPC bridge error: {error}")

            finally:
                self._connected = False
                self._cleanup_active_task_on_stream_end()
                if channel is not None:
                    channel.close()

            if not self._stop_event.is_set():
                self.ros_node.get_logger().info(f"Reconnecting in {delay:.1f}s...")
                time.sleep(delay)
                delay = min(self.reconnect_max_delay_sec, delay * 1.5)

    # -------------------------------------------------------------------------
    # Health status handling
    # -------------------------------------------------------------------------

    def _handle_robot_health(self, msg: String):
        try:
            data = json.loads(msg.data)
        except Exception as error:
            self.ros_node.get_logger().warn(
                f"Invalid robot health payload: {error}: {msg.data}",
                throttle_duration_sec=5.0,
            )
            return

        status = str(data.get("status", "")).strip().upper()
        code = str(data.get("code", "")).strip()
        message = str(data.get("message", "")).strip()
        ready = bool(data.get("ready", False))

        self.ros_node.get_logger().info(
            f"Received robot health: status={status}, ready={ready}, "
            f"code={code}, message={message}",
            throttle_duration_sec=5.0,
        )

        with self._health_lock:
            previous_status = self._last_health_status
            previous_code = self._last_health_code
            self._last_health_status = status
            self._last_health_code = code
            self._last_health_message = message
            self._last_health_ready = ready
            self._last_health_event_time = time.monotonic()

        self._emit_current_robot_health()

        if (status, code) != (previous_status, previous_code):
            self.ros_node.get_logger().info(
                f"Robot health changed: {previous_status or '<none>'}/"
                f"{previous_code or '<none>'} -> {status}/{code or '<none>'}"
            )

    def _emit_current_robot_health(self, force: bool = False):
        with self._health_lock:
            status = self._last_health_status
            code = self._last_health_code
            message = self._last_health_message
            ready = self._last_health_ready

        # STARTING is intentionally not forwarded to Spring to avoid noisy state.
        if not status or status == "STARTING":
            return

        if status == "OK" and ready:
            # Only report IDLE if no task is currently active.
            with self._task_lock:
                has_active_task = self._active_task_id is not None
            if not has_active_task:
                self._send_robot_status_once(
                    task_status="IDLE",
                    error_code="",
                    message="Robot is ready for a new task.",
                    force=force,
                )
            return

        if status == "HW_ERROR":
            self._send_robot_status_once(
                task_status="HW_ERROR",
                error_code=code or "HW_ERROR",
                message=message or "Robot hardware error.",
                force=force,
            )
            return

        if status == "SERVICE_UNAVAILABLE":
            self._send_robot_status_once(
                task_status="FAILED",
                error_code=code or "SERVICE_UNAVAILABLE",
                message=message or "Required ROS service is unavailable.",
                force=force,
            )
            return

        self.ros_node.get_logger().warn(
            f"Unhandled robot health status={status}, code={code}, message={message}",
            throttle_duration_sec=5.0,
        )

    def _robot_ready_for_new_task(self) -> tuple[bool, str]:
        with self._health_lock:
            status = self._last_health_status
            code = self._last_health_code
            message = self._last_health_message
            ready = self._last_health_ready

        if status == "OK" and ready:
            return True, "Robot is ready."

        if status == "":
            elapsed = time.monotonic() - self._started_at
            if elapsed >= self.startup_health_timeout_sec:
                return (
                    False,
                    "Robot health is not available yet "
                    f"({elapsed:.1f}s >= {self.startup_health_timeout_sec:.1f}s).",
                )
            return False, "Robot health is not available yet."

        return False, (
            f"Robot is not ready yet. "
            f"health_status={status}, code={code}, message={message}"
        )

    def _health_allows_idle(self) -> bool:
        with self._health_lock:
            status = self._last_health_status
            message = self._last_health_message
            ready = self._last_health_ready

        # IDLE은 robot_health_monitor가 명시적으로 OK를 낸 뒤에만 허용.
        # STARTING 또는 health 미수신 상태에서는 절대 IDLE을 보내지 않는다.
        if status == "OK" and ready:
            return True

        self.ros_node.get_logger().warn(
            f"Skipping IDLE because robot health is not OK yet: "
            f"status={status or '<none>'}, message={message}",
            throttle_duration_sec=2.0,
        )
        return False

    def _suppress_idle_after_terminal_status(self, task_status: str, reason: str = ""):
        if not self._is_terminal_status(task_status):
            return

        if self.idle_after_terminal_delay_sec <= 0.0:
            return

        self._idle_suppressed_until_monotonic = max(
            self._idle_suppressed_until_monotonic,
            time.monotonic() + self.idle_after_terminal_delay_sec,
        )
        self.ros_node.get_logger().info(
            f"Suppressing IDLE for {self.idle_after_terminal_delay_sec:.1f}s "
            f"after terminal status {task_status} ({reason or 'terminal'}).",
            throttle_duration_sec=2.0,
        )

    def _idle_suppression_remaining_sec(self) -> float:
        return max(0.0, self._idle_suppressed_until_monotonic - time.monotonic())

    def _send_status_heartbeat_if_available(self):
        if not self._connected:
            return

        with self._task_lock:
            active_task_id = self._active_task_id

        with self._last_task_event_lock:
            last_event = bridge_pb2.ControlTaskEvent()
            has_last_event = self._last_task_event is not None
            if has_last_event:
                last_event.CopyFrom(self._last_task_event)
            last_source = self._last_task_event_source

        if active_task_id and has_last_event and last_event.control_request_id == active_task_id:
            last_event.timestamp_unix_ms = _now_ms()
            self._queue_task_event(
                last_event,
                source=f"heartbeat:{last_source or 'task'}",
                remember=False,
                drop_if_backlogged=True,
            )
            return
        if active_task_id:
            return

        robot_status_event = self._build_current_robot_status_event()

        if (
            not active_task_id
            and has_last_event
            and self._is_terminal_status(last_event.task_status)
            and robot_status_event.task_status == "IDLE"
            and self._idle_suppression_remaining_sec() > 0.0
        ):
            last_event.timestamp_unix_ms = _now_ms()
            self._queue_task_event(
                last_event,
                source=f"terminal_heartbeat:{last_source or 'task'}",
                remember=False,
                drop_if_backlogged=True,
            )
            return

        self._queue_task_event(
            robot_status_event,
            source="robot_status_heartbeat",
            remember=False,
            drop_if_backlogged=True,
        )

    def _build_current_robot_status_event(self):
        with self._health_lock:
            status = self._last_health_status
            code = self._last_health_code
            message = self._last_health_message
            ready = self._last_health_ready

        if not status:
            elapsed = time.monotonic() - self._started_at
            task_status = "STARTING"
            error_code = "ROBOT_HEALTH_UNAVAILABLE"
            message = (
                "Robot health is not available yet "
                f"({elapsed:.1f}s since bridge start)."
            )
        elif status == "OK" and ready:
            task_status = "IDLE"
            error_code = ""
            message = "Robot is ready for a new task."
        elif status == "OK":
            task_status = "STARTING"
            error_code = code or "READY_WAIT"
            message = message or "Robot is not ready yet."
        elif status == "HW_ERROR":
            task_status = "ESTOP_LATCHED" if code == "ESTOP_LATCHED" else "HW_ERROR"
            error_code = code or "HW_ERROR"
            message = message or "Robot hardware error."
        elif status == "SERVICE_UNAVAILABLE":
            task_status = "SERVICE_UNAVAILABLE"
            error_code = code or "SERVICE_UNAVAILABLE"
            message = message or "Required ROS service is unavailable."
        else:
            task_status = status
            error_code = code
            message = message or f"Robot health status={status}."

        return bridge_pb2.ControlTaskEvent(
            timestamp_unix_ms=_now_ms(),
            control_request_id="",
            mission_id=0,
            robot_id=self.robot_id,
            task_type="",
            task_status=task_status,
            current_step="ready" if task_status == "IDLE" else "health_monitor",
            progress_percent=0.0,
            message=message,
            error_code=error_code,
            result=task_status,
        )

    def _send_robot_status_once(
        self,
        task_status: str,
        error_code: str,
        message: str,
        force: bool = False,
    ):
        key = f"{task_status}:{error_code}:{message}"
        if not force and key == self._last_sent_robot_status_key:
            return

        if not self._connected:
            self.ros_node.get_logger().info(
                f"Deferring robot status until Spring stream is connected: "
                f"{task_status}, code={error_code}",
                throttle_duration_sec=5.0,
            )
            return

        self._last_sent_robot_status_key = key

        event = bridge_pb2.ControlTaskEvent(
            timestamp_unix_ms=_now_ms(),
            control_request_id="",
            mission_id=0,
            robot_id=self.robot_id,
            task_type="",
            task_status=task_status,
            current_step="ready" if task_status == "IDLE" else "health_monitor",
            progress_percent=0.0,
            message=message,
            error_code=error_code,
            result=task_status,
        )
        self._queue_task_event(event, source="robot_status")

    # -------------------------------------------------------------------------
    # Task handling
    # -------------------------------------------------------------------------

    def _handle_submit_task(self, request):
        cid = str(request.control_request_id or "").strip()
        mid = request.mission_id
        tt = str(request.task_type or "").strip()

        self.ros_node.get_logger().info(f"Received task: {tt} ({cid})")

        if not cid:
            self.ros_node.get_logger().error(
                "Received task without control_request_id. Ignoring request."
            )
            return

        if self._is_duplicate_completed(cid):
            self.ros_node.get_logger().warn(f"Duplicate completed task ignored: {cid}")
            self._send_error(
                cid,
                mid,
                tt,
                "DUPLICATE_REQUEST",
                "Task was already completed and will not be executed again.",
                task_status="FAILED",
            )
            self._send_idle(cid, mid, tt)
            return

        if self._is_duplicate_active(cid):
            self.ros_node.get_logger().warn(f"Duplicate active task ignored: {cid}")
            self._send_error(
                cid,
                mid,
                tt,
                "DUPLICATE_REQUEST",
                "Task is already running.",
                task_status="FAILED",
            )
            return

        if tt not in SUPPORTED_TASK_TYPES:
            self.ros_node.get_logger().error(f"Unsupported task_type: {tt}")
            self._send_error(
                cid,
                mid,
                tt,
                "UNSUPPORTED_TASK",
                f"Task type {tt} is not supported by this bridge.",
                task_status="FAILED",
            )
            self._send_idle(cid, mid, tt)
            self._cleanup_task(cid, mark_completed=True)
            return

        if tt not in {"EMERGENCY_STOP", "RETURN_HOME"}:
            ready, reason = self._robot_ready_for_new_task()
            if not ready:
                self.ros_node.get_logger().warn(
                    f"Rejecting task before IDLE/health OK: {cid}. {reason}"
                )
                self._send_error(
                    cid,
                    mid,
                    tt,
                    "ROBOT_NOT_READY",
                    reason,
                    task_status="FAILED",
                )
                return

        if not self._begin_task_if_available(cid, tt):
            with self._task_lock:
                active_id = self._active_task_id

            self.ros_node.get_logger().warn(
                f"Robot busy with {active_id}. Rejecting {cid}."
            )
            self._send_error(
                cid,
                mid,
                tt,
                "ROBOT_NOT_READY",
                "Another task is already running.",
                task_status="FAILED",
            )
            return

        context = TaskContext(
            control_request_id=cid,
            mission_id=mid,
            request_id=request.request_id,
            session_id=request.session_id,
            robot_id=self.robot_id,
            task_type=tt,
            ros_request_id=cid,
            ros_session_id=str(request.session_id),
        )
        self.context_store.save(context)

        try:
            ros_req = ControlBridgeMapper.spring_to_ros_request(request)
        except Exception as error:
            self.ros_node.get_logger().error(
                f"Failed to map Spring task to ROS request: {error}"
            )
            self._send_error(
                cid,
                mid,
                tt,
                "MAPPING_FAILED",
                f"Failed to map Spring task to ROS request: {error}",
                task_status="FAILED",
            )
            self._send_idle(cid, mid, tt)
            self._cleanup_task(cid, mark_completed=True)
            return

        try:
            service_ready = self.adapter.wait_for_service()
        except Exception as error:
            self.ros_node.get_logger().error(
                f"Failed while waiting for ROS /control_task service: {error}"
            )
            self._send_error(
                cid,
                mid,
                tt,
                "SERVICE_WAIT_FAILED",
                f"Failed while waiting for ROS /control_task service: {error}",
                task_status="FAILED",
            )
            self._send_idle(cid, mid, tt)
            self._cleanup_task(cid, mark_completed=True)
            return

        if not service_ready:
            self._send_error(
                cid,
                mid,
                tt,
                "SERVICE_UNAVAILABLE",
                "ROS /control_task service not available.",
                task_status="FAILED",
            )
            self._send_idle(cid, mid, tt)
            self._cleanup_task(cid, mark_completed=True)
            return

        def on_done(ros_res):
            try:
                self.ros_node.get_logger().info(
                    f"Task finished: {cid}, status: {ros_res.task_status}"
                )
                spring_event = ControlBridgeMapper.ros_response_to_spring_event(
                    ros_res,
                    context,
                )
                self._queue_task_event(spring_event, source="ros_response")
                self._suppress_idle_after_terminal_status(
                    ros_res.task_status,
                    reason="ros_response",
                )

                if self._is_terminal_status(ros_res.task_status):
                    self._send_idle(cid, mid, tt)

            except Exception as error:
                self.ros_node.get_logger().error(
                    f"Failed to publish ROS task result to Spring: {error}"
                )
                self._send_error(
                    cid,
                    mid,
                    tt,
                    "RESULT_MAPPING_FAILED",
                    f"Failed to publish ROS task result to Spring: {error}",
                    task_status="FAILED",
                )
                self._send_idle(cid, mid, tt)

            finally:
                self._cleanup_task(cid, mark_completed=True)

        def on_error(error):
            if isinstance(error, RosTaskCancelledError):
                status = "CANCELED"
                code = "ROS_TASK_CANCELED"
            else:
                # Bridge/ROS-call level exception, not necessarily a Dynamixel HW error.
                status = "FAILED"
                code = "ROS_TASK_EXCEPTION"

            self._send_error(
                cid,
                mid,
                tt,
                code,
                f"ROS /control_task call failed: {error}",
                task_status=status,
            )
            self._send_idle(cid, mid, tt)
            self._cleanup_task(cid, mark_completed=True)

        try:
            self.adapter.call_task_async(ros_req, on_done, on_error)
        except Exception as error:
            self.ros_node.get_logger().error(
                f"Failed to call ROS /control_task service: {error}"
            )
            self._send_error(
                cid,
                mid,
                tt,
                "ROS_CALL_FAILED",
                f"Failed to call ROS /control_task service: {error}",
                task_status="FAILED",
            )
            self._send_idle(cid, mid, tt)
            self._cleanup_task(cid, mark_completed=True)

    # -------------------------------------------------------------------------
    # Dedupe / cleanup
    # -------------------------------------------------------------------------

    def _is_terminal_status(self, status: str) -> bool:
        return str(status or "").strip().upper() in TERMINAL_TASK_STATUSES

    def _is_duplicate_completed(self, cid: str) -> bool:
        with self._task_lock:
            return cid in self._completed_request_ids

    def _is_duplicate_active(self, cid: str) -> bool:
        with self._task_lock:
            return self._active_task_id == cid

    def _begin_task_if_available(self, cid: str, task_type: str) -> bool:
        with self._task_lock:
            if cid in self._completed_request_ids:
                return False

            if self._active_task_id == cid:
                return False

            # EMERGENCY_STOP is allowed while another normal task is active.
            # It should not replace _active_task_id, because the original task may still
            # need cleanup/final reporting from ROS.
            if task_type == "EMERGENCY_STOP":
                return True

            if self._active_task_id is not None:
                return False

            self._active_task_id = cid
            return True

    def _mark_request_completed(self, cid: str):
        cid = str(cid or "").strip()
        if not cid:
            return

        with self._task_lock:
            self._completed_request_ids[cid] = time.monotonic()
            while len(self._completed_request_ids) > self.dedupe_cache_size:
                self._completed_request_ids.popitem(last=False)

    def _clear_active_task(self, cid):
        with self._task_lock:
            if self._active_task_id == cid:
                self._active_task_id = None

    def _cleanup_task(self, cid, mark_completed=True):
        try:
            self._clear_active_task(cid)
            self.context_store.remove_by_control_request_id(cid)
            if mark_completed:
                self._mark_request_completed(cid)
        except Exception as error:
            self.ros_node.get_logger().error(f"Task cleanup failed for {cid}: {error}")

    def _cleanup_active_task_on_stream_end(self):
        with self._task_lock:
            cid = self._active_task_id

        if not cid:
            return

        self.ros_node.get_logger().warn(
            f"Spring stream ended while task {cid} was active. "
            "Clearing bridge task state."
        )

        # Do not mark completed on stream loss. The task may not have reached a
        # terminal ROS result, and Spring may legitimately resubmit after reconnect.
        self._cleanup_task(cid, mark_completed=False)

    # -------------------------------------------------------------------------
    # Event helpers
    # -------------------------------------------------------------------------

    def _queue_task_event(
        self,
        event,
        source: str,
        remember: bool = True,
        drop_if_backlogged: bool = False,
    ):
        queue_size = self.outbound_queue.qsize()
        if (
            drop_if_backlogged
            and self.drop_heartbeat_when_backlogged
            and queue_size > 0
        ):
            now = time.monotonic()
            if now - self._last_backlog_warn_monotonic >= 2.0:
                self._last_backlog_warn_monotonic = now
                self.ros_node.get_logger().warn(
                    "Dropping heartbeat because Spring outbound queue is backlogged "
                    f"(size={queue_size}, source={source})."
                )
            self._append_spring_task_event_log(
                event,
                source=source,
                phase="dropped",
                queue_size=queue_size,
            )
            return

        self.outbound_queue.put(bridge_pb2.ControlPcMessage(task_event=event))
        queue_size_after = self.outbound_queue.qsize()
        self._append_spring_task_event_log(
            event,
            source=source,
            phase="queued",
            queue_size=queue_size_after,
        )
        if queue_size_after >= self.outbound_backlog_warn_size:
            now = time.monotonic()
            if now - self._last_backlog_warn_monotonic >= 2.0:
                self._last_backlog_warn_monotonic = now
                self.ros_node.get_logger().warn(
                    "Spring outbound queue is growing; status delivery may be delayed "
                    f"(size={queue_size_after}, latest_source={source})."
                )
        if remember:
            with self._last_task_event_lock:
                self._last_task_event = bridge_pb2.ControlTaskEvent()
                self._last_task_event.CopyFrom(event)
                self._last_task_event_source = source

        should_log = True
        if "heartbeat" in source:
            now = time.monotonic()
            if now - self._last_heartbeat_log_monotonic < 1.0:
                should_log = False
            else:
                self._last_heartbeat_log_monotonic = now

        if should_log:
            self.ros_node.get_logger().info(
                "Queued Spring task_event "
                f"({source}): control_request_id={event.control_request_id or '<none>'}, "
                f"mission_id={event.mission_id}, "
                f"status={event.task_status or '<none>'}, "
                f"step={event.current_step or '<none>'}, "
                f"progress={event.progress_percent:.1f}, "
                f"result={event.result or '<none>'}, "
                f"error_code={event.error_code or '<none>'}"
            )

    def _append_spring_task_event_log(
        self,
        event,
        source: str,
        phase: str,
        queue_size: int,
    ):
        if not self.spring_event_log_path:
            return

        record = {
            "timeUnix": time.time(),
            "phase": phase,
            "source": source,
            "queueSize": int(queue_size),
            "timestampUnixMs": int(event.timestamp_unix_ms or 0),
            "controlRequestId": event.control_request_id,
            "missionId": int(event.mission_id),
            "robotId": event.robot_id,
            "taskType": event.task_type,
            "taskStatus": event.task_status,
            "currentStep": event.current_step,
            "progressPercent": float(event.progress_percent),
            "message": event.message,
            "errorCode": event.error_code,
            "selectedLabel": event.selected_label,
            "selectedScore": float(event.selected_score),
            "selectedPosition": {
                "x": float(event.selected_position.x),
                "y": float(event.selected_position.y),
                "z": float(event.selected_position.z),
            },
            "selectedGraspType": event.selected_grasp_type,
            "selectedGraspQuality": float(event.selected_grasp_quality),
            "selectedGraspSource": event.selected_grasp_source,
            "planMode": event.plan_mode,
            "snapshotPath": event.snapshot_path,
            "retryCount": int(event.retry_count),
            "result": event.result,
            "executionTimeMs": int(event.execution_time_ms),
        }

        try:
            with self._spring_event_log_lock:
                if not self._spring_event_log_ready:
                    log_dir = os.path.dirname(os.path.expanduser(self.spring_event_log_path))
                    if log_dir:
                        os.makedirs(log_dir, exist_ok=True)
                    self._spring_event_log_ready = True

                with open(
                    os.path.expanduser(self.spring_event_log_path),
                    "a",
                    encoding="utf-8",
                ) as handle:
                    handle.write(
                        json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
                    )
        except OSError as error:
            self.ros_node.get_logger().warn(
                f"Failed to append Spring bridge event log: {error}",
                throttle_duration_sec=5.0,
            )

    def _send_error(self, cid, mid, tt, code, msg, task_status="FAILED"):
        if not cid:
            # Startup/robot-wide status should use _send_robot_status_once().
            self.ros_node.get_logger().error(
                f"Cannot send task_event without control_request_id: {code} {msg}"
            )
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
        self._queue_task_event(err_event, source="error")
        self._suppress_idle_after_terminal_status(task_status, reason="error")

    def _send_idle(self, cid="", mid=0, tt="", reason="task"):
        if not self._health_allows_idle():
            return

        remaining_sec = self._idle_suppression_remaining_sec()
        if remaining_sec > 0.0:
            self.ros_node.get_logger().info(
                f"Skipping IDLE ({reason}) for {remaining_sec:.1f}s after terminal event.",
                throttle_duration_sec=2.0,
            )
            return

        idle_event = bridge_pb2.ControlTaskEvent(
            timestamp_unix_ms=_now_ms(),
            control_request_id=cid or "",
            mission_id=int(mid or 0),
            robot_id=self.robot_id,
            task_type=tt or "",
            task_status="IDLE",
            current_step="ready",
            progress_percent=0.0,
            message="Robot is ready for a new task.",
            error_code="",
            result="IDLE",
        )
        self._queue_task_event(idle_event, source=f"idle:{reason}")

        # Keep robot-wide dedupe key aligned so the next OK health packet does not
        # immediately send another identical IDLE event.
        self._last_sent_robot_status_key = "IDLE::Robot is ready for a new task."

    def stop(self):
        self._stop_event.set()
        self.ros_node.destroy_node()
        self.adapter.destroy_node()


def main(args=None):
    rclpy.init(args=args)
    client = GrpcSpringBridgeClient()

    executor = MultiThreadedExecutor()
    executor.add_node(client.ros_node)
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
