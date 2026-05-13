#!/usr/bin/env python3
import argparse
import select
import sys
import termios
import time
import tty
from dataclasses import dataclass
from typing import Sequence, Tuple

import rclpy
from control_msgs.msg import JointJog
from geometry_msgs.msg import TwistStamped
from moveit_msgs.msg import ServoStatus
from moveit_msgs.srv import ServoCommandType
from rclpy.node import Node
from std_srvs.srv import Trigger


TWIST_KEY_BINDINGS = {
    "w": ("linear", "y", +1.0),
    "s": ("linear", "y", -1.0),
    "a": ("linear", "x", +1.0),
    "d": ("linear", "x", -1.0),
    "r": ("linear", "z", +1.0),
    "f": ("linear", "z", -1.0),
    "u": ("angular", "x", +1.0),
    "j": ("angular", "x", -1.0),
    "i": ("angular", "y", +1.0),
    "k": ("angular", "y", -1.0),
    "o": ("angular", "z", +1.0),
    "l": ("angular", "z", -1.0),
}

ARM_JOINTS = [
    "base_yaw_joint",
    "shoulder_pitch_joint",
    "upper_arm_roll_joint",
    "elbow_pitch_joint",
    "forearm_roll_joint",
    "wrist_pitch_joint",
    "wrist_yaw_joint",
    "tool_roll_joint",
]

JOINT_KEY_BINDINGS = {
    str(index + 1): joint_name for index, joint_name in enumerate(ARM_JOINTS)
}


@dataclass
class ServoTeleopConfig:
    twist_topic: str
    joint_topic: str
    status_topic: str
    controller_topic: str
    switch_service: str
    start_service: str
    base_frame: str
    tool_frame: str
    linear_speed: float
    angular_speed: float
    joint_speed: float
    pulse_sec: float
    publish_rate_hz: float
    service_timeout: float


class RawTerminal:
    def __enter__(self):
        self.fd = sys.stdin.fileno()
        self.old_settings = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)
        return self

    def __exit__(self, exc_type, exc, tb):
        termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old_settings)


