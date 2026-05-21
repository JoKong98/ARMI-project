#!/usr/bin/env python3
import math
import re
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, List, Optional, Sequence, Set, Tuple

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
from rcl_interfaces.msg import SetParametersResult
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
DEFAULT_INITIAL_POSITIONS = [0.0] * 9
DEFAULT_OUTPUT_DEGREES = [0.0] * 9
DEG_TO_RAD = math.pi / 180.0
DEFAULT_MIN_DEGREES = [-160.0, 0.0, -180.0, 0.0, -180.0, -80.0, -90.0, -180.0, -90.0]
DEFAULT_MAX_DEGREES = [160.0, 180.0, 180.0, 180.0, 180.0, 80.0, 90.0, 180.0, 10.0]
DEFAULT_JOINT_STATE_MIN_POSITIONS = [
    math.radians(-160.0),
    0.0,
    -math.pi,
    0.0,
    -math.pi,
    -1.39626,
    -1.57079,
    -math.pi,
    -1.570796,
]
DEFAULT_JOINT_STATE_MAX_POSITIONS = [
    math.radians(160.0),
    math.pi,
    math.pi,
    math.pi,
    math.pi,
    1.39626,
    1.57079,
    math.pi,
    0.174533,
]
IGNORED_HARDWARE_ERROR_SENTINEL = -999999
STATE_NUMBER_PATTERN = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)")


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


def parse_int_set(value: str) -> Set[int]:
    result: Set[int] = set()
    for token in value.replace(",", " ").split():
        token = token.strip()
        if not token:
            continue
        result.add(int(token))
    return result


@dataclass
class StateSnapshot:
    t_ms: int
    positions_deg: List[float]
    errors: List[int]
    mode: str = "UNKNOWN"
    estop_latched: bool = False
    estop_pin_pressed: bool = False


