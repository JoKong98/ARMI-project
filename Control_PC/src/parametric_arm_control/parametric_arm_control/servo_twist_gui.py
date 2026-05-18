#!/usr/bin/env python3
from __future__ import annotations

import argparse
import math
import threading
import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk
from typing import Optional, Sequence

import rclpy
from geometry_msgs.msg import TwistStamped
from moveit_msgs.msg import ServoStatus
from moveit_msgs.srv import ServoCommandType
from parametric_arm_interfaces.srv import GoToNamedPose
from rclpy.node import Node
from std_srvs.srv import Trigger


@dataclass
class ServoGuiConfig:
    twist_topic: str
    status_topic: str
    controller_topic: str
    switch_service: str
    start_service: str
    named_pose_service: str
    recovery_pose: str
    recovery_duration: float
    base_frame: str
    tool_frame: str
    linear_speed: float
    angular_speed: float
    publish_rate_hz: float
    service_timeout: float


class ServoTwistGuiNode(Node):
    def __init__(self, config: ServoGuiConfig):
        super().__init__("parametric_arm_servo_twist_gui")
        self.config = config
        self.command_frame = config.base_frame
        self.command_type: Optional[int] = None
        self.last_status: Optional[ServoStatus] = None
        self.twist_pub = self.create_publisher(TwistStamped, config.twist_topic, 10)
        self.switch_client = self.create_client(ServoCommandType, config.switch_service)
        self.start_client = self.create_client(Trigger, config.start_service)
        self.named_pose_client = self.create_client(GoToNamedPose, config.named_pose_service)
        self.create_subscription(ServoStatus, config.status_topic, self._handle_status, 10)

    def _handle_status(self, msg: ServoStatus) -> None:
        self.last_status = msg

    def start_servo(self) -> tuple[bool, str]:
        if not self.start_client.wait_for_service(timeout_sec=self.config.service_timeout):
            return True, "start service not available; assuming Servo auto-started"

        future = self.start_client.call_async(Trigger.Request())
        rclpy.spin_until_future_complete(
            self, future, timeout_sec=self.config.service_timeout
        )
        if not future.done():
            return False, "timed out while starting Servo"
        response = future.result()
        if response is None:
            return False, "start service returned no response"
        return True, response.message or "Servo start request completed"

    def switch_to_twist(self) -> tuple[bool, str]:
        if self.command_type == ServoCommandType.Request.TWIST:
            return True, "TWIST mode already active"
        if not self.switch_client.wait_for_service(timeout_sec=self.config.service_timeout):
            return False, f"switch service not available: {self.config.switch_service}"

        request = ServoCommandType.Request()
        request.command_type = ServoCommandType.Request.TWIST
        future = self.switch_client.call_async(request)
        rclpy.spin_until_future_complete(
            self, future, timeout_sec=self.config.service_timeout
        )
        if not future.done():
            return False, "timed out while switching Servo command type"
        response = future.result()
        if response is None:
            return False, "switch service returned no response"
        if not response.success:
            return False, "Servo refused TWIST mode"
        self.command_type = ServoCommandType.Request.TWIST
        return True, "TWIST mode active"

    def toggle_frame(self) -> str:
        self.command_frame = (
            self.config.tool_frame
            if self.command_frame == self.config.base_frame
            else self.config.base_frame
        )
        return self.command_frame

    def move_to_recovery_pose(self) -> tuple[bool, str]:
        if not self.named_pose_client.wait_for_service(timeout_sec=self.config.service_timeout):
            return False, f"named pose service not available: {self.config.named_pose_service}"

        request = GoToNamedPose.Request()
        request.name = self.config.recovery_pose
        request.duration = self.config.recovery_duration
        request.wait = False
        future = self.named_pose_client.call_async(request)
        rclpy.spin_until_future_complete(
            self, future, timeout_sec=self.config.service_timeout
        )
        if not future.done():
            return False, "timed out while requesting recovery pose"
        response = future.result()
        if response is None:
            return False, "recovery pose service returned no response"
        return response.success, response.message

    def graph_summary(self) -> str:
        twist_subscribers = self.count_subscribers(self.config.twist_topic)
        controller_subscribers = self.count_subscribers(self.config.controller_topic)
        joint_state_publishers = self.count_publishers("/joint_states")
        return (
            f"twist_sub={twist_subscribers}, controller_sub={controller_subscribers}, "
            f"joint_state_pub={joint_state_publishers}"
        )

    def publish_twist(
        self,
        linear_x: float = 0.0,
        linear_y: float = 0.0,
        linear_z: float = 0.0,
        angular_x: float = 0.0,
        angular_y: float = 0.0,
        angular_z: float = 0.0,
    ) -> None:
        if not rclpy.ok():
            return
        msg = TwistStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.command_frame
        msg.twist.linear.x = linear_x
        msg.twist.linear.y = linear_y
        msg.twist.linear.z = linear_z
        msg.twist.angular.x = angular_x
        msg.twist.angular.y = angular_y
        msg.twist.angular.z = angular_z
        self.twist_pub.publish(msg)

    def publish_stop(self) -> None:
        self.publish_twist()