class ServoTwistKeyboard(Node):
    def __init__(self, config: ServoTeleopConfig):
        super().__init__("parametric_arm_servo_twist_keyboard")
        self.config = config
        self.command_frame = config.base_frame
        self.command_type = None
        self.joint_direction = +1.0
        self.last_status = None
        self.twist_pub = self.create_publisher(TwistStamped, config.twist_topic, 10)
        self.joint_pub = self.create_publisher(JointJog, config.joint_topic, 10)
        self.switch_client = self.create_client(ServoCommandType, config.switch_service)
        self.start_client = self.create_client(Trigger, config.start_service)
        self.create_subscription(ServoStatus, config.status_topic, self._handle_status, 10)

    def print_graph_diagnostics(self) -> None:
        checks = [
            (
                "Servo twist input",
                self.config.twist_topic,
                self.count_subscribers(self.config.twist_topic),
                "servo_node should subscribe here",
            ),
            (
                "Servo joint input",
                self.config.joint_topic,
                self.count_subscribers(self.config.joint_topic),
                "servo_node should subscribe here",
            ),
            (
                "Controller trajectory output",
                self.config.controller_topic,
                self.count_subscribers(self.config.controller_topic),
                "arduino_trajectory_bridge or ros2_control should subscribe here",
            ),
            (
                "Joint state feedback",
                "/joint_states",
                self.count_publishers("/joint_states"),
                "robot_state_publisher/Servo need live joint states",
            ),
        ]

        print("ROS graph check:")
        for label, topic, count, hint in checks:
            status = "OK" if count > 0 else "MISSING"
            print(f"  {status:7} {label}: {topic} count={count} ({hint})")

        controller_subscribers = self.count_subscribers(self.config.controller_topic)
        if controller_subscribers == 0:
            print(
                "\nWARNING: Servo can receive keyboard commands, but nothing is "
                f"subscribing to {self.config.controller_topic}."
            )
            print(
                "Start the main hardware/demo launch with use_arduino_bridge:=true "
                "or a ros2_control controller before using this teleop."
            )
        print()

    def start_servo(self) -> bool:
        deadline = time.monotonic() + self.config.service_timeout
        while time.monotonic() < deadline and rclpy.ok():
            if self.start_client.wait_for_service(timeout_sec=0.2):
                break
            rclpy.spin_once(self, timeout_sec=0.0)
        else:
            # Older ServoNode setups may start automatically; keep going.
            self.get_logger().info(
                f"Servo start service not available: {self.config.start_service}. "
                "Continuing; this ServoNode may auto-start."
            )
            return True

        future = self.start_client.call_async(Trigger.Request())
        rclpy.spin_until_future_complete(
            self, future, timeout_sec=self.config.service_timeout
        )
        if not future.done():
            self.get_logger().warn("Timed out while calling Servo start service.")
            return False
        response = future.result()
        if not response.success:
            self.get_logger().info(f"Servo start response: {response.message}")
        return True

    def switch_command_type(self, command_type: int, label: str) -> bool:
        if self.command_type == command_type:
            return True

        deadline = time.monotonic() + self.config.service_timeout
        while time.monotonic() < deadline and rclpy.ok():
            if self.switch_client.wait_for_service(timeout_sec=0.2):
                break
            rclpy.spin_once(self, timeout_sec=0.0)
        else:
            self.get_logger().warn(
                f"Servo switch service not available: {self.config.switch_service}. "
                "Start parametric_arm_moveit_config servo.launch.py first."
            )
            return False

        request = ServoCommandType.Request()
        request.command_type = command_type
        future = self.switch_client.call_async(request)
        rclpy.spin_until_future_complete(
            self, future, timeout_sec=self.config.service_timeout
        )
        if not future.done():
            self.get_logger().warn(f"Timed out while switching Servo to {label} mode.")
            return False
        response = future.result()
        if not response.success:
            self.get_logger().warn(f"Servo command type switch failed: {response.message}")
            return False
        self.command_type = command_type
        self.get_logger().info(f"Servo command type set to {label}.")
        return True

    def switch_to_twist(self) -> bool:
        return self.switch_command_type(ServoCommandType.Request.TWIST, "TWIST")

    def switch_to_joint_jog(self) -> bool:
        return self.switch_command_type(ServoCommandType.Request.JOINT_JOG, "JOINT_JOG")

    def _handle_status(self, msg: ServoStatus) -> None:
        if self.last_status is None or self.last_status.code != msg.code:
            print(f"servo status: {msg.code} {msg.message}")
        self.last_status = msg

    def toggle_frame(self) -> None:
        self.command_frame = (
            self.config.tool_frame
            if self.command_frame == self.config.base_frame
            else self.config.base_frame
        )
        print(f"command frame -> {self.command_frame}")

    def toggle_joint_direction(self) -> None:
        self.joint_direction *= -1.0
        sign = "+" if self.joint_direction > 0.0 else "-"
        print(f"joint jog direction -> {sign}")

    def send_twist_pulse(self, binding: Tuple[str, str, float]) -> None:
        if not self.switch_to_twist():
            print("Servo is not in TWIST mode yet; command not sent.")
            return

        field, axis, sign = binding
        msg = TwistStamped()
        msg.header.frame_id = self.command_frame
        if field == "linear":
            setattr(msg.twist.linear, axis, sign * self.config.linear_speed)
        else:
            setattr(msg.twist.angular, axis, sign * self.config.angular_speed)

        period = 1.0 / max(self.config.publish_rate_hz, 1.0)
        deadline = time.monotonic() + self.config.pulse_sec
        while time.monotonic() < deadline and rclpy.ok():
            msg.header.stamp = self.get_clock().now().to_msg()
            self.twist_pub.publish(msg)
            rclpy.spin_once(self, timeout_sec=0.0)
            time.sleep(period)

        self.publish_stop()

    def send_joint_pulse(self, joint_name: str) -> None:
        if not self.switch_to_joint_jog():
            print("Servo is not in JOINT_JOG mode yet; command not sent.")
            return

        msg = JointJog()
        msg.header.frame_id = self.config.base_frame
        msg.joint_names = [joint_name]
        msg.velocities = [self.joint_direction * self.config.joint_speed]
        msg.duration = self.config.pulse_sec

        period = 1.0 / max(self.config.publish_rate_hz, 1.0)
        deadline = time.monotonic() + self.config.pulse_sec
        while time.monotonic() < deadline and rclpy.ok():
            msg.header.stamp = self.get_clock().now().to_msg()
            self.joint_pub.publish(msg)
            rclpy.spin_once(self, timeout_sec=0.0)
            time.sleep(period)

        self.publish_stop()

    def publish_stop(self) -> None:
        twist = TwistStamped()
        twist.header.stamp = self.get_clock().now().to_msg()
        twist.header.frame_id = self.command_frame
        self.twist_pub.publish(twist)

        joint = JointJog()
        joint.header.stamp = self.get_clock().now().to_msg()
        joint.header.frame_id = self.config.base_frame
        joint.joint_names = []
        joint.velocities = []
        joint.duration = 0.0
        self.joint_pub.publish(joint)