class ArduinoTrajectoryBridge(Node):
    def __init__(self):
        super().__init__("arduino_trajectory_bridge")
        self.callback_group = ReentrantCallbackGroup()

        self.declare_parameter("serial_port", "/dev/ttyACM0")
        self.declare_parameter("serial_baudrate", 115200)
        self.declare_parameter("serial_timeout_sec", 0.10)
        self.declare_parameter("serial_write_timeout_sec", 1.0)
        self.declare_parameter("serial_rx_buffer_limit", 8192)
        self.declare_parameter("serial_exclusive", True)
        self.declare_parameter("serial_connect_attempts", 5)
        self.declare_parameter("serial_connect_retry_delay_sec", 1.0)
        self.declare_parameter("serial_open_settle_sec", 1.0)
        self.declare_parameter("serial_reset_input_on_connect", True)
        self.declare_parameter("serial_reset_output_on_connect", True)
        self.declare_parameter("serial_toggle_dtr_on_connect", False)
        self.declare_parameter("serial_toggle_rts_on_connect", False)
        self.declare_parameter("serial_dtr_reset_low_sec", 0.10)
        self.declare_parameter("serial_dtr_reset_settle_sec", 2.0)
        self.declare_parameter("post_connect_delay_sec", 3.0)
        self.declare_parameter("arduino_init_on_connect", True)
        self.declare_parameter("arduino_init_command", "init")
        self.declare_parameter("arduino_init_response_timeout_sec", 30.0)
        self.declare_parameter("arduino_init_retry_attempts", 3)
        self.declare_parameter("arduino_init_retry_delay_sec", 2.0)
        self.declare_parameter("nonstate_response_quiet_sec", 0.25)
        self.declare_parameter("keep_serial_open_on_stream_failure", True)
        self.declare_parameter("connect_on_start", True)
        self.declare_parameter("auto_reconnect", True)
        self.declare_parameter("dry_run", False)
        self.declare_parameter("auto_stream_on", True)
        self.declare_parameter("state_stream_interval_ms", 200)
        self.declare_parameter("stream_on_retry_sec", 2.0)
        self.declare_parameter("stream_restart_off_delay_sec", 0.20)
        self.declare_parameter("state_stream_watchdog_sec", 5.0)
        self.declare_parameter("state_stream_reconnect_sec", 30.0)
        self.declare_parameter("state_stream_auto_reopen", False)
        self.declare_parameter("state_stream_reopen_without_packets", True)
        self.declare_parameter("startup_home_on_connect", False)
        self.declare_parameter("startup_home_delay_sec", 0.50)
        self.declare_parameter("startup_home_response_timeout_sec", 1.50)
        self.declare_parameter("startup_home_settle_sec", 0.50)
        self.declare_parameter("startup_home_ready_timeout_sec", 8.0)
        self.declare_parameter("ready_state_packets_required", 3)
        self.declare_parameter("state_feedback_required", True)
        self.declare_parameter("topic_state_feedback_required", False)
        self.declare_parameter("topic_latest_only", True)
        self.declare_parameter("topic_trajectory_mode", "final_point")
        self.declare_parameter("topic_respect_trajectory_timing", False)
        self.declare_parameter("action_profile_move_time_ms", 1200)
        self.declare_parameter("action_profile_acc_time_ms", 400)
        self.declare_parameter("action_start_blend_sec", 0.25)
        self.declare_parameter("action_start_blend_min_delta_rad", 0.03)
        self.declare_parameter("action_completion_settle_sec", 0.8)
        self.declare_parameter("topic_profile_move_time_ms", 250)
        self.declare_parameter("topic_profile_acc_time_ms", 80)
        self.declare_parameter("gripper_open_current_raw", 60)
        self.declare_parameter("gripper_close_current_raw", 120)
        self.declare_parameter("gripper_hold_current_raw", 80)
        self.declare_parameter("gripper_pwm_limit_raw", 885)
        self.declare_parameter("gripper_open_pwm_raw", 180)
        self.declare_parameter("gripper_close_pwm_raw", 400)
        self.declare_parameter("gripper_hold_pwm_raw", 80)
        self.declare_parameter("gripper_close_pwm_ramp_ms", 1000)
        self.declare_parameter("gripper_close_pwm_start_raw", 120)
        self.declare_parameter("gripper_open_position_rad", -0.392699)
        self.declare_parameter("gripper_home_position_rad", 0.0)
        self.declare_parameter("gripper_close_position_rad", 0.174533)
        self.declare_parameter("gripper_home_tolerance_rad", 0.087266)
        self.declare_parameter("response_collect_timeout_sec", 1.50)
        self.declare_parameter("publish_raw_state", False)
        self.declare_parameter("diagnostic_publish_interval_sec", 1.0)

        self.declare_parameter(
            "controller_action", "/arm_controller/follow_joint_trajectory"
        )
        self.declare_parameter(
            "gripper_controller_action", "/gripper_controller/follow_joint_trajectory"
        )
        self.declare_parameter("trajectory_topic", "/arm_controller/joint_trajectory")
        self.declare_parameter("trajectory_mode", "sampled")
        self.declare_parameter("command_interval_sec", 0.10)
        self.declare_parameter("respect_trajectory_timing", True)
        self.declare_parameter("goal_position_tolerance_rad", 0.10)
        self.declare_parameter("goal_feedback_ignored_joints", ["gripper_finger_joint"])
        self.declare_parameter("goal_completion_timeout_sec", 2.0)
        self.declare_parameter("joint_state_publish_rate_hz", 20.0)
        self.declare_parameter(
            "ignored_hardware_error_codes", [IGNORED_HARDWARE_ERROR_SENTINEL]
        )
        self.declare_parameter(
            "ignored_hardware_error_codes_by_joint",
            ["gripper_finger_joint:32"],
        )
        self.declare_parameter("hardware_error_auto_recover_enabled", True)
        self.declare_parameter("hardware_error_auto_recover_codes", [32])
        self.declare_parameter("hardware_error_auto_recover_joints", [""])
        self.declare_parameter("hardware_error_auto_recover_home_command", "home")
        self.declare_parameter("hardware_error_auto_recover_recover_command", "recover")
        self.declare_parameter("hardware_error_auto_recover_home_timeout_sec", 0.50)
        self.declare_parameter("hardware_error_auto_recover_delay_sec", 10.50)
        self.declare_parameter("hardware_error_auto_recover_require_home_reached", True)
        self.declare_parameter("hardware_error_auto_recover_home_wait_timeout_sec", 20.0)
        self.declare_parameter("hardware_error_auto_recover_home_tolerance_deg", 8.0)
        self.declare_parameter("hardware_error_auto_recover_timeout_sec", 3.00)
        self.declare_parameter("hardware_error_auto_recover_cooldown_sec", 20.00)
        self.declare_parameter("open_loop_joint_state_tracking", True)
        self.declare_parameter("simulated_feedback_joint_names", [""])
        self.declare_parameter("use_joint_offsets", True)

        self.declare_parameter("moveit_joint_names", MOVEIT_JOINT_NAMES)
        self.declare_parameter("joint_names_by_id", JOINT_NAMES_BY_ID)
        self.declare_parameter("arduino_output_names", DEFAULT_OUTPUT_NAMES)
        self.declare_parameter("initial_robot_positions", DEFAULT_INITIAL_POSITIONS)
        self.declare_parameter("default_output_degrees", DEFAULT_OUTPUT_DEGREES)
        self.declare_parameter(
            "joint_position_scales_to_degrees",
            [180.0 / math.pi] * 9,
        )
        self.declare_parameter("joint_offsets_degrees", [0.0] * 9)
        self.declare_parameter("joint_directions", [1.0] * 9)
        self.declare_parameter("min_degrees", DEFAULT_MIN_DEGREES)
        self.declare_parameter("max_degrees", DEFAULT_MAX_DEGREES)
        self.declare_parameter("pregrasp_joint_bias_enabled", False)
        self.declare_parameter("pregrasp_joint_bias_joint_name", "elbow_pitch_joint")
        self.declare_parameter("pregrasp_joint_bias_degrees", 0.0)
        self.declare_parameter("pregrasp_joint_bias_joint_names", [""])
        self.declare_parameter("pregrasp_joint_bias_degrees_list", [0.0])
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
        self.serial_rx_buffer_limit = max(
            1024, int(self.get_parameter("serial_rx_buffer_limit").value)
        )
        self.serial_exclusive = bool(self.get_parameter("serial_exclusive").value)
        self.serial_connect_attempts = max(
            1, int(self.get_parameter("serial_connect_attempts").value)
        )
        self.serial_connect_retry_delay_sec = max(
            0.0, float(self.get_parameter("serial_connect_retry_delay_sec").value)
        )
        self.serial_open_settle_sec = max(
            0.0, float(self.get_parameter("serial_open_settle_sec").value)
        )
        self.serial_reset_input_on_connect = bool(
            self.get_parameter("serial_reset_input_on_connect").value
        )
        self.serial_reset_output_on_connect = bool(
            self.get_parameter("serial_reset_output_on_connect").value
        )
        self.serial_toggle_dtr_on_connect = bool(
            self.get_parameter("serial_toggle_dtr_on_connect").value
        )
        self.serial_toggle_rts_on_connect = bool(
            self.get_parameter("serial_toggle_rts_on_connect").value
        )
        self.serial_dtr_reset_low_sec = max(
            0.0, float(self.get_parameter("serial_dtr_reset_low_sec").value)
        )
        self.serial_dtr_reset_settle_sec = max(
            0.0, float(self.get_parameter("serial_dtr_reset_settle_sec").value)
        )
        self.post_connect_delay_sec = float(
            self.get_parameter("post_connect_delay_sec").value
        )
        self.arduino_init_on_connect = bool(
            self.get_parameter("arduino_init_on_connect").value
        )
        self.arduino_init_command = str(
            self.get_parameter("arduino_init_command").value
        ).strip()
        self.arduino_init_response_timeout_sec = max(
            0.0, float(self.get_parameter("arduino_init_response_timeout_sec").value)
        )
        self.arduino_init_retry_attempts = max(
            1, int(self.get_parameter("arduino_init_retry_attempts").value)
        )
        self.arduino_init_retry_delay_sec = max(
            0.0, float(self.get_parameter("arduino_init_retry_delay_sec").value)
        )
        self.nonstate_response_quiet_sec = max(
            0.0, float(self.get_parameter("nonstate_response_quiet_sec").value)
        )
        self.keep_serial_open_on_stream_failure = bool(
            self.get_parameter("keep_serial_open_on_stream_failure").value
        )
        self.connect_on_start = bool(self.get_parameter("connect_on_start").value)
        self.auto_reconnect = bool(self.get_parameter("auto_reconnect").value)
        self.dry_run = bool(self.get_parameter("dry_run").value)
        self.auto_stream_on = bool(self.get_parameter("auto_stream_on").value)
        self.state_stream_interval_ms = max(
            50, int(self.get_parameter("state_stream_interval_ms").value)
        )
        self.stream_on_retry_sec = float(
            self.get_parameter("stream_on_retry_sec").value
        )
        self.stream_restart_off_delay_sec = max(
            0.0, float(self.get_parameter("stream_restart_off_delay_sec").value)
        )
        self.state_stream_watchdog_sec = float(
            self.get_parameter("state_stream_watchdog_sec").value
        )
        self.state_stream_reconnect_sec = float(
            self.get_parameter("state_stream_reconnect_sec").value
        )
        self.state_stream_auto_reopen = bool(
            self.get_parameter("state_stream_auto_reopen").value
        )
        self.state_stream_reopen_without_packets = bool(
            self.get_parameter("state_stream_reopen_without_packets").value
        )
        self.startup_home_on_connect = bool(
            self.get_parameter("startup_home_on_connect").value
        )
        self.startup_home_delay_sec = float(
            self.get_parameter("startup_home_delay_sec").value
        )
        self.startup_home_response_timeout_sec = float(
            self.get_parameter("startup_home_response_timeout_sec").value
        )
        self.startup_home_settle_sec = float(
            self.get_parameter("startup_home_settle_sec").value
        )
        self.startup_home_ready_timeout_sec = float(
            self.get_parameter("startup_home_ready_timeout_sec").value
        )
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
        self.action_profile_move_time_ms = int(
            self.get_parameter("action_profile_move_time_ms").value
        )
        self.action_profile_acc_time_ms = int(
            self.get_parameter("action_profile_acc_time_ms").value
        )
        self.action_start_blend_sec = max(
            0.0, float(self.get_parameter("action_start_blend_sec").value)
        )
        self.action_start_blend_min_delta_rad = max(
            0.0,
            float(self.get_parameter("action_start_blend_min_delta_rad").value),
        )
        self.action_completion_settle_sec = max(
            0.0, float(self.get_parameter("action_completion_settle_sec").value)
        )
        self.topic_profile_move_time_ms = int(
            self.get_parameter("topic_profile_move_time_ms").value
        )
        self.topic_profile_acc_time_ms = int(
            self.get_parameter("topic_profile_acc_time_ms").value
        )
        self.gripper_open_current_raw = int(
            self.get_parameter("gripper_open_current_raw").value
        )
        self.gripper_close_current_raw = int(
            self.get_parameter("gripper_close_current_raw").value
        )
        self.gripper_hold_current_raw = int(
            self.get_parameter("gripper_hold_current_raw").value
        )
        self.gripper_pwm_limit_raw = int(
            self.get_parameter("gripper_pwm_limit_raw").value
        )
        self.gripper_open_pwm_raw = int(
            self.get_parameter("gripper_open_pwm_raw").value
        )
        self.gripper_close_pwm_raw = int(
            self.get_parameter("gripper_close_pwm_raw").value
        )
        self.gripper_hold_pwm_raw = int(
            self.get_parameter("gripper_hold_pwm_raw").value
        )
        self.gripper_close_pwm_ramp_ms = int(
            self.get_parameter("gripper_close_pwm_ramp_ms").value
        )
        self.gripper_close_pwm_start_raw = int(
            self.get_parameter("gripper_close_pwm_start_raw").value
        )
        self.gripper_open_position_rad = float(
            self.get_parameter("gripper_open_position_rad").value
        )
        self.gripper_home_position_rad = float(
            self.get_parameter("gripper_home_position_rad").value
        )
        self.gripper_close_position_rad = float(
            self.get_parameter("gripper_close_position_rad").value
        )
        self.gripper_home_tolerance_rad = max(
            0.0, float(self.get_parameter("gripper_home_tolerance_rad").value)
        )
        self.response_collect_timeout_sec = float(
            self.get_parameter("response_collect_timeout_sec").value
        )
        self.publish_raw_state = bool(
            self.get_parameter("publish_raw_state").value
        )
        self.diagnostic_publish_interval_sec = max(
            0.0,
            float(self.get_parameter("diagnostic_publish_interval_sec").value),
        )
        self._last_diagnostic_publish_monotonic = 0.0

        self.controller_action = str(self.get_parameter("controller_action").value)
        self.gripper_controller_action = str(
            self.get_parameter("gripper_controller_action").value
        )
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
        self.goal_feedback_ignored_joints = {
            str(name)
            for name in self.get_parameter("goal_feedback_ignored_joints").value
            if str(name)
        }
        self.goal_completion_timeout_sec = float(
            self.get_parameter("goal_completion_timeout_sec").value
        )
        self.joint_state_publish_rate_hz = float(
            self.get_parameter("joint_state_publish_rate_hz").value
        )
        self.ignored_hardware_error_codes = {
            int(value)
            for value in self.get_parameter("ignored_hardware_error_codes").value
            if int(value) != IGNORED_HARDWARE_ERROR_SENTINEL
        }
        self.ignored_hardware_error_codes_by_joint = (
            self._parse_joint_hardware_error_ignores(
                self.get_parameter("ignored_hardware_error_codes_by_joint").value
            )
        )
        self.hardware_error_auto_recover_enabled = bool(
            self.get_parameter("hardware_error_auto_recover_enabled").value
        )
        self.hardware_error_auto_recover_codes = {
            int(value)
            for value in self.get_parameter("hardware_error_auto_recover_codes").value
        }
        self.hardware_error_auto_recover_joints = {
            str(name).strip()
            for name in self.get_parameter("hardware_error_auto_recover_joints").value
            if str(name).strip()
        }
        self.hardware_error_auto_recover_home_command = str(
            self.get_parameter("hardware_error_auto_recover_home_command").value
        ).strip()
        self.hardware_error_auto_recover_recover_command = str(
            self.get_parameter("hardware_error_auto_recover_recover_command").value
        ).strip()
        self.hardware_error_auto_recover_home_timeout_sec = max(
            0.0,
            float(self.get_parameter("hardware_error_auto_recover_home_timeout_sec").value),
        )
        self.hardware_error_auto_recover_delay_sec = max(
            0.0,
            float(self.get_parameter("hardware_error_auto_recover_delay_sec").value),
        )
        self.hardware_error_auto_recover_require_home_reached = bool(
            self.get_parameter("hardware_error_auto_recover_require_home_reached").value
        )
        self.hardware_error_auto_recover_home_wait_timeout_sec = max(
            0.0,
            float(
                self.get_parameter(
                    "hardware_error_auto_recover_home_wait_timeout_sec"
                ).value
            ),
        )
        self.hardware_error_auto_recover_home_tolerance_deg = max(
            0.0,
            float(self.get_parameter("hardware_error_auto_recover_home_tolerance_deg").value),
        )
        self.hardware_error_auto_recover_timeout_sec = max(
            0.0,
            float(self.get_parameter("hardware_error_auto_recover_timeout_sec").value),
        )
        self.hardware_error_auto_recover_cooldown_sec = max(
            0.0,
            float(self.get_parameter("hardware_error_auto_recover_cooldown_sec").value),
        )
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
        self._offline_joints: Set[str] = set()

        self.default_output_degrees = normalize_vector(
            self.get_parameter("default_output_degrees").value,
            self.output_count,
            0.0,
        )
        self.current_output_degrees = list(self.default_output_degrees)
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
        self.pregrasp_joint_biases: List[Tuple[int, str, float]] = []
        self._configure_pregrasp_joint_biases_from_values(
            self.get_parameter("pregrasp_joint_bias_enabled").value,
            self.get_parameter("pregrasp_joint_bias_joint_names").value,
            self.get_parameter("pregrasp_joint_bias_degrees_list").value,
            self.get_parameter("pregrasp_joint_bias_joint_name").value,
            self.get_parameter("pregrasp_joint_bias_degrees").value,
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
        self._connect_lock = threading.Lock()
        self._serial_rx_buffer_lock = threading.Lock()
        self._serial_rx_buffer = bytearray()
        self._state_lock = threading.Lock()
        self._nonstate_condition = threading.Condition()
        self._recent_nonstate_lines: Deque[Tuple[float, str]] = deque(maxlen=200)
        self._stop_event = threading.Event()
        self._reader_thread: Optional[threading.Thread] = None
        self._trajectory_lock = threading.Lock()
        self._active_topic_worker: Optional[threading.Thread] = None
        self._topic_worker_lock = threading.Lock()
        self._pending_topic_trajectory: Optional[JointTrajectory] = None
        self._pregrasp_joint_bias_active = False
        self._pregrasp_joint_bias_consumed = False
        self._pregrasp_joint_bias_applied_logged = False
        self._active_profile: Optional[Tuple[int, int]] = None

        self._state_packets_received = 0
        self._ready = False
        self._last_state_t_ms = 0
        self._last_state_ros_time = self.get_clock().now()
        self._last_state_monotonic = 0.0
        self._arduino_mode = "UNKNOWN"
        self._arduino_estop_latched = False
        self._arduino_estop_pin_pressed = False
        self._last_serial_line_monotonic = 0.0
        self._serial_connected_monotonic = 0.0
        self._last_stream_on_attempt_monotonic = 0.0
        self._last_reconnect_attempt_monotonic = 0.0
        self._connect_setup_in_progress = False
        self._state_parse_failure_count = 0
        self._last_state_parse_failure_log_monotonic = 0.0
        self._hardware_error_auto_recover_lock = threading.Lock()
        self._hardware_error_auto_recover_active = False
        self._hardware_error_auto_recover_last_trigger_monotonic = 0.0
        self.add_on_set_parameters_callback(self._handle_parameter_update)

        self.action_server = ActionServer(
            self,
            FollowJointTrajectory,
            self.controller_action,
            execute_callback=self._execute_action,
            goal_callback=self._goal_callback,
            cancel_callback=self._cancel_callback,
            callback_group=self.callback_group,
        )
        self.gripper_action_server = ActionServer(
            self,
            FollowJointTrajectory,
            self.gripper_controller_action,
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
        self.state_stream_watchdog_timer = self.create_timer(
            1.0,
            self._watch_state_stream,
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
            "arduino_release_estop",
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
            "arduino_init",
            self._handle_init,
            callback_group=self.callback_group,
        )
        self.create_service(
            Trigger,
            "arduino_grip_open",
            self._handle_grip_open,
            callback_group=self.callback_group,
        )
        self.create_service(
            Trigger,
            "arduino_grip_close",
            self._handle_grip_close,
            callback_group=self.callback_group,
        )
        self.create_service(
            Trigger,
            "arduino_grip_home",
            self._handle_grip_home,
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
        self.create_service(
            Trigger,
            "arduino_torque_off",
            self._handle_torque_off,
            callback_group=self.callback_group,
        )
        self.create_service(
            Trigger,
            "arduino_torque_on",
            self._handle_torque_on,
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

        with self._connect_lock:
            for attempt in range(1, self.serial_connect_attempts + 1):
                with self._serial_lock:
                    if self._serial and self._serial.is_open:
                        return True

                serial_handle = None
                try:
                    serial_kwargs = {
                        "port": self.serial_port,
                        "baudrate": self.serial_baudrate,
                        "timeout": self.serial_timeout_sec,
                        "write_timeout": self.serial_write_timeout_sec,
                    }
                    if self.serial_exclusive:
                        serial_kwargs["exclusive"] = True
                    try:
                        serial_handle = serial.Serial(**serial_kwargs)
                    except TypeError:
                        serial_kwargs.pop("exclusive", None)
                        serial_handle = serial.Serial(**serial_kwargs)

                    if self.serial_reset_output_on_connect:
                        serial_handle.reset_output_buffer()
                    if self.serial_reset_input_on_connect:
                        serial_handle.reset_input_buffer()

                    with self._serial_lock:
                        self._serial = serial_handle
                        self._serial_connected_monotonic = time.monotonic()
                        self._last_serial_line_monotonic = 0.0
                        self._last_state_monotonic = 0.0
                        self._state_packets_received = 0
                        self._last_stream_on_attempt_monotonic = 0.0
                        self._ready = False
                        self._connect_setup_in_progress = True
                    self._reset_serial_rx_buffer()
                    self._start_reader_thread()

                    # Opening the USB CDC port usually resets Arduino-class boards.
                    # Make that behavior explicit so the bridge can recover the board
                    # without the IDE Serial Monitor or a physical USB replug.
                    # Keep RTS optional: some USB CDC stacks react differently to RTS
                    # than the Arduino IDE serial monitor, while DTR is the reset line
                    # we actually need to exercise.
                    if self.serial_toggle_dtr_on_connect:
                        try:
                            serial_handle.setDTR(False)
                            if self.serial_toggle_rts_on_connect:
                                serial_handle.setRTS(False)
                            if self.serial_dtr_reset_low_sec > 0.0:
                                time.sleep(self.serial_dtr_reset_low_sec)
                            serial_handle.setDTR(True)
                            if self.serial_toggle_rts_on_connect:
                                serial_handle.setRTS(True)
                            if self.serial_dtr_reset_settle_sec > 0.0:
                                self.get_logger().info(
                                    "Waiting %.1f sec after Arduino DTR reset."
                                    % self.serial_dtr_reset_settle_sec
                                )
                                time.sleep(self.serial_dtr_reset_settle_sec)
                        except Exception as exc:
                            self.get_logger().warn(
                                f"Failed to toggle Arduino DTR on connect: {exc}"
                            )
                            if self.serial_open_settle_sec > 0.0:
                                time.sleep(self.serial_open_settle_sec)
                    elif self.serial_open_settle_sec > 0.0:
                        time.sleep(self.serial_open_settle_sec)

                    if self.post_connect_delay_sec > 0.0:
                        self.get_logger().info(
                            "Waiting %.1f sec for Arduino setup/home sequence."
                            % self.post_connect_delay_sec
                        )
                        time.sleep(self.post_connect_delay_sec)
                    self.get_logger().info(
                        f"Connected to Arduino on {self.serial_port} "
                        f"(attempt {attempt}/{self.serial_connect_attempts})"
                    )
                    break
                except (SerialException, OSError, TypeError, ValueError) as exc:
                    if serial_handle is not None:
                        try:
                            serial_handle.close()
                        except Exception:
                            pass
                    self.get_logger().warn(
                        "Failed to open Arduino serial port %s "
                        "(attempt %d/%d): %s. If this repeats, check for another "
                        "process holding the port with `lsof %s` or `fuser %s`."
                        % (
                            self.serial_port,
                            attempt,
                            self.serial_connect_attempts,
                            exc,
                            self.serial_port,
                            self.serial_port,
                        )
                    )
                    if attempt < self.serial_connect_attempts:
                        time.sleep(self.serial_connect_retry_delay_sec)
            else:
                self.get_logger().error(
                    f"Failed to open Arduino serial port {self.serial_port} "
                    f"after {self.serial_connect_attempts} attempt(s)."
                )
                return False

        try:
            if self.auto_stream_on:
                try:
                    self._collect_nonstate_response(
                        "stream_off",
                        timeout_sec=min(0.30, self.response_collect_timeout_sec),
                    )
                except SerialException as exc:
                    self.get_logger().warn(
                        f"Failed to quiet Arduino state stream before setup: {exc}"
                    )
            self._send_arduino_init_config()
            self._send_state_stream_rate_config()
            self._send_gripper_current_config()
            self._send_gripper_pwm_limit_config()
            self._send_gripper_pwm_config()
            self._send_gripper_pwm_ramp_config()
            if self.startup_home_on_connect:
                self._run_startup_home_sequence()
            elif self.auto_stream_on:
                try:
                    self._send_stream_on()
                except SerialException as exc:
                    self.get_logger().error(
                        f"Failed to enable Arduino state stream: {exc}"
                    )
                    if not self.keep_serial_open_on_stream_failure:
                        self._disconnect_serial()
                        return False
                    self.get_logger().warn(
                        "Keeping Arduino serial port open; watchdog will continue stream_on retries."
                    )
            return True
        finally:
            self._connect_setup_in_progress = False

    def _send_arduino_init_config(self):
        if not self.arduino_init_on_connect or not self.arduino_init_command:
            return

        for attempt in range(1, self.arduino_init_retry_attempts + 1):
            self.get_logger().info(
                "Sending Arduino init command: %s (attempt %d/%d). "
                "This may take several seconds while Dynamixel modes/profiles are reapplied."
                % (
                    self.arduino_init_command,
                    attempt,
                    self.arduino_init_retry_attempts,
                )
            )
            try:
                response = self._collect_nonstate_response(
                    self.arduino_init_command,
                    timeout_sec=self.arduino_init_response_timeout_sec,
                    expected_substrings=("init,done", "error,estop_latched"),
                )
            except SerialException as exc:
                self.get_logger().warn(
                    "Arduino init command failed; keeping serial open for watchdog retries: %s"
                    % exc
                )
                return

            if response:
                self.get_logger().info(
                    "Arduino init response: %s"
                    % (response if len(response) <= 500 else response[:497] + "...")
                )
            else:
                self.get_logger().warn(
                    "Arduino init command produced no captured response; continuing."
                )
                return

            if "error,estop_latched" in response:
                return

            if not self._init_response_has_no_motors(response):
                return

            if attempt >= self.arduino_init_retry_attempts:
                self.get_logger().error(
                    "Arduino init completed, but every Dynamixel ID was reported "
                    "as not found after %d attempt(s). Check Dynamixel power/bus wiring."
                    % self.arduino_init_retry_attempts
                )
                return

            self.get_logger().warn(
                "Arduino init found no Dynamixel motors. Waiting %.1f sec and retrying init."
                % self.arduino_init_retry_delay_sec
            )
            if self.arduino_init_retry_delay_sec > 0.0:
                time.sleep(self.arduino_init_retry_delay_sec)

    def _init_response_has_no_motors(self, response: str) -> bool:
        if " configured" in response:
            return False
        return all(
            f"ID {motor_id} not found" in response
            for motor_id in range(1, self.output_count + 1)
        )

    def _send_state_stream_rate_config(self):
        if self.state_stream_interval_ms <= 0:
            return

        command = "stream_rate,%d" % self.state_stream_interval_ms
        try:
            response = self._collect_nonstate_response(
                command, timeout_sec=min(0.50, self.response_collect_timeout_sec)
            )
            if response and "stream_rate" not in response:
                self.get_logger().warn(
                    "Arduino did not acknowledge stream_rate command. "
                    "Upload the latest Arduino sketch to enable this setting. "
                    f"Response: {response}"
                )
                return
            self.get_logger().info(
                "Configured Arduino state stream interval: %d ms"
                % self.state_stream_interval_ms
            )
        except SerialException as exc:
            self.get_logger().warn(
                f"Failed to configure Arduino state stream interval: {exc}"
            )

    def _send_gripper_current_config(self):
        if (
            self.gripper_open_current_raw <= 0
            or self.gripper_close_current_raw <= 0
            or self.gripper_hold_current_raw <= 0
        ):
            self.get_logger().warn(
                "Skipping gripper current config because one or more values are <= 0."
            )
            return

        command = (
            "grip_current,%d,%d,%d"
            % (
                self.gripper_open_current_raw,
                self.gripper_close_current_raw,
                self.gripper_hold_current_raw,
            )
        )
        try:
            self._collect_nonstate_response(
                command, timeout_sec=min(0.50, self.response_collect_timeout_sec)
            )
            self.get_logger().info(
                "Configured gripper currents raw: open=%d close=%d hold=%d"
                % (
                    self.gripper_open_current_raw,
                    self.gripper_close_current_raw,
                    self.gripper_hold_current_raw,
                )
            )
        except SerialException as exc:
            self.get_logger().warn(f"Failed to configure gripper currents: {exc}")

    def _send_gripper_pwm_limit_config(self):
        if self.gripper_pwm_limit_raw <= 0:
            self.get_logger().warn("Skipping gripper PWM limit because value is <= 0.")
            return

        command = "grip_pwm_limit,%d" % self.gripper_pwm_limit_raw
        try:
            self._collect_nonstate_response(
                command, timeout_sec=min(0.50, self.response_collect_timeout_sec)
            )
            self.get_logger().info(
                "Configured gripper PWM limit raw: %d" % self.gripper_pwm_limit_raw
            )
        except SerialException as exc:
            self.get_logger().warn(f"Failed to configure gripper PWM limit: {exc}")

    def _send_gripper_pwm_config(self):
        if (
            self.gripper_open_pwm_raw <= 0
            or self.gripper_close_pwm_raw <= 0
            or self.gripper_hold_pwm_raw < 0
        ):
            self.get_logger().warn(
                "Skipping gripper PWM config because one or more values are out of range."
            )
            return

        command = (
            "grip_pwm,%d,%d,%d"
            % (
                self.gripper_open_pwm_raw,
                self.gripper_close_pwm_raw,
                self.gripper_hold_pwm_raw,
            )
        )
        try:
            self._collect_nonstate_response(
                command, timeout_sec=min(0.50, self.response_collect_timeout_sec)
            )
            self.get_logger().info(
                "Configured gripper PWM raw: open=-%d close=%d hold=%d"
                % (
                    self.gripper_open_pwm_raw,
                    self.gripper_close_pwm_raw,
                    self.gripper_hold_pwm_raw,
                )
            )
        except SerialException as exc:
            self.get_logger().warn(f"Failed to configure gripper PWM values: {exc}")

    def _send_gripper_pwm_ramp_config(self):
        if self.gripper_close_pwm_ramp_ms < 0 or self.gripper_close_pwm_start_raw < 0:
            self.get_logger().warn(
                "Skipping gripper PWM ramp config because one or more values are out of range."
            )
            return

        command = (
            "grip_pwm_ramp,%d,%d"
            % (
                self.gripper_close_pwm_ramp_ms,
                self.gripper_close_pwm_start_raw,
            )
        )
        try:
            self._collect_nonstate_response(
                command, timeout_sec=min(0.50, self.response_collect_timeout_sec)
            )
            self.get_logger().info(
                "Configured gripper close PWM ramp: ramp_ms=%d start_raw=%d"
                % (
                    self.gripper_close_pwm_ramp_ms,
                    self.gripper_close_pwm_start_raw,
                )
            )
        except SerialException as exc:
            self.get_logger().warn(f"Failed to configure gripper PWM ramp: {exc}")

    def _send_stream_on(self):
        self._last_stream_on_attempt_monotonic = time.monotonic()
        self._send_serial_command("stream_on")

    def _restart_state_stream(self):
        self._last_stream_on_attempt_monotonic = time.monotonic()
        try:
            self._collect_nonstate_response(
                "stream_off", timeout_sec=min(0.30, self.response_collect_timeout_sec)
            )
        except SerialException:
            raise
        except Exception as exc:
            self.get_logger().warn(f"Unexpected stream_off retry response error: {exc}")
        if self.stream_restart_off_delay_sec > 0.0:
            time.sleep(self.stream_restart_off_delay_sec)
        self._send_serial_command("stream_on")

    def _run_startup_home_sequence(self):
        if self.startup_home_delay_sec > 0.0:
            self.get_logger().info(
                "Waiting %.2f sec before startup home command."
                % self.startup_home_delay_sec
            )
            time.sleep(self.startup_home_delay_sec)

        self.get_logger().warn(
            "Sending startup home command to Arduino. "
            "Use startup_home_on_connect:=false if this motion is not desired."
        )
        try:
            with self._state_lock:
                self._ready = False
                self._state_packets_received = 0
            response_text = self._collect_nonstate_response(
                "home", timeout_sec=self.startup_home_response_timeout_sec
            )
            if response_text:
                self.get_logger().info(f"Arduino startup home response: {response_text}")
            self.last_output_degrees = list(self.default_output_degrees)
            if self.auto_stream_on:
                self._send_stream_on()
            if self.startup_home_settle_sec > 0.0:
                time.sleep(self.startup_home_settle_sec)
            if self._wait_until_ready(self.startup_home_ready_timeout_sec):
                self.get_logger().info(
                    "Arduino state stream is ready after startup home."
                )
            else:
                self.get_logger().warn(
                    "Timed out waiting for Arduino state stream after startup home."
                )
        except SerialException as exc:
            self.get_logger().error(f"Startup home command failed: {exc}")

    def _wait_until_ready(self, timeout_sec: float) -> bool:
        deadline = time.monotonic() + max(0.0, timeout_sec)
        while time.monotonic() < deadline:
            with self._state_lock:
                if self._ready:
                    return True
            time.sleep(0.05)
        with self._state_lock:
            return self._ready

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
                bytes_to_read = 1
                try:
                    waiting = int(getattr(serial_handle, "in_waiting", 0) or 0)
                    if waiting > 0:
                        bytes_to_read = min(waiting, 512)
                except (OSError, TypeError, ValueError):
                    bytes_to_read = 1
                chunk = serial_handle.read(bytes_to_read)
            except (SerialException, OSError, TypeError, ValueError, AttributeError) as exc:
                self.get_logger().error(f"Serial read error: {exc}")
                self._disconnect_serial(close_handle=serial_handle)
                time.sleep(0.5)
                continue

            if not chunk:
                continue

            for decoded in self._drain_serial_lines(chunk):
                if not decoded:
                    continue
                self._last_serial_line_monotonic = time.monotonic()
                self._handle_serial_line(decoded)

    def _reset_serial_rx_buffer(self):
        with self._serial_rx_buffer_lock:
            self._serial_rx_buffer.clear()

    def _drain_serial_lines(self, chunk: bytes) -> List[str]:
        lines: List[str] = []
        with self._serial_rx_buffer_lock:
            self._serial_rx_buffer.extend(chunk)
            while True:
                newline_index = self._serial_rx_buffer.find(b"\n")
                if newline_index < 0:
                    break

                raw_line = bytes(self._serial_rx_buffer[:newline_index])
                del self._serial_rx_buffer[: newline_index + 1]

                decoded = raw_line.decode("utf-8", "replace").strip()
                if decoded:
                    lines.append(decoded)

            if len(self._serial_rx_buffer) > self.serial_rx_buffer_limit:
                tail = bytes(self._serial_rx_buffer[-self.serial_rx_buffer_limit :])
                state_index = tail.rfind(b"state,")
                if state_index > 0:
                    tail = tail[state_index:]
                self._serial_rx_buffer = bytearray(tail)
                self.get_logger().warn(
                    "Arduino serial RX buffer exceeded %d bytes; discarded stale "
                    "partial data and resynchronized."
                    % self.serial_rx_buffer_limit
                )

        return lines

    def _handle_serial_line(self, line: str):
        if self.publish_raw_state:
            self.raw_state_pub.publish(String(data=line))

        state_line = self._extract_state_line(line)
        if state_line is not None:
            if not state_line:
                return
            snapshot = self._parse_state_line(state_line)
            if snapshot is None:
                self._log_state_parse_failure(state_line)
                return
            self._apply_state_snapshot(snapshot)
            return

        with self._nonstate_condition:
            self._recent_nonstate_lines.append((time.monotonic(), line))
            self._nonstate_condition.notify_all()

    @staticmethod
    def _extract_state_line(line: str) -> Optional[str]:
        stripped = line.strip()
        if not stripped:
            return None
        if stripped.startswith("state,t_ms"):
            return ""
        state_index = stripped.rfind("state,")
        if state_index < 0:
            return None
        return stripped[state_index:]

    def _parse_state_line(self, line: str) -> Optional[StateSnapshot]:
        parts = [item.strip() for item in line.split(",")]
        if len(parts) < 2 or parts[0] != "state":
            return None

        compact_len = 2 + self.output_count * 2
        legacy_len = 2 + self.output_count * 3
        metadata_keys = {"mode", "estop", "estop_pin"}

        try:
            t_ms = int(parts[1])
            positions_deg: List[float] = []
            errors: List[int] = []

            # Preferred compact format from the optimized Arduino sketch:
            # state,t_ms,pos1_deg,err1,...,pos9_deg,err9,mode,...
            if (
                len(parts) >= compact_len
                and (
                    len(parts) == compact_len
                    or parts[compact_len].strip().casefold() in metadata_keys
                )
            ):
                index = 2
                for _ in range(self.output_count):
                    positions_deg.append(float(parts[index]))
                    errors.append(int(parts[index + 1]))
                    index += 2
                metadata = self._parse_state_metadata(parts[index:])
            elif len(parts) >= legacy_len:
                # Backward compatibility for the older format:
                # state,t_ms,pos1_deg,vel1_deg_s,err1,...
                index = 2
                for _ in range(self.output_count):
                    positions_deg.append(float(parts[index]))
                    errors.append(int(parts[index + 2]))
                    index += 3
                metadata = self._parse_state_metadata(parts[index:])
            else:
                return self._parse_state_line_numeric_fallback(line)

            return StateSnapshot(
                t_ms=t_ms,
                positions_deg=positions_deg,
                errors=errors,
                mode=metadata.get("mode", "UNKNOWN"),
                estop_latched=self._truthy_metadata(metadata.get("estop", "0")),
                estop_pin_pressed=self._truthy_metadata(
                    metadata.get("estop_pin", "0")
                ),
            )
        except ValueError:
            return self._parse_state_line_numeric_fallback(line)

    def _parse_state_line_numeric_fallback(self, line: str) -> Optional[StateSnapshot]:
        """Recover useful state packets from slightly corrupted serial lines.

        Arduino USB CDC occasionally merges text fragments when the host opens
        or resets the port. The strict CSV parser above is kept for normal data;
        this fallback extracts the required numeric fields so one bad comma or a
        stray prefix does not keep the bridge stuck in not-ready forever.
        """
        if not line.startswith("state,"):
            return None

        metadata = self._parse_state_metadata_from_line(line)
        numeric_region = self._state_numeric_region(line)
        numbers = [match.group(0) for match in STATE_NUMBER_PATTERN.finditer(numeric_region)]
        compact_needed = 1 + self.output_count * 2
        legacy_needed = 1 + self.output_count * 3
        if len(numbers) < compact_needed:
            return None

        try:
            t_ms = int(float(numbers[0]))
            positions_deg: List[float] = []
            errors: List[int] = []
            if len(numbers) >= legacy_needed and not metadata:
                for index in range(self.output_count):
                    base = 1 + index * 3
                    positions_deg.append(float(numbers[base]))
                    errors.append(int(round(float(numbers[base + 2]))))
            else:
                for index in range(self.output_count):
                    base = 1 + index * 2
                    positions_deg.append(float(numbers[base]))
                    errors.append(int(round(float(numbers[base + 1]))))

            return StateSnapshot(
                t_ms=t_ms,
                positions_deg=positions_deg,
                errors=errors,
                mode=metadata.get("mode", "UNKNOWN"),
                estop_latched=self._truthy_metadata(metadata.get("estop", "0")),
                estop_pin_pressed=self._truthy_metadata(
                    metadata.get("estop_pin", "0")
                ),
            )
        except (ValueError, IndexError):
            return None

    @staticmethod
    def _state_numeric_region(line: str) -> str:
        metadata_markers = (",mode,", ",estop,", ",estop_pin,", ",auto_reinit,")
        end = len(line)
        for marker in metadata_markers:
            index = line.find(marker)
            if index >= 0:
                end = min(end, index)
        return line[:end]

    def _parse_state_metadata_from_line(self, line: str) -> Dict[str, str]:
        parts = [item.strip() for item in line.split(",")]
        metadata_keys = {"mode", "estop", "estop_pin", "auto_reinit"}
        for index, part in enumerate(parts):
            if part.casefold() in metadata_keys:
                return self._parse_state_metadata(parts[index:])
        return {}

    @staticmethod
    def _parse_state_metadata(parts: Sequence[str]) -> Dict[str, str]:
        metadata: Dict[str, str] = {}
        for index in range(0, len(parts) - 1, 2):
            key = parts[index].strip().casefold()
            if key:
                metadata[key] = parts[index + 1].strip()
        return metadata

    @staticmethod
    def _truthy_metadata(value: str) -> bool:
        return str(value).strip().casefold() in {"1", "true", "yes", "pressed", "on"}

    def _log_state_parse_failure(self, line: str):
        self._state_parse_failure_count += 1
        now = time.monotonic()
        if now - self._last_state_parse_failure_log_monotonic < 2.0:
            return

        suppressed = max(0, self._state_parse_failure_count - 1)
        suffix = f" (suppressed {suppressed} similar line(s))" if suppressed else ""
        preview = line if len(line) <= 240 else line[:237] + "..."
        self.get_logger().warn(
            f"Failed to parse Arduino state line{suffix}: {preview}"
        )
        self._state_parse_failure_count = 0
        self._last_state_parse_failure_log_monotonic = now

    def _apply_state_snapshot(self, snapshot: StateSnapshot):
        self._state_parse_failure_count = 0
        with self._state_lock:
            self._last_state_t_ms = snapshot.t_ms
            self._last_state_ros_time = self.get_clock().now()
            self._last_state_monotonic = time.monotonic()
            self._arduino_mode = snapshot.mode
            self._arduino_estop_latched = snapshot.estop_latched
            self._arduino_estop_pin_pressed = snapshot.estop_pin_pressed
            self._state_packets_received += 1
            self._offline_joints = {
                self.joint_names_by_id[index]
                for index, error_code in enumerate(snapshot.errors)
                if index < len(self.joint_names_by_id) and int(error_code) == -1
            }

            if snapshot.estop_latched or snapshot.mode == "ESTOP":
                self._ready = False
            elif self._offline_joints:
                # Arduino is alive, but one or more Dynamixels are offline.
                # Let the Arduino auto-reinit state machine recover before accepting goals.
                self._ready = False
            elif snapshot.mode != "READY":
                # BOOT_HOLD/BOOT_HOMING/REINIT_WAIT/REINITIALIZING packets prove USB is alive,
                # but the arm should not accept trajectories until the Arduino reports READY.
                self._ready = False
            elif self._state_packets_received >= self.ready_state_packets_required:
                self._ready = True

            for index, joint_name in enumerate(self.joint_names_by_id):
                self.current_errors[joint_name] = snapshot.errors[index]
                if index < len(self.current_output_degrees):
                    self.current_output_degrees[index] = snapshot.positions_deg[index]
                if joint_name in self.simulated_feedback_joint_names:
                    continue

                position_rad = self._degrees_to_ros_position(
                    index, snapshot.positions_deg[index], joint_name
                )
                self.current_positions[joint_name] = self._clamp_joint_position(
                    joint_name, position_rad
                )
                # The Arduino state stream intentionally omits velocity to keep
                # Dynamixel bus and serial load low. Keep the internal value at
                # zero and publish JointState.velocity as an empty array.
                self.current_velocities[joint_name] = 0.0
                if joint_name != "gripper_finger_joint":
                    self.last_output_degrees[index] = snapshot.positions_deg[index]

        self._publish_current_joint_state()
        self._maybe_start_hardware_error_auto_recover(snapshot)

        now = time.monotonic()
        if (
            self.diagnostic_publish_interval_sec <= 0.0
            or now - self._last_diagnostic_publish_monotonic
            >= self.diagnostic_publish_interval_sec
        ):
            self._last_diagnostic_publish_monotonic = now
            self.diagnostic_pub.publish(
                self._make_diagnostic_array(snapshot)
            )

    def _maybe_start_hardware_error_auto_recover(self, snapshot: StateSnapshot) -> None:
        if not self.hardware_error_auto_recover_enabled:
            return
        if not self.hardware_error_auto_recover_codes:
            return
        if snapshot.estop_latched or snapshot.mode == "ESTOP":
            return

        matches = self._hardware_error_auto_recover_matches(snapshot)
        if not matches:
            return

        now = time.monotonic()
        with self._hardware_error_auto_recover_lock:
            if self._hardware_error_auto_recover_active:
                return
            if (
                now - self._hardware_error_auto_recover_last_trigger_monotonic
                < self.hardware_error_auto_recover_cooldown_sec
            ):
                return
            self._hardware_error_auto_recover_active = True
            self._hardware_error_auto_recover_last_trigger_monotonic = now

        with self._topic_worker_lock:
            self._pending_topic_trajectory = None

        self._ready = False
        self._state_packets_received = 0

        details = ", ".join(
            f"{joint_name}(id={motor_id},err={error_code})"
            for joint_name, motor_id, error_code in matches
        )
        self.get_logger().error(
            "Dynamixel hardware error triggered auto home/recover: %s. "
            "Sending '%s' now; sending '%s' after %.1fs."
            % (
                details,
                self.hardware_error_auto_recover_home_command,
                self.hardware_error_auto_recover_recover_command,
                self.hardware_error_auto_recover_delay_sec,
            )
        )

        worker = threading.Thread(
            target=self._run_hardware_error_auto_recover,
            args=(details,),
            daemon=True,
        )
        worker.start()

    def _hardware_error_auto_recover_matches(
        self, snapshot: StateSnapshot
    ) -> List[Tuple[str, int, int]]:
        matches: List[Tuple[str, int, int]] = []
        for index, error_code in enumerate(snapshot.errors):
            error_code = int(error_code)
            if error_code not in self.hardware_error_auto_recover_codes:
                continue

            motor_id = index + 1
            joint_name = (
                self.joint_names_by_id[index]
                if index < len(self.joint_names_by_id)
                else f"joint_{motor_id}"
            )
            if self._is_ignored_hardware_error(
                error_code,
                joint_name=joint_name,
                motor_id=motor_id,
            ):
                continue
            if not self._hardware_error_auto_recover_joint_matches(
                joint_name,
                motor_id,
            ):
                continue
            matches.append((joint_name, motor_id, error_code))
        return matches

    def _hardware_error_auto_recover_joint_matches(
        self,
        joint_name: str,
        motor_id: int,
    ) -> bool:
        if not self.hardware_error_auto_recover_joints:
            return True
        return any(
            key in self.hardware_error_auto_recover_joints
            for key in (joint_name, str(motor_id), f"motor_id_{motor_id}")
        )

    def _hardware_error_auto_recover_in_progress(self) -> bool:
        with self._hardware_error_auto_recover_lock:
            return self._hardware_error_auto_recover_active

    def _wait_for_hardware_error_home(self) -> bool:
        deadline = time.monotonic() + self.hardware_error_auto_recover_home_wait_timeout_sec
        last_report = 0.0
        tolerance = self.hardware_error_auto_recover_home_tolerance_deg

        while time.monotonic() < deadline:
            with self._state_lock:
                errors = []
                for index, target_deg in enumerate(self.default_output_degrees):
                    if index >= len(self.current_output_degrees):
                        continue
                    if index >= len(self.joint_names_by_id):
                        continue
                    joint_name = self.joint_names_by_id[index]
                    if joint_name in self.goal_feedback_ignored_joints:
                        continue
                    actual_deg = self.current_output_degrees[index]
                    error_deg = abs(target_deg - actual_deg)
                    errors.append((joint_name, target_deg, actual_deg, error_deg))

                max_error = max((error for _, _, _, error in errors), default=0.0)
                if max_error <= tolerance:
                    self.last_output_degrees = list(self.default_output_degrees)
                    return True

            now = time.monotonic()
            if now - last_report >= 1.0:
                worst = sorted(errors, key=lambda item: item[3], reverse=True)[:3]
                self.get_logger().warn(
                    "Waiting for hardware-error home before recover: max_error=%.1f deg, worst=%s"
                    % (
                        max_error,
                        ", ".join(
                            f"{name}: target={target:.1f}, actual={actual:.1f}, err={err:.1f}"
                            for name, target, actual, err in worst
                        ),
                    )
                )
                last_report = now
            time.sleep(0.05)

        self.get_logger().error(
            "Timed out waiting for hardware-error home before recover. "
            "Leaving recover unsent so torque is not released away from home."
        )
        return False

    def _run_hardware_error_auto_recover(self, details: str) -> None:
        try:
            home_command = self.hardware_error_auto_recover_home_command
            recover_command = self.hardware_error_auto_recover_recover_command
            home_reached = not self.hardware_error_auto_recover_require_home_reached

            if home_command:
                try:
                    self._collect_nonstate_response(
                        home_command,
                        timeout_sec=self.hardware_error_auto_recover_home_timeout_sec,
                    )
                    self.get_logger().warn(
                        "Sent auto-recover home command after hardware error: %s"
                        % details
                    )
                except SerialException as exc:
                    self.get_logger().error(
                        "Failed to send auto-recover home command after hardware "
                        "error %s: %s" % (details, exc)
                    )

            if self.hardware_error_auto_recover_require_home_reached and home_command == "home":
                home_reached = self._wait_for_hardware_error_home()

            if home_reached and self.hardware_error_auto_recover_delay_sec > 0.0:
                time.sleep(self.hardware_error_auto_recover_delay_sec)

            if recover_command and home_reached:
                try:
                    text = self._collect_nonstate_response(
                        recover_command,
                        timeout_sec=self.hardware_error_auto_recover_timeout_sec,
                    )
                    self.get_logger().warn(
                        "Sent auto-recover command after hardware error: %s%s"
                        % (
                            recover_command,
                            f"; response={text}" if text else "",
                        )
                    )
                except SerialException as exc:
                    self.get_logger().error(
                        "Failed to send auto-recover command after hardware "
                        "error %s: %s" % (details, exc)
                    )
            elif recover_command and not home_reached:
                self.get_logger().error(
                    "Skipping auto-recover command '%s' because hardware-error home was not reached: %s"
                    % (recover_command, details)
                )

            if self.auto_stream_on:
                try:
                    self._send_stream_on()
                except SerialException as exc:
                    self.get_logger().warn(
                        "Failed to restart Arduino stream after hardware-error "
                        f"auto recover: {exc}"
                    )
        finally:
            with self._hardware_error_auto_recover_lock:
                self._hardware_error_auto_recover_active = False

    def _publish_current_joint_state(self):
        msg = JointState()
        msg.header.stamp = self.get_clock().now().to_msg()
        with self._state_lock:
            msg.name = list(self.joint_names_by_id)
            msg.position = [
                self._clamp_joint_position(name, self.current_positions.get(name, 0.0))
                for name in msg.name
            ]
            msg.velocity = []
            msg.effort = []
        self.joint_state_pub.publish(msg)

    def _make_diagnostic_array(self, snapshot: StateSnapshot) -> DiagnosticArray:
        array = DiagnosticArray()
        array.header.stamp = self.get_clock().now().to_msg()
        statuses: List[DiagnosticStatus] = []

        overall = DiagnosticStatus()
        overall.name = "dynamixel_bridge/overall"
        overall.hardware_id = "arduino_dynamixel_bridge"
        overall.level = DiagnosticStatus.OK
        overall.message = "All motor error flags are clear."
        overall.values = [
            KeyValue(key="arduino_mode", value=snapshot.mode),
            KeyValue(key="estop_latched", value=str(int(snapshot.estop_latched))),
            KeyValue(
                key="estop_pin_pressed",
                value=str(int(snapshot.estop_pin_pressed)),
            ),
        ]

        if snapshot.estop_latched or snapshot.mode == "ESTOP":
            overall.level = DiagnosticStatus.ERROR
            if snapshot.estop_pin_pressed:
                overall.message = "Arduino ESTOP latched; physical button is still pressed."
            else:
                overall.message = "Arduino ESTOP latched; call /arduino_clear_estop after releasing the button."
        elif snapshot.mode in {"REINIT_WAIT", "REINITIALIZING"}:
            overall.level = DiagnosticStatus.WARN
            overall.message = "Dynamixel auto reinitialization is in progress."
        elif any(int(error_code) == -1 for error_code in snapshot.errors):
            overall.level = DiagnosticStatus.ERROR
            overall.message = "One or more Dynamixel motors are offline."

        for index, joint_name in enumerate(self.joint_names_by_id):
            status = DiagnosticStatus()
            status.name = f"dynamixel_bridge/{joint_name}"
            status.hardware_id = f"motor_id_{index + 1}"
            error_code = self.current_errors[joint_name]
            ignored = self._is_ignored_hardware_error(
                error_code,
                joint_name=joint_name,
                motor_id=index + 1,
            )
            if error_code == 0:
                status.level = DiagnosticStatus.OK
                status.message = "OK"
            elif error_code == -1:
                status.level = DiagnosticStatus.ERROR
                status.message = "Dynamixel offline or communication failure"
                overall.level = DiagnosticStatus.ERROR
                if not (snapshot.estop_latched or snapshot.mode == "ESTOP"):
                    overall.message = "One or more Dynamixel motors are offline."
            elif ignored:
                status.level = DiagnosticStatus.OK
                status.message = f"Ignored hardware error status={error_code}"
            else:
                status.level = DiagnosticStatus.ERROR
                status.message = f"Hardware error status={error_code}"
                overall.level = DiagnosticStatus.ERROR
                if not (snapshot.estop_latched or snapshot.mode == "ESTOP"):
                    overall.message = "One or more motor error flags are set."

            status.values = [
                KeyValue(key="motor_id", value=str(index + 1)),
                KeyValue(key="joint_name", value=joint_name),
                KeyValue(key="position_deg", value=f"{snapshot.positions_deg[index]:.3f}"),
                KeyValue(key="hardware_error_status", value=str(error_code)),
            ]
            statuses.append(status)

        statuses.insert(0, overall)
        array.status = statuses
        return array

    def _parse_joint_hardware_error_ignores(
        self, entries: Sequence[str]
    ) -> Dict[str, Set[int]]:
        ignored: Dict[str, Set[int]] = {}
        for raw_entry in entries:
            entry = str(raw_entry).strip()
            if not entry:
                continue
            if ":" not in entry:
                self.get_logger().warn(
                    "Ignoring malformed joint hardware-error ignore entry "
                    f"{entry!r}; expected 'joint_name:code[,code...]'."
                )
                continue

            joint_name, raw_codes = entry.split(":", 1)
            joint_name = joint_name.strip()
            if not joint_name:
                self.get_logger().warn(
                    "Ignoring hardware-error ignore entry with empty joint name."
                )
                continue

            try:
                codes = parse_int_set(raw_codes)
            except ValueError:
                self.get_logger().warn(
                    "Ignoring malformed hardware-error code list in entry "
                    f"{entry!r}; codes must be integers."
                )
                continue

            if codes:
                ignored.setdefault(joint_name, set()).update(codes)
        return ignored

    def _is_ignored_hardware_error(
        self,
        error_code: int,
        joint_name: Optional[str] = None,
        motor_id: Optional[int] = None,
    ) -> bool:
        if error_code in self.ignored_hardware_error_codes:
            return True

        candidate_keys = []
        if joint_name:
            candidate_keys.append(joint_name)
        if motor_id is not None:
            candidate_keys.extend((str(motor_id), f"motor_id_{motor_id}"))

        return any(
            error_code in self.ignored_hardware_error_codes_by_joint.get(key, set())
            for key in candidate_keys
        )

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
        self._connect_setup_in_progress = False
        self._arduino_mode = "UNKNOWN"
        self._arduino_estop_latched = False
        self._arduino_estop_pin_pressed = False
        self._serial_connected_monotonic = 0.0
        self._last_state_monotonic = 0.0
        self._last_serial_line_monotonic = 0.0
        self._reset_serial_rx_buffer()

    def _watch_state_stream(self):
        if self.dry_run or not self.auto_reconnect:
            return

        now = time.monotonic()
        with self._serial_lock:
            serial_handle = self._serial
            serial_open = bool(serial_handle and serial_handle.is_open)

        if not serial_open:
            if now - self._last_reconnect_attempt_monotonic >= 1.0:
                self._last_reconnect_attempt_monotonic = now
                self.get_logger().warn(
                    f"Arduino serial port is closed. Reconnecting to {self.serial_port}."
                )
                self._connect()
            return

        if self._connect_setup_in_progress:
            return

        if self._state_packets_received > 0:
            state_age = now - self._last_state_monotonic
            if state_age <= self.state_stream_watchdog_sec:
                return
        else:
            stream_reference = (
                self._last_stream_on_attempt_monotonic
                or self._serial_connected_monotonic
            )
            state_age = now - stream_reference
            if state_age < self.state_stream_watchdog_sec:
                return

        if (
            self.auto_stream_on
            and now - self._last_stream_on_attempt_monotonic
            >= self.stream_on_retry_sec
        ):
            try:
                self.get_logger().warn(
                    "Arduino state stream is stale or missing "
                    f"(age={state_age:.1f}s). Restarting stream_off -> stream_on."
                )
                self._restart_state_stream()
            except SerialException as exc:
                self.get_logger().error(f"Failed to restart Arduino state stream: {exc}")

        if state_age < self.state_stream_reconnect_sec:
            return
        if now - self._last_reconnect_attempt_monotonic < self.state_stream_reconnect_sec:
            return
        self._last_reconnect_attempt_monotonic = now

        if self._state_packets_received == 0 and not self.state_stream_reopen_without_packets:
            self.get_logger().warn(
                "No Arduino state packets received yet; keeping serial open and "
                "continuing stream_on retries instead of reopening immediately."
            )
            return

        if not self.state_stream_auto_reopen and not (
            self._state_packets_received == 0 and self.state_stream_reopen_without_packets
        ):
            self.get_logger().error(
                "Arduino state stream did not recover, but automatic serial reopen "
                "is disabled to avoid closing the port while the reader thread is "
                "active. Restart the bridge or run arduino_stream_on after checking "
                f"{self.serial_port}."
            )
            return
        if self._trajectory_lock.locked():
            self.get_logger().warn(
                "Arduino state stream is stale, but a trajectory is executing; "
                "deferring serial reconnect."
            )
            return

        if self._state_packets_received == 0:
            self.get_logger().error(
                "Arduino state stream never produced a packet after connect. "
                "Reopening serial port to emulate an IDE/USB reconnect on "
                f"{self.serial_port}."
            )
        else:
            self.get_logger().error(
                "Arduino state stream did not recover. Reopening serial port "
                f"{self.serial_port}."
            )
        self._disconnect_serial()
        self._connect()

    def _collect_nonstate_response(
        self,
        command: str,
        timeout_sec: float,
        expected_substrings: Optional[Sequence[str]] = None,
    ) -> str:
        """Send a command and collect non-state response lines.

        Return early once a response has gone quiet, instead of always waiting
        for the full timeout. This matters during connect-time init, because the
        init timeout is intentionally large enough for Dynamixel configuration.
        """
        if threading.current_thread() is self._reader_thread:
            self._send_serial_command(command)
            return ""

        marker_time = time.monotonic()
        with self._nonstate_condition:
            self._recent_nonstate_lines.clear()
        self._send_serial_command(command)

        deadline = marker_time + max(0.0, timeout_sec)
        quiet_sec = self.nonstate_response_quiet_sec
        expected = tuple(expected_substrings or ())
        collected: List[str] = []
        last_collected_count = 0
        last_update_time = marker_time

        with self._nonstate_condition:
            while time.monotonic() < deadline:
                self._nonstate_condition.wait(timeout=0.05)
                now = time.monotonic()
                fresh = [
                    line
                    for timestamp, line in self._recent_nonstate_lines
                    if timestamp >= marker_time
                ]

                if len(fresh) != last_collected_count:
                    collected = fresh
                    last_collected_count = len(fresh)
                    last_update_time = now

                    if expected and any(
                        token in line for line in fresh for token in expected
                    ):
                        break

                if collected and quiet_sec > 0.0 and now - last_update_time >= quiet_sec:
                    break

        return "\n".join(collected).strip()

    def _goal_callback(self, goal_request):
        if self._hardware_error_auto_recover_in_progress():
            self.get_logger().warn(
                "Rejecting trajectory because hardware-error auto recovery is active."
            )
            return GoalResponse.REJECT

        joint_names = list(goal_request.trajectory.joint_names)
        unknown = [name for name in joint_names if name not in self.arduino_output_names]
        if unknown:
            self.get_logger().error(
                f"Rejecting trajectory with unknown joints: {unknown}"
            )
            return GoalResponse.REJECT

        with self._state_lock:
            offline_joints = sorted(self._offline_joints)

        if offline_joints:
            self.get_logger().warn(
                "Rejecting trajectory because Dynamixel joints are offline: %s"
                % offline_joints
            )
            return GoalResponse.REJECT

        if self.state_feedback_required and not self._ready:
            self.get_logger().warn(
                "Rejecting trajectory because Arduino/Dynamixel state is not ready yet."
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
        if self._hardware_error_auto_recover_in_progress():
            self.get_logger().warn(
                "Ignoring topic trajectory because hardware-error auto recovery is active."
            )
            return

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
        if self._hardware_error_auto_recover_in_progress():
            return False, "Hardware-error auto recovery is active."

        joint_names = list(trajectory.joint_names)
        unknown = [name for name in joint_names if name not in self.arduino_output_names]
        if unknown:
            return False, f"Trajectory contains unknown joints: {unknown}"

        if self._is_gripper_only_trajectory(joint_names):
            return self._execute_gripper_only_trajectory(
                trajectory,
                source=source,
                goal_handle=goal_handle,
            )

        samples = self._build_samples(
            trajectory,
            trajectory_mode=trajectory_mode,
            start_blend_sec=self.action_start_blend_sec if source == "action" else 0.0,
            start_blend_min_delta_rad=(
                self.action_start_blend_min_delta_rad if source == "action" else 0.0
            ),
        )
        if not samples:
            return False, "No trajectory samples selected for execution."

        warned_wait = False
        while not self._trajectory_lock.acquire(timeout=0.05):
            if not warned_wait:
                self.get_logger().info(
                    "Waiting for active trajectory to finish before arm trajectory..."
                )
                warned_wait = True
            if goal_handle and goal_handle.is_cancel_requested:
                return False, "Trajectory canceled while waiting for active trajectory."
            

        try:
            if self._hardware_error_auto_recover_in_progress():
                return False, "Hardware-error auto recovery is active."
            if wait_for_feedback is None:
                wait_for_feedback = self.state_feedback_required
            if respect_trajectory_timing is None:
                respect_trajectory_timing = self.respect_trajectory_timing
            self._select_motion_profile(source)
            start_time = time.monotonic()
            for sample_index, (sample_time, point) in enumerate(samples, start=1):
                if self._hardware_error_auto_recover_in_progress():
                    return False, "Hardware-error auto recovery interrupted trajectory."
                if goal_handle and goal_handle.is_cancel_requested:
                    return False, "Trajectory canceled."

                if respect_trajectory_timing:
                    self._sleep_until(start_time + sample_time, goal_handle)
                elif sample_index > 1:
                    self._sleep_until(
                        time.monotonic() + self.command_interval_sec, goal_handle
                    )

                if self._hardware_error_auto_recover_in_progress():
                    return False, "Hardware-error auto recovery interrupted trajectory."
                if goal_handle and goal_handle.is_cancel_requested:
                    return False, "Trajectory canceled."

                degrees = self._point_to_degrees(joint_names, point.positions)
                degrees = self._apply_pregrasp_joint_bias(degrees, source)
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
            elif source == "action" and self.action_completion_settle_sec > 0.0:
                self._sleep_until(
                    time.monotonic() + self.action_completion_settle_sec,
                    goal_handle,
                )
                if goal_handle and goal_handle.is_cancel_requested:
                    return False, "Trajectory canceled during final settle."

            return True, f"Sent {len(samples)} sampled point(s) to Arduino from {source}."
        except SerialException as exc:
            return False, f"Arduino serial error: {exc}"
        finally:
            self._trajectory_lock.release()

    def _is_gripper_only_trajectory(self, joint_names: Sequence[str]) -> bool:
        return bool(joint_names) and set(joint_names) == {"gripper_finger_joint"}

    def _execute_gripper_only_trajectory(
        self,
        trajectory: JointTrajectory,
        source: str,
        goal_handle=None,
    ) -> Tuple[bool, str]:
        if self._hardware_error_auto_recover_in_progress():
            return False, "Hardware-error auto recovery is active."

        warned_wait = False
        while not self._trajectory_lock.acquire(timeout=0.05):
            if not warned_wait:
                self.get_logger().info(
                    "Waiting for active trajectory to finish before gripper-only command..."
                )
                warned_wait = True
            if goal_handle and goal_handle.is_cancel_requested:
                return False, "Trajectory canceled while waiting for active trajectory."

        try:
            if self._hardware_error_auto_recover_in_progress():
                return False, "Hardware-error auto recovery is active."
            joint_names = list(trajectory.joint_names)
            gripper_index = joint_names.index("gripper_finger_joint")
            final_point = trajectory.points[-1]
            if len(final_point.positions) <= gripper_index:
                return False, "Gripper trajectory final point has no gripper position."

            target = float(final_point.positions[gripper_index])
            command = self._gripper_command_for_position(target)
            self.get_logger().info(
                "Sending %s gripper-only trajectory target %.3f rad -> %s"
                % (source, target, command)
            )
            self._update_pregrasp_joint_bias_scope(command)
            self._collect_nonstate_response(
                command, timeout_sec=min(0.50, self.response_collect_timeout_sec)
            )

            output_index = self.arduino_output_names.index("gripper_finger_joint")
            with self._state_lock:
                self.last_output_degrees[output_index] = min(
                    self.max_degrees[output_index],
                    max(
                        self.min_degrees[output_index],
                        self._ros_position_to_degrees(output_index, target),
                    ),
                )
            self._apply_open_loop_joint_state(
                ["gripper_finger_joint"],
                [target],
                duration_to_seconds(final_point.time_from_start),
            )

            if goal_handle:
                feedback = FollowJointTrajectory.Feedback()
                feedback.joint_names = ["gripper_finger_joint"]
                feedback.desired = final_point
                feedback.actual = self._make_feedback_point(["gripper_finger_joint"])
                feedback.error = self._make_error_point(
                    ["gripper_finger_joint"],
                    [target],
                )
                goal_handle.publish_feedback(feedback)

            return True, f"Sent direct Arduino {command} command for gripper trajectory."
        except SerialException as exc:
            return False, f"Arduino serial error: {exc}"
        finally:
            self._trajectory_lock.release()

    def _gripper_command_for_position(self, target_rad: float) -> str:
        if abs(target_rad - self.gripper_home_position_rad) <= self.gripper_home_tolerance_rad:
            return "grip_home"
        midpoint = (self.gripper_open_position_rad + self.gripper_close_position_rad) / 2.0
        if target_rad >= midpoint:
            return "grip_close"
        return "grip_open"

    def _set_gripper_output_intent(self, command: str) -> None:
        if "gripper_finger_joint" not in self.arduino_output_names:
            return

        if command == "grip_open":
            target = self.gripper_open_position_rad
        elif command == "grip_close":
            target = self.gripper_close_position_rad
        elif command == "grip_home":
            target = self.gripper_home_position_rad
        else:
            return

        output_index = self.arduino_output_names.index("gripper_finger_joint")
        degrees = self._ros_position_to_degrees(output_index, target)
        with self._state_lock:
            self.last_output_degrees[output_index] = min(
                self.max_degrees[output_index],
                max(self.min_degrees[output_index], degrees),
            )

    def _configure_pregrasp_joint_biases_from_values(
        self,
        enabled,
        joint_names,
        degrees_list,
        legacy_joint_name,
        legacy_degrees,
    ) -> None:
        self.pregrasp_joint_bias_enabled = bool(enabled)
        self.pregrasp_joint_bias_joint_name = str(legacy_joint_name)
        self.pregrasp_joint_bias_degrees = float(legacy_degrees)
        if not self.pregrasp_joint_bias_enabled:
            self.pregrasp_joint_biases = []
            return

        names = [str(name).strip() for name in joint_names if str(name).strip()]
        degrees = [float(value) for value in degrees_list]
        if names:
            configured_pregrasp_biases = list(zip(names, degrees))
            if len(names) != len(degrees):
                self.get_logger().warn(
                    "pregrasp_joint_bias_joint_names has %d entries but "
                    "pregrasp_joint_bias_degrees_list has %d; extra entries ignored."
                    % (len(names), len(degrees))
                )
        else:
            configured_pregrasp_biases = [
                (self.pregrasp_joint_bias_joint_name, self.pregrasp_joint_bias_degrees)
            ]

        biases: List[Tuple[int, str, float]] = []
        for joint_name, bias_degrees in configured_pregrasp_biases:
            if abs(bias_degrees) < 1e-9:
                continue
            if joint_name in self.arduino_output_names:
                biases.append(
                    (
                        self.arduino_output_names.index(joint_name),
                        joint_name,
                        bias_degrees,
                    )
                )
            elif self.pregrasp_joint_bias_enabled:
                self.get_logger().warn(
                    "pregrasp_joint_bias joint_name=%s is not in arduino_output_names; "
                    "that bias is ignored."
                    % joint_name
                )

        if self.pregrasp_joint_bias_enabled and not biases:
            self.get_logger().warn(
                "No valid non-zero pregrasp joint biases are configured; "
                "pregrasp bias disabled."
            )
            self.pregrasp_joint_bias_enabled = False
        self.pregrasp_joint_biases = biases

    def _handle_parameter_update(self, parameters) -> SetParametersResult:
        names = {parameter.name for parameter in parameters}
        bias_names = {
            "pregrasp_joint_bias_enabled",
            "pregrasp_joint_bias_joint_names",
            "pregrasp_joint_bias_degrees_list",
            "pregrasp_joint_bias_joint_name",
            "pregrasp_joint_bias_degrees",
        }
        if not names.intersection(bias_names):
            return SetParametersResult(successful=True)

        values = {
            "pregrasp_joint_bias_enabled": self.pregrasp_joint_bias_enabled,
            "pregrasp_joint_bias_joint_names": [
                joint_name for _, joint_name, _ in self.pregrasp_joint_biases
            ],
            "pregrasp_joint_bias_degrees_list": [
                bias_degrees for _, _, bias_degrees in self.pregrasp_joint_biases
            ],
            "pregrasp_joint_bias_joint_name": self.pregrasp_joint_bias_joint_name,
            "pregrasp_joint_bias_degrees": self.pregrasp_joint_bias_degrees,
        }
        for parameter in parameters:
            if parameter.name in values:
                values[parameter.name] = parameter.value

        try:
            self._configure_pregrasp_joint_biases_from_values(
                values["pregrasp_joint_bias_enabled"],
                values["pregrasp_joint_bias_joint_names"],
                values["pregrasp_joint_bias_degrees_list"],
                values["pregrasp_joint_bias_joint_name"],
                values["pregrasp_joint_bias_degrees"],
            )
        except (TypeError, ValueError) as exc:
            return SetParametersResult(successful=False, reason=str(exc))

        self._pregrasp_joint_bias_consumed = False
        self._pregrasp_joint_bias_applied_logged = False
        self._pregrasp_joint_bias_active = bool(
            self.pregrasp_joint_bias_enabled and self.pregrasp_joint_biases
        )
        self.get_logger().info(
            "Updated pregrasp joint bias: %s%s"
            % (
                ", ".join(
                    "%s %+0.3f deg" % (joint_name, bias_degrees)
                    for _, joint_name, bias_degrees in self.pregrasp_joint_biases
                )
                or "<none>",
                " (primed for next action trajectory)"
                if self._pregrasp_joint_bias_active
                else "",
            )
        )
        return SetParametersResult(successful=True)

    def _update_pregrasp_joint_bias_scope(self, command: str) -> None:
        if (
            not self.pregrasp_joint_bias_enabled
            or not self.pregrasp_joint_biases
        ):
            return

        if command == "grip_open":
            if not self._pregrasp_joint_bias_consumed:
                self._pregrasp_joint_bias_active = True
                self._pregrasp_joint_bias_applied_logged = False
                self.get_logger().info(
                    "Pregrasp joint bias active: %s until grip_close"
                    % ", ".join(
                        "%s %+0.3f deg" % (joint_name, bias_degrees)
                        for _, joint_name, bias_degrees in self.pregrasp_joint_biases
                    )
                )
            return

        if command not in {"grip_close", "grip_home"}:
            return

        if self._pregrasp_joint_bias_active:
            self._pregrasp_joint_bias_active = False
            self._pregrasp_joint_bias_applied_logged = False
            self._pregrasp_joint_bias_consumed = True
            self.get_logger().info(
                "Pregrasp joint bias inactive after %s; later place-open commands "
                "will not reactivate it."
                % command
            )
        elif self._pregrasp_joint_bias_consumed:
            self._pregrasp_joint_bias_consumed = False
            self.get_logger().info(
                "Pregrasp joint bias scope reset after final %s."
                % command
            )

    def _apply_pregrasp_joint_bias(
        self,
        degrees: Sequence[float],
        source: str,
    ) -> List[float]:
        biased = list(degrees)
        if (
            source != "action"
            or not self._pregrasp_joint_bias_active
            or not self.pregrasp_joint_biases
        ):
            return biased

        applied_details = []
        for index, joint_name, bias_degrees in self.pregrasp_joint_biases:
            before = biased[index]
            target = biased[index] + bias_degrees
            biased[index] = min(
                self.max_degrees[index],
                max(self.min_degrees[index], target),
            )
            applied_details.append(
                "%s %.3f->%.3f (%+.3f)"
                % (joint_name, before, biased[index], bias_degrees)
            )
        if not self._pregrasp_joint_bias_applied_logged:
            self._pregrasp_joint_bias_applied_logged = True
            self.get_logger().info(
                "Applied pregrasp joint bias to first %s command: %s"
                % (source, ", ".join(applied_details))
            )
        return biased

    def _select_motion_profile(self, source: str) -> None:
        if source == "topic":
            move_time_ms = self.topic_profile_move_time_ms
            acc_time_ms = self.topic_profile_acc_time_ms
        else:
            move_time_ms = self.action_profile_move_time_ms
            acc_time_ms = self.action_profile_acc_time_ms

        if move_time_ms <= 0 or acc_time_ms <= 0:
            return

        profile = (move_time_ms, acc_time_ms)
        if self._active_profile == profile:
            return

        self._send_serial_command(f"profile,{move_time_ms},{acc_time_ms}")
        self._active_profile = profile
        self.get_logger().info(
            "Selected Arduino %s profile: move=%dms acc=%dms"
            % (source, move_time_ms, acc_time_ms)
        )

    def _build_samples(
        self,
        trajectory: JointTrajectory,
        trajectory_mode: Optional[str] = None,
        start_blend_sec: float = 0.0,
        start_blend_min_delta_rad: float = 0.0,
    ) -> List[Tuple[float, JointTrajectoryPoint]]:
        points = self._build_interpolation_points(
            trajectory.joint_names,
            trajectory.points,
            start_blend_sec=start_blend_sec,
            start_blend_min_delta_rad=start_blend_min_delta_rad,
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
        start_blend_sec: float = 0.0,
        start_blend_min_delta_rad: float = 0.0,
    ) -> List[JointTrajectoryPoint]:
        if not points:
            return []

        first_time = duration_to_seconds(points[0].time_from_start)
        with self._state_lock:
            start_positions = [self.current_positions.get(name, 0.0) for name in joint_names]

        if first_time <= 0.0 and start_blend_sec > 0.0:
            first_positions = list(points[0].positions)
            if len(first_positions) == len(start_positions):
                max_delta = max(
                    abs(float(desired) - float(actual))
                    for desired, actual in zip(first_positions, start_positions)
                )
                if max_delta >= start_blend_min_delta_rad:
                    start_point = JointTrajectoryPoint()
                    start_point.positions = start_positions
                    start_point.time_from_start = self._seconds_to_duration(0.0)
                    shifted = [
                        self._copy_point(
                            point,
                            duration_to_seconds(point.time_from_start) + start_blend_sec,
                        )
                        for point in points
                    ]
                    self.get_logger().info(
                        "Blending action trajectory start over %.2fs "
                        "(current/plan max_delta=%.3f rad)."
                        % (start_blend_sec, max_delta)
                    )
                    return [start_point] + shifted

        if first_time <= 0.0:
            return list(points)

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
        last_report = 0.0
        last_errors = []
        last_ready = False

        while time.monotonic() < deadline:
            with self._state_lock:
                ready = self._ready
                last_ready = ready
                if ready:
                    max_error = 0.0
                    errors = []
                    for name, desired in zip(joint_names, desired_positions):
                        if name in self.goal_feedback_ignored_joints:
                            continue
                        actual = self.current_positions.get(name, 0.0)
                        error = abs(desired - actual)
                        errors.append((name, desired, actual, error))
                        max_error = max(max_error, error)

                    last_errors = errors

                    now = time.monotonic()
                    if now - last_report > 1.0:
                        worst = sorted(errors, key=lambda x: x[3], reverse=True)[:3]
                        self.get_logger().warn(
                            "Waiting for goal feedback: max_error=%.3f rad, worst=%s"
                            % (
                                max_error,
                                ", ".join(
                                    f"{name}: desired={desired:.3f}, actual={actual:.3f}, err={err:.3f}"
                                    for name, desired, actual, err in worst
                                ),
                            )
                        )
                        last_report = now

                    if max_error <= self.goal_position_tolerance_rad:
                        return True

            time.sleep(0.02)

        worst = sorted(last_errors, key=lambda x: x[3], reverse=True)[:8]
        self.get_logger().error(
            "Timed out waiting for goal feedback. ready=%s, tolerance=%.3f rad, worst=%s"
            % (
                last_ready,
                self.goal_position_tolerance_rad,
                ", ".join(
                    f"{name}: desired={desired:.3f}, actual={actual:.3f}, err={err:.3f}"
                    for name, desired, actual, err in worst
                ),
            )
        )
        return False

    def _sleep_until(self, target_time: float, goal_handle=None):
        while time.monotonic() < target_time:
            if self._hardware_error_auto_recover_in_progress():
                return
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
            if "error,estop_pin_pressed" in text:
                response.success = False
                response.message = (
                    "Physical ESTOP button is still pressed. Release it, then call "
                    "/arduino_clear_estop or /arduino_recover again."
                )
                return response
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
            if "error,estop_pin_pressed" in text:
                response.success = False
                response.message = (
                    "Physical ESTOP button is still pressed. Release it, then call "
                    "/arduino_clear_estop again."
                )
                return response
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

    def _handle_init(self, request, response):
        try:
            command = self.arduino_init_command or "init"
            text = self._collect_nonstate_response(
                command,
                timeout_sec=self.arduino_init_response_timeout_sec,
                expected_substrings=("init,done", "error,estop_latched"),
            )
            with self._state_lock:
                self._ready = False
                self._state_packets_received = 0
            response.success = True
            response.message = text or f"Sent {command} command."
        except SerialException as exc:
            response.success = False
            response.message = str(exc)
        return response

    def _handle_grip_open(self, request, response):
        return self._handle_grip_command("grip_open", "Sent grip_open command.", response)

    def _handle_grip_close(self, request, response):
        return self._handle_grip_command("grip_close", "Sent grip_close command.", response)

    def _handle_grip_home(self, request, response):
        return self._handle_grip_command("grip_home", "Sent grip_home command.", response)

    def _handle_grip_command(self, command: str, default_message: str, response):
        try:
            text = self._collect_nonstate_response(
                command, timeout_sec=self.response_collect_timeout_sec
            )
            self._set_gripper_output_intent(command)
            response.success = True
            response.message = text or default_message
        except SerialException as exc:
            response.success = False
            response.message = str(exc)
        return response

    def _handle_stream_on(self, request, response):
        try:
            self._send_stream_on()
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

    def _handle_torque_off(self, request, response):
        try:
            text = self._collect_nonstate_response(
                "torque_off", timeout_sec=self.response_collect_timeout_sec
            )
            response.success = True
            response.message = text or "Sent torque_off command."
        except SerialException as exc:
            response.success = False
            response.message = str(exc)
        return response

    def _handle_torque_on(self, request, response):
        try:
            text = self._collect_nonstate_response(
                "torque_on", timeout_sec=self.response_collect_timeout_sec
            )
            response.success = True
            response.message = text or "Sent torque_on command."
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
