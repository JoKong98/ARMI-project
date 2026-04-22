#!/usr/bin/env python3
import threading
import time
from typing import Optional

import rclpy
from geometry_msgs.msg import Point
from parametric_arm_interfaces.msg import DetectedObjectArray, GraspCandidateArray
from parametric_arm_interfaces.srv import ControlTask, GoToNamedPose, PickPlaceToPose
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.duration import Duration
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from std_srvs.srv import Trigger

from parametric_arm_control.grasp_candidate_selector import GraspCandidateSelector
from parametric_arm_control.result_publisher import ResultPublisher
from parametric_arm_control.safety_monitor import SafetyMonitor
from parametric_arm_control.snapshot_recorder import SnapshotRecorder
from parametric_arm_control.target_selector import TargetSelector
from parametric_arm_control.task_types import ErrorCode, TaskContext, TaskState, TaskType


class TaskManager(Node):
    def __init__(self):
        super().__init__("control_task_manager")
        self.callback_group = ReentrantCallbackGroup()

        self.service_name = self.declare_parameter("service_name", "/control_task").value
        self.event_topic = self.declare_parameter(
            "event_topic", "/control_task_events"
        ).value
        self.detection_topic = self.declare_parameter(
            "detection_topic", "/recognized_objects"
        ).value
        self.grasp_candidate_topic = self.declare_parameter(
            "grasp_candidate_topic", "/grasp_candidates"
        ).value
        self.pick_place_service = self.declare_parameter(
            "pick_place_service", "/pick_place_to_pose"
        ).value
        self.named_pose_service = self.declare_parameter(
            "named_pose_service", "/go_to_named_pose"
        ).value
        self.stop_service = self.declare_parameter("stop_service", "/stop_motion").value
        self.diagnostics_topic = self.declare_parameter(
            "diagnostics_topic", "/dynamixel_diagnostics"
        ).value
        self.safety_status_topics = list(
            self.declare_parameter(
                "safety_status_topics",
                ["/link_z_guard_status", "/safety_status"],
            ).value
        )
        self.safety_abort_keywords = list(
            self.declare_parameter(
                "safety_abort_keywords",
                ["violation", "collision", "emergency", "abort", "danger", "limit"],
            ).value
        )
        self.auto_stop_on_safety_abort = bool(
            self.declare_parameter("auto_stop_on_safety_abort", True).value
        )

        self.view_pose_name = self.declare_parameter("view_pose_name", "ready").value
        self.view_pose_duration = float(
            self.declare_parameter("view_pose_duration", 5.0).value
        )
        self.home_pose_name = self.declare_parameter("home_pose_name", "ready").value
        self.home_pose_duration = float(
            self.declare_parameter("home_pose_duration", 5.0).value
        )
        self.detection_timeout = float(
            self.declare_parameter("detection_timeout", 3.0).value
        )
        self.min_score = float(self.declare_parameter("min_score", 0.40).value)
        self.fail_on_ambiguous_target = bool(
            self.declare_parameter("fail_on_ambiguous_target", False).value
        )
        self.grasp_mode = self.declare_parameter("grasp_mode", "top_down").value
        self.use_grasp_candidates = bool(
            self.declare_parameter("use_grasp_candidates", True).value
        )
        self.use_exact_grasp_pose = bool(
            self.declare_parameter("use_exact_grasp_pose", True).value
        )
        self.grasp_candidate_timeout = float(
            self.declare_parameter("grasp_candidate_timeout", 0.5).value
        )
        self.min_grasp_quality = float(
            self.declare_parameter("min_grasp_quality", 0.0).value
        )
        self.max_grasp_position_distance = float(
            self.declare_parameter("max_grasp_position_distance", 0.18).value
        )
        self.angle_delta = float(self.declare_parameter("angle_delta", 6.283185).value)
        self.max_solutions = int(self.declare_parameter("max_solutions", 1).value)
        self.publish_solution = bool(
            self.declare_parameter("publish_solution", True).value
        )
        self.execute_delay = float(self.declare_parameter("execute_delay", 0.0).value)
        self.event_log_enabled = bool(
            self.declare_parameter("event_log_enabled", True).value
        )
        self.event_log_dir = self.declare_parameter(
            "event_log_dir", "/home/ascroid/robot_ws/task_logs"
        ).value
        self.snapshot_enabled = bool(
            self.declare_parameter("snapshot_enabled", True).value
        )
        self.snapshot_image_topic = self.declare_parameter(
            "snapshot_image_topic", "/recognized_objects/annotated_image"
        ).value
        self.snapshot_dir = self.declare_parameter(
            "snapshot_dir", "/home/ascroid/robot_ws/task_logs/snapshots"
        ).value
        self.default_delivery_position = self._point_from_params(
            "default_delivery", 0.32, 0.30, -0.001
        )

        self.latest_detections: Optional[DetectedObjectArray] = None
        self.latest_detection_time = None
        self.detections_condition = threading.Condition()
        self.latest_grasp_candidates: Optional[GraspCandidateArray] = None
        self.latest_grasp_candidate_time = None
        self.grasp_candidates_condition = threading.Condition()
        self.active_task_lock = threading.Lock()

        self.selector = TargetSelector(min_score=self.min_score)
        self.grasp_selector = GraspCandidateSelector(
            min_quality=self.min_grasp_quality,
            max_position_distance=self.max_grasp_position_distance,
        )
        self.result_publisher = ResultPublisher(
            self,
            self.event_topic,
            log_enabled=self.event_log_enabled,
            log_dir=self.event_log_dir,
        )
        self.snapshot_recorder = SnapshotRecorder(
            self,
            image_topic=self.snapshot_image_topic,
            snapshot_dir=self.snapshot_dir,
            enabled=self.snapshot_enabled,
        )

        self.pick_place_client = self.create_client(
            PickPlaceToPose, self.pick_place_service, callback_group=self.callback_group
        )
        self.named_pose_client = self.create_client(
            GoToNamedPose, self.named_pose_service, callback_group=self.callback_group
        )
        self.stop_client = self.create_client(
            Trigger, self.stop_service, callback_group=self.callback_group
        )
        self.safety_monitor = SafetyMonitor(
            self,
            diagnostics_topic=self.diagnostics_topic,
            safety_status_topics=self.safety_status_topics,
            stop_service=self.stop_service,
            abort_keywords=self.safety_abort_keywords,
            auto_stop_on_abort=self.auto_stop_on_safety_abort,
        )

        self.create_subscription(
            DetectedObjectArray,
            self.detection_topic,
            self._handle_detections,
            10,
            callback_group=self.callback_group,
        )
        self.create_subscription(
            GraspCandidateArray,
            self.grasp_candidate_topic,
            self._handle_grasp_candidates,
            10,
            callback_group=self.callback_group,
        )
        self.create_service(
            ControlTask,
            self.service_name,
            self._handle_task,
            callback_group=self.callback_group,
        )

        self.get_logger().info(
            f"Task Manager ready on {self.service_name}; events={self.event_topic}, "
            f"detections={self.detection_topic}, grasps={self.grasp_candidate_topic}"
        )

    def _handle_task(self, request: ControlTask.Request, response: ControlTask.Response):
        try:
            context = TaskContext.from_request(request)
        except ValueError as error:
            return self._fill_response(
                response,
                None,
                success=False,
                result="FAIL",
                status=TaskState.FAILED,
                error_code=ErrorCode.UNSUPPORTED_TASK,
                message=f"Unsupported task_type: {request.task_type}. {error}",
            )

        if not self.active_task_lock.acquire(blocking=False):
            return self._fill_response(
                response,
                context,
                success=False,
                result="FAIL",
                status=TaskState.FAILED,
                error_code=ErrorCode.ROBOT_NOT_READY,
                message="Another task is already running.",
            )

        try:
            self.safety_monitor.begin_task()
            self.result_publisher.publish(
                context, TaskState.RECEIVED, "request_received", 0.0, "Task received."
            )
            task_result = self._run_task(context)
            snapshot_path = self.snapshot_recorder.save_snapshot(context, task_result.status)
            context.snapshot_path = snapshot_path
            task_result.snapshot_path = snapshot_path
            self.result_publisher.publish_result(context, task_result)
            return self._fill_response(
                response,
                context,
                success=task_result.success,
                result=task_result.result,
                status=task_result.status,
                error_code=task_result.error_code,
                message=task_result.message,
                selected_label=task_result.selected_label,
                selected_score=task_result.selected_score,
                selected_position=task_result.selected_position,
                snapshot_path=task_result.snapshot_path,
                retry_count=task_result.retry_count,
                execution_time_ms=task_result.execution_time_ms,
            )
        finally:
            self.active_task_lock.release()

    def _run_task(self, context: TaskContext):
        validation_error = self._validate_context(context)
        if validation_error:
            self.result_publisher.publish(
                context,
                TaskState.FAILED,
                "validation_failed",
                100.0,
                validation_error[1],
                validation_error[0],
            )
            return context.make_result(False, validation_error[1], validation_error[0])

        self.result_publisher.publish(
            context, TaskState.VALIDATED, "validated", 5.0, "Task request validated."
        )

        if context.task_type == TaskType.EMERGENCY_STOP:
            return self._run_emergency_stop(context)
        if context.task_type == TaskType.RETURN_HOME:
            return self._run_return_home(context)
        return self._run_pick_and_deliver(context)

    def _run_pick_and_deliver(self, context: TaskContext):
        if context.target_item == "":
            message = "PICK_AND_DELIVER needs target_item."
            return context.make_result(False, message, ErrorCode.INVALID_REQUEST)

        delivery_position = self._resolve_delivery_position(context)
        last_message = ""
        last_error_code = ErrorCode.TARGET_NOT_FOUND
        for attempt in range(context.max_retries + 1):
            context.retry_count = attempt
            failure = self._blocking_failure(context, "precheck")
            if failure is not None:
                return failure
            if attempt > 0:
                self.result_publisher.publish(
                    context,
                    TaskState.DETECTING,
                    "retry",
                    min(20.0 + attempt * 5.0, 35.0),
                    f"Retrying task attempt {attempt + 1}/{context.max_retries + 1}.",
                )

            if self.view_pose_name:
                self.result_publisher.publish(
                    context,
                    TaskState.MOVING_TO_VIEW,
                    "move_to_view_pose",
                    15.0,
                    f"Moving to view pose '{self.view_pose_name}'.",
                )
                view_response = self._move_named_pose(self.view_pose_name, self.view_pose_duration)
                failure = self._blocking_failure(context, "move_to_view_pose")
                if failure is not None:
                    return failure
                if view_response is None or not view_response.success:
                    last_message = (
                        view_response.message
                        if view_response is not None
                        else f"Service is not available: {self.named_pose_service}"
                    )
                    last_error_code = (
                        ErrorCode.MOTION_FAILED
                        if view_response is not None
                        else ErrorCode.SERVICE_UNAVAILABLE
                    )
                    continue

            self.result_publisher.publish(
                context,
                TaskState.DETECTING,
                "detect_target",
                30.0,
                f"Waiting for YOLO/depth detections for '{context.target_item}'.",
            )
            request_time = self.get_clock().now()
            detections = self._wait_for_fresh_detections(
                request_time,
                min(self.detection_timeout, max(0.1, context.deadline() - time.monotonic())),
                context,
            )
            failure = self._blocking_failure(context, "detect_target")
            if failure is not None:
                return failure
            if detections is None:
                last_message = f"No fresh detections received within {self.detection_timeout:.1f}s."
                last_error_code = ErrorCode.DETECTION_TIMEOUT
                continue

            selection = self.selector.select(detections, context.target_item, self.min_score)
            if selection.selected is None:
                last_message = selection.reason
                last_error_code = ErrorCode.TARGET_NOT_FOUND
                continue
            if selection.ambiguous and self.fail_on_ambiguous_target:
                context.selected_target = selection.selected
                context.alternative_targets = selection.alternatives
                self.result_publisher.publish(
                    context,
                    TaskState.PENDING,
                    "target_ambiguous",
                    45.0,
                    selection.reason,
                    ErrorCode.TARGET_AMBIGUOUS,
                )
                return context.make_result(False, selection.reason, ErrorCode.TARGET_AMBIGUOUS, TaskState.PENDING)

            context.selected_target = selection.selected
            context.alternative_targets = selection.alternatives
            self.result_publisher.publish(
                context,
                TaskState.TARGET_SELECTED,
                "target_selected",
                45.0,
                selection.reason,
            )

            grasp_result = self._select_grasp_candidate(context, request_time)
            if grasp_result.selected is not None:
                self.result_publisher.publish(
                    context,
                    TaskState.TARGET_SELECTED,
                    "grasp_candidate_selected",
                    52.0,
                    grasp_result.reason,
                )
            elif self.use_grasp_candidates:
                self.result_publisher.publish(
                    context,
                    TaskState.TARGET_SELECTED,
                    "grasp_candidate_fallback",
                    52.0,
                    f"{grasp_result.reason} Falling back to grasp_mode={self.grasp_mode}.",
                )

            self.result_publisher.publish(
                context,
                TaskState.PLANNING,
                "plan_pick_place",
                60.0,
                "Generating pick/place motion plan.",
            )
            self.result_publisher.publish(
                context,
                TaskState.EXECUTING if context.execute else TaskState.PLANNING,
                "execute_pick_place" if context.execute else "plan_only_pick_place",
                75.0,
                "Sending selected target to pick/place planner.",
            )
            pick_response, pick_error_code, pick_error_message = self._call_pick_place(
                context,
                delivery_position,
                grasp_result.selected,
                timeout_sec=max(5.0, context.deadline() - time.monotonic()),
            )
            failure = self._blocking_failure(context, "execute_pick_place")
            if failure is not None:
                return failure
            if pick_response is not None and pick_response.success:
                self.result_publisher.publish(
                    context,
                    TaskState.COMPLETED,
                    "completed",
                    100.0,
                    pick_response.message or "Task completed.",
                )
                return context.make_result(True, pick_response.message or "Task completed.")
            if pick_response is not None:
                last_message = pick_response.message or "Pick/place planner failed."
                last_error_code = ErrorCode.MOTION_FAILED
            else:
                last_message = pick_error_message
                last_error_code = pick_error_code

        message = last_message or "No target could be selected for pick/deliver."
        self.result_publisher.publish(
            context, TaskState.FAILED, "failed", 100.0, message, last_error_code
        )
        return context.make_result(False, message, last_error_code)

    def _run_return_home(self, context: TaskContext):
        self.result_publisher.publish(
            context,
            TaskState.EXECUTING,
            "return_home",
            50.0,
            f"Moving to home pose '{self.home_pose_name}'.",
        )
        failure = self._blocking_failure(context, "return_home")
        if failure is not None:
            return failure
        home_response = self._move_named_pose(self.home_pose_name, self.home_pose_duration)
        failure = self._blocking_failure(context, "return_home")
        if failure is not None:
            return failure
        if home_response is None:
            message = f"Service is not available: {self.named_pose_service}"
            self.result_publisher.publish(
                context, TaskState.FAILED, "return_home_failed", 100.0, message, ErrorCode.SERVICE_UNAVAILABLE
            )
            return context.make_result(False, message, ErrorCode.SERVICE_UNAVAILABLE)
        if not home_response.success:
            self.result_publisher.publish(
                context,
                TaskState.FAILED,
                "return_home_failed",
                100.0,
                home_response.message,
                ErrorCode.MOTION_FAILED,
            )
            return context.make_result(False, home_response.message, ErrorCode.MOTION_FAILED)
        self.result_publisher.publish(
            context, TaskState.COMPLETED, "completed", 100.0, home_response.message
        )
        return context.make_result(True, home_response.message or "Returned home.")

    def _run_emergency_stop(self, context: TaskContext):
        self.result_publisher.publish(
            context,
            TaskState.CANCELED,
            "emergency_stop",
            50.0,
            "Requesting motion stop.",
        )
        if not self.stop_client.wait_for_service(timeout_sec=1.0):
            message = f"Service is not available: {self.stop_service}"
            return context.make_result(False, message, ErrorCode.SERVICE_UNAVAILABLE, TaskState.FAILED)
        stop_response = self._call_service(self.stop_client, Trigger.Request(), 2.0, None)
        if stop_response is None or not stop_response.success:
            message = stop_response.message if stop_response is not None else "Stop request timed out."
            return context.make_result(False, message, ErrorCode.SAFETY_ABORT, TaskState.FAILED)
        self.result_publisher.publish(
            context, TaskState.CANCELED, "emergency_stop_sent", 100.0, stop_response.message
        )
        return context.make_result(True, stop_response.message, ErrorCode.NONE, TaskState.CANCELED)

    def _validate_context(self, context: TaskContext):
        if context.task_type == TaskType.PICK_AND_DELIVER:
            if not context.target_item:
                return ErrorCode.INVALID_REQUEST, "targetItem is required."
            if not context.delivery_zone and self._is_zero_point(context.delivery_position):
                context.delivery_position = self._copy_point(self.default_delivery_position)
                context.delivery_z_is_surface = True
        return None

    def _resolve_delivery_position(self, context: TaskContext) -> Point:
        if not self._is_zero_point(context.delivery_position):
            return context.delivery_position
        return self._delivery_zone_position(context.delivery_zone)

    def _delivery_zone_position(self, zone: str) -> Point:
        normalized = zone.strip().casefold()
        presets = {
            "patient_hand_zone": self._make_point(0.32, 0.30, -0.001),
            "bed_left_side": self._make_point(0.30, 0.38, -0.001),
            "bed_right_side": self._make_point(0.30, -0.38, -0.001),
            "tray_zone": self._make_point(0.35, 0.00, -0.001),
        }
        return self._copy_point(presets.get(normalized, self.default_delivery_position))

    def _move_named_pose(self, name: str, duration: float):
        if not self.named_pose_client.wait_for_service(timeout_sec=2.0):
            return None
        request = GoToNamedPose.Request()
        request.name = name
        request.duration = duration
        request.wait = True
        return self._call_service(self.named_pose_client, request, duration + 10.0, None)

    def _call_pick_place(
        self,
        context: TaskContext,
        delivery_position: Point,
        grasp_candidate,
        timeout_sec: float,
    ):
        if context.selected_target is None:
            return None, ErrorCode.TARGET_NOT_FOUND, "No selected target is available."
        if not self.pick_place_client.wait_for_service(timeout_sec=2.0):
            return (
                None,
                ErrorCode.SERVICE_UNAVAILABLE,
                f"Service is not available: {self.pick_place_service}",
            )
        request = PickPlaceToPose.Request()
        request.place_position = delivery_position
        request.place_z_is_surface = context.delivery_z_is_surface
        request.override_object_position = True
        request.object_position = context.selected_target.pose.pose.position
        request.object_z_is_surface = False
        request.execute = context.execute
        request.execute_delay = self.execute_delay
        request.publish_solution = self.publish_solution
        request.grasp_mode = self.grasp_selector.to_mtc_grasp_mode(
            grasp_candidate, self.grasp_mode
        )
        if self.use_exact_grasp_pose and grasp_candidate is not None:
            request.override_grasp_pose = True
            request.grasp_pose = grasp_candidate.grasp_pose
            request.pre_grasp_pose = grasp_candidate.pre_grasp_pose
        request.angle_delta = self.angle_delta
        request.max_solutions = self.max_solutions
        response = self._call_service(self.pick_place_client, request, timeout_sec, context)
        if response is None:
            return (
                None,
                ErrorCode.CONTROL_TIMEOUT,
                f"Timed out waiting for {self.pick_place_service}.",
            )
        return response, ErrorCode.NONE, ""

    def _select_grasp_candidate(self, context: TaskContext, request_time):
        if not self.use_grasp_candidates:
            return self.grasp_selector.select(None, context.target_item, context.selected_target)
        candidates = self._wait_for_fresh_grasp_candidates(
            request_time,
            min(
                self.grasp_candidate_timeout,
                max(0.05, context.deadline() - time.monotonic()),
            ),
            context,
        )
        return self.grasp_selector.select(
            candidates,
            context.target_item,
            context.selected_target,
        )

    def _wait_for_fresh_detections(
        self, request_time, timeout_sec: float, context: Optional[TaskContext] = None
    ) -> Optional[DetectedObjectArray]:
        deadline = self.get_clock().now() + Duration(seconds=timeout_sec)
        with self.detections_condition:
            while rclpy.ok():
                if context is not None and self._blocking_failure(context, "detect_target") is not None:
                    return None
                if (
                    self.latest_detections is not None
                    and self.latest_detection_time is not None
                    and self.latest_detection_time >= request_time
                ):
                    return self.latest_detections
                remaining = (deadline - self.get_clock().now()).nanoseconds / 1e9
                if remaining <= 0.0:
                    return None
                self.detections_condition.wait(timeout=min(remaining, 0.1))
        return None

    def _wait_for_fresh_grasp_candidates(
        self, request_time, timeout_sec: float, context: Optional[TaskContext] = None
    ) -> Optional[GraspCandidateArray]:
        deadline = self.get_clock().now() + Duration(seconds=timeout_sec)
        with self.grasp_candidates_condition:
            while rclpy.ok():
                if context is not None and self._blocking_failure(context, "select_grasp") is not None:
                    return None
                if (
                    self.latest_grasp_candidates is not None
                    and self.latest_grasp_candidate_time is not None
                    and self.latest_grasp_candidate_time >= request_time
                ):
                    return self.latest_grasp_candidates
                remaining = (deadline - self.get_clock().now()).nanoseconds / 1e9
                if remaining <= 0.0:
                    return None
                self.grasp_candidates_condition.wait(timeout=min(remaining, 0.05))
        return None

    def _handle_detections(self, detections: DetectedObjectArray) -> None:
        with self.detections_condition:
            self.latest_detections = detections
            self.latest_detection_time = self.get_clock().now()
            self.detections_condition.notify_all()

    def _handle_grasp_candidates(self, candidates: GraspCandidateArray) -> None:
        with self.grasp_candidates_condition:
            self.latest_grasp_candidates = candidates
            self.latest_grasp_candidate_time = self.get_clock().now()
            self.grasp_candidates_condition.notify_all()

    def _blocking_failure(self, context: TaskContext, step: str):
        safety_message = self.safety_monitor.abort_message()
        if safety_message:
            self.safety_monitor.request_stop()
            message = f"Safety abort: {safety_message}"
            self.result_publisher.publish(
                context,
                TaskState.SAFETY_STOP,
                step,
                100.0,
                message,
                ErrorCode.SAFETY_ABORT,
            )
            return context.make_result(False, message, ErrorCode.SAFETY_ABORT, TaskState.SAFETY_STOP)

        hardware_message = self.safety_monitor.hardware_error()
        if hardware_message:
            message = f"Hardware error reported: {hardware_message}"
            self.result_publisher.publish(
                context,
                TaskState.HW_ERROR,
                "hardware_error",
                100.0,
                message,
                ErrorCode.HARDWARE_ERROR,
            )
            return context.make_result(False, message, ErrorCode.HARDWARE_ERROR, TaskState.HW_ERROR)

        if context.timed_out():
            message = "Task timed out before completion."
            self.result_publisher.publish(
                context,
                TaskState.FAILED,
                "timeout",
                100.0,
                message,
                ErrorCode.CONTROL_TIMEOUT,
            )
            return context.make_result(False, message, ErrorCode.CONTROL_TIMEOUT)

        return None

    def _call_service(
        self,
        client,
        request,
        timeout_sec: float,
        context: Optional[TaskContext] = None,
    ):
        done = threading.Event()
        future = client.call_async(request)
        future.add_done_callback(lambda _future: done.set())

        deadline = time.monotonic() + max(0.1, timeout_sec)
        while time.monotonic() < deadline:
            if done.wait(timeout=0.05):
                break
            if context is not None and self._blocking_failure(context, "service_call") is not None:
                return None
        if not done.is_set():
            return None
        try:
            return future.result()
        except Exception:
            return None

    def _point_from_params(self, prefix: str, x: float, y: float, z: float) -> Point:
        return self._make_point(
            float(self.declare_parameter(f"{prefix}_x", x).value),
            float(self.declare_parameter(f"{prefix}_y", y).value),
            float(self.declare_parameter(f"{prefix}_z", z).value),
        )

    @staticmethod
    def _fill_response(
        response,
        context: Optional[TaskContext],
        success: bool,
        result: str,
        status: TaskState,
        error_code: ErrorCode,
        message: str,
        selected_label: str = "",
        selected_score: float = 0.0,
        selected_position: Optional[Point] = None,
        snapshot_path: str = "",
        retry_count: int = 0,
        execution_time_ms: int = 0,
    ):
        response.success = bool(success)
        response.result = result
        response.task_status = status.value
        response.error_code = error_code.value
        response.message = message
        response.selected_label = selected_label
        response.selected_score = float(selected_score)
        response.selected_position = selected_position if selected_position is not None else Point()
        response.snapshot_path = snapshot_path
        response.retry_count = int(retry_count if context is None else context.retry_count)
        response.execution_time_ms = int(
            execution_time_ms if context is None else context.elapsed_ms()
        )
        return response

    @staticmethod
    def _make_point(x: float, y: float, z: float) -> Point:
        point = Point()
        point.x = float(x)
        point.y = float(y)
        point.z = float(z)
        return point

    @staticmethod
    def _copy_point(point: Point) -> Point:
        copied = Point()
        copied.x = point.x
        copied.y = point.y
        copied.z = point.z
        return copied

    @staticmethod
    def _is_zero_point(point: Point) -> bool:
        return abs(point.x) < 1e-9 and abs(point.y) < 1e-9 and abs(point.z) < 1e-9


def main(args: Optional[list[str]] = None) -> int:
    rclpy.init(args=args)
    node = TaskManager()
    executor = MultiThreadedExecutor(num_threads=6)
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        executor.remove_node(node)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
