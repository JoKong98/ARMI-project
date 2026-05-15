#!/usr/bin/env python3
import json
import re
import time
from typing import Optional

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from sensor_msgs.msg import Image
from rosidl_runtime_py.utilities import get_message

from std_srvs.srv import Trigger
from parametric_arm_interfaces.srv import ControlTask, GoToNamedPose, PickPlaceToPose


class RobotHealthMonitor(Node):
    """
    Publishes /robot_health as std_msgs/String JSON.

    Health states:
      - STARTING: within startup grace period
      - OK: ready for new task
      - HW_ERROR: Arduino/Dynamixel/camera-related problem
      - SERVICE_UNAVAILABLE: required ROS service unavailable
    """

    def __init__(self):
        super().__init__("robot_health_monitor")

        self.health_topic = self.declare_parameter("health_topic", "/robot_health").value

        self.control_task_service = self.declare_parameter(
            "control_task_service", "/control_task"
        ).value

        self.require_camera = bool(
            self.declare_parameter("require_camera", True).value
        )
        self.color_topic = self.declare_parameter(
            "color_topic", "/camera/camera/color/image_raw"
        ).value
        self.depth_topic = self.declare_parameter(
            "depth_topic", "/camera/camera/aligned_depth_to_color/image_raw"
        ).value
        self.camera_timeout_sec = float(
            self.declare_parameter("camera_timeout_sec", 5.0).value
        )

        self.require_diagnostics = bool(
            self.declare_parameter("require_diagnostics", True).value
        )
        self.diagnostics_topic = self.declare_parameter(
            "diagnostics_topic", "/dynamixel_diagnostics"
        ).value
        self.diagnostics_timeout_sec = float(
            self.declare_parameter("diagnostics_timeout_sec", 5.0).value
        )

        self.startup_grace_sec = float(
            self.declare_parameter("startup_grace_sec", 15.0).value
        )
        self.check_period_sec = float(
            self.declare_parameter("check_period_sec", 1.0).value
        )
        self.publish_unchanged_period_sec = float(
            self.declare_parameter("publish_unchanged_period_sec", 10.0).value
        )

        self.started_at = time.monotonic()
        self.last_color_time: Optional[float] = None
        self.last_depth_time: Optional[float] = None
        self.last_diagnostics_time: Optional[float] = None
        self.last_diagnostics_error = False
        self.last_diagnostics_message = ""

        self.last_published_key = None
        self.last_publish_time = 0.0

        self.ok_stable_sec = float(
            self.declare_parameter("ok_stable_sec", 3.0).value
        )
        self.first_ok_time = None

        self.health_pub = self.create_publisher(String, self.health_topic, 10)

        self.control_task_client = self.create_client(
            ControlTask, self.control_task_service
        )

        self.pick_place_service = self.declare_parameter(
            "pick_place_service", "/pick_place_to_pose"
        ).value
        self.named_pose_service = self.declare_parameter(
            "named_pose_service", "/go_to_named_pose"
        ).value
        self.stop_service = self.declare_parameter(
            "stop_service", "/stop_motion"
        ).value

        self.pick_place_client = self.create_client(
            PickPlaceToPose, self.pick_place_service
        )
        self.named_pose_client = self.create_client(
            GoToNamedPose, self.named_pose_service
        )
        self.stop_client = self.create_client(
            Trigger, self.stop_service
        )

        self.create_subscription(Image, self.color_topic, self._handle_color, 10)
        self.create_subscription(Image, self.depth_topic, self._handle_depth, 10)

        self._diagnostics_sub = None
        self._try_create_diagnostics_subscription()

        self.create_timer(self.check_period_sec, self._on_timer)

        self.get_logger().info(
            f"RobotHealthMonitor publishing {self.health_topic}; "
            f"control_task={self.control_task_service}, "
            f"camera=({self.color_topic}, {self.depth_topic}), "
            f"diagnostics={self.diagnostics_topic}"
        )

        self.ignored_diagnostics_motor_ids = {
            int(x.strip())
            for x in str(
                self.declare_parameter(
                    "ignored_diagnostics_motor_ids",
                    "9",
                ).value
            ).split(",")
            if x.strip()
        }
        self.ignored_diagnostics_joints = {
            x.strip()
            for x in str(
                self.declare_parameter(
                    "ignored_diagnostics_joints",
                    "gripper_finger_joint",
                ).value
            ).split(",")
            if x.strip()
        }


    def _handle_color(self, _msg):
        self.last_color_time = time.monotonic()

    def _handle_depth(self, _msg):
        self.last_depth_time = time.monotonic()

    def _try_create_diagnostics_subscription(self):
        if self._diagnostics_sub is not None:
            return

        topic_types = dict(self.get_topic_names_and_types())
        types = topic_types.get(self.diagnostics_topic)
        if not types:
            return

        msg_type_name = types[0]
        try:
            msg_cls = get_message(msg_type_name)
        except Exception as error:
            self.get_logger().warn(
                f"Cannot import diagnostics message type {msg_type_name}: {error}",
                throttle_duration_sec=5.0,
            )
            return

        self._diagnostics_sub = self.create_subscription(
            msg_cls,
            self.diagnostics_topic,
            self._handle_diagnostics,
            10,
        )
        self.get_logger().info(
            f"Subscribed diagnostics topic {self.diagnostics_topic} as {msg_type_name}"
        )

    def _handle_diagnostics(self, msg):
        self.last_diagnostics_time = time.monotonic()
        has_error, message = self._parse_diagnostics(msg)
        self.last_diagnostics_error = has_error
        self.last_diagnostics_message = message

    @staticmethod
    def _safe_int(value, default: int = 0) -> int:
        if isinstance(value, bytes):
            if len(value) == 0:
                return default
            return int(value[0])
        if isinstance(value, bytearray):
            if len(value) == 0:
                return default
            return int(value[0])
        try:
            return int(value)
        except Exception:
            try:
                return int(float(str(value).strip()))
            except Exception:
                return default

    @staticmethod
    def _safe_str(value) -> str:
        if isinstance(value, bytes):
            try:
                return value.decode("utf-8", errors="replace")
            except Exception:
                return repr(value)
        return str(value)

    def _diagnostic_status_is_ignored(self, status) -> bool:
        text_parts = [
            self._safe_str(getattr(status, "name", "")),
            self._safe_str(getattr(status, "message", "")),
        ]

        for kv in getattr(status, "values", []):
            key = self._safe_str(getattr(kv, "key", "")).strip().casefold()
            value = self._safe_str(getattr(kv, "value", "")).strip()

            text_parts.append(key)
            text_parts.append(value)

            if key in ("id", "motor_id", "dynamixel_id"):
                try:
                    if int(float(value)) in self.ignored_diagnostics_motor_ids:
                        return True
                except Exception:
                    pass

            if key in ("joint", "joint_name", "name"):
                if value in self.ignored_diagnostics_joints:
                    return True

        text = " ".join(text_parts)
        text_lower = text.casefold()

        for motor_id in self.ignored_diagnostics_motor_ids:
            if (
                f"id {motor_id}" in text_lower
                or f"id={motor_id}" in text_lower
                or f"id: {motor_id}" in text_lower
                or f"motor_id={motor_id}" in text_lower
                or f"dynamixel_id={motor_id}" in text_lower
            ):
                return True

        return any(joint in text for joint in self.ignored_diagnostics_joints)


    def _parse_diagnostics(self, msg):
        """
        Tries to support:
          - diagnostic_msgs/DiagnosticArray
          - std_msgs/String-like text
          - custom message converted to text
        """
        # diagnostic_msgs/DiagnosticArray style
        if hasattr(msg, "status"):
            for status in getattr(msg, "status", []):
                if self._diagnostic_status_is_ignored(status):
                    continue

                level = self._safe_int(getattr(status, "level", 0))
                name = self._safe_str(getattr(status, "name", ""))
                message = self._safe_str(getattr(status, "message", ""))

                # DiagnosticStatus: 0 OK, 1 WARN, 2 ERROR, 3 STALE
                if level >= 2:
                    return True, f"{name}: {message}".strip(": ")

                for kv in getattr(status, "values", []):
                    key = str(getattr(kv, "key", "")).casefold()
                    value = str(getattr(kv, "value", ""))

                    if any(token in key for token in ("hw", "hardware", "error", "fault")):
                        if self._numeric_nonzero(value):
                            return True, f"{name}: {key}={value}"

            return False, "Dynamixel diagnostics OK."

        text = getattr(msg, "data", None)
        if text is None:
            text = str(msg)

        return self._parse_diagnostics_text(str(text))

    @staticmethod
    def _numeric_nonzero(value: str) -> bool:
        try:
            return int(float(str(value).strip())) != 0
        except Exception:
            return str(value).strip().casefold() not in ("", "0", "false", "none", "ok")

    def _parse_diagnostics_text(self, text: str):
        lower = text.casefold()

        # Common OK patterns
        if "hwerr=0" in lower or "hardware error status=0" in lower:
            return False, "Dynamixel diagnostics OK."

        # Common error patterns:
        #   hwErr=32
        #   hardware error status=32
        #   error flags are set
        patterns = [
            r"hwerr\s*=\s*(-?\d+)",
            r"hardware\s+error\s+status\s*=\s*(-?\d+)",
            r"error\s+status\s*=\s*(-?\d+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, lower)
            if match and int(match.group(1)) != 0:
                return True, text.strip()

        if "error flags are set" in lower:
            return True, text.strip()

        if any(word in lower for word in ("overload", "overheat", "fault", "hardware error")):
            return True, text.strip()

        return False, "Dynamixel diagnostics OK."

    def _services_ready(self):
        missing = []

        checks = [
            (self.control_task_service, self.control_task_client),
            (self.pick_place_service, self.pick_place_client),
            (self.named_pose_service, self.named_pose_client),
            (self.stop_service, self.stop_client),
        ]

        for name, client in checks:
            if not client.service_is_ready():
                missing.append(name)

        return missing

    def _fresh(self, stamp: Optional[float], timeout_sec: float) -> bool:
        if stamp is None:
            return False
        return (time.monotonic() - stamp) <= timeout_sec

    def _not_ready(self, status: str, code: str, message: str):
        self.first_ok_time = None
        return status, code, message

    def _evaluate(self):
        now = time.monotonic()
        in_startup_grace = (now - self.started_at) < self.startup_grace_sec

        if self._diagnostics_sub is None:
            self._try_create_diagnostics_subscription()

        missing_services = self._services_ready()
        if missing_services:
            if in_startup_grace:
                return self._not_ready(
                    "STARTING",
                    "STARTUP_CHECK",
                    "Waiting for ROS services: " + ", ".join(missing_services),
                )
            return self._not_ready(
                "SERVICE_UNAVAILABLE",
                "SERVICE_UNAVAILABLE",
                "ROS services not available: " + ", ".join(missing_services),
            )

        if self.require_camera:
            color_ok = self._fresh(self.last_color_time, self.camera_timeout_sec)
            depth_ok = self._fresh(self.last_depth_time, self.camera_timeout_sec)

            if not color_ok or not depth_ok:
                missing = []
                if not color_ok:
                    missing.append(self.color_topic)
                if not depth_ok:
                    missing.append(self.depth_topic)

                if in_startup_grace:
                    return self._not_ready(
                        "STARTING",
                        "STARTUP_CHECK",
                        "Waiting for camera topics: " + ", ".join(missing),
                    )
                return self._not_ready(
                    "HW_ERROR",
                    "CAMERA_TIMEOUT",
                    "Camera topic timeout: " + ", ".join(missing),
                )

        if self.require_diagnostics:
            diag_ok = self._fresh(
                self.last_diagnostics_time, self.diagnostics_timeout_sec
            )

            if not diag_ok:
                if in_startup_grace:
                    return self._not_ready(
                        "STARTING",
                        "STARTUP_CHECK",
                        f"Waiting for diagnostics topic: {self.diagnostics_topic}",
                    )
                return self._not_ready(
                    "HW_ERROR",
                    "DIAGNOSTICS_TIMEOUT",
                    f"Dynamixel diagnostics timeout: {self.diagnostics_topic}",
                )

            if self.last_diagnostics_error:
                if "estop" in self.last_diagnostics_message.casefold():
                    return self._not_ready(
                        "HW_ERROR",
                        "ESTOP_LATCHED",
                        self.last_diagnostics_message or "Emergency stop is latched.",
                    )
                return self._not_ready(
                    "HW_ERROR",
                    "DYNAMIXEL_HW_ERROR",
                    self.last_diagnostics_message or "Dynamixel hardware error.",
                )

        if self.first_ok_time is None:
            self.first_ok_time = time.monotonic()

        ok_elapsed = time.monotonic() - self.first_ok_time
        if ok_elapsed < self.ok_stable_sec:
            return (
                "STARTING",
                "STARTUP_CHECK",
                f"Robot health OK; waiting for stable ready state "
                f"({ok_elapsed:.1f}/{self.ok_stable_sec:.1f}s).",
            )

        return ("OK", "", "Robot health OK.")

    def _on_timer(self):
        status, code, message = self._evaluate()
        self._publish_if_changed(status, code, message)

    def _publish_if_changed(self, status: str, code: str, message: str):
        now = time.monotonic()
        key = (status, code, message)

        if (
            key == self.last_published_key
            and now - self.last_publish_time < self.publish_unchanged_period_sec
        ):
            return

        payload = {
            "stamp_ms": int(time.time() * 1000),
            "status": status,
            "code": code,
            "message": message,
            "ready": status == "OK",
        }

        msg = String()
        msg.data = json.dumps(payload, ensure_ascii=False)
        self.health_pub.publish(msg)

        self.last_published_key = key
        self.last_publish_time = now

        log_msg = f"robot_health status={status}, code={code}, message={message}"
        if status == "OK":
            self.get_logger().info(log_msg)
        elif status == "STARTING":
            self.get_logger().info(log_msg)
        else:
            self.get_logger().warn(log_msg)


def main(args=None):
    rclpy.init(args=args)
    node = RobotHealthMonitor()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
