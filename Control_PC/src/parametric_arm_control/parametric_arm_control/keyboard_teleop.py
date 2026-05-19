#!/usr/bin/env python3
import argparse
import math
import select
import sys
import termios
import time
import tty
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

import rclpy
from parametric_arm_interfaces.srv import GetJointAngles, GoToJointTarget
from rclpy.node import Node
from std_srvs.srv import Trigger


JOINT_NAMES = [
    "base_yaw_joint",
    "shoulder_pitch_joint",
    "upper_arm_roll_joint",
    "elbow_pitch_joint",
    "forearm_roll_joint",
    "wrist_pitch_joint",
    "wrist_yaw_joint",
    "tool_roll_joint",
    "gripper_finger_joint",
]

JOINT_LIMITS = {
    "base_yaw_joint": (math.radians(-160.0), math.radians(160.0)),
    "shoulder_pitch_joint": (0.0, math.pi),
    "upper_arm_roll_joint": (-math.pi, math.pi),
    "elbow_pitch_joint": (0.0, math.pi),
    "forearm_roll_joint": (-math.pi, math.pi),
    "wrist_pitch_joint": (-1.39626, 1.39626),
    "wrist_yaw_joint": (-1.57079, 1.57079),
    "tool_roll_joint": (-math.pi, math.pi),
    "gripper_finger_joint": (-1.570796, 0.087266),
}

KEY_BINDINGS = {
    "q": ("base_yaw_joint", +1),
    "a": ("base_yaw_joint", -1),
    "w": ("shoulder_pitch_joint", +1),
    "s": ("shoulder_pitch_joint", -1),
    "e": ("upper_arm_roll_joint", +1),
    "d": ("upper_arm_roll_joint", -1),
    "r": ("elbow_pitch_joint", +1),
    "f": ("elbow_pitch_joint", -1),
    "t": ("forearm_roll_joint", +1),
    "g": ("forearm_roll_joint", -1),
    "y": ("wrist_pitch_joint", +1),
    "h": ("wrist_pitch_joint", -1),
    "u": ("wrist_yaw_joint", +1),
    "j": ("wrist_yaw_joint", -1),
    "i": ("tool_roll_joint", +1),
    "k": ("tool_roll_joint", -1),
    "o": ("gripper_finger_joint", +1),
    "l": ("gripper_finger_joint", -1),
}


@dataclass
class TeleopConfig:
    step_rad: float
    gripper_step_rad: float
    duration: float
    wait: bool
    service_timeout: float


class RawTerminal:
    def __enter__(self):
        self.fd = sys.stdin.fileno()
        self.old_settings = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)
        return self

    def __exit__(self, exc_type, exc, tb):
        termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old_settings)


class KeyboardTeleop(Node):
    def __init__(self, config: TeleopConfig):
        super().__init__("parametric_arm_keyboard_teleop")
        self.config = config
        self.positions: Dict[str, float] = {name: 0.0 for name in JOINT_NAMES}

        self.joint_client = self.create_client(GoToJointTarget, "/go_to_joint_target")
        self.state_client = self.create_client(GetJointAngles, "/get_joint_angles")
        self.stop_client = self.create_client(Trigger, "/stop_motion")

    def wait_for_services(self) -> None:
        for client in (self.joint_client, self.state_client, self.stop_client):
            if not client.wait_for_service(timeout_sec=self.config.service_timeout):
                raise RuntimeError(f"Service is not available: {client.srv_name}")

    def refresh_state(self) -> bool:
        request = GetJointAngles.Request()
        request.joint_names = JOINT_NAMES
        response = self._call(self.state_client, request)
        if not response.success:
            self.get_logger().warn(response.message)
            return False
        self.positions = dict(zip(response.joint_names, response.positions))
        return True

    def send_current_target(self) -> bool:
        request = GoToJointTarget.Request()
        request.joint_names = JOINT_NAMES
        request.positions = [self.positions[name] for name in JOINT_NAMES]
        request.duration = self.config.duration
        request.wait = self.config.wait
        response = self._call(self.joint_client, request)
        if not response.success:
            self.get_logger().warn(response.message)
            return False
        return True

    def stop_motion(self) -> bool:
        response = self._call(self.stop_client, Trigger.Request())
        if not response.success:
            self.get_logger().warn(response.message)
            return False
        return True

    def apply_key(self, key: str) -> bool:
        if key not in KEY_BINDINGS:
            return False

        joint_name, direction = KEY_BINDINGS[key]
        step = (
            self.config.gripper_step_rad
            if joint_name == "gripper_finger_joint"
            else self.config.step_rad
        )
        lower, upper = JOINT_LIMITS[joint_name]
        next_value = self.positions[joint_name] + direction * step
        self.positions[joint_name] = min(upper, max(lower, next_value))
        print(
            f"{joint_name}: {self.positions[joint_name]:+.3f} rad "
            f"({math.degrees(self.positions[joint_name]):+.1f} deg)"
        )
        return self.send_current_target()

    def zero_all(self) -> bool:
        for joint_name in JOINT_NAMES:
            lower, upper = JOINT_LIMITS[joint_name]
            self.positions[joint_name] = min(upper, max(lower, 0.0))
        print("all joints -> 0.000 rad")
        return self.send_current_target()

    def print_positions(self) -> None:
        print()
        print("Current target/local state:")
        for joint_name in JOINT_NAMES:
            value = self.positions[joint_name]
            print(f"  {joint_name:22s} {value:+.3f} rad  {math.degrees(value):+7.1f} deg")
        print()

    def _call(self, client, request):
        future = client.call_async(request)
        rclpy.spin_until_future_complete(
            self, future, timeout_sec=self.config.service_timeout
        )
        if not future.done():
            raise TimeoutError(f"Timed out waiting for service response: {client.srv_name}")
        return future.result()