def print_help(config: ServoTeleopConfig, frame: str) -> None:
    print(
        """
Parametric arm endpoint Servo teleop

Linear jog:
  w/s  +y / -y
  a/d  +x / -x
  r/f  +z / -z

Angular jog:
  u/j  +roll  / -roll
  i/k  +pitch / -pitch
  o/l  +yaw   / -yaw

Joint jog escape mode:
  1    base_yaw_joint
  2    shoulder_pitch_joint
  3    upper_arm_roll_joint
  4    elbow_pitch_joint
  5    forearm_roll_joint
  6    wrist_pitch_joint
  7    wrist_yaw_joint
  8    tool_roll_joint
  R    reverse joint jog direction

Other keys:
  space  publish zero twist
  c      toggle command frame between base/tool
  ?      show this help
  Q      quit
"""
    )
    print(
        f"topic={config.twist_topic}, frame={frame}, "
        f"linear_speed={config.linear_speed:.3f} m/s, "
        f"angular_speed={config.angular_speed:.3f} rad/s, "
        f"joint_speed={config.joint_speed:.3f} rad/s, "
        f"pulse={config.pulse_sec:.2f}s"
    )
    print()


def read_key(timeout_sec: float = 0.1) -> str:
    ready, _, _ = select.select([sys.stdin], [], [], timeout_sec)
    if not ready:
        return ""
    return sys.stdin.read(1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Keyboard endpoint/joint jogger for MoveIt Servo."
    )
    parser.add_argument("--twist-topic", default="/servo_node/delta_twist_cmds")
    parser.add_argument("--joint-topic", default="/servo_node/delta_joint_cmds")
    parser.add_argument("--status-topic", default="/servo_node/status")
    parser.add_argument("--controller-topic", default="/arm_controller/joint_trajectory")
    parser.add_argument("--switch-service", default="/servo_node/switch_command_type")
    parser.add_argument("--start-service", default="/servo_node/start_servo")
    parser.add_argument("--base-frame", default="base_link")
    parser.add_argument("--tool-frame", default="gripper_tcp_link")
    parser.add_argument("--linear-speed", type=float, default=0.08)
    parser.add_argument("--angular-speed", type=float, default=0.45)
    parser.add_argument("--joint-speed", type=float, default=0.80)
    parser.add_argument("--pulse-sec", type=float, default=0.35)
    parser.add_argument("--publish-rate", type=float, default=50.0)
    parser.add_argument("--service-timeout", type=float, default=10.0)
    return parser


def main(args: Sequence[str] = None) -> int:
    parsed = build_parser().parse_args(args=args)
    config = ServoTeleopConfig(
        twist_topic=parsed.twist_topic,
        joint_topic=parsed.joint_topic,
        status_topic=parsed.status_topic,
        controller_topic=parsed.controller_topic,
        switch_service=parsed.switch_service,
        start_service=parsed.start_service,
        base_frame=parsed.base_frame,
        tool_frame=parsed.tool_frame,
        linear_speed=parsed.linear_speed,
        angular_speed=parsed.angular_speed,
        joint_speed=parsed.joint_speed,
        pulse_sec=parsed.pulse_sec,
        publish_rate_hz=parsed.publish_rate,
        service_timeout=parsed.service_timeout,
    )

    rclpy.init()
    node = ServoTwistKeyboard(config)
    try:
        node.print_graph_diagnostics()
        node.start_servo()
        node.switch_to_twist()
        print_help(config, node.command_frame)
        with RawTerminal():
            while rclpy.ok():
                key = read_key()
                if not key:
                    rclpy.spin_once(node, timeout_sec=0.0)
                    continue
                if key in ("\x03", "Q"):
                    break
                if key == "?":
                    print_help(config, node.command_frame)
                elif key == "c":
                    node.toggle_frame()
                elif key == "R":
                    node.toggle_joint_direction()
                elif key == " ":
                    node.publish_stop()
                    print("zero command")
                elif key in TWIST_KEY_BINDINGS:
                    print(f"{key} -> {TWIST_KEY_BINDINGS[key]} in {node.command_frame}")
                    node.send_twist_pulse(TWIST_KEY_BINDINGS[key])
                elif key in JOINT_KEY_BINDINGS:
                    joint_name = JOINT_KEY_BINDINGS[key]
                    sign = "+" if node.joint_direction > 0.0 else "-"
                    print(f"{key} -> {sign}{joint_name}")
                    node.send_joint_pulse(joint_name)
    finally:
        node.publish_stop()
        node.destroy_node()
        rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
