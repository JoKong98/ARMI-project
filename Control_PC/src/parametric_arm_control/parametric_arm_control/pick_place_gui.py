#!/usr/bin/env python3
import threading
import tkinter as tk
from tkinter import ttk
from typing import Optional

import rclpy
from geometry_msgs.msg import PoseStamped
from parametric_arm_interfaces.srv import PickPlaceToPose
from rclpy.node import Node
from std_msgs.msg import String


class PickPlaceGui:
    def __init__(self, root: tk.Tk, node: Node):
        self.root = root
        self.node = node
        self.client = node.create_client(PickPlaceToPose, "/pick_place_to_pose")
        self.request_running = False
        self.dragging_marker: Optional[str] = None
        self.latest_detection: Optional[PoseStamped] = None
        self.auto_use_detection = tk.BooleanVar(value=False)

        self.object_x = tk.DoubleVar(value=0.300)
        self.object_y = tk.DoubleVar(value=0.160)
        self.object_z = tk.DoubleVar(value=-0.001)
        self.object_z_is_center = tk.BooleanVar(value=False)

        self.target_x = tk.DoubleVar(value=0.320)
        self.target_y = tk.DoubleVar(value=0.300)
        self.target_z = tk.DoubleVar(value=-0.001)
        self.target_z_is_center = tk.BooleanVar(value=False)

        self.execute_delay = tk.DoubleVar(value=0.0)
        self.publish_solution = tk.BooleanVar(value=False)
        self.grasp_mode = tk.StringVar(value="top_down")
        self.angle_delta = tk.DoubleVar(value=6.283185)
        self.max_solutions = tk.IntVar(value=1)
        self.status = tk.StringVar(value="파란 object / 빨간 target 을 드래그할 수 있습니다.")
        self.detected_status = tk.StringVar(value="camera: waiting")
        self.detection_subscription = node.create_subscription(
            PoseStamped, "/detected_object_pose", self._handle_detection, 10
        )
        self.detection_status_subscription = node.create_subscription(
            String, "/detected_object_status", self._handle_detection_status, 10
        )

        self.root.title("Parametric Arm Pick/Place")
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._build_layout()
        self._bind_redraws()
        self._redraw_canvas()
        self._spin_ros_once()

    def _build_layout(self) -> None:
        main = ttk.Frame(self.root, padding=12)
        main.grid(row=0, column=0, sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(main, width=520, height=360, bg="#f7f7f4", highlightthickness=1)
        self.canvas.grid(row=0, column=0, rowspan=5, sticky="nsew", padx=(0, 12))
        self.canvas.bind("<ButtonPress-1>", self._on_canvas_press)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_canvas_release)
        self.canvas.bind("<Configure>", lambda _event: self._redraw_canvas())

        current = ttk.LabelFrame(main, text="현재 물체 위치")
        current.grid(row=0, column=1, sticky="ew")
        self._add_xyz_fields(current, self.object_x, self.object_y, self.object_z, self.object_z_is_center)

        target = ttk.LabelFrame(main, text="목표 위치")
        target.grid(row=1, column=1, sticky="ew", pady=(8, 0))
        self._add_xyz_fields(target, self.target_x, self.target_y, self.target_z, self.target_z_is_center)

        options = ttk.LabelFrame(main, text="실행 옵션")
        options.grid(row=2, column=1, sticky="ew", pady=(8, 0))
        ttk.Label(options, text="execute delay").grid(row=0, column=0, sticky="w")
        ttk.Entry(options, textvariable=self.execute_delay, width=10).grid(row=0, column=1, sticky="ew")
        ttk.Checkbutton(options, text="preview publish", variable=self.publish_solution).grid(
            row=1, column=0, columnspan=2, sticky="w"
        )
        ttk.Label(options, text="grasp").grid(row=2, column=0, sticky="w")
        ttk.Combobox(
            options,
            textvariable=self.grasp_mode,
            values=("top_down", "front", "custom"),
            width=10,
            state="readonly",
        ).grid(row=2, column=1, sticky="ew")
        ttk.Label(options, text="angle delta").grid(row=3, column=0, sticky="w")
        ttk.Entry(options, textvariable=self.angle_delta, width=10).grid(row=3, column=1, sticky="ew")
        ttk.Label(options, text="max solutions").grid(row=4, column=0, sticky="w")
        ttk.Spinbox(options, from_=1, to=32, textvariable=self.max_solutions, width=8).grid(
            row=4, column=1, sticky="ew"
        )
        options.columnconfigure(1, weight=1)

        buttons = ttk.Frame(main)
        buttons.grid(row=3, column=1, sticky="ew", pady=(10, 0))
        self.plan_button = ttk.Button(buttons, text="Plan only", command=lambda: self._call_service(False))
        self.plan_button.grid(row=0, column=0, sticky="ew")
        self.move_button = ttk.Button(buttons, text="Move object", command=lambda: self._call_service(True))
        self.move_button.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        ttk.Button(buttons, text="현재=목표", command=self._copy_target_to_object).grid(
            row=1, column=0, sticky="ew", pady=(6, 0)
        )
        ttk.Button(buttons, text="샘플 위치", command=self._reset_sample).grid(
            row=1, column=1, sticky="ew", padx=(6, 0), pady=(6, 0)
        )
        ttk.Button(buttons, text="카메라 위치 사용", command=self._copy_detection_to_object).grid(
            row=2, column=0, sticky="ew", pady=(6, 0)
        )
        ttk.Checkbutton(buttons, text="카메라 자동 갱신", variable=self.auto_use_detection).grid(
            row=2, column=1, sticky="w", padx=(6, 0), pady=(6, 0)
        )
        buttons.columnconfigure(0, weight=1)
        buttons.columnconfigure(1, weight=1)

        detection = ttk.Label(main, textvariable=self.detected_status, wraplength=280, justify="left")
        detection.grid(row=4, column=1, sticky="new", pady=(10, 0))
        status = ttk.Label(main, textvariable=self.status, wraplength=280, justify="left")
        status.grid(row=4, column=1, sticky="sew", pady=(10, 0))

        main.columnconfigure(0, weight=1)
        main.rowconfigure(4, weight=1)

    def _spin_ros_once(self) -> None:
        if not self.request_running:
            rclpy.spin_once(self.node, timeout_sec=0.0)
        self.root.after(50, self._spin_ros_once)

    def _add_xyz_fields(
        self,
        parent: ttk.LabelFrame,
        x_var: tk.DoubleVar,
        y_var: tk.DoubleVar,
        z_var: tk.DoubleVar,
        z_center_var: tk.BooleanVar,
    ) -> None:
        for row, (label, var) in enumerate((("x", x_var), ("y", y_var), ("z", z_var))):
            ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w")
            ttk.Entry(parent, textvariable=var, width=11).grid(row=row, column=1, sticky="ew")
        ttk.Checkbutton(parent, text="z는 물체 중심", variable=z_center_var).grid(
            row=3, column=0, columnspan=2, sticky="w"
        )
        parent.columnconfigure(1, weight=1)

    def _bind_redraws(self) -> None:
        for var in (
            self.object_x,
            self.object_y,
            self.target_x,
            self.target_y,
            self.object_z,
            self.target_z,
        ):
            var.trace_add("write", lambda *_: self._redraw_canvas())

    def _world_to_canvas(self, x: float, y: float) -> tuple[float, float]:
        x_min, x_max = 0.0, 0.70
        y_min, y_max = -0.15, 0.45
        width = max(float(self.canvas.winfo_width()), 520.0)
        height = max(float(self.canvas.winfo_height()), 360.0)
        pad = 34.0
        cx = pad + (x - x_min) / (x_max - x_min) * (width - 2.0 * pad)
        cy = height - pad - (y - y_min) / (y_max - y_min) * (height - 2.0 * pad)
        return cx, cy

    def _canvas_to_world(self, cx: float, cy: float) -> tuple[float, float]:
        x_min, x_max = 0.0, 0.70
        y_min, y_max = -0.15, 0.45
        width = max(float(self.canvas.winfo_width()), 520.0)
        height = max(float(self.canvas.winfo_height()), 360.0)
        pad = 34.0
        x = x_min + (cx - pad) / (width - 2.0 * pad) * (x_max - x_min)
        y = y_min + (height - pad - cy) / (height - 2.0 * pad) * (y_max - y_min)
        return max(x_min, min(x_max, x)), max(y_min, min(y_max, y))

    def _nearest_marker(self, cx: float, cy: float) -> Optional[str]:
        try:
            ox, oy = self._world_to_canvas(self.object_x.get(), self.object_y.get())
            tx, ty = self._world_to_canvas(self.target_x.get(), self.target_y.get())
        except tk.TclError:
            return None

        object_distance = (cx - ox) ** 2 + (cy - oy) ** 2
        target_distance = (cx - tx) ** 2 + (cy - ty) ** 2
        threshold = 28.0**2
        if min(object_distance, target_distance) > threshold:
            return None
        return "object" if object_distance <= target_distance else "target"

    def _on_canvas_press(self, event: tk.Event) -> None:
        self.dragging_marker = self._nearest_marker(float(event.x), float(event.y))
        if self.dragging_marker:
            self.canvas.configure(cursor="fleur")

    def _on_canvas_drag(self, event: tk.Event) -> None:
        if not self.dragging_marker:
            return
        x, y = self._canvas_to_world(float(event.x), float(event.y))
        if self.dragging_marker == "object":
            self.object_x.set(round(x, 3))
            self.object_y.set(round(y, 3))
            self.status.set("현재 물체 위치를 드래그로 조정 중입니다.")
        else:
            self.target_x.set(round(x, 3))
            self.target_y.set(round(y, 3))
            self.status.set("목표 위치를 드래그로 조정 중입니다.")

    def _on_canvas_release(self, _event: tk.Event) -> None:
        if self.dragging_marker == "object":
            self.status.set("현재 물체 위치를 드래그로 갱신했습니다.")
        elif self.dragging_marker == "target":
            self.status.set("목표 위치를 드래그로 갱신했습니다.")
        self.dragging_marker = None
        self.canvas.configure(cursor="")

    def _redraw_canvas(self) -> None:
        self.canvas.delete("all")
        width = max(float(self.canvas.winfo_width()), 520.0)
        height = max(float(self.canvas.winfo_height()), 360.0)

        table_a = self._world_to_canvas(-0.10, -0.10)
        table_b = self._world_to_canvas(0.70, 0.60)
        self.canvas.create_rectangle(table_a[0], table_b[1], table_b[0], table_a[1], fill="#e6e2d8", outline="#8f8a7a")
        self.canvas.create_text(14, 14, text="base_link top view (m) - drag object / target", anchor="nw", fill="#31312c")

        bx, by = self._world_to_canvas(0.0, 0.0)
        self.canvas.create_oval(bx - 10, by - 10, bx + 10, by + 10, fill="#31312c", outline="")
        self.canvas.create_text(bx + 14, by, text="base", anchor="w", fill="#31312c")

        try:
            ox, oy = self._world_to_canvas(self.object_x.get(), self.object_y.get())
            tx, ty = self._world_to_canvas(self.target_x.get(), self.target_y.get())
        except tk.TclError:
            return

        self.canvas.create_line(ox, oy, tx, ty, fill="#8e8e8e", dash=(4, 3), width=2)
        self.canvas.create_oval(
            ox - 12, oy - 12, ox + 12, oy + 12, fill="#1f6feb", outline="#0b3d91", width=2
        )
        self.canvas.create_text(ox + 16, oy, text="object", anchor="w", fill="#0b3d91")
        self.canvas.create_line(tx - 14, ty, tx + 14, ty, fill="#b22d2d", width=3)
        self.canvas.create_line(tx, ty - 14, tx, ty + 14, fill="#b22d2d", width=3)
        self.canvas.create_text(tx + 16, ty, text="target", anchor="w", fill="#8e1f1f")

        for x in (0.0, 0.35, 0.70):
            cx, _ = self._world_to_canvas(x, -0.15)
            self.canvas.create_text(cx, height - 12, text=f"x {x:.2f}", fill="#666")
        for y in (-0.10, 0.20, 0.45):
            _, cy = self._world_to_canvas(0.0, y)
            self.canvas.create_text(8, cy, text=f"y {y:.2f}", anchor="w", fill="#666")

    def _copy_target_to_object(self) -> None:
        self.object_x.set(self.target_x.get())
        self.object_y.set(self.target_y.get())
        self.object_z.set(self.target_z.get())
        self.object_z_is_center.set(self.target_z_is_center.get())
        self.status.set("현재 물체 위치를 목표 위치로 수동 갱신했습니다.")

    def _reset_sample(self) -> None:
        self.object_x.set(0.300)
        self.object_y.set(0.160)
        self.object_z.set(-0.001)
        self.object_z_is_center.set(False)
        self.target_x.set(0.320)
        self.target_y.set(0.300)
        self.target_z.set(-0.001)
        self.target_z_is_center.set(False)
        self.status.set("샘플 위치로 되돌렸습니다.")

    def _handle_detection(self, pose: PoseStamped) -> None:
        self.latest_detection = pose
        self.root.after(0, self._update_detection_ui)

    def _handle_detection_status(self, status: String) -> None:
        self.root.after(0, lambda: self.detected_status.set(f"camera: {status.data}"))

    def _update_detection_ui(self) -> None:
        if self.latest_detection is None:
            return
        position = self.latest_detection.pose.position
        self.detected_status.set(
            f"camera: x={position.x:.3f}, y={position.y:.3f}, z={position.z:.3f} ({self.latest_detection.header.frame_id})"
        )
        if self.auto_use_detection.get() and not self.request_running:
            self._copy_detection_to_object(set_status=False)

    def _copy_detection_to_object(self, set_status: bool = True) -> None:
        if self.latest_detection is None:
            self.status.set("아직 카메라 물체 좌표를 받지 못했습니다.")
            return
        position = self.latest_detection.pose.position
        self.object_x.set(round(position.x, 3))
        self.object_y.set(round(position.y, 3))
        self.object_z.set(round(position.z, 3))
        self.object_z_is_center.set(False)
        if set_status:
            self.status.set("카메라가 추정한 물체 위치를 현재 물체 위치로 복사했습니다.")

    def _set_busy(self, busy: bool) -> None:
        self.request_running = busy
        state = "disabled" if busy else "normal"
        self.plan_button.configure(state=state)
        self.move_button.configure(state=state)

    def _call_service(self, execute: bool) -> None:
        if self.request_running:
            return

        try:
            request = self._build_request(execute)
        except (tk.TclError, ValueError) as error:
            self.status.set(f"입력값을 확인해주세요: {error}")
            return

        self._set_busy(True)
        action = "실행" if execute else "플랜"
        self.status.set(f"{action} 요청 중...")
        threading.Thread(target=self._service_worker, args=(request, execute), daemon=True).start()

    def _build_request(self, execute: bool) -> PickPlaceToPose.Request:
        request = PickPlaceToPose.Request()
        request.place_position.x = float(self.target_x.get())
        request.place_position.y = float(self.target_y.get())
        request.place_position.z = float(self.target_z.get())
        request.place_z_is_surface = not bool(self.target_z_is_center.get())
        request.override_object_position = True
        request.object_position.x = float(self.object_x.get())
        request.object_position.y = float(self.object_y.get())
        request.object_position.z = float(self.object_z.get())
        request.object_z_is_surface = not bool(self.object_z_is_center.get())
        request.execute = execute
        request.execute_delay = float(self.execute_delay.get())
        request.publish_solution = bool(self.publish_solution.get())
        request.grasp_mode = self.grasp_mode.get()
        request.angle_delta = float(self.angle_delta.get())
        request.max_solutions = int(self.max_solutions.get())
        return request

    def _service_worker(self, request: PickPlaceToPose.Request, execute: bool) -> None:
        try:
            if not self.client.wait_for_service(timeout_sec=2.0):
                self._finish_request(False, "서비스가 없습니다. service_mode:=true 로 MTC launch를 켜주세요.", execute)
                return
            future = self.client.call_async(request)
            rclpy.spin_until_future_complete(self.node, future, timeout_sec=120.0)
            if not future.done():
                self._finish_request(False, "서비스 응답 시간이 초과되었습니다.", execute)
                return
            response = future.result()
            if response is None:
                self._finish_request(False, "서비스 응답을 받지 못했습니다.", execute)
                return
            self._finish_request(response.success, response.message, execute)
        except Exception as error:
            self._finish_request(False, str(error), execute)

    def _finish_request(self, success: bool, message: str, execute: bool) -> None:
        def apply_result() -> None:
            if success and execute:
                self._copy_target_to_object()
                self.status.set(f"이동 완료. 현재 물체 위치를 갱신했습니다.\n{message}")
            else:
                prefix = "성공" if success else "실패"
                self.status.set(f"{prefix}: {message}")
            self._set_busy(False)

        self.root.after(0, apply_result)

    def close(self) -> None:
        self.root.destroy()


def main(argv: Optional[list[str]] = None) -> int:
    rclpy.init(args=argv)
    node = rclpy.create_node("parametric_arm_pick_place_gui")
    root = tk.Tk()
    gui = PickPlaceGui(root, node)
    try:
        root.mainloop()
    finally:
        node.destroy_node()
        rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
