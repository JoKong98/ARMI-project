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
from geometry_msgs.msg import TwistStamped
from moveit_msgs.srv import ServoCommandType
from rclpy.node import Node


KEY_BINDINGS = {
    "w": ("linear", "x", +1.0),
    "s": ("linear", "x", -1.0),
    "a": ("linear", "y", +1.0),
    "d": ("linear", "y", -1.0),
    "r": ("linear", "z", +1.0),
    "f": ("linear", "z", -1.0),
    "u": ("angular", "x", +1.0),
    "j": ("angular", "x", -1.0),
    "i": ("angular", "y", +1.0),
    "k": ("angular", "y", -1.0),
    "o": ("angular", "z", +1.0),
    "l": ("angular", "z", -1.0),
}


@dataclass
class ServoTeleopConfig:
    twist_topic: str
    switch_service: str
    base_frame: str
    tool_frame: str
    linear_speed: float
    angular_speed: float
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
        self.twist_mode_ready = False
        self.twist_pub = self.create_publisher(TwistStamped, config.twist_topic, 10)
        self.switch_client = self.create_client(ServoCommandType, config.switch_service)

    def switch_to_twist(self) -> bool:
        if self.twist_mode_ready:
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
        request.command_type = ServoCommandType.Request.TWIST
        future = self.switch_client.call_async(request)
        rclpy.spin_until_future_complete(
            self, future, timeout_sec=self.config.service_timeout
        )
        if not future.done():
            self.get_logger().warn("Timed out while switching Servo to TWIST mode.")
            return False
        response = future.result()
        if not response.success:
            self.get_logger().warn(f"Servo command type switch failed: {response.message}")
            return False
        self.twist_mode_ready = True
        self.get_logger().info("Servo command type set to TWIST.")
        return True

    def toggle_frame(self) -> None:
        self.command_frame = (
            self.config.tool_frame
            if self.command_frame == self.config.base_frame
            else self.config.base_frame
        )
        print(f"command frame -> {self.command_frame}")

    def send_pulse(self, binding: Tuple[str, str, float]) -> None:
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

    def publish_stop(self) -> None:
        msg = TwistStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.command_frame
        self.twist_pub.publish(msg)


def print_help(config: ServoTeleopConfig, frame: str) -> None:
    print(
        """
Parametric arm endpoint Servo teleop

Linear jog:
  w/s  +x / -x
  a/d  +y / -y
  r/f  +z / -z

Angular jog:
  u/j  +roll  / -roll
  i/k  +pitch / -pitch
  o/l  +yaw   / -yaw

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
        description="Keyboard endpoint jogger for MoveIt Servo TwistStamped input."
    )
    parser.add_argument("--twist-topic", default="/servo_node/delta_twist_cmds")
    parser.add_argument("--switch-service", default="/servo_node/switch_command_type")
    parser.add_argument("--base-frame", default="base_link")
    parser.add_argument("--tool-frame", default="gripper_tcp_link")
    parser.add_argument("--linear-speed", type=float, default=0.025)
    parser.add_argument("--angular-speed", type=float, default=0.20)
    parser.add_argument("--pulse-sec", type=float, default=0.20)
    parser.add_argument("--publish-rate", type=float, default=20.0)
    parser.add_argument("--service-timeout", type=float, default=10.0)
    return parser


def main(args: Sequence[str] = None) -> int:
    parsed = build_parser().parse_args(args=args)
    config = ServoTeleopConfig(
        twist_topic=parsed.twist_topic,
        switch_service=parsed.switch_service,
        base_frame=parsed.base_frame,
        tool_frame=parsed.tool_frame,
        linear_speed=parsed.linear_speed,
        angular_speed=parsed.angular_speed,
        pulse_sec=parsed.pulse_sec,
        publish_rate_hz=parsed.publish_rate,
        service_timeout=parsed.service_timeout,
    )

    rclpy.init()
    node = ServoTwistKeyboard(config)
    try:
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
                elif key == " ":
                    node.publish_stop()
                    print("zero twist")
                elif key in KEY_BINDINGS:
                    print(f"{key} -> {KEY_BINDINGS[key]} in {node.command_frame}")
                    node.send_pulse(KEY_BINDINGS[key])
    finally:
        node.publish_stop()
        node.destroy_node()
        rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
