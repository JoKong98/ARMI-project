#!/usr/bin/env python3
import math
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, List, Optional, Sequence, Tuple

try:
    import serial
    from serial import SerialException
except ImportError:  # pragma: no cover - reported clearly at runtime
    serial = None

    class SerialException(Exception):
        pass

import rclpy
from builtin_interfaces.msg import Duration
from control_msgs.action import FollowJointTrajectory
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import String
from std_srvs.srv import Trigger
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint


ARM_JOINT_NAMES = [
    "base_yaw_joint",
    "shoulder_pitch_joint",
    "upper_arm_roll_joint",
    "elbow_pitch_joint",
    "forearm_roll_joint",
    "wrist_pitch_joint",
    "wrist_yaw_joint",
    "tool_roll_joint",
]

MOVEIT_JOINT_NAMES = ARM_JOINT_NAMES + ["gripper_finger_joint"]

JOINT_NAMES_BY_ID = MOVEIT_JOINT_NAMES

DEFAULT_OUTPUT_NAMES = JOINT_NAMES_BY_ID
DEFAULT_INITIAL_POSITIONS = [0.0] * len(JOINT_NAMES_BY_ID)
DEG_TO_RAD = math.pi / 180.0
DEFAULT_MIN_DEGREES = [-180.0, 0.0, -180.0, 0.0, -180.0, -120.0, -90.0, -180.0, 0.0]
DEFAULT_MAX_DEGREES = [180.0, 180.0, 180.0, 180.0, 180.0, 120.0, 90.0, 180.0, 40.0]
DEFAULT_JOINT_STATE_MIN_POSITIONS = [
    -math.pi,
    0.0,
    -math.pi,
    0.0,
    -math.pi,
    -2.09439,
    -1.57079,
    -math.pi,
    0.0,
]
DEFAULT_JOINT_STATE_MAX_POSITIONS = [
    math.pi,
    math.pi,
    math.pi,
    math.pi,
    math.pi,
    2.09439,
    1.57079,
    math.pi,
    0.70,
]


def duration_to_seconds(duration: Duration) -> float:
    return float(duration.sec) + float(duration.nanosec) * 1e-9


def normalize_vector(value, expected_len: int, default: float) -> List[float]:
    if value is None:
        return [default] * expected_len
    result = list(value)
    if len(result) < expected_len:
        result.extend([default] * (expected_len - len(result)))
    return [float(item) for item in result[:expected_len]]


def normalize_string_vector(
    value: Optional[Sequence[str]], expected_len: int, default_prefix: str
) -> List[str]:
    if value is None:
        return [f"{default_prefix}_{index + 1}" for index in range(expected_len)]
    result = [str(item) for item in list(value)]
    if len(result) < expected_len:
        result.extend(
            f"{default_prefix}_{index + 1}" for index in range(len(result), expected_len)
        )
    return result[:expected_len]


@dataclass
class StateSnapshot:
    t_ms: int
    positions_deg: List[float]
    velocities_deg_s: List[float]
    errors: List[int]


