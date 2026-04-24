#!/usr/bin/env python3
from typing import Dict, List

import rclpy
from builtin_interfaces.msg import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import JointState
from std_msgs.msg import String
from std_srvs.srv import Trigger
from tf2_ros import Buffer, TransformException, TransformListener
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint


DEFAULT_LINKS = [
    "gripper_collision_guard_link",
    "gripper_tcp_link",
    "ee_center_link",
]

DEFAULT_JOINTS = [
    "base_yaw_joint",
    "shoulder_pitch_joint",
    "upper_arm_roll_joint",
    "elbow_pitch_joint",
    "forearm_roll_joint",
    "wrist_pitch_joint",
    "wrist_yaw_joint",
    "gripper_finger_joint",
]


class LinkZGuard(Node):
    def __init__(self):
        super().__init__("link_z_guard")
        self.declare_parameter("base_frame", "base_link")
        self.declare_parameter("link_names", DEFAULT_LINKS)
        self.declare_parameter("min_z", 0.030)
        self.declare_parameter("check_period", 0.040)
        self.declare_parameter("warn_period", 0.500)
        self.declare_parameter("hold_period", 0.200)
        self.declare_parameter("stop_on_violation", True)
        self.declare_parameter("hold_on_violation", True)
        self.declare_parameter("stop_service", "/stop_motion")
        self.declare_parameter("hold_topic", "/arm_controller/joint_trajectory")
        self.declare_parameter("joint_states_topic", "/joint_states")
        self.declare_parameter("status_topic", "/link_z_guard_status")
        self.declare_parameter("joint_names", DEFAULT_JOINTS)

        self.base_frame = self.get_parameter("base_frame").value
        self.link_names = list(self.get_parameter("link_names").value)
        self.min_z = float(self.get_parameter("min_z").value)
        self.warn_period = float(self.get_parameter("warn_period").value)
        self.hold_period = float(self.get_parameter("hold_period").value)
        self.stop_on_violation = bool(self.get_parameter("stop_on_violation").value)
        self.hold_on_violation = bool(self.get_parameter("hold_on_violation").value)
        self.joint_names = list(self.get_parameter("joint_names").value)

        self.current_positions: Dict[str, float] = {}
        self.last_warning_time = 0.0
        self.last_hold_time = 0.0
        self.stop_requested = False
        self.violation_active = False

        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.stop_client = self.create_client(Trigger, self.get_parameter("stop_service").value)
        self.hold_publisher = self.create_publisher(
            JointTrajectory, self.get_parameter("hold_topic").value, 10
        )
        self.status_publisher = self.create_publisher(
            String, self.get_parameter("status_topic").value, 10
        )
        self.create_subscription(
            JointState,
            self.get_parameter("joint_states_topic").value,
            self._on_joint_state,
            10,
        )
        self.create_timer(float(self.get_parameter("check_period").value), self._check_links)

        self.get_logger().info(
            "Link Z guard active: min_z=%.3f frame=%s links=%s"
            % (self.min_z, self.base_frame, ", ".join(self.link_names))
        )

    def _on_joint_state(self, msg: JointState) -> None:
        for name, position in zip(msg.name, msg.position):
            self.current_positions[name] = float(position)

    def _check_links(self) -> None:
        lowest_link = ""
        lowest_z = float("inf")
        for link_name in self.link_names:
            try:
                transform = self.tf_buffer.lookup_transform(
                    self.base_frame, link_name, Time()
                )
            except TransformException:
                continue
            z = float(transform.transform.translation.z)
            if z < lowest_z:
                lowest_z = z
                lowest_link = link_name

        if not lowest_link:
            return

        if lowest_z >= self.min_z:
            if self.violation_active:
                message = (
                    "recovered: lowest %s z=%.3f >= %.3f"
                    % (lowest_link, lowest_z, self.min_z)
                )
                self.get_logger().info("Link Z guard " + message)
                self._publish_status(message)
            self.violation_active = False
            self.stop_requested = False
            return

        now = self.get_clock().now().nanoseconds * 1e-9
        self.violation_active = True
        if now - self.last_warning_time >= self.warn_period:
            self.last_warning_time = now
            message = (
                "violation: %s z=%.3f < %.3f; holding current joints"
                % (lowest_link, lowest_z, self.min_z)
            )
            self.get_logger().warn("Link Z guard " + message)
            self._publish_status(message)

        if self.hold_on_violation and now - self.last_hold_time >= self.hold_period:
            self.last_hold_time = now
            self._publish_hold()

        if self.stop_on_violation and not self.stop_requested and self.stop_client.service_is_ready():
            self.stop_requested = True
            self.stop_client.call_async(Trigger.Request())

    def _publish_status(self, text: str) -> None:
        message = String()
        message.data = text
        self.status_publisher.publish(message)

    def _publish_hold(self) -> None:
        joint_names = [name for name in self.joint_names if name in self.current_positions]
        if not joint_names:
            return

        trajectory = JointTrajectory()
        trajectory.joint_names = joint_names
        point = JointTrajectoryPoint()
        point.positions = [self.current_positions[name] for name in joint_names]
        point.velocities = [0.0 for _ in joint_names]
        point.time_from_start = Duration(sec=0, nanosec=200_000_000)
        trajectory.points.append(point)
        self.hold_publisher.publish(trajectory)


def main() -> int:
    rclpy.init()
    node = LinkZGuard()
    try:
        rclpy.spin(node)
    except (ExternalShutdownException, KeyboardInterrupt):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