def print_help(config: TeleopConfig) -> None:
    print(
        """
Parametric arm keyboard teleop

Joint keys:
  q/a  base_yaw_joint          +/- step
  w/s  shoulder_pitch_joint    +/- step
  e/d  upper_arm_roll_joint    +/- step
  r/f  elbow_pitch_joint       +/- step
  t/g  forearm_roll_joint      +/- step
  y/h  wrist_pitch_joint       +/- step
  u/j  wrist_yaw_joint         +/- step
  i/k  tool_roll_joint         +/- step
  o/l  gripper_finger_joint    +/- gripper step

Other keys:
  0    send all joints to 0 rad
  p    print current local target
  z    refresh from /get_joint_angles
  x    stop_motion
  ?    show this help
  Q    quit
"""
    )
    print(
        f"step={config.step_rad:.3f} rad ({math.degrees(config.step_rad):.1f} deg), "
        f"gripper_step={config.gripper_step_rad:.3f} rad, "
        f"duration={config.duration:.2f}s, wait={config.wait}"
    )
    print()


def read_key(timeout_sec: float = 0.1) -> str:
    ready, _, _ = select.select([sys.stdin], [], [], timeout_sec)
    if not ready:
        return ""
    return sys.stdin.read(1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Keyboard teleop demo for the parametric arm joint controller."
    )
    parser.add_argument(
        "--step-deg",
        type=float,
        default=5.0,
        help="Joint increment in degrees for each key press.",
    )
    parser.add_argument(
        "--gripper-step",
        type=float,
        default=0.05,
        help="Gripper increment in radians for each key press.",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=1.0,
        help="Trajectory duration sent for each key press.",
    )
    parser.add_argument(
        "--wait",
        action="store_true",
        help="Wait for each trajectory service call to complete.",
    )
    parser.add_argument(
        "--service-timeout",
        type=float,
        default=5.0,
        help="Seconds to wait for command services and responses.",
    )
    return parser


def main(args: Sequence[str] = None) -> int:
    parsed = build_parser().parse_args(args=args)
    config = TeleopConfig(
        step_rad=math.radians(parsed.step_deg),
        gripper_step_rad=parsed.gripper_step,
        duration=parsed.duration,
        wait=parsed.wait,
        service_timeout=parsed.service_timeout,
    )

    rclpy.init()
    node = KeyboardTeleop(config)
    try:
        node.wait_for_services()
        node.refresh_state()
        print_help(config)
        with RawTerminal():
            while rclpy.ok():
                key = read_key()
                if not key:
                    continue
                if key == "Q":
                    break
                if key == "\x03":
                    break
                if key == "?":
                    print_help(config)
                elif key == "p":
                    node.print_positions()
                elif key == "z":
                    if node.refresh_state():
                        print("refreshed from /get_joint_angles")
                elif key == "x":
                    node.stop_motion()
                    print("stop_motion requested")
                elif key == "0":
                    node.zero_all()
                elif key in KEY_BINDINGS:
                    node.apply_key(key)
    finally:
        node.destroy_node()
        rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