class ArduinoTrajectoryBridge(Node):
    def __init__(self):
        super().__init__("arduino_trajectory_bridge")
        self.callback_group = ReentrantCallbackGroup()

        self.declare_parameter("serial_port", "/dev/ttyACM0")
        self.declare_parameter("serial_baudrate", 115200)
        self.declare_parameter("serial_timeout_sec", 0.10)
        self.declare_parameter("serial_write_timeout_sec", 1.0)
        self.declare_parameter("post_connect_delay_sec", 10.0)
        self.declare_parameter("connect_on_start", True)
        self.declare_parameter("auto_reconnect", True)
        self.declare_parameter("dry_run", False)
        self.declare_parameter("auto_stream_on", True)
        self.declare_parameter("ready_state_packets_required", 3)
        self.declare_parameter("state_feedback_required", True)
        self.declare_parameter("topic_state_feedback_required", False)
        self.declare_parameter("topic_latest_only", True)
        self.declare_parameter("topic_trajectory_mode", "final_point")
        self.declare_parameter("topic_respect_trajectory_timing", False)
        self.declare_parameter("response_collect_timeout_sec", 1.50)

        self.declare_parameter(
            "controller_action", "/arm_controller/follow_joint_trajectory"
        )
        self.declare_parameter("trajectory_topic", "/arm_controller/joint_trajectory")
        self.declare_parameter("trajectory_mode", "sampled")
        self.declare_parameter("command_interval_sec", 0.10)
        self.declare_parameter("respect_trajectory_timing", True)
        self.declare_parameter("goal_position_tolerance_rad", 0.10)
        self.declare_parameter("goal_completion_timeout_sec", 2.0)
        self.declare_parameter("joint_state_publish_rate_hz", 20.0)
        self.declare_parameter("ignored_hardware_error_codes", [-1])
        self.declare_parameter("open_loop_joint_state_tracking", True)
        self.declare_parameter("simulated_feedback_joint_names", [""])
        self.declare_parameter("use_joint_offsets", True)

        self.declare_parameter("moveit_joint_names", MOVEIT_JOINT_NAMES)
        self.declare_parameter("joint_names_by_id", JOINT_NAMES_BY_ID)
        self.declare_parameter("arduino_output_names", DEFAULT_OUTPUT_NAMES)
        self.declare_parameter("initial_robot_positions", DEFAULT_INITIAL_POSITIONS)
        self.declare_parameter("default_output_degrees", [0.0] * 9)
        self.declare_parameter(
            "joint_position_scales_to_degrees",
            [180.0 / math.pi] * 9,
        )
        self.declare_parameter("joint_offsets_degrees", [0.0] * 9)
        self.declare_parameter("joint_directions", [1.0] * 9)
        self.declare_parameter("min_degrees", DEFAULT_MIN_DEGREES)
        self.declare_parameter("max_degrees", DEFAULT_MAX_DEGREES)
        self.declare_parameter(
            "joint_state_min_positions",
            DEFAULT_JOINT_STATE_MIN_POSITIONS,
        )
        self.declare_parameter(
            "joint_state_max_positions",
            DEFAULT_JOINT_STATE_MAX_POSITIONS,
        )
        self.declare_parameter("joint_state_limit_margin_rad", 0.001)

        self.serial_port = str(self.get_parameter("serial_port").value)
        self.serial_baudrate = int(self.get_parameter("serial_baudrate").value)
        self.serial_timeout_sec = float(
            self.get_parameter("serial_timeout_sec").value
        )
        self.serial_write_timeout_sec = float(
            self.get_parameter("serial_write_timeout_sec").value
        )
        self.post_connect_delay_sec = float(
            self.get_parameter("post_connect_delay_sec").value
        )
        self.connect_on_start = bool(self.get_parameter("connect_on_start").value)
        self.auto_reconnect = bool(self.get_parameter("auto_reconnect").value)
        self.dry_run = bool(self.get_parameter("dry_run").value)
        self.auto_stream_on = bool(self.get_parameter("auto_stream_on").value)
        self.ready_state_packets_required = int(
            self.get_parameter("ready_state_packets_required").value
        )
        self.state_feedback_required = bool(
            self.get_parameter("state_feedback_required").value
        )
        self.topic_state_feedback_required = bool(
            self.get_parameter("topic_state_feedback_required").value
        )
        self.topic_latest_only = bool(
            self.get_parameter("topic_latest_only").value
        )
        self.topic_trajectory_mode = str(
            self.get_parameter("topic_trajectory_mode").value
        )
        self.topic_respect_trajectory_timing = bool(
            self.get_parameter("topic_respect_trajectory_timing").value
        )
        self.response_collect_timeout_sec = float(
            self.get_parameter("response_collect_timeout_sec").value
        )

        self.controller_action = str(self.get_parameter("controller_action").value)
        self.trajectory_topic = str(self.get_parameter("trajectory_topic").value)
        self.trajectory_mode = str(self.get_parameter("trajectory_mode").value)
        self.command_interval_sec = float(
            self.get_parameter("command_interval_sec").value
        )
        self.respect_trajectory_timing = bool(
            self.get_parameter("respect_trajectory_timing").value
        )
        self.goal_position_tolerance_rad = float(
            self.get_parameter("goal_position_tolerance_rad").value
        )
        self.goal_completion_timeout_sec = float(
            self.get_parameter("goal_completion_timeout_sec").value
        )
        self.joint_state_publish_rate_hz = float(
            self.get_parameter("joint_state_publish_rate_hz").value
        )
        self.ignored_hardware_error_codes = {
            int(value)
            for value in self.get_parameter("ignored_hardware_error_codes").value
        }
        self.open_loop_joint_state_tracking = bool(
            self.get_parameter("open_loop_joint_state_tracking").value
        )
        self.simulated_feedback_joint_names = {
            str(name)
            for name in self.get_parameter("simulated_feedback_joint_names").value
            if str(name)
        }
        self.use_joint_offsets = bool(
            self.get_parameter("use_joint_offsets").value
        )

        self.moveit_joint_names = list(self.get_parameter("moveit_joint_names").value)
        self.joint_names_by_id = normalize_string_vector(
            self.get_parameter("joint_names_by_id").value,
            9,
            "joint",
        )
        self.arduino_output_names = normalize_string_vector(
            self.get_parameter("arduino_output_names").value,
            9,
            "joint",
        )
        self.output_count = len(self.arduino_output_names)
        if self.output_count != 9:
            raise RuntimeError(
                "Arduino sketch expects exactly 9 outputs: angles,a1,...,a9"
            )

        initial_positions = normalize_vector(
            self.get_parameter("initial_robot_positions").value,
            len(self.joint_names_by_id),
            0.0,
        )
        self.current_positions: Dict[str, float] = dict(
            zip(self.joint_names_by_id, initial_positions)
        )
        self.current_velocities: Dict[str, float] = dict(
            (name, 0.0) for name in self.joint_names_by_id
        )
        self.current_errors: Dict[str, int] = dict(
            (name, 0) for name in self.joint_names_by_id
        )

        self.default_output_degrees = normalize_vector(
            self.get_parameter("default_output_degrees").value,
            self.output_count,
            0.0,
        )
        self.last_output_degrees = list(self.default_output_degrees)
        self.scales = normalize_vector(
            self.get_parameter("joint_position_scales_to_degrees").value,
            self.output_count,
            180.0 / math.pi,
        )
        self.offsets = normalize_vector(
            self.get_parameter("joint_offsets_degrees").value,
            self.output_count,
            0.0,
        )
        self.directions = normalize_vector(
            self.get_parameter("joint_directions").value,
            self.output_count,
            1.0,
        )
        self.min_degrees = normalize_vector(
            self.get_parameter("min_degrees").value,
            self.output_count,
            -180.0,
        )
        self.max_degrees = normalize_vector(
            self.get_parameter("max_degrees").value,
            self.output_count,
            180.0,
        )
        self.joint_state_min_positions = normalize_vector(
            self.get_parameter("joint_state_min_positions").value,
            len(self.joint_names_by_id),
            -math.pi,
        )
        self.joint_state_max_positions = normalize_vector(
            self.get_parameter("joint_state_max_positions").value,
            len(self.joint_names_by_id),
            math.pi,
        )
        self.joint_state_limit_margin_rad = max(
            0.0, float(self.get_parameter("joint_state_limit_margin_rad").value)
        )
        self.joint_state_limits_by_name = {
            name: (
                self.joint_state_min_positions[index],
                self.joint_state_max_positions[index],
            )
            for index, name in enumerate(self.joint_names_by_id)
        }

        self._serial = None
        self._serial_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._nonstate_condition = threading.Condition()
        self._recent_nonstate_lines: Deque[Tuple[float, str]] = deque(maxlen=200)
        self._stop_event = threading.Event()
        self._reader_thread: Optional[threading.Thread] = None
        self._trajectory_lock = threading.Lock()
        self._active_topic_worker: Optional[threading.Thread] = None
        self._topic_worker_lock = threading.Lock()
        self._pending_topic_trajectory: Optional[JointTrajectory] = None

        self._state_packets_received = 0
        self._ready = False
        self._last_state_t_ms = 0
        self._last_state_ros_time = self.get_clock().now()

        self.action_server = ActionServer(
            self,
            FollowJointTrajectory,
            self.controller_action,
            execute_callback=self._execute_action,
            goal_callback=self._goal_callback,
            cancel_callback=self._cancel_callback,
            callback_group=self.callback_group,
        )

        self.create_subscription(
            JointTrajectory,
            self.trajectory_topic,
            self._on_joint_trajectory,
            10,
            callback_group=self.callback_group,
        )

        self.joint_state_pub = self.create_publisher(JointState, "/joint_states", 10)
        self.raw_state_pub = self.create_publisher(String, "/dynamixel_state_raw", 50)
        self.diagnostic_pub = self.create_publisher(
            DiagnosticArray, "/dynamixel_diagnostics", 10
        )
        publish_period = 1.0 / max(1e-3, self.joint_state_publish_rate_hz)
        self.joint_state_timer = self.create_timer(
            publish_period,
            self._publish_current_joint_state,
            callback_group=self.callback_group,
        )

        self.create_service(
            Trigger,
            "arduino_home",
            self._handle_home,
            callback_group=self.callback_group,
        )
        self.create_service(
            Trigger,
            "arduino_recover",
            self._handle_recover,
            callback_group=self.callback_group,
        )
        self.create_service(
            Trigger,
            "arduino_estop",
            self._handle_estop,
            callback_group=self.callback_group,
        )
        self.create_service(
            Trigger,
            "arduino_clear_estop",
            self._handle_clear_estop,
            callback_group=self.callback_group,
        )
        self.create_service(
            Trigger,
            "arduino_status",
            self._handle_status,
            callback_group=self.callback_group,
        )
        self.create_service(
            Trigger,
            "arduino_stream_on",
            self._handle_stream_on,
            callback_group=self.callback_group,
        )
        self.create_service(
            Trigger,
            "arduino_stream_off",
            self._handle_stream_off,
            callback_group=self.callback_group,
        )

        if self.connect_on_start and not self.dry_run:
            self._connect()

        self.get_logger().info(
            "Arduino trajectory bridge ready. action=%s topic=%s serial=%s@%d dry_run=%s"
            % (
                self.controller_action,
                self.trajectory_topic,
                self.serial_port,
                self.serial_baudrate,
                self.dry_run,
            )
        )

    def _connect(self) -> bool:
        if self.dry_run:
            self._ready = True
            return True
        if serial is None:
            self.get_logger().error(
                "pyserial is not installed. Install python3-serial or enable dry_run."
            )
            return False

        with self._serial_lock:
            if self._serial and self._serial.is_open:
                return True
            try:
                self._serial = serial.Serial(
                    self.serial_port,
                    self.serial_baudrate,
                    timeout=self.serial_timeout_sec,
                    write_timeout=self.serial_write_timeout_sec,
                )
                self._state_packets_received = 0
                self._ready = False
                self._start_reader_thread()
                if self.post_connect_delay_sec > 0.0:
                    self.get_logger().info(
                        "Waiting %.1f sec for Arduino setup/home sequence."
                        % self.post_connect_delay_sec
                    )
                    time.sleep(self.post_connect_delay_sec)
                self._serial.reset_input_buffer()
                self.get_logger().info(f"Connected to Arduino on {self.serial_port}")
            except SerialException as exc:
                self._disconnect_serial()
                self.get_logger().error(
                    f"Failed to open Arduino serial port {self.serial_port}: {exc}"
                )
                return False

        if self.auto_stream_on:
            try:
                self._send_serial_command("stream_on")
            except SerialException as exc:
                self._disconnect_serial()
                self.get_logger().error(f"Failed to enable Arduino state stream: {exc}")
                return False
        return True

    def _start_reader_thread(self):
        if self._reader_thread and self._reader_thread.is_alive():
            return
        self._reader_thread = threading.Thread(
            target=self._reader_loop,
            name="arduino_serial_reader",
            daemon=True,
        )
        self._reader_thread.start()

    def _reader_loop(self):
        while not self._stop_event.is_set():
            if self.dry_run:
                time.sleep(0.1)
                continue

            with self._serial_lock:
                serial_handle = self._serial

            if not serial_handle or not serial_handle.is_open:
                if self.auto_reconnect:
                    self._connect()
                time.sleep(0.2)
                continue

            try:
                line = serial_handle.readline()
            except (SerialException, OSError, TypeError, ValueError, AttributeError) as exc:
                self.get_logger().error(f"Serial read error: {exc}")
                self._disconnect_serial()
                time.sleep(0.5)
                continue

            if not line:
                continue

            decoded = line.decode("utf-8", "replace").strip()
            if not decoded:
                continue
            self._handle_serial_line(decoded)

    def _handle_serial_line(self, line: str):
        self.raw_state_pub.publish(String(data=line))

        if line.startswith("state,"):
            snapshot = self._parse_state_line(line)
            if snapshot is None:
                self.get_logger().warn(f"Failed to parse Arduino state line: {line}")
                return
            self._apply_state_snapshot(snapshot)
            return

        with self._nonstate_condition:
            self._recent_nonstate_lines.append((time.monotonic(), line))
            self._nonstate_condition.notify_all()

    def _parse_state_line(self, line: str) -> Optional[StateSnapshot]:
        parts = [item.strip() for item in line.split(",")]
        expected_len = 2 + self.output_count * 3
        if len(parts) != expected_len or parts[0] != "state":
            return None

        try:
            t_ms = int(parts[1])
            positions_deg: List[float] = []
            velocities_deg_s: List[float] = []
            errors: List[int] = []
            index = 2
            for _ in range(self.output_count):
                positions_deg.append(float(parts[index]))
                velocities_deg_s.append(float(parts[index + 1]))
                errors.append(int(parts[index + 2]))
                index += 3
            return StateSnapshot(
                t_ms=t_ms,
                positions_deg=positions_deg,
                velocities_deg_s=velocities_deg_s,
                errors=errors,
            )
        except ValueError:
            return None

    def _apply_state_snapshot(self, snapshot: StateSnapshot):
        with self._state_lock:
            self._last_state_t_ms = snapshot.t_ms
            self._last_state_ros_time = self.get_clock().now()
            self._state_packets_received += 1
            if self._state_packets_received >= self.ready_state_packets_required:
                self._ready = True

            for index, joint_name in enumerate(self.joint_names_by_id):
                self.current_errors[joint_name] = snapshot.errors[index]
                if joint_name in self.simulated_feedback_joint_names:
                    continue

                position_rad = self._degrees_to_ros_position(
                    index, snapshot.positions_deg[index], joint_name
                )
                velocity_rad_s = self._degrees_to_ros_velocity(
                    index, snapshot.velocities_deg_s[index], joint_name
                )
                self.current_positions[joint_name] = self._clamp_joint_position(
                    joint_name, position_rad
                )
                self.current_velocities[joint_name] = velocity_rad_s
                self.last_output_degrees[index] = snapshot.positions_deg[index]

        self._publish_current_joint_state()
        self.diagnostic_pub.publish(
            self._make_diagnostic_array(snapshot.positions_deg, snapshot.velocities_deg_s)
        )

    def _publish_current_joint_state(self):
        msg = JointState()
        msg.header.stamp = self.get_clock().now().to_msg()
        with self._state_lock:
            msg.name = list(self.joint_names_by_id)
            msg.position = [
                self._clamp_joint_position(name, self.current_positions.get(name, 0.0))
                for name in msg.name
            ]
            msg.velocity = [self.current_velocities.get(name, 0.0) for name in msg.name]
            msg.effort = []
        self.joint_state_pub.publish(msg)

    def _make_diagnostic_array(
        self, positions_deg: Sequence[float], velocities_deg_s: Sequence[float]
    ) -> DiagnosticArray:
        array = DiagnosticArray()
        array.header.stamp = self.get_clock().now().to_msg()
        statuses: List[DiagnosticStatus] = []

        overall = DiagnosticStatus()
        overall.name = "dynamixel_bridge/overall"
        overall.hardware_id = "arduino_dynamixel_bridge"
        overall.level = DiagnosticStatus.OK
        overall.message = "All motor error flags are clear."

        for index, joint_name in enumerate(self.joint_names_by_id):
            status = DiagnosticStatus()
            status.name = f"dynamixel_bridge/{joint_name}"
            status.hardware_id = f"motor_id_{index + 1}"
            error_code = self.current_errors[joint_name]
            ignored = self._is_ignored_hardware_error(error_code)
            if error_code == 0:
                status.level = DiagnosticStatus.OK
                status.message = "OK"
            elif ignored:
                status.level = DiagnosticStatus.OK
                status.message = f"Ignored hardware error status={error_code}"
            else:
                status.level = DiagnosticStatus.ERROR
                status.message = f"Hardware error status={error_code}"
                overall.level = DiagnosticStatus.ERROR
                overall.message = "One or more motor error flags are set."

            status.values = [
                KeyValue(key="motor_id", value=str(index + 1)),
                KeyValue(key="joint_name", value=joint_name),
                KeyValue(key="position_deg", value=f"{positions_deg[index]:.3f}"),
                KeyValue(
                    key="velocity_deg_s", value=f"{velocities_deg_s[index]:.3f}"
                ),
                KeyValue(key="hardware_error_status", value=str(error_code)),
            ]
            statuses.append(status)

        statuses.insert(0, overall)
        array.status = statuses
        return array

    def _is_ignored_hardware_error(self, error_code: int) -> bool:
        return error_code in self.ignored_hardware_error_codes

    def _send_serial_command(self, command: str):
        if self.dry_run:
            self.get_logger().info(f"[dry_run] {command}")
            return

        with self._serial_lock:
            serial_handle = self._serial

        if not serial_handle or not serial_handle.is_open:
            if not self.auto_reconnect or not self._connect():
                raise SerialException(
                    f"Arduino serial port is not open: {self.serial_port}"
                )

        with self._serial_lock:
            serial_handle = self._serial
            if not serial_handle or not serial_handle.is_open:
                raise SerialException(
                    f"Arduino serial port is not open: {self.serial_port}"
                )
            try:
                payload = (command.strip() + "\n").encode("utf-8")
                serial_handle.write(payload)
                serial_handle.flush()
            except (SerialException, OSError, TypeError, ValueError) as exc:
                self._disconnect_serial(close_handle=serial_handle)
                raise SerialException(str(exc))

    def _disconnect_serial(self, close_handle=None):
        if close_handle is None:
            with self._serial_lock:
                close_handle = self._serial
                self._serial = None
        else:
            with self._serial_lock:
                if self._serial is close_handle:
                    self._serial = None

        if close_handle is not None:
            try:
                close_handle.close()
            except Exception:
                pass

        self._ready = False
        self._state_packets_received = 0

    def _collect_nonstate_response(self, command: str, timeout_sec: float) -> str:
        marker_time = time.monotonic()
        with self._nonstate_condition:
            self._recent_nonstate_lines.clear()
        self._send_serial_command(command)

        deadline = marker_time + timeout_sec
        collected: List[str] = []
        last_collected_count = 0

        with self._nonstate_condition:
            while time.monotonic() < deadline:
                self._nonstate_condition.wait(timeout=0.10)
                fresh = [
                    line
                    for timestamp, line in self._recent_nonstate_lines
                    if timestamp >= marker_time
                ]
                if len(fresh) != last_collected_count:
                    collected = fresh
                    last_collected_count = len(fresh)

        return "\n".join(collected).strip()

    def _goal_callback(self, goal_request):
        joint_names = list(goal_request.trajectory.joint_names)
        unknown = [name for name in joint_names if name not in self.arduino_output_names]
        if unknown:
            self.get_logger().error(
                f"Rejecting trajectory with unknown joints: {unknown}"
            )
            return GoalResponse.REJECT

        if self.state_feedback_required and not self._ready:
            self.get_logger().warn(
                "Rejecting trajectory because Arduino state stream is not ready yet."
            )
            return GoalResponse.REJECT
        return GoalResponse.ACCEPT

    def _cancel_callback(self, goal_handle):
        self.get_logger().warn(
            "Trajectory cancel requested; no stop command exists on Arduino yet."
        )
        return CancelResponse.ACCEPT

    def _execute_action(self, goal_handle):
        result = FollowJointTrajectory.Result()
        trajectory = goal_handle.request.trajectory
        self.get_logger().info(
            "Received action trajectory: joints=%s points=%d"
            % (list(trajectory.joint_names), len(trajectory.points))
        )
        ok, message = self._execute_trajectory(
            trajectory,
            source="action",
            goal_handle=goal_handle,
        )
        result.error_string = message
        if ok:
            goal_handle.succeed()
            result.error_code = FollowJointTrajectory.Result.SUCCESSFUL
        else:
            if goal_handle.is_cancel_requested:
                goal_handle.canceled()
            else:
                goal_handle.abort()
            result.error_code = FollowJointTrajectory.Result.INVALID_GOAL
        return result

    def _on_joint_trajectory(self, msg: JointTrajectory):
        self.get_logger().info(
            "Received topic trajectory: joints=%s points=%d"
            % (list(msg.joint_names), len(msg.points))
        )
        with self._topic_worker_lock:
            if self._active_topic_worker and self._active_topic_worker.is_alive():
                if self.topic_latest_only:
                    self._pending_topic_trajectory = msg
                    self.get_logger().debug(
                        "Queued latest topic trajectory while previous one is active."
                    )
                else:
                    self.get_logger().warn(
                        "Ignoring topic trajectory because a previous one is active."
                    )
                return

            self._pending_topic_trajectory = None
            self._active_topic_worker = threading.Thread(
                target=self._execute_topic_trajectory,
                args=(msg,),
                daemon=True,
            )
            self._active_topic_worker.start()

    def _execute_topic_trajectory(self, trajectory: JointTrajectory):
        current = trajectory
        while current is not None:
            ok, message = self._execute_trajectory(
                current,
                source="topic",
                wait_for_feedback=self.topic_state_feedback_required,
                trajectory_mode=self.topic_trajectory_mode,
                respect_trajectory_timing=self.topic_respect_trajectory_timing,
            )
            if ok:
                self.get_logger().info(f"Topic trajectory completed: {message}")
            else:
                self.get_logger().error(f"Topic trajectory failed: {message}")

            with self._topic_worker_lock:
                current = self._pending_topic_trajectory
                self._pending_topic_trajectory = None
                if current is not None:
                    self.get_logger().debug("Executing queued latest topic trajectory.")

    def _execute_trajectory(
        self,
        trajectory: JointTrajectory,
        source: str,
        goal_handle=None,
        wait_for_feedback: Optional[bool] = None,
        trajectory_mode: Optional[str] = None,
        respect_trajectory_timing: Optional[bool] = None,
    ) -> Tuple[bool, str]:
        if not trajectory.points:
            return False, "Trajectory has no points."

        joint_names = list(trajectory.joint_names)
        unknown = [name for name in joint_names if name not in self.arduino_output_names]
        if unknown:
            return False, f"Trajectory contains unknown joints: {unknown}"

        samples = self._build_samples(trajectory, trajectory_mode=trajectory_mode)
        if not samples:
            return False, "No trajectory samples selected for execution."

        if not self._trajectory_lock.acquire(blocking=False):
            return False, "Another trajectory is already executing."

        try:
            if wait_for_feedback is None:
                wait_for_feedback = self.state_feedback_required
            if respect_trajectory_timing is None:
                respect_trajectory_timing = self.respect_trajectory_timing
            start_time = time.monotonic()
            for sample_index, (sample_time, point) in enumerate(samples, start=1):
                if goal_handle and goal_handle.is_cancel_requested:
                    return False, "Trajectory canceled."

                if respect_trajectory_timing:
                    self._sleep_until(start_time + sample_time, goal_handle)
                elif sample_index > 1:
                    self._sleep_until(
                        time.monotonic() + self.command_interval_sec, goal_handle
                    )

                if goal_handle and goal_handle.is_cancel_requested:
                    return False, "Trajectory canceled."

                degrees = self._point_to_degrees(joint_names, point.positions)
                command = self._make_angles_command(degrees)
                self.get_logger().info(
                    "Sending %s sample %d/%d @ %.3fs -> %s"
                    % (
                        source,
                        sample_index,
                        len(samples),
                        sample_time,
                        command,
                    )
                )
                self._send_serial_command(command)
                with self._state_lock:
                    self.last_output_degrees = list(degrees)

                previous_sample_time = (
                    0.0 if sample_index == 1 else samples[sample_index - 2][0]
                )
                sample_dt = max(0.0, sample_time - previous_sample_time)
                if (
                    not wait_for_feedback
                    and self.open_loop_joint_state_tracking
                ):
                    self._apply_open_loop_joint_state(
                        joint_names,
                        point.positions,
                        sample_dt,
                    )
                elif self.simulated_feedback_joint_names:
                    self._apply_open_loop_joint_state(
                        joint_names,
                        point.positions,
                        sample_dt,
                        joint_filter=self.simulated_feedback_joint_names,
                    )

                if goal_handle:
                    feedback = FollowJointTrajectory.Feedback()
                    feedback.joint_names = joint_names
                    feedback.desired = point
                    feedback.actual = self._make_feedback_point(joint_names)
                    feedback.error = self._make_error_point(joint_names, point.positions)
                    goal_handle.publish_feedback(feedback)

            if wait_for_feedback:
                final_positions = samples[-1][1].positions
                if not self._wait_for_goal_positions(joint_names, final_positions):
                    return False, "Timed out waiting for Arduino state feedback to reach the final sample."

            return True, f"Sent {len(samples)} sampled point(s) to Arduino from {source}."
        except SerialException as exc:
            return False, f"Arduino serial error: {exc}"
        finally:
            self._trajectory_lock.release()

    def _build_samples(
        self, trajectory: JointTrajectory, trajectory_mode: Optional[str] = None
    ) -> List[Tuple[float, JointTrajectoryPoint]]:
        points = self._build_interpolation_points(
            trajectory.joint_names, trajectory.points
        )
        mode = trajectory_mode or self.trajectory_mode

        if mode == "final_point":
            final_time = duration_to_seconds(points[-1].time_from_start)
            return [(final_time, points[-1])]

        if mode == "timed_points":
            result: List[Tuple[float, JointTrajectoryPoint]] = []
            last_time = None
            for point in points:
                point_time = duration_to_seconds(point.time_from_start)
                if last_time is None or point_time - last_time >= self.command_interval_sec:
                    result.append((point_time, point))
                    last_time = point_time
            if result[-1][0] != duration_to_seconds(points[-1].time_from_start):
                result.append(
                    (
                        duration_to_seconds(points[-1].time_from_start),
                        points[-1],
                    )
                )
            return result

        # Default mode: sampled
        final_time = duration_to_seconds(points[-1].time_from_start)
        if final_time <= 0.0:
            return [(0.0, points[-1])]

        sample_times = [0.0]
        cursor = self.command_interval_sec
        while cursor < final_time:
            sample_times.append(cursor)
            cursor += self.command_interval_sec
        if sample_times[-1] != final_time:
            sample_times.append(final_time)

        return [
            (sample_time, self._interpolate_point(points, sample_time))
            for sample_time in sample_times
        ]

    def _build_interpolation_points(
        self,
        joint_names: Sequence[str],
        points: Sequence[JointTrajectoryPoint],
    ) -> List[JointTrajectoryPoint]:
        if not points:
            return []

        first_time = duration_to_seconds(points[0].time_from_start)
        if first_time <= 0.0:
            return list(points)

        with self._state_lock:
            start_positions = [self.current_positions.get(name, 0.0) for name in joint_names]

        start_point = JointTrajectoryPoint()
        start_point.positions = start_positions
        start_point.time_from_start = self._seconds_to_duration(0.0)
        return [start_point] + [self._copy_point(point, duration_to_seconds(point.time_from_start)) for point in points]

    def _interpolate_point(
        self, points: Sequence[JointTrajectoryPoint], sample_time: float
    ) -> JointTrajectoryPoint:
        if sample_time <= duration_to_seconds(points[0].time_from_start):
            return self._copy_point(points[0], sample_time)

        for previous, current in zip(points[:-1], points[1:]):
            t0 = duration_to_seconds(previous.time_from_start)
            t1 = duration_to_seconds(current.time_from_start)
            if sample_time <= t1:
                if t1 <= t0:
                    return self._copy_point(current, sample_time)
                ratio = (sample_time - t0) / (t1 - t0)
                positions = [
                    p0 + ratio * (p1 - p0)
                    for p0, p1 in zip(previous.positions, current.positions)
                ]
                point = JointTrajectoryPoint()
                point.positions = positions
                point.time_from_start = self._seconds_to_duration(sample_time)
                return point

        return self._copy_point(points[-1], sample_time)

    def _copy_point(
        self, point: JointTrajectoryPoint, sample_time: float
    ) -> JointTrajectoryPoint:
        copied = JointTrajectoryPoint()
        copied.positions = list(point.positions)
        copied.time_from_start = self._seconds_to_duration(sample_time)
        return copied

    def _seconds_to_duration(self, seconds: float) -> Duration:
        duration = Duration()
        whole = int(seconds)
        duration.sec = whole
        duration.nanosec = int((seconds - whole) * 1e9)
        return duration

    def _point_to_degrees(
        self, joint_names: Sequence[str], positions: Sequence[float]
    ) -> List[float]:
        index_by_name = {name: index for index, name in enumerate(joint_names)}
        degrees = list(self.last_output_degrees)

        for output_index, output_name in enumerate(self.arduino_output_names):
            if output_name not in index_by_name:
                continue
            joint_position = positions[index_by_name[output_name]]
            raw_degrees = self._ros_position_to_degrees(output_index, joint_position)
            degrees[output_index] = min(
                self.max_degrees[output_index],
                max(self.min_degrees[output_index], raw_degrees),
            )
        return degrees

    def _ros_position_to_degrees(self, index: int, ros_position: float) -> float:
        offset = self.offsets[index] if self.use_joint_offsets else 0.0
        return offset + self.directions[index] * ros_position * self.scales[index]

    def _degrees_to_ros_position(
        self, index: int, degrees: float, joint_name: str
    ) -> float:
        scale = self.scales[index]
        if abs(scale) < 1e-9:
            return self.current_positions.get(joint_name, 0.0)
        offset = self.offsets[index] if self.use_joint_offsets else 0.0
        return self.directions[index] * (degrees - offset) / scale

    def _clamp_joint_position(self, joint_name: str, position: float) -> float:
        limits = self.joint_state_limits_by_name.get(joint_name)
        if limits is None:
            return float(position)

        lower, upper = limits
        if lower > upper:
            return float(position)

        margin = min(self.joint_state_limit_margin_rad, max(0.0, (upper - lower) / 4.0))
        return min(upper - margin, max(lower + margin, float(position)))

    def _degrees_to_ros_velocity(
        self, index: int, degrees_per_second: float, joint_name: str
    ) -> float:
        scale = self.scales[index]
        if abs(scale) < 1e-9:
            return self.current_velocities.get(joint_name, 0.0)
        return self.directions[index] * degrees_per_second / scale

    def _make_angles_command(self, degrees: Sequence[float]) -> str:
        values = ",".join(f"{value:.3f}" for value in degrees)
        return f"angles,{values}"

    def _apply_open_loop_joint_state(
        self,
        joint_names: Sequence[str],
        positions: Sequence[float],
        sample_dt: float,
        joint_filter=None,
    ) -> None:
        with self._state_lock:
            for joint_name, desired in zip(joint_names, positions):
                if joint_filter is not None and joint_name not in joint_filter:
                    continue
                previous = self.current_positions.get(joint_name, float(desired))
                velocity = 0.0
                if sample_dt > 1e-6:
                    velocity = (float(desired) - previous) / sample_dt
                self.current_positions[joint_name] = self._clamp_joint_position(
                    joint_name, float(desired)
                )
                self.current_velocities[joint_name] = float(velocity)
        self._publish_current_joint_state()

    def _make_feedback_point(self, joint_names: Sequence[str]) -> JointTrajectoryPoint:
        point = JointTrajectoryPoint()
        with self._state_lock:
            point.positions = [self.current_positions.get(name, 0.0) for name in joint_names]
            point.velocities = [self.current_velocities.get(name, 0.0) for name in joint_names]
        return point

    def _make_error_point(
        self, joint_names: Sequence[str], desired_positions: Sequence[float]
    ) -> JointTrajectoryPoint:
        point = JointTrajectoryPoint()
        with self._state_lock:
            point.positions = [
                desired - self.current_positions.get(name, 0.0)
                for name, desired in zip(joint_names, desired_positions)
            ]
            point.velocities = [0.0] * len(joint_names)
        return point

    def _wait_for_goal_positions(
        self, joint_names: Sequence[str], desired_positions: Sequence[float]
    ) -> bool:
        deadline = time.monotonic() + self.goal_completion_timeout_sec
        while time.monotonic() < deadline:
            with self._state_lock:
                ready = self._ready
                if ready:
                    max_error = 0.0
                    for name, desired in zip(joint_names, desired_positions):
                        actual = self.current_positions.get(name, 0.0)
                        max_error = max(max_error, abs(desired - actual))
                    if max_error <= self.goal_position_tolerance_rad:
                        return True
            time.sleep(0.02)
        return False

    def _sleep_until(self, target_time: float, goal_handle=None):
        while time.monotonic() < target_time:
            if goal_handle and goal_handle.is_cancel_requested:
                return
            time.sleep(min(0.02, max(0.0, target_time - time.monotonic())))

    def _handle_home(self, request, response):
        try:
            self._ready = False
            self._state_packets_received = 0
            self._collect_nonstate_response("home", timeout_sec=0.50)
            self.last_output_degrees = list(self.default_output_degrees)
            response.success = True
            response.message = "Sent home command."
        except SerialException as exc:
            response.success = False
            response.message = str(exc)
        return response

    def _handle_recover(self, request, response):
        try:
            self._ready = False
            self._state_packets_received = 0
            text = self._collect_nonstate_response(
                "recover", timeout_sec=self.response_collect_timeout_sec
            )
            response.success = True
            response.message = text or "Sent recover command."
        except SerialException as exc:
            response.success = False
            response.message = str(exc)
        return response

    def _handle_estop(self, request, response):
        try:
            text = self._collect_nonstate_response(
                "estop", timeout_sec=self.response_collect_timeout_sec
            )
            response.success = True
            response.message = text or "Sent estop command."
        except SerialException as exc:
            response.success = False
            response.message = str(exc)
        return response

    def _handle_clear_estop(self, request, response):
        try:
            self._ready = False
            self._state_packets_received = 0
            text = self._collect_nonstate_response(
                "clear_estop", timeout_sec=self.response_collect_timeout_sec
            )
            response.success = True
            response.message = text or "Sent clear_estop command."
        except SerialException as exc:
            response.success = False
            response.message = str(exc)
        return response

    def _handle_status(self, request, response):
        try:
            text = self._collect_nonstate_response(
                "status", timeout_sec=self.response_collect_timeout_sec
            )
            response.success = True
            response.message = text or "Status command sent; no non-state response captured."
        except SerialException as exc:
            response.success = False
            response.message = str(exc)
        return response

    def _handle_stream_on(self, request, response):
        try:
            self._send_serial_command("stream_on")
            response.success = True
            response.message = "Sent stream_on command."
        except SerialException as exc:
            response.success = False
            response.message = str(exc)
        return response

    def _handle_stream_off(self, request, response):
        try:
            self._send_serial_command("stream_off")
            response.success = True
            response.message = "Sent stream_off command."
        except SerialException as exc:
            response.success = False
            response.message = str(exc)
        return response

    def destroy_node(self):
        self._stop_event.set()
        if self._reader_thread and self._reader_thread.is_alive():
            self._reader_thread.join(timeout=1.0)
        with self._serial_lock:
            if self._serial and self._serial.is_open:
                self._serial.close()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = ArduinoTrajectoryBridge()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    finally:
        executor.shutdown()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