class ServoTwistGui:
    PAD_SIZE = 240
    PAD_RADIUS = 92.0
    PAD_KNOB_RADIUS = 18.0
    AXIS_WIDTH = 84
    AXIS_HEIGHT = 240
    AXIS_RADIUS = 92.0

    def __init__(self, root: tk.Tk, node: ServoTwistGuiNode):
        self.root = root
        self.node = node
        self.status = tk.StringVar(value="Servo 연결 전입니다.")
        self.frame_text = tk.StringVar(value=f"frame: {self.node.command_frame}")
        self.graph_text = tk.StringVar(value=self.node.graph_summary())
        self.servo_status_text = tk.StringVar(value="servo status: waiting")
        self.translate_pad_value = (0.0, 0.0)
        self.translate_axis_value = 0.0
        self.rotate_pad_value = (0.0, 0.0)
        self.rotate_axis_value = 0.0
        self.translate_pad_dragging = False
        self.translate_axis_dragging = False
        self.rotate_pad_dragging = False
        self.rotate_axis_dragging = False
        self.last_servo_status_code: Optional[int] = None

        self.root.title("Parametric Arm Servo Joystick")
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._build_layout()
        self._draw_all_inputs()
        self.root.after(100, self._connect_servo)
        self._tick()

    def _build_layout(self) -> None:
        main = ttk.Frame(self.root, padding=12)
        main.grid(row=0, column=0, sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        pads = ttk.Frame(main)
        pads.grid(row=0, column=0, sticky="nsew")

        self.translate_pad_canvas, self.translate_axis_canvas = self._build_stick_group(
            pads,
            column=0,
            title="이동",
            kind="translate",
        )
        self.rotate_pad_canvas, self.rotate_axis_canvas = self._build_stick_group(
            pads,
            column=1,
            title="회전",
            kind="rotate",
        )

        controls = ttk.Frame(main)
        controls.grid(row=0, column=1, sticky="nsew", padx=(16, 0))

        ttk.Button(controls, text="Servo 연결", command=self._connect_servo).grid(
            row=0, column=0, sticky="ew"
        )
        ttk.Button(controls, text="기준 프레임 전환", command=self._toggle_frame).grid(
            row=1, column=0, sticky="ew", pady=(6, 0)
        )
        ttk.Button(controls, text="정지", command=self._reset_inputs).grid(
            row=2, column=0, sticky="ew", pady=(6, 0)
        )
        ttk.Button(controls, text="탈출 자세", command=self._move_to_recovery_pose).grid(
            row=3, column=0, sticky="ew", pady=(6, 0)
        )
        ttk.Button(controls, text="그래프 새로고침", command=self._refresh_graph).grid(
            row=4, column=0, sticky="ew", pady=(6, 0)
        )

        ttk.Label(controls, textvariable=self.frame_text).grid(
            row=5, column=0, sticky="w", pady=(14, 0)
        )
        ttk.Label(controls, textvariable=self.graph_text, wraplength=220, justify="left").grid(
            row=6, column=0, sticky="w", pady=(6, 0)
        )
        ttk.Label(
            controls,
            textvariable=self.servo_status_text,
            wraplength=220,
            justify="left",
        ).grid(row=7, column=0, sticky="w", pady=(6, 0))
        ttk.Label(controls, textvariable=self.status, wraplength=220, justify="left").grid(
            row=8, column=0, sticky="nw", pady=(12, 0)
        )
        controls.columnconfigure(0, weight=1)

        main.rowconfigure(0, weight=1)
        pads.rowconfigure(0, weight=1)

    def _build_stick_group(
        self,
        parent: ttk.Frame,
        column: int,
        title: str,
        kind: str,
    ) -> tuple[tk.Canvas, tk.Canvas]:
        group = ttk.LabelFrame(parent, text=title, padding=8)
        group.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 12, 0))

        pad_canvas = tk.Canvas(
            group,
            width=self.PAD_SIZE,
            height=self.PAD_SIZE,
            bg="#f6f7f8",
            highlightthickness=1,
        )
        pad_canvas.grid(row=0, column=0, sticky="nsew")
        pad_canvas.bind("<ButtonPress-1>", lambda event, group_kind=kind: self._on_pad_press(group_kind, event))
        pad_canvas.bind("<B1-Motion>", lambda event, group_kind=kind: self._on_pad_drag(group_kind, event))
        pad_canvas.bind("<ButtonRelease-1>", lambda event, group_kind=kind: self._on_pad_release(group_kind, event))

        axis_canvas = tk.Canvas(
            group,
            width=self.AXIS_WIDTH,
            height=self.AXIS_HEIGHT,
            bg="#f6f7f8",
            highlightthickness=1,
        )
        axis_canvas.grid(row=0, column=1, sticky="ns", padx=(12, 0))
        axis_canvas.bind("<ButtonPress-1>", lambda event, group_kind=kind: self._on_axis_press(group_kind, event))
        axis_canvas.bind("<B1-Motion>", lambda event, group_kind=kind: self._on_axis_drag(group_kind, event))
        axis_canvas.bind("<ButtonRelease-1>", lambda event, group_kind=kind: self._on_axis_release(group_kind, event))

        group.rowconfigure(0, weight=1)
        parent.columnconfigure(column, weight=1)
        return pad_canvas, axis_canvas

    def _draw_pad(
        self,
        canvas: tk.Canvas,
        value: tuple[float, float],
        top_label: str,
        bottom_label: str,
        left_label: str,
        right_label: str,
    ) -> None:
        canvas.delete("all")
        center = self.PAD_SIZE / 2.0
        radius = self.PAD_RADIUS
        canvas.create_oval(
            center - radius,
            center - radius,
            center + radius,
            center + radius,
            fill="#e9eef2",
            outline="#52606d",
            width=2,
        )
        canvas.create_line(center, center - radius, center, center + radius, fill="#9aa5b1")
        canvas.create_line(center - radius, center, center + radius, center, fill="#9aa5b1")
        labels = [(top_label, center, center - radius - 14), (bottom_label, center, center + radius + 14)]
        side_labels = [(left_label, center - radius - 28, center), (right_label, center + radius + 28, center)]
        for text, x, y in labels + side_labels:
            canvas.create_text(x, y, text=text, fill="#334e68")
        # The pad value stores the command-space X sign so the arm keeps the
        # keyboard convention. Flip it back for the screen-space knob so the
        # dot follows the user's drag direction.
        knob_x = center - value[0] * radius
        knob_y = center - value[1] * radius
        knob_radius = self.PAD_KNOB_RADIUS
        canvas.create_oval(
            knob_x - knob_radius,
            knob_y - knob_radius,
            knob_x + knob_radius,
            knob_y + knob_radius,
            fill="#1f6feb",
            outline="#0b3d91",
            width=2,
        )

    def _draw_axis(
        self,
        canvas: tk.Canvas,
        value: float,
        top_label: str,
        bottom_label: str,
    ) -> None:
        canvas.delete("all")
        center_x = self.AXIS_WIDTH / 2.0
        center_y = self.AXIS_HEIGHT / 2.0
        radius = self.AXIS_RADIUS
        canvas.create_line(center_x, center_y - radius, center_x, center_y + radius, fill="#52606d", width=8)
        canvas.create_text(center_x, center_y - radius - 14, text=top_label, fill="#334e68")
        canvas.create_text(center_x, center_y + radius + 14, text=bottom_label, fill="#334e68")
        knob_y = center_y - value * radius
        canvas.create_oval(
            center_x - self.PAD_KNOB_RADIUS,
            knob_y - self.PAD_KNOB_RADIUS,
            center_x + self.PAD_KNOB_RADIUS,
            knob_y + self.PAD_KNOB_RADIUS,
            fill="#16a34a",
            outline="#166534",
            width=2,
        )

    def _draw_all_inputs(self) -> None:
        self._draw_pad(
            self.translate_pad_canvas,
            self.translate_pad_value,
            "+Y",
            "-Y",
            "+X",
            "-X",
        )
        self._draw_axis(self.translate_axis_canvas, self.translate_axis_value, "+Z", "-Z")
        self._draw_pad(
            self.rotate_pad_canvas,
            self.rotate_pad_value,
            "+roll",
            "-roll",
            "+pitch",
            "-pitch",
        )
        self._draw_axis(self.rotate_axis_canvas, self.rotate_axis_value, "+yaw", "-yaw")

    def _normalized_pad(self, x: float, y: float) -> tuple[float, float]:
        center = self.PAD_SIZE / 2.0
        dx = x - center
        dy = center - y
        distance = math.hypot(dx, dy)
        if distance > self.PAD_RADIUS and distance > 0.0:
            scale = self.PAD_RADIUS / distance
            dx *= scale
            dy *= scale
        # Preserve the keyboard convention: left is +X, right is -X.
        return -dx / self.PAD_RADIUS, dy / self.PAD_RADIUS

    def _normalized_axis(self, y: float) -> float:
        center_y = self.AXIS_HEIGHT / 2.0
        value = (center_y - y) / self.AXIS_RADIUS
        return max(-1.0, min(1.0, value))

    def _on_pad_press(self, kind: str, event: tk.Event) -> None:
        self._set_pad_dragging(kind, True)
        self._set_pad_from_event(kind, event)

    def _on_pad_drag(self, kind: str, event: tk.Event) -> None:
        if self._is_pad_dragging(kind):
            self._set_pad_from_event(kind, event)

    def _on_pad_release(self, kind: str, _event: tk.Event) -> None:
        self._set_pad_dragging(kind, False)
        self._set_pad_value(kind, (0.0, 0.0))
        self._draw_all_inputs()
        self._publish_active_twist_or_stop()

    def _set_pad_from_event(self, kind: str, event: tk.Event) -> None:
        self._set_pad_value(kind, self._normalized_pad(float(event.x), float(event.y)))
        self._draw_all_inputs()

    def _on_axis_press(self, kind: str, event: tk.Event) -> None:
        self._set_axis_dragging(kind, True)
        self._set_axis_from_event(kind, event)

    def _on_axis_drag(self, kind: str, event: tk.Event) -> None:
        if self._is_axis_dragging(kind):
            self._set_axis_from_event(kind, event)

    def _on_axis_release(self, kind: str, _event: tk.Event) -> None:
        self._set_axis_dragging(kind, False)
        self._set_axis_value(kind, 0.0)
        self._draw_all_inputs()
        self._publish_active_twist_or_stop()

    def _set_axis_from_event(self, kind: str, event: tk.Event) -> None:
        self._set_axis_value(kind, self._normalized_axis(float(event.y)))
        self._draw_all_inputs()

    def _set_pad_value(self, kind: str, value: tuple[float, float]) -> None:
        if kind == "translate":
            self.translate_pad_value = value
        else:
            self.rotate_pad_value = value

    def _set_axis_value(self, kind: str, value: float) -> None:
        if kind == "translate":
            self.translate_axis_value = value
        else:
            self.rotate_axis_value = value

    def _set_pad_dragging(self, kind: str, dragging: bool) -> None:
        if kind == "translate":
            self.translate_pad_dragging = dragging
        else:
            self.rotate_pad_dragging = dragging

    def _set_axis_dragging(self, kind: str, dragging: bool) -> None:
        if kind == "translate":
            self.translate_axis_dragging = dragging
        else:
            self.rotate_axis_dragging = dragging

    def _is_pad_dragging(self, kind: str) -> bool:
        return self.translate_pad_dragging if kind == "translate" else self.rotate_pad_dragging

    def _is_axis_dragging(self, kind: str) -> bool:
        return self.translate_axis_dragging if kind == "translate" else self.rotate_axis_dragging

    def _connect_servo(self) -> None:
        self.status.set("Servo 연결 중...")
        threading.Thread(target=self._connect_worker, daemon=True).start()

    def _connect_worker(self) -> None:
        success, message = self.node.switch_to_twist()
        self.root.after(
            0,
            lambda: self.status.set(("연결됨: " if success else "실패: ") + message),
        )

    def _toggle_frame(self) -> None:
        frame = self.node.toggle_frame()
        self.frame_text.set(f"frame: {frame}")
        self._reset_inputs()

    def _move_to_recovery_pose(self) -> None:
        self._reset_inputs()
        self.status.set(f"{self.node.config.recovery_pose} 자세 요청 중...")
        threading.Thread(target=self._recovery_worker, daemon=True).start()

    def _recovery_worker(self) -> None:
        success, message = self.node.move_to_recovery_pose()
        self.root.after(
            0,
            lambda: self.status.set(("탈출 자세 요청됨: " if success else "실패: ") + message),
        )

    def _refresh_graph(self) -> None:
        self.graph_text.set(self.node.graph_summary())

    def _reset_inputs(self) -> None:
        self.translate_pad_dragging = False
        self.translate_axis_dragging = False
        self.rotate_pad_dragging = False
        self.rotate_axis_dragging = False
        self.translate_pad_value = (0.0, 0.0)
        self.translate_axis_value = 0.0
        self.rotate_pad_value = (0.0, 0.0)
        self.rotate_axis_value = 0.0
        self._draw_all_inputs()
        self.node.publish_stop()

    def _publish_active_twist(self) -> None:
        linear_x, linear_y = self.translate_pad_value
        horizontal_rotation, vertical_rotation = self.rotate_pad_value
        self.node.publish_twist(
            linear_x=linear_x * self.node.config.linear_speed,
            linear_y=-linear_y * self.node.config.linear_speed,
            linear_z=self.translate_axis_value * self.node.config.linear_speed,
            angular_x=vertical_rotation * self.node.config.angular_speed,
            angular_y=horizontal_rotation * self.node.config.angular_speed,
            angular_z=self.rotate_axis_value * self.node.config.angular_speed,
        )

    def _has_active_input(self) -> bool:
        return any(
            (
                self.translate_pad_dragging,
                self.translate_axis_dragging,
                self.rotate_pad_dragging,
                self.rotate_axis_dragging,
            )
        )

    def _publish_active_twist_or_stop(self) -> None:
        if self._has_active_input():
            self._publish_active_twist()
        else:
            self.node.publish_stop()

    def _tick(self) -> None:
        rclpy.spin_once(self.node, timeout_sec=0.0)
        if self._has_active_input():
            self._publish_active_twist()
        if self.node.last_status is not None:
            status = self.node.last_status
            if status.code != self.last_servo_status_code:
                self.last_servo_status_code = status.code
                self.servo_status_text.set(f"servo status: {status.code} {status.message}")
        delay_ms = max(1, int(1000.0 / max(self.node.config.publish_rate_hz, 1.0)))
        self.root.after(delay_ms, self._tick)

    def close(self) -> None:
        self.node.publish_stop()
        self.root.destroy()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Joystick GUI for MoveIt Servo Cartesian jogs.")
    parser.add_argument("--twist-topic", default="/servo_node/delta_twist_cmds")
    parser.add_argument("--status-topic", default="/servo_node/status")
    parser.add_argument("--controller-topic", default="/arm_controller/joint_trajectory")
    parser.add_argument("--switch-service", default="/servo_node/switch_command_type")
    parser.add_argument("--start-service", default="/servo_node/start_servo")
    parser.add_argument("--named-pose-service", default="/go_to_named_pose")
    parser.add_argument("--recovery-pose", default="folded")
    parser.add_argument("--recovery-duration", type=float, default=4.0)
    parser.add_argument("--base-frame", default="base_link")
    parser.add_argument("--tool-frame", default="gripper_tcp_link")
    parser.add_argument("--linear-speed", type=float, default=0.08)
    parser.add_argument("--angular-speed", type=float, default=0.45)
    parser.add_argument("--publish-rate", type=float, default=50.0)
    parser.add_argument("--service-timeout", type=float, default=10.0)
    return parser


def main(args: Optional[Sequence[str]] = None) -> int:
    parsed = build_parser().parse_args(args=args)
    config = ServoGuiConfig(
        twist_topic=parsed.twist_topic,
        status_topic=parsed.status_topic,
        controller_topic=parsed.controller_topic,
        switch_service=parsed.switch_service,
        start_service=parsed.start_service,
        named_pose_service=parsed.named_pose_service,
        recovery_pose=parsed.recovery_pose,
        recovery_duration=parsed.recovery_duration,
        base_frame=parsed.base_frame,
        tool_frame=parsed.tool_frame,
        linear_speed=parsed.linear_speed,
        angular_speed=parsed.angular_speed,
        publish_rate_hz=parsed.publish_rate,
        service_timeout=parsed.service_timeout,
    )
    rclpy.init()
    node = ServoTwistGuiNode(config)
    root = tk.Tk()
    ServoTwistGui(root, node)
    try:
        root.mainloop()
    finally:
        if rclpy.ok():
            node.publish_stop()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
