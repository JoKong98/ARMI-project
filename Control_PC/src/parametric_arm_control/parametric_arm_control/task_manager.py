#!/usr/bin/env python3
from dataclasses import dataclass
import threading
import time
from typing import Optional

import rclpy
from geometry_msgs.msg import Point, Vector3
from parametric_arm_interfaces.msg import (
    DetectedObject,
    DetectedObjectArray,
    GraspCandidateArray,
)
from parametric_arm_interfaces.srv import ControlTask, GoToNamedPose, PickPlaceToPose
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
from rcl_interfaces.srv import SetParameters
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.duration import Duration
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from std_srvs.srv import SetBool, Trigger

from parametric_arm_control.grasp_dataset_logger import GraspDatasetLogger
from parametric_arm_control.grasp_candidate_selector import GraspCandidateSelector
from parametric_arm_control.object_memory_store import ObjectMemoryStore
from parametric_arm_control.result_publisher import ResultPublisher
from parametric_arm_control.safety_monitor import SafetyMonitor
from parametric_arm_control.snapshot_recorder import SnapshotRecorder
from parametric_arm_control.target_selector import TargetSelector
from parametric_arm_control.task_types import (
    ErrorCode,
    TaskContext,
    TaskState,
    TaskStep,
    TaskType,
)


@dataclass
class GraspAttempt:
    grasp_mode: str
    grasp_candidate: object | None
    use_exact_grasp_pose: bool
    description: str
    angle_delta: Optional[float] = None
    max_solutions: Optional[int] = None
    object_shape: str = ""
    object_size: Optional[Vector3] = None
    object_yaw: Optional[float] = None


@dataclass(frozen=True)
class RetryStrategy:
    retryable: bool
    category: str
    reason: str
    next_action: str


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
        self.manage_yolo_detection = bool(
            self.declare_parameter("manage_yolo_detection", True).value
        )
        self.yolo_detection_enable_service = self.declare_parameter(
            "yolo_detection_enable_service", "/yolo_detection/set_enabled"
        ).value
        self.manage_yolo_target_labels = bool(
            self.declare_parameter("manage_yolo_target_labels", True).value
        )
        self.yolo_target_parameter_service = self.declare_parameter(
            "yolo_target_parameter_service", "/yolo_depth_detector/set_parameters"
        ).value
        self.pick_place_service = self.declare_parameter(
            "pick_place_service", "/pick_place_to_pose"
        ).value
        self.pick_place_timeout_sec = float(
            self.declare_parameter("pick_place_timeout_sec", 120.0).value
        )
        self.named_pose_service = self.declare_parameter(
            "named_pose_service", "/go_to_named_pose"
        ).value
        self.stop_service = self.declare_parameter("stop_service", "/stop_motion").value
        self.estop_service = self.declare_parameter(
            "estop_service", "/arduino_estop"
        ).value
        self.recover_service = self.declare_parameter(
            "recover_service", "/arduino_recover"
        ).value
        self.clear_estop_service = self.declare_parameter(
            "clear_estop_service", "/arduino_clear_estop"
        ).value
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

        self.view_pose_name = self.declare_parameter("view_pose_name", "front").value
        self.view_pose_duration = float(
            self.declare_parameter("view_pose_duration", 8.0).value
        )
        self.retry_stop_settle_sec = max(
            0.0, float(self.declare_parameter("retry_stop_settle_sec", 1.0).value)
        )
        self.enable_active_perception = bool(
            self.declare_parameter("enable_active_perception", True).value
        )
        self.active_view_pose_names = str(
            self.declare_parameter(
                "active_view_pose_names",
                "front,top,left-to-right,right-to-left",
            ).value
        )
        self.active_view_pose_duration = float(
            self.declare_parameter("active_view_pose_duration", 8.0).value
        )
        self.active_view_detection_timeout = float(
            self.declare_parameter("active_view_detection_timeout", 3.0).value
        )
        self.active_view_fail_on_motion_error = bool(
            self.declare_parameter("active_view_fail_on_motion_error", False).value
        )
        self.active_view_rotate_on_retry = bool(
            self.declare_parameter("active_view_rotate_on_retry", False).value
        )
        self.top_down_refine_with_top_view = bool(
            self.declare_parameter("top_down_refine_with_top_view", True).value
        )
        self.top_down_refine_view_pose_name = self.declare_parameter(
            "top_down_refine_view_pose_name", "top"
        ).value
        self.top_down_refine_min_xy_distance = float(
            self.declare_parameter("top_down_refine_min_xy_distance", 0.08).value
        )
        self.top_down_refine_max_xy_distance = float(
            self.declare_parameter("top_down_refine_max_xy_distance", 0.75).value
        )
        self.return_object_view_pose_name = self.declare_parameter(
            "return_object_view_pose_name", "return_object_view"
        ).value
        self.home_pose_name = self.declare_parameter("home_pose_name", "home").value
        self.home_pose_duration = float(
            self.declare_parameter("home_pose_duration", 8.0).value
        )
        self.return_home_after_failure = bool(
            self.declare_parameter("return_home_after_failure", True).value
        )
        self.return_home_before_pick_retry = bool(
            self.declare_parameter("return_home_before_pick_retry", True).value
        )
        self.detection_timeout = float(
            self.declare_parameter("detection_timeout", 3.0).value
        )
        self.min_score = float(self.declare_parameter("min_score", 0.40).value)
        self.fail_on_ambiguous_target = bool(
            self.declare_parameter("fail_on_ambiguous_target", False).value
        )
        self.retry_on_perception_errors = bool(
            self.declare_parameter("retry_on_perception_errors", False).value
        )
        self.retry_on_grasp_errors = bool(
            self.declare_parameter("retry_on_grasp_errors", True).value
        )
        self.retry_on_planning_errors = bool(
            self.declare_parameter("retry_on_planning_errors", True).value
        )
        self.retry_on_infrastructure_errors = bool(
            self.declare_parameter("retry_on_infrastructure_errors", True).value
        )
        self.min_detection_hits = max(
            1, int(self.declare_parameter("min_detection_hits", 1).value)
        )
        self.detection_settle_time = max(
            0.0, float(self.declare_parameter("detection_settle_time", 0.8).value)
        )
        self.grasp_mode = self.declare_parameter("grasp_mode", "top_down").value
        self.use_grasp_candidates = bool(
            self.declare_parameter("use_grasp_candidates", True).value
        )
        self.use_exact_grasp_pose = bool(
            self.declare_parameter("use_exact_grasp_pose", True).value
        )
        self.enable_grasp_fallback = bool(
            self.declare_parameter("enable_grasp_fallback", True).value
        )
        self.fallback_grasp_modes = str(
            self.declare_parameter("fallback_grasp_modes", "top_down").value
        )
        self.fallback_to_sampled_grasps = bool(
            self.declare_parameter("fallback_to_sampled_grasps", True).value
        )
        self.max_grasp_attempts = max(
            1, int(self.declare_parameter("max_grasp_attempts", 3).value)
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
        self.object_box_labels = str(
            self.declare_parameter(
                "object_box_labels",
                "cell_phone|cell phone|phone|mobile phone|remote_control|remote|"
                "remote control|tissue|comb|book|orange|oranges",
            ).value
        )
        self.object_cylinder_labels = str(
            self.declare_parameter(
                "object_cylinder_labels",
                "cup|bottles|bottle|water bottle|drinks|mug|can",
            ).value
        )
        self.object_collision_padding = max(
            0.0, float(self.declare_parameter("object_collision_padding", 0.006).value)
        )
        self.object_box_aspect_ratio_threshold = max(
            1.0,
            float(self.declare_parameter("object_box_aspect_ratio_threshold", 1.35).value),
        )
        self.min_collision_object_size = max(
            0.001,
            float(self.declare_parameter("min_collision_object_size", 0.010).value),
        )
        self.max_collision_object_size = max(
            self.min_collision_object_size,
            float(self.declare_parameter("max_collision_object_size", 0.220).value),
        )
        self.label_grasp_preferences = str(
            self.declare_parameter(
                "label_grasp_preferences",
                "cell_phone|cell phone|phone|mobile phone|remote_control|remote|"
                "remote control|tissue|comb|book|orange|oranges:top_down,front,side;"
                "cup|bottles|bottle|water bottle|drinks|mug|can:front,side,top_down",
            ).value
        )
        self.angle_delta = float(self.declare_parameter("angle_delta", 6.283185).value)
        self.top_down_angle_delta = float(
            self.declare_parameter("top_down_angle_delta", 0.523599).value
        )
        self.top_down_fine_angle_delta = float(
            self.declare_parameter("top_down_fine_angle_delta", 0.261799).value
        )
        self.top_down_use_sampled_yaw = bool(
            self.declare_parameter("top_down_use_sampled_yaw", True).value
        )
        self.max_solutions = int(self.declare_parameter("max_solutions", 1).value)
        self.top_down_max_solutions = int(
            self.declare_parameter("top_down_max_solutions", 4).value
        )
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
        self.grasp_dataset_log_enabled = bool(
            self.declare_parameter("grasp_dataset_log_enabled", True).value
        )
        self.grasp_dataset_dir = self.declare_parameter(
            "grasp_dataset_dir", "/home/ascroid/robot_ws/task_logs/grasp_dataset"
        ).value
        self.object_memory_path = self.declare_parameter(
            "object_memory_path", "/home/ascroid/robot_ws/task_logs/object_memory.json"
        ).value
        self.local_obstacle_snapshot_enabled = bool(
            self.declare_parameter("local_obstacle_snapshot_enabled", False).value
        )
        self.local_obstacle_snapshot_service = self.declare_parameter(
            "local_obstacle_snapshot_service", "/snapshot_local_obstacles"
        ).value
        self.local_obstacle_clear_service = self.declare_parameter(
            "local_obstacle_clear_service", "/clear_local_obstacles"
        ).value
        self.local_obstacle_snapshot_timeout_sec = max(
            0.1,
            float(self.declare_parameter("local_obstacle_snapshot_timeout_sec", 1.5).value),
        )
        self.local_obstacle_clear_after_task = bool(
            self.declare_parameter("local_obstacle_clear_after_task", True).value
        )
        self.local_obstacle_fail_on_error = bool(
            self.declare_parameter("local_obstacle_fail_on_error", False).value
        )
        self.default_delivery_position = self._point_from_params(
            "default_delivery", 0.32, 0.30, 0.035
        )
        self.pick_object_offset = self._point_from_params(
            "pick_object_offset", 0.0, 0.0, 0.0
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
            label_grasp_preferences=self.label_grasp_preferences,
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
        self.grasp_dataset_logger = GraspDatasetLogger(
            self,
            enabled=self.grasp_dataset_log_enabled,
            dataset_dir=self.grasp_dataset_dir,
        )
        self.object_memory_store = ObjectMemoryStore(self.object_memory_path)

        self.pick_place_client = self.create_client(
            PickPlaceToPose, self.pick_place_service, callback_group=self.callback_group
        )
        self.named_pose_client = self.create_client(
            GoToNamedPose, self.named_pose_service, callback_group=self.callback_group
        )
        self.stop_client = self.create_client(
            Trigger, self.stop_service, callback_group=self.callback_group
        )
        self.estop_client = self.create_client(
            Trigger, self.estop_service, callback_group=self.callback_group
        )
        self.recover_client = self.create_client(
            Trigger, self.recover_service, callback_group=self.callback_group
        )
        self.clear_estop_client = self.create_client(
            Trigger, self.clear_estop_service, callback_group=self.callback_group
        )
        self.yolo_detection_enable_client = self.create_client(
            SetBool,
            self.yolo_detection_enable_service,
            callback_group=self.callback_group,
        )
        self.yolo_target_parameter_client = self.create_client(
            SetParameters,
            self.yolo_target_parameter_service,
            callback_group=self.callback_group,
        )
        self.local_obstacle_snapshot_client = self.create_client(
            Trigger,
            self.local_obstacle_snapshot_service,
            callback_group=self.callback_group,
        )
        self.local_obstacle_clear_client = self.create_client(
            Trigger,
            self.local_obstacle_clear_service,
            callback_group=self.callback_group,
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

    def _publish_event(
        self,
        context: TaskContext,
        state: TaskState,
        step: TaskStep | str,
        progress: float,
        message: str,
        error_code: ErrorCode = ErrorCode.NONE,
    ) -> None:
        step_name = step.value if isinstance(step, TaskStep) else step
        self.result_publisher.publish(
            context, state, step_name, progress, message, error_code
        )

    @staticmethod
    def _step_name(step: TaskStep | str) -> str:
        return step.value if isinstance(step, TaskStep) else step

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
            self._publish_event(
                context, TaskState.RECEIVED, TaskStep.REQUEST_RECEIVED, 0.0, "Task received."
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
                selected_grasp_type=task_result.selected_grasp_type,
                selected_grasp_quality=task_result.selected_grasp_quality,
                selected_grasp_source=task_result.selected_grasp_source,
                plan_mode=task_result.plan_mode,
            )
        finally:
            self.active_task_lock.release()

    def _run_task(self, context: TaskContext):
        validation_error = self._validate_context(context)
        if validation_error:
            self._publish_event(
                context,
                TaskState.FAILED,
                TaskStep.VALIDATION_FAILED,
                100.0,
                validation_error[1],
                validation_error[0],
            )
            return context.make_result(False, validation_error[1], validation_error[0])

        self._publish_event(
            context, TaskState.VALIDATED, TaskStep.VALIDATED, 5.0, "Task request validated."
        )

        if context.task_type == TaskType.EMERGENCY_STOP:
            return self._run_emergency_stop(context)
        if context.task_type == TaskType.RECOVER_FROM_ESTOP:
            return self._run_recover_from_estop(context)
        if context.task_type == TaskType.RETURN_HOME:
            return self._run_return_home(context)
        if context.task_type == TaskType.RETURN_OBJECT_TO_ORIGIN:
            result = self._run_return_object_to_origin(context)
            return self._return_home_after_pick_failure(context, result)
        result = self._run_pick_and_deliver(context)
        return self._return_home_after_pick_failure(context, result)

    def _run_return_object_to_origin(self, context: TaskContext):
        origin_record = self.object_memory_store.lookup_origin(
            self._object_memory_lookup_keys(context.target_item)
        )
        origin_point = ObjectMemoryStore.point_from_record(origin_record or {})
        if origin_record is None or origin_point is None:
            message = (
                f"No remembered origin pose is available for target_item='{context.target_item}'."
            )
            return context.make_result(False, message, ErrorCode.INVALID_REQUEST)

        context.delivery_position = origin_point
        context.delivery_zone = "object_origin"
        context.delivery_z_is_surface = False

        self._publish_event(
            context,
            TaskState.VALIDATED,
            TaskStep.LOOKUP_OBJECT_ORIGIN,
            10.0,
            "Loaded remembered origin pose "
            f"({origin_point.x:.3f}, {origin_point.y:.3f}, {origin_point.z:.3f}) "
            f"from {self.object_memory_path}.",
        )

        result = self._run_pick_and_deliver(context)
        if result.success:
            try:
                self.object_memory_store.mark_returned(
                    self._object_memory_lookup_keys(context.target_item),
                    context.request_id,
                )
            except OSError as error:
                self.get_logger().warn(f"Failed to update object memory return state: {error}")
        return result

    def _run_pick_and_deliver(self, context: TaskContext):
        if context.target_item == "":
            message = f"{context.task_type.value} needs target_item."
            return context.make_result(False, message, ErrorCode.INVALID_REQUEST)

        delivery_position = self._resolve_delivery_position(context)
        last_message = ""
        last_error_code = ErrorCode.TARGET_NOT_FOUND
        for attempt in range(context.max_retries + 1):
            context.retry_count = attempt
            failure = self._blocking_failure(context, TaskStep.PRECHECK)
            if failure is not None:
                return failure

            if self.view_pose_name and not (
                self.enable_active_perception and self._active_view_pose_names(context)
            ):
                self._publish_event(
                    context,
                    TaskState.MOVING_TO_VIEW,
                    TaskStep.MOVE_TO_VIEW_POSE,
                    15.0,
                    f"Moving to view pose '{self.view_pose_name}'.",
                )
                view_response = self._move_named_pose(self.view_pose_name, self.view_pose_duration)
                failure = self._blocking_failure(context, TaskStep.MOVE_TO_VIEW_POSE)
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
                    if self._retry_or_stop(context, attempt, last_error_code, last_message):
                        continue
                    break

            self._set_yolo_target_labels_for_context(context)
            self._set_yolo_detection_enabled(True)
            try:
                selection, request_time, detection_message, detection_error_code = self._select_target_for_context(
                    context
                )
                failure = self._blocking_failure(context, TaskStep.DETECT_TARGET)
                if failure is not None:
                    return failure
                if selection is None or selection.selected is None:
                    last_message = detection_message
                    last_error_code = detection_error_code
                    if self._retry_or_stop(context, attempt, last_error_code, last_message):
                        continue
                    break

                if selection.ambiguous and self.fail_on_ambiguous_target:
                    context.selected_target = selection.selected
                    context.alternative_targets = selection.alternatives
                    self._publish_event(
                        context,
                        TaskState.PENDING,
                        TaskStep.TARGET_AMBIGUOUS,
                        45.0,
                        selection.reason,
                        ErrorCode.TARGET_AMBIGUOUS,
                    )
                    return context.make_result(False, selection.reason, ErrorCode.TARGET_AMBIGUOUS, TaskState.PENDING)

                context.selected_target = selection.selected
                context.alternative_targets = selection.alternatives
                self._publish_event(
                    context,
                    TaskState.TARGET_SELECTED,
                    TaskStep.TARGET_SELECTED,
                    45.0,
                    selection.reason,
                )

                grasp_result = self._select_grasp_candidate(context, request_time)
                attempts = self._build_grasp_attempts(context, grasp_result)
                if grasp_result.selected is not None:
                    self._publish_event(
                        context,
                        TaskState.TARGET_SELECTED,
                        TaskStep.GRASP_CANDIDATE_SELECTED,
                        52.0,
                        grasp_result.reason,
                    )
                elif self.use_grasp_candidates:
                    self._publish_event(
                        context,
                        TaskState.TARGET_SELECTED,
                        TaskStep.GRASP_CANDIDATE_FALLBACK,
                        52.0,
                        f"{grasp_result.reason} Falling back to grasp_mode={self.grasp_mode}.",
                    )
            finally:
                self._set_yolo_detection_enabled(False)

            local_snapshot_active = self._capture_local_obstacle_snapshot(context)
            if (
                self.local_obstacle_snapshot_enabled
                and not local_snapshot_active
                and self.local_obstacle_fail_on_error
            ):
                last_message = (
                    f"Failed to capture local obstacle snapshot via "
                    f"{self.local_obstacle_snapshot_service}."
                )
                last_error_code = ErrorCode.SERVICE_UNAVAILABLE
                if self._retry_or_stop(context, attempt, last_error_code, last_message):
                    continue
                break

            attempt_failures = []
            attempt_error_codes = []
            for attempt_index, attempt in enumerate(attempts, start=1):
                self._set_context_grasp_metadata(context, attempt)
                self._publish_event(
                    context,
                    TaskState.PLANNING,
                    TaskStep.PLAN_PICK_PLACE,
                    60.0,
                    f"Generating pick/place motion plan "
                    f"({attempt_index}/{len(attempts)}: {attempt.description}).",
                )
                self._publish_event(
                    context,
                    TaskState.EXECUTING if context.execute else TaskState.PLANNING,
                    TaskStep.EXECUTE_PICK_PLACE if context.execute else TaskStep.PLAN_ONLY_PICK_PLACE,
                    75.0,
                    f"Sending selected target to pick/place planner "
                    f"({attempt.description}).",
                )
                pick_response, pick_error_code, pick_error_message = self._call_pick_place(
                    context,
                    delivery_position,
                    attempt,
                    timeout_sec=self.pick_place_timeout_sec,
                )
                # The external request timeout is a command lifecycle hint, while
                # pick/place may legitimately run longer. Do not turn a successful
                # hardware execution into a timeout just because the response arrived
                # after context.deadline(); still honor safety and hardware faults.
                failure = self._blocking_failure(
                    context,
                    TaskStep.EXECUTE_PICK_PLACE,
                    check_timeout=False,
                )
                if failure is not None:
                    if local_snapshot_active:
                        self._clear_local_obstacle_snapshot()
                    return failure
                if pick_response is not None and pick_response.success:
                    message = pick_response.message or "Task completed."
                    if context.task_type == TaskType.PICK_AND_DELIVER:
                        self._remember_object_origin(context)
                    self._record_grasp_dataset_attempt(
                        context,
                        delivery_position,
                        attempt,
                        attempt_index,
                        len(attempts),
                        True,
                        message,
                        ErrorCode.NONE,
                    )
                    self._publish_event(
                        context,
                        TaskState.COMPLETED,
                        TaskStep.COMPLETED,
                        100.0,
                        f"{message} (grasp attempt: {attempt.description})",
                    )
                    if local_snapshot_active:
                        self._clear_local_obstacle_snapshot()
                    return context.make_result(
                        True, f"{message} (grasp attempt: {attempt.description})"
                    )

                failure = self._blocking_failure(context, TaskStep.EXECUTE_PICK_PLACE)
                if failure is not None:
                    if local_snapshot_active:
                        self._clear_local_obstacle_snapshot()
                    return failure

                if pick_response is not None:
                    error_message = pick_response.message or "Pick/place planner failed."
                    error_code = self._classify_pick_failure(error_message)
                else:
                    error_message = pick_error_message
                    error_code = pick_error_code
                attempt_failures.append(f"{attempt.description}: {error_message}")
                attempt_error_codes.append(error_code)
                last_message = error_message
                last_error_code = error_code
                self._record_grasp_dataset_attempt(
                    context,
                    delivery_position,
                    attempt,
                    attempt_index,
                    len(attempts),
                    False,
                    error_message,
                    error_code,
                )
                self._publish_event(
                    context,
                    TaskState.PLANNING,
                    TaskStep.GRASP_ATTEMPT_FAILED,
                    min(82.0 + attempt_index * 3.0, 95.0),
                    f"Grasp attempt failed: {attempt.description}. {error_message}",
                    error_code,
                )

            if attempt_failures:
                if local_snapshot_active:
                    self._clear_local_obstacle_snapshot()
                last_message = "All grasp attempts failed. " + " | ".join(attempt_failures)
                last_error_code = self._aggregate_attempt_error_codes(attempt_error_codes)
                if self._retry_or_stop(
                    context,
                    context.retry_count,
                    last_error_code,
                    last_message,
                    return_home_before_retry=True,
                ):
                    continue
                break

        message = last_message or "No target could be selected for pick/deliver."
        return context.make_result(False, message, last_error_code)

    def _capture_local_obstacle_snapshot(self, context: TaskContext) -> bool:
        if not self.local_obstacle_snapshot_enabled:
            return False
        if not self.local_obstacle_snapshot_client.wait_for_service(timeout_sec=0.5):
            self.get_logger().warn(
                f"Local obstacle snapshot service is not available: "
                f"{self.local_obstacle_snapshot_service}",
                throttle_duration_sec=5.0,
            )
            return False

        self._publish_event(
            context,
            TaskState.PLANNING,
            "snapshot_local_obstacles",
            58.0,
            "Capturing one-shot local point-cloud obstacle snapshot.",
        )
        response = self._call_service(
            self.local_obstacle_snapshot_client,
            Trigger.Request(),
            self.local_obstacle_snapshot_timeout_sec,
            context,
        )
        if response is None or not response.success:
            message = response.message if response is not None else "no response"
            self.get_logger().warn(f"Local obstacle snapshot failed: {message}")
            return False
        self.get_logger().info(f"Local obstacle snapshot captured: {response.message}")
        return True

    def _clear_local_obstacle_snapshot(self) -> None:
        if not self.local_obstacle_snapshot_enabled or not self.local_obstacle_clear_after_task:
            return
        if not self.local_obstacle_clear_client.wait_for_service(timeout_sec=0.2):
            self.get_logger().warn(
                f"Local obstacle clear service is not available: {self.local_obstacle_clear_service}",
                throttle_duration_sec=5.0,
            )
            return
        response = self._call_service(
            self.local_obstacle_clear_client,
            Trigger.Request(),
            1.0,
            None,
        )
        if response is None or not response.success:
            message = response.message if response is not None else "no response"
            self.get_logger().warn(f"Local obstacle clear failed: {message}")

    def _return_home_after_pick_failure(self, context: TaskContext, result):
        if not self._should_return_home_after_failure(result):
            return result

        original_message = result.message or "Task failed."
        self._publish_event(
            context,
            TaskState.EXECUTING,
            TaskStep.RETURN_HOME,
            98.0,
            f"{original_message} Moving to home pose '{self.home_pose_name}' before IDLE.",
            result.error_code,
        )

        failure = self._blocking_failure(
            context,
            TaskStep.RETURN_HOME,
            check_timeout=False,
        )
        if failure is not None:
            return failure

        home_response = self._move_named_pose(self.home_pose_name, self.home_pose_duration)

        failure = self._blocking_failure(
            context,
            TaskStep.RETURN_HOME,
            check_timeout=False,
        )
        if failure is not None:
            return failure

        if home_response is None:
            final_message = (
                f"{original_message} Return-home skipped: service is not available "
                f"({self.named_pose_service})."
            )
        elif not home_response.success:
            final_message = (
                f"{original_message} Return-home failed: "
                f"{home_response.message or 'motion failed'}"
            )
        else:
            final_message = (
                f"{original_message} Returned home: "
                f"{home_response.message or self.home_pose_name}"
            )

        self._publish_event(
            context,
            TaskState.FAILED,
            TaskStep.FAILED,
            100.0,
            final_message,
            result.error_code,
        )
        result.message = final_message
        result.execution_time_ms = context.elapsed_ms()
        return result

    def _should_return_home_after_failure(self, result) -> bool:
        if not self.return_home_after_failure:
            return False
        if not self.home_pose_name:
            return False
        if result is None or result.success:
            return False
        if result.status != TaskState.FAILED:
            return False
        return result.error_code not in {
            ErrorCode.INVALID_REQUEST,
            ErrorCode.SAFETY_ABORT,
            ErrorCode.HARDWARE_ERROR,
            ErrorCode.ESTOP_TRIGGERED,
            ErrorCode.USER_CONFIRMATION_REQUIRED,
        }

    def _run_return_home(self, context: TaskContext):
        self._publish_event(
            context,
            TaskState.EXECUTING,
            TaskStep.RECOVER_FROM_ESTOP,
            15.0,
            "Clearing Arduino ESTOP before returning home.",
        )
        clear_response = self._clear_estop_for_return_home()
        if clear_response is not None and not clear_response.success:
            message = clear_response.message or "Failed to clear Arduino ESTOP."
            self._publish_event(
                context,
                TaskState.FAILED,
                TaskStep.RETURN_HOME_FAILED,
                100.0,
                message,
                ErrorCode.SAFETY_ABORT,
            )
            return context.make_result(
                False,
                message,
                ErrorCode.SAFETY_ABORT,
                TaskState.FAILED,
            )

        clear_message = ""
        if clear_response is not None and clear_response.message:
            clear_message = f" ESTOP clear: {clear_response.message}"

        self._publish_event(
            context,
            TaskState.EXECUTING,
            TaskStep.RETURN_HOME,
            50.0,
            f"Moving to home pose '{self.home_pose_name}'.{clear_message}",
        )
        failure = self._blocking_failure(context, TaskStep.RETURN_HOME)
        if failure is not None:
            return failure
        home_response = self._move_named_pose(self.home_pose_name, self.home_pose_duration)
        failure = self._blocking_failure(context, TaskStep.RETURN_HOME)
        if failure is not None:
            return failure
        if home_response is None:
            message = f"Service is not available: {self.named_pose_service}"
            self._publish_event(
                context, TaskState.FAILED, TaskStep.RETURN_HOME_FAILED, 100.0, message, ErrorCode.SERVICE_UNAVAILABLE
            )
            return context.make_result(False, message, ErrorCode.SERVICE_UNAVAILABLE)
        if not home_response.success:
            self._publish_event(
                context,
                TaskState.FAILED,
                TaskStep.RETURN_HOME_FAILED,
                100.0,
                home_response.message,
                ErrorCode.MOTION_FAILED,
            )
            return context.make_result(False, home_response.message, ErrorCode.MOTION_FAILED)
        self._publish_event(
            context, TaskState.COMPLETED, TaskStep.COMPLETED, 100.0, home_response.message
        )
        return context.make_result(True, home_response.message or "Returned home.")

    def _clear_estop_for_return_home(self):
        if not self.clear_estop_client.wait_for_service(timeout_sec=1.0):
            self.get_logger().warn(
                f"Arduino clear ESTOP service is not available: {self.clear_estop_service}. "
                "Continuing RETURN_HOME without explicit ESTOP clear.",
                throttle_duration_sec=5.0,
            )
            return None

        return self._call_service(
            self.clear_estop_client,
            Trigger.Request(),
            2.0,
            None,
        )

    def _run_emergency_stop(self, context: TaskContext):
        self._publish_event(
            context,
            TaskState.CANCELED,
            TaskStep.EMERGENCY_STOP,
            50.0,
            "Requesting motion stop and Arduino ESTOP hold.",
        )
        stop_message = ""
        if not self.stop_client.wait_for_service(timeout_sec=1.0):
            stop_message = f"MoveIt stop service is not available: {self.stop_service}"
        else:
            stop_response = self._call_service(self.stop_client, Trigger.Request(), 2.0, None)
            if stop_response is None or not stop_response.success:
                stop_message = (
                    stop_response.message
                    if stop_response is not None
                    else "Stop request timed out."
                )
            else:
                stop_message = stop_response.message

        if not self.estop_client.wait_for_service(timeout_sec=1.0):
            message = f"Service is not available: {self.estop_service}; {stop_message}"
            return context.make_result(
                False, message, ErrorCode.SERVICE_UNAVAILABLE, TaskState.FAILED
            )

        estop_response = self._call_service(
            self.estop_client, Trigger.Request(), 2.0, None
        )
        if estop_response is None or not estop_response.success:
            message = (
                estop_response.message
                if estop_response is not None
                else "Arduino ESTOP request timed out."
            )
            return context.make_result(
                False, message, ErrorCode.SAFETY_ABORT, TaskState.FAILED
            )

        message = estop_response.message
        if stop_message:
            message = f"{message} | motion stop: {stop_message}"
        self._publish_event(
            context, TaskState.SAFETY_STOP, TaskStep.EMERGENCY_STOP_SENT, 100.0, message
        )
        return context.make_result(
            True, message, ErrorCode.ESTOP_TRIGGERED, TaskState.SAFETY_STOP
        )

    def _run_recover_from_estop(self, context: TaskContext):
        self._publish_event(
            context,
            TaskState.SAFETY_STOP,
            TaskStep.RECOVER_FROM_ESTOP,
            50.0,
            "Requesting Arduino ESTOP recovery.",
        )
        if not self.recover_client.wait_for_service(timeout_sec=1.0):
            message = f"Service is not available: {self.recover_service}"
            return context.make_result(
                False,
                message,
                ErrorCode.SERVICE_UNAVAILABLE,
                TaskState.FAILED,
            )

        recover_response = self._call_service(
            self.recover_client, Trigger.Request(), 2.0, None
        )
        if recover_response is None or not recover_response.success:
            message = (
                recover_response.message
                if recover_response is not None
                else "Recover request timed out."
            )
            return context.make_result(
                False,
                message,
                ErrorCode.CONTROL_TIMEOUT,
                TaskState.FAILED,
            )

        self._publish_event(
            context,
            TaskState.COMPLETED,
            TaskStep.RECOVER_FROM_ESTOP_SENT,
            100.0,
            recover_response.message,
        )
        return context.make_result(
            True,
            recover_response.message or "Arduino ESTOP recovery requested.",
            ErrorCode.NONE,
            TaskState.COMPLETED,
        )

    def _validate_context(self, context: TaskContext):
        if context.task_type in {
            TaskType.PICK_AND_DELIVER,
            TaskType.RETURN_OBJECT_TO_ORIGIN,
        }:
            if not context.target_item:
                return ErrorCode.INVALID_REQUEST, "targetItem is required."
        if context.task_type == TaskType.PICK_AND_DELIVER:
            if not context.delivery_zone and self._is_zero_point(context.delivery_position):
                context.delivery_position = self._copy_point(self.default_delivery_position)
                context.delivery_z_is_surface = False
        return None

    def _resolve_delivery_position(self, context: TaskContext) -> Point:
        if not self._is_zero_point(context.delivery_position):
            return context.delivery_position
        return self._delivery_zone_position(context.delivery_zone)

    def _delivery_zone_position(self, zone: str) -> Point:
        normalized = zone.strip().casefold()
        presets = {
            "patient_hand_zone": self._make_point(-0.450, 0.000, 0.000),
            "bed_left_side": self._make_point(0.30, 0.38, 0.100),
            "bed_right_side": self._make_point(0.30, -0.38, 0.100),
            "tray_zone": self._make_point(0.35, 0.00, 0.035),
        }
        return self._copy_point(presets.get(normalized, self.default_delivery_position))

    def _move_named_pose(self, name: str, duration: float):
        if not self.named_pose_client.wait_for_service(timeout_sec=2.0):
            return None
        request = GoToNamedPose.Request()
        request.name = name
        request.duration = duration
        request.wait = True
        return self._call_service(self.named_pose_client, request, max(duration + 18.0, 25.0), None)

    def _set_yolo_target_labels_for_context(self, context: TaskContext) -> bool:
        if not self.manage_yolo_target_labels:
            return True

        labels = self.selector.labels_for(context.target_item)
        labels_text = ",".join(labels) if labels else "all"
        if not self.yolo_target_parameter_client.wait_for_service(timeout_sec=0.5):
            self.get_logger().warn(
                f"YOLO parameter service is not available: {self.yolo_target_parameter_service}",
                throttle_duration_sec=5.0,
            )
            return False

        parameter = Parameter()
        parameter.name = "target_labels"
        parameter.value = ParameterValue(
            type=ParameterType.PARAMETER_STRING,
            string_value=labels_text,
        )

        request = SetParameters.Request()
        request.parameters = [parameter]
        response = self._call_service(
            self.yolo_target_parameter_client,
            request,
            1.0,
            None,
        )
        if response is None or not response.results or not response.results[0].successful:
            reason = (
                response.results[0].reason
                if response is not None and response.results
                else "no response"
            )
            self.get_logger().warn(
                f"Failed to update YOLO target_labels to {labels_text!r}: {reason}",
                throttle_duration_sec=5.0,
            )
            return False

        self.get_logger().info(
            f"YOLO target_labels set from task target_item={context.target_item!r}: {labels_text}"
        )
        return True

    def _remember_object_origin(self, context: TaskContext) -> None:
        if context.selected_target is None:
            return
        keys = self._object_memory_remember_keys(context)
        if not keys:
            return
        point = self._copy_point(context.selected_target.pose.pose.position)
        label = context.selected_target.label
        stored_at = context.delivery_zone or "delivery_position"
        try:
            self.object_memory_store.remember_origin(
                keys=keys,
                label=label,
                point=point,
                frame_id=context.selected_target.pose.header.frame_id or "base_link",
                request_id=context.request_id,
                session_id=context.session_id,
                stored_at=stored_at,
            )
        except OSError as error:
            self.get_logger().warn(f"Failed to write object memory: {error}")
            return
        except Exception as error:
            self.get_logger().warn(f"Unexpected object memory write failure: {error}")
            return
        self.get_logger().info(
            f"Remembered origin for {label or context.target_item}: "
            f"({point.x:.3f}, {point.y:.3f}, {point.z:.3f}) -> {self.object_memory_path}"
        )

    def _object_memory_lookup_keys(self, target_item: str) -> list[str]:
        return ObjectMemoryStore.lookup_keys(target_item, self.selector.labels_for(target_item))

    def _object_memory_remember_keys(self, context: TaskContext) -> list[str]:
        keys = self._object_memory_lookup_keys(context.target_item)
        if context.selected_target is not None:
            keys.append(context.selected_target.label)
        return keys

    def _set_yolo_detection_enabled(self, enabled: bool) -> bool:
        if not self.manage_yolo_detection:
            return True
        if not self.yolo_detection_enable_client.wait_for_service(timeout_sec=0.2):
            self.get_logger().warn(
                f"YOLO enable service is not available: {self.yolo_detection_enable_service}",
                throttle_duration_sec=5.0,
            )
            return False

        request = SetBool.Request()
        request.data = bool(enabled)
        response = self._call_service(
            self.yolo_detection_enable_client,
            request,
            1.0,
            None,
        )
        if response is None or not response.success:
            message = response.message if response is not None else "no response"
            self.get_logger().warn(
                f"Failed to {'enable' if enabled else 'disable'} YOLO detection: {message}",
                throttle_duration_sec=5.0,
            )
            return False
        return True

    def _select_target_for_context(self, context: TaskContext):
        timeout_sec = min(
            self.detection_timeout, max(0.1, context.deadline() - time.monotonic())
        )
        if self.enable_active_perception and self._active_view_pose_names(context):
            return self._select_target_from_active_views(context, timeout_sec)

        self._publish_event(
            context,
            TaskState.DETECTING,
            TaskStep.DETECT_TARGET,
            30.0,
            f"Waiting for YOLO/depth detections for '{context.target_item}'.",
        )
        request_time = self.get_clock().now()
        selection, summary = self._wait_for_best_selection(
            request_time, timeout_sec, context
        )
        if selection is None or selection.selected is None:
            error_code = (
                ErrorCode.DETECTION_TIMEOUT
                if "Observed 0 fresh detection" in summary
                else ErrorCode.TARGET_NOT_FOUND
            )
            return None, request_time, summary, error_code
        return selection, request_time, summary, ErrorCode.NONE

    def _select_target_from_active_views(self, context: TaskContext, timeout_sec: float):
        summaries = []
        per_view_timeout = (
            self.active_view_detection_timeout
            if self.active_view_detection_timeout > 0.0
            else timeout_sec
        )
        view_duration = self.active_view_pose_duration
        top_down_refinement_requested = self._prefers_top_down_grasp(context)
        top_view_name = self.top_down_refine_view_pose_name.strip()
        fallback_selection = None
        fallback_request_time = None
        fallback_summary = ""
        should_try_top_view = False
        top_view_attempted = False

        view_names = self._ordered_active_view_pose_names(context)
        self._publish_event(
            context,
            TaskState.MOVING_TO_VIEW,
            TaskStep.ACTIVE_PERCEPTION_START,
            12.0,
            f"Active perception across views: {', '.join(view_names)}",
        )

        for pose_name in view_names:
            if pose_name == top_view_name:
                top_view_attempted = True
            view_response = self._move_named_pose(pose_name, view_duration)
            failure = self._blocking_failure(context, TaskStep.MOVE_TO_VIEW_POSE)
            if failure is not None:
                return None, self.get_clock().now(), failure.message, failure.error_code
            if view_response is None or not view_response.success:
                message = (
                    view_response.message
                    if view_response is not None
                    else f"Service is not available: {self.named_pose_service}"
                )
                summaries.append(f"{pose_name}: motion failed ({message})")
                if self.active_view_fail_on_motion_error:
                    return None, self.get_clock().now(), message, ErrorCode.MOTION_FAILED
                continue

            self._publish_event(
                context,
                TaskState.DETECTING,
                TaskStep.DETECT_TARGET,
                30.0,
                f"Observing target '{context.target_item}' from view '{pose_name}'.",
            )
            request_time = self.get_clock().now()
            selection, summary = self._wait_for_best_selection(
                request_time,
                min(per_view_timeout, max(0.1, context.deadline() - time.monotonic())),
                context,
            )
            summaries.append(f"{pose_name}: {summary}")
            if selection is None or selection.selected is None:
                continue

            if (
                top_down_refinement_requested
                and self.top_down_refine_with_top_view
                and top_view_name
                and pose_name != top_view_name
                and top_view_name in view_names
            ):
                fallback_selection = selection
                fallback_request_time = request_time
                fallback_summary = " | ".join(summaries)
                should_try_top_view, reason = self._top_down_refinement_is_observable(
                    selection
                )
                summaries.append(f"top_down_refine: {reason}")
                if should_try_top_view and not top_view_attempted:
                    continue

            return (
                selection,
                request_time,
                " | ".join(summaries) if summaries else "Active perception selected target.",
                ErrorCode.NONE,
            )

        if fallback_selection is not None and fallback_request_time is not None:
            if should_try_top_view and top_view_attempted:
                summaries.append(
                    f"{top_view_name}: no top-view correction; using previous observation."
                )
            return (
                fallback_selection,
                fallback_request_time,
                " | ".join(summaries) if summaries else fallback_summary,
                ErrorCode.NONE,
            )

        message = "Active perception found no target. " + " | ".join(summaries)
        return None, self.get_clock().now(), message, ErrorCode.TARGET_NOT_FOUND

    def _wait_for_best_selection(self, request_time, timeout_sec: float, context: Optional[TaskContext] = None):
        deadline = self.get_clock().now() + Duration(seconds=timeout_sec)
        settle_deadline = self.get_clock().now() + Duration(
            seconds=min(self.detection_settle_time, timeout_sec)
        )
        best_selection = None
        best_score = -1.0
        fresh_messages = 0
        matching_hits = 0
        last_processed_stamp_ns: Optional[int] = None

        with self.detections_condition:
            while rclpy.ok():
                now = self.get_clock().now()
                if context is not None and self._blocking_failure(context, TaskStep.DETECT_TARGET) is not None:
                    return None, "Detection interrupted by safety or timeout."
                if (
                    self.latest_detections is not None
                    and self.latest_detection_time is not None
                    and self.latest_detection_time >= request_time
                    and self.latest_detection_time.nanoseconds != last_processed_stamp_ns
                ):
                    fresh_messages += 1
                    last_processed_stamp_ns = self.latest_detection_time.nanoseconds
                    selection = self.selector.select(
                        self.latest_detections, context.target_item if context else "", self.min_score
                    )
                    if selection.selected is not None:
                        matching_hits += 1
                        score = float(selection.selected.score)
                        if best_selection is None or score > best_score:
                            best_selection = selection
                            best_score = score

                    if (
                        best_selection is not None
                        and matching_hits >= self.min_detection_hits
                        and now >= settle_deadline
                    ):
                        break

                remaining = (deadline - now).nanoseconds / 1e9
                if remaining <= 0.0:
                    break
                self.detections_condition.wait(timeout=min(remaining, 0.1))

        summary = (
            f"Observed {fresh_messages} fresh detection message(s), "
            f"{matching_hits} matching hit(s) over {timeout_sec:.1f}s "
            f"(min_hits={self.min_detection_hits}, settle={self.detection_settle_time:.1f}s)."
        )
        if best_selection is not None:
            summary = f"{best_selection.reason} {summary}"
        return best_selection, summary

    def _call_pick_place(
        self,
        context: TaskContext,
        delivery_position: Point,
        attempt: GraspAttempt,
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

        self.get_logger().info(
            f"PickPlace request place=({request.place_position.x:.3f}, "
            f"{request.place_position.y:.3f}, {request.place_position.z:.3f}), "
            f"place_z_is_surface={request.place_z_is_surface}"
        )
        request.override_object_position = True
        request.object_position = self._copy_point(context.selected_target.pose.pose.position)

        request.object_position.x += self.pick_object_offset.x
        request.object_position.y += self.pick_object_offset.y
        request.object_position.z += self.pick_object_offset.z

        request.object_z_is_surface = False
        request.object_shape = attempt.object_shape or self._object_shape_for_context(context)
        object_size = self._collision_object_size_for_attempt(attempt)
        if object_size is not None:
            request.object_size = object_size
        if attempt.object_yaw is not None:
            request.override_object_yaw = True
            request.object_yaw = float(attempt.object_yaw)

        self.get_logger().info(
            f"Pick target object raw=({context.selected_target.pose.pose.position.x:.3f}, "
            f"{context.selected_target.pose.pose.position.y:.3f}, "
            f"{context.selected_target.pose.pose.position.z:.3f}), "
            f"offset=({self.pick_object_offset.x:.3f}, "
            f"{self.pick_object_offset.y:.3f}, "
            f"{self.pick_object_offset.z:.3f}), "
            f"corrected=({request.object_position.x:.3f}, "
            f"{request.object_position.y:.3f}, "
            f"{request.object_position.z:.3f})"
        )
        object_yaw_text = (
            f"{request.object_yaw:.3f}" if request.override_object_yaw else "<none>"
        )
        self.get_logger().info(
            f"Pick collision object shape={request.object_shape}, "
            f"size=({request.object_size.x:.3f}, {request.object_size.y:.3f}, "
            f"{request.object_size.z:.3f}), yaw={object_yaw_text}"
        )
        request.execute = context.execute
        request.execute_delay = self.execute_delay
        request.publish_solution = self.publish_solution
        request.grasp_mode = attempt.grasp_mode
        if attempt.use_exact_grasp_pose and attempt.grasp_candidate is not None:
            request.override_grasp_pose = True
            request.grasp_pose = attempt.grasp_candidate.grasp_pose
            request.pre_grasp_pose = attempt.grasp_candidate.pre_grasp_pose
        request.angle_delta = self._angle_delta_for_attempt(attempt)
        request.max_solutions = self._max_solutions_for_attempt(attempt)
        self.get_logger().info(
            f"PickPlace grasp attempt mode={attempt.grasp_mode}, "
            f"angle_delta={request.angle_delta:.6f}, "
            f"max_solutions={request.max_solutions}, "
            f"exact_grasp={request.override_grasp_pose}, "
            f"description={attempt.description}"
        )
        response = self._call_service(
            self.pick_place_client,
            request,
            timeout_sec,
            context,
            check_task_timeout=False,
        )
        if response is None:
            return (
                None,
                ErrorCode.CONTROL_TIMEOUT,
                f"Timed out waiting for {self.pick_place_service}.",
            )
        return response, ErrorCode.NONE, ""

    def _angle_delta_for_attempt(self, attempt: GraspAttempt) -> float:
        if attempt.angle_delta is not None and attempt.angle_delta > 0.0:
            return attempt.angle_delta
        if attempt.grasp_mode == "top_down" and self.top_down_angle_delta > 0.0:
            return self.top_down_angle_delta
        return self.angle_delta

    def _max_solutions_for_attempt(self, attempt: GraspAttempt) -> int:
        if attempt.max_solutions is not None and attempt.max_solutions > 0:
            return attempt.max_solutions
        if attempt.grasp_mode == "top_down" and self.top_down_max_solutions > 0:
            return self.top_down_max_solutions
        return self.max_solutions

    def _collision_object_size_for_attempt(self, attempt: GraspAttempt) -> Optional[Vector3]:
        if attempt.object_size is None:
            return None
        return self._padded_collision_size(attempt.object_size)

    def _padded_collision_size(self, size: Vector3) -> Optional[Vector3]:
        values = [float(size.x), float(size.y), float(size.z)]
        if any(value <= 0.0 for value in values):
            return None
        output = Vector3()
        output.x = self._clamp_collision_size(values[0] + self.object_collision_padding)
        output.y = self._clamp_collision_size(values[1] + self.object_collision_padding)
        output.z = self._clamp_collision_size(values[2] + self.object_collision_padding)
        return output

    def _clamp_collision_size(self, value: float) -> float:
        return min(
            self.max_collision_object_size,
            max(self.min_collision_object_size, value),
        )

    def _object_shape_for_context(self, context: TaskContext) -> str:
        label = context.selected_target.label if context.selected_target else context.target_item
        return self._object_shape_for_size_and_label(label, None, self.grasp_mode)

    def _object_shape_for_label(self, label: str, requested_grasp_mode: str = "") -> str:
        return self._object_shape_for_size_and_label(label, None, requested_grasp_mode)

    def _object_shape_for_size_and_label(
        self,
        label: str,
        object_size: Optional[Vector3],
        requested_grasp_mode: str = "",
    ) -> str:
        normalized_labels = self._normalized_label_candidates(label)
        if normalized_labels & self._parse_label_set(self.object_box_labels):
            return "box"
        if object_size is not None:
            xy_values = [abs(float(object_size.x)), abs(float(object_size.y))]
            xy_min = min(xy_values)
            xy_max = max(xy_values)
            if xy_min > 1e-6 and xy_max / xy_min >= self.object_box_aspect_ratio_threshold:
                return "box"
        if normalized_labels & self._parse_label_set(self.object_cylinder_labels):
            return "cylinder"
        if self._attempt_modes(requested_grasp_mode or self.grasp_mode, label)[0] == "top_down":
            return "box"
        return "cylinder"

    @staticmethod
    def _candidate_object_size(candidate) -> Optional[Vector3]:
        if candidate is None:
            return None
        size = getattr(candidate, "object_size", None)
        if size is None:
            return None
        if float(size.x) <= 0.0 or float(size.y) <= 0.0 or float(size.z) <= 0.0:
            return None
        output = Vector3()
        output.x = float(size.x)
        output.y = float(size.y)
        output.z = float(size.z)
        return output

    @staticmethod
    def _candidate_object_yaw(candidate) -> Optional[float]:
        if candidate is None or not bool(getattr(candidate, "has_object_yaw", False)):
            return None
        return float(getattr(candidate, "object_yaw", 0.0))

    def _normalized_label_candidates(self, label: str) -> set[str]:
        labels = {label}
        labels.update(self.selector.labels_for(label))
        return {
            candidate.strip().casefold()
            for candidate in labels
            if str(candidate).strip()
        }

    @staticmethod
    def _parse_label_set(labels: str) -> set[str]:
        return {
            label.strip().casefold()
            for label in labels.split("|")
            if label.strip()
        }

    @staticmethod
    def _classify_pick_failure(message: str) -> ErrorCode:
        normalized = " ".join((message or "").strip().casefold().split())
        if not normalized:
            return ErrorCode.MOTION_FAILED

        if "target not found" in normalized:
            return ErrorCode.TARGET_NOT_FOUND
        if any(
            keyword in normalized
            for keyword in (
                "service is not available",
                "service unavailable",
            )
        ):
            return ErrorCode.SERVICE_UNAVAILABLE
        if any(
            keyword in normalized
            for keyword in (
                "timed out",
                "timeout",
            )
        ):
            return ErrorCode.CONTROL_TIMEOUT
        if any(
            keyword in normalized
            for keyword in (
                "in collision",
                "colliding",
                "collision",
            )
        ):
            if any(
                keyword in normalized
                for keyword in (
                    "attach object",
                    "approach object",
                    "close gripper",
                    "grasp",
                    "finger_link",
                    "left_finger_link",
                    "right_finger_link",
                )
            ):
                return ErrorCode.GRASP_FAILED
            return ErrorCode.COLLISION_RISK
        if any(
            keyword in normalized
            for keyword in (
                "place pose",
                "move to place",
                "delivery pose",
                "support surface",
                "release",
            )
        ):
            return ErrorCode.DELIVERY_POSE_INVALID
        if any(
            keyword in normalized
            for keyword in (
                "unreachable",
                "out of bounds",
                "outside bounds",
                "no ik",
                "ik failed",
                "ik solution",
                "could not find ik",
                "min_distance not reached",
                "cartesianpath: min_fraction not met",
            )
        ):
            return ErrorCode.UNREACHABLE_TARGET
        if any(
            keyword in normalized
            for keyword in (
                "attach object",
                "approach object",
                "lift object",
                "close gripper",
                "grasp",
            )
        ):
            return ErrorCode.GRASP_FAILED
        return ErrorCode.MOTION_FAILED

    @staticmethod
    def _aggregate_attempt_error_codes(error_codes: list[ErrorCode]) -> ErrorCode:
        if not error_codes:
            return ErrorCode.GRASP_FAILED
        for preferred in (
            ErrorCode.SERVICE_UNAVAILABLE,
            ErrorCode.CONTROL_TIMEOUT,
            ErrorCode.COLLISION_RISK,
            ErrorCode.UNREACHABLE_TARGET,
            ErrorCode.DELIVERY_POSE_INVALID,
            ErrorCode.GRASP_FAILED,
            ErrorCode.TARGET_NOT_FOUND,
            ErrorCode.MOTION_FAILED,
        ):
            if preferred in error_codes:
                return preferred
        return error_codes[-1]

    def _retry_strategy_for_error(self, error_code: ErrorCode) -> RetryStrategy:
        if error_code in {
            ErrorCode.DETECTION_TIMEOUT,
            ErrorCode.TARGET_NOT_FOUND,
            ErrorCode.DEPTH_ESTIMATION_FAILED,
        }:
            return RetryStrategy(
                retryable=self.retry_on_perception_errors,
                category="perception",
                reason={
                    ErrorCode.DETECTION_TIMEOUT: "No fresh detections arrived in time",
                    ErrorCode.TARGET_NOT_FOUND: "The target was not found in the latest observation",
                    ErrorCode.DEPTH_ESTIMATION_FAILED: "Depth estimation was unstable",
                }[error_code],
                next_action="Refresh camera observations and rerun target selection.",
            )
        if error_code in {
            ErrorCode.UNREACHABLE_TARGET,
            ErrorCode.GRASP_FAILED,
        }:
            return RetryStrategy(
                retryable=self.retry_on_grasp_errors,
                category="grasp",
                reason={
                    ErrorCode.UNREACHABLE_TARGET: "The current grasp or approach was unreachable",
                    ErrorCode.GRASP_FAILED: "The current grasp attempt was not feasible",
                }[error_code],
                next_action="Refresh perception, rebuild grasp candidates, and try alternate grasp modes.",
            )
        if error_code in {
            ErrorCode.COLLISION_RISK,
            ErrorCode.MOTION_FAILED,
        }:
            return RetryStrategy(
                retryable=self.retry_on_planning_errors,
                category="planning",
                reason={
                    ErrorCode.COLLISION_RISK: "The current plan was blocked by collision risk",
                    ErrorCode.MOTION_FAILED: "Motion planning failed for the current attempt",
                }[error_code],
                next_action="Replan from a fresh observation and try a different motion/grasp combination.",
            )
        if error_code in {
            ErrorCode.ROBOT_NOT_READY,
            ErrorCode.CONTROL_TIMEOUT,
            ErrorCode.SERVICE_UNAVAILABLE,
            ErrorCode.ROS_ERROR,
        }:
            return RetryStrategy(
                retryable=self.retry_on_infrastructure_errors,
                category="infrastructure",
                reason={
                    ErrorCode.ROBOT_NOT_READY: "The robot was not ready for a new attempt",
                    ErrorCode.CONTROL_TIMEOUT: "A planner or controller call timed out",
                    ErrorCode.SERVICE_UNAVAILABLE: "A required service was temporarily unavailable",
                    ErrorCode.ROS_ERROR: "An internal ROS-side error occurred",
                }[error_code],
                next_action="Retry the full task loop after a short reset of services and state.",
            )
        return RetryStrategy(
            retryable=False,
            category="terminal",
            reason="The previous attempt failed with a non-retryable error",
            next_action="Stop retrying and return the failure to the caller.",
        )

    def _retry_message_for_error(
        self, error_code: ErrorCode, attempt_index: int, total_attempts: int, message: str
    ) -> str:
        strategy = self._retry_strategy_for_error(error_code)
        return (
            f"Retrying task attempt {attempt_index + 2}/{total_attempts}. "
            f"[{strategy.category}] {strategy.reason}. {strategy.next_action} "
            f"Last detail: {message}"
        )

    def _retry_or_stop(
        self,
        context: TaskContext,
        attempt_index: int,
        error_code: ErrorCode,
        message: str,
        return_home_before_retry: bool = False,
    ) -> bool:
        total_attempts = context.max_retries + 1
        has_more_attempts = attempt_index < context.max_retries
        strategy = self._retry_strategy_for_error(error_code)
        if not has_more_attempts or not strategy.retryable:
            return False
        self._reset_task_selection_state(context)
        self._settle_before_retry(
            context,
            error_code,
            return_home_before_retry=return_home_before_retry,
        )
        self._publish_event(
            context,
            TaskState.DETECTING,
            TaskStep.TASK_RETRY,
            min(20.0 + (attempt_index + 1) * 5.0, 35.0),
            self._retry_message_for_error(error_code, attempt_index, total_attempts, message),
            error_code,
        )
        return True

    def _settle_before_retry(
        self,
        context: TaskContext,
        error_code: ErrorCode,
        return_home_before_retry: bool = False,
    ) -> None:
        if error_code in {
            ErrorCode.COLLISION_RISK,
            ErrorCode.MOTION_FAILED,
            ErrorCode.ROBOT_NOT_READY,
            ErrorCode.CONTROL_TIMEOUT,
            ErrorCode.ROS_ERROR,
        }:
            self._request_motion_stop_for_retry()
        if return_home_before_retry:
            self._return_home_before_retry(context, error_code)
        if self.retry_stop_settle_sec > 0.0:
            time.sleep(self.retry_stop_settle_sec)

    def _return_home_before_retry(self, context: TaskContext, error_code: ErrorCode) -> None:
        if not self.return_home_before_pick_retry or not self.home_pose_name:
            return
        if error_code in {
            ErrorCode.INVALID_REQUEST,
            ErrorCode.SAFETY_ABORT,
            ErrorCode.HARDWARE_ERROR,
            ErrorCode.ESTOP_TRIGGERED,
            ErrorCode.USER_CONFIRMATION_REQUIRED,
        }:
            return

        self._publish_event(
            context,
            TaskState.EXECUTING,
            TaskStep.RETURN_HOME,
            88.0,
            f"Pick/place attempt failed. Returning to home pose '{self.home_pose_name}' before retry.",
            error_code,
        )

        failure = self._blocking_failure(
            context,
            TaskStep.RETURN_HOME,
            check_timeout=False,
        )
        if failure is not None:
            return

        home_response = self._move_named_pose(self.home_pose_name, self.home_pose_duration)

        failure = self._blocking_failure(
            context,
            TaskStep.RETURN_HOME,
            check_timeout=False,
        )
        if failure is not None:
            return

        if home_response is None:
            self.get_logger().warning(
                "Cannot return home before retry; named pose service unavailable: "
                f"{self.named_pose_service}"
            )
            return
        if not home_response.success:
            self.get_logger().warning(
                "Return-home before retry failed: "
                f"{home_response.message or 'motion failed'}"
            )
            return

        self._publish_event(
            context,
            TaskState.EXECUTING,
            TaskStep.RETURN_HOME,
            90.0,
            f"Returned to home before retry: {home_response.message or self.home_pose_name}",
            error_code,
        )

    def _request_motion_stop_for_retry(self) -> None:
        if not self.stop_client.wait_for_service(timeout_sec=0.5):
            self.get_logger().warning(
                f"Cannot settle retry; stop service unavailable: {self.stop_service}"
            )
            return
        response = self._call_service(self.stop_client, Trigger.Request(), 2.0, None)
        if response is None or not response.success:
            message = response.message if response is not None else "timeout"
            self.get_logger().warning(f"Retry stop request did not complete: {message}")

    @staticmethod
    def _reset_task_selection_state(context: TaskContext) -> None:
        context.selected_target = None
        context.alternative_targets = []
        context.selected_grasp_type = ""
        context.selected_grasp_quality = 0.0
        context.selected_grasp_source = ""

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
            self.grasp_mode,
        )

    def _build_grasp_attempts(self, context: TaskContext, grasp_result):
        selected_candidate = grasp_result.selected if grasp_result is not None else None
        selected_object_size = self._candidate_object_size(selected_candidate)
        selected_label = (
            context.selected_target.label
            if context.selected_target is not None
            else context.target_item
        )
        selected_object_shape = self._object_shape_for_size_and_label(
            selected_label,
            selected_object_size,
            self.grasp_mode,
        )
        selected_object_yaw = self._candidate_object_yaw(selected_candidate)
        modes = self._attempt_modes(
            self.grasp_mode,
            selected_label,
        )
        attempts: list[GraspAttempt] = []
        seen: set[tuple[str, str, bool, float]] = set()

        if self.top_down_use_sampled_yaw and modes and modes[0] == "top_down":
            self._append_grasp_attempt(
                attempts,
                seen,
                "top_down",
                None,
                False,
                "sampled top_down grasp coarse yaw=30deg",
                angle_delta=self.top_down_angle_delta,
                max_solutions=self.top_down_max_solutions,
                object_shape=selected_object_shape,
                object_size=selected_object_size,
                object_yaw=selected_object_yaw,
            )
            if (
                self.enable_grasp_fallback
                and self.top_down_fine_angle_delta > 0.0
                and abs(self.top_down_fine_angle_delta - self.top_down_angle_delta) > 1e-6
            ):
                self._append_grasp_attempt(
                    attempts,
                    seen,
                    "top_down",
                    None,
                    False,
                    "sampled top_down grasp fine yaw=15deg",
                    angle_delta=self.top_down_fine_angle_delta,
                    max_solutions=self.top_down_max_solutions,
                    object_shape=selected_object_shape,
                    object_size=selected_object_size,
                    object_yaw=selected_object_yaw,
                )

        if self.use_exact_grasp_pose and self.use_grasp_candidates:
            candidate = selected_candidate
            if candidate is not None:
                candidate_mode = self.grasp_selector.to_mtc_grasp_mode(candidate, self.grasp_mode)
                if self._use_exact_grasp_for_mode(candidate_mode):
                    candidate_size = self._candidate_object_size(candidate)
                    candidate_yaw = self._candidate_object_yaw(candidate)
                    candidate_shape = self._object_shape_for_size_and_label(
                        candidate.label,
                        candidate_size,
                        candidate_mode,
                    )
                    self._append_grasp_attempt(
                        attempts,
                        seen,
                        candidate_mode,
                        candidate,
                        True,
                        f"exact {candidate.grasp_type} grasp quality={candidate.quality:.2f} mode={candidate_mode}",
                        object_shape=candidate_shape,
                        object_size=candidate_size,
                        object_yaw=candidate_yaw,
                    )
                if self.enable_grasp_fallback:
                    for alternative in grasp_result.alternatives:
                        alternative_mode = self.grasp_selector.to_mtc_grasp_mode(
                            alternative, alternative.grasp_type
                        )
                        if self._use_exact_grasp_for_mode(alternative_mode):
                            alternative_size = self._candidate_object_size(alternative)
                            alternative_yaw = self._candidate_object_yaw(alternative)
                            alternative_shape = self._object_shape_for_size_and_label(
                                alternative.label,
                                alternative_size,
                                alternative_mode,
                            )
                            self._append_grasp_attempt(
                                attempts,
                                seen,
                                alternative_mode,
                                alternative,
                                True,
                                f"exact {alternative.grasp_type} grasp quality={alternative.quality:.2f} mode={alternative_mode}",
                                object_shape=alternative_shape,
                                object_size=alternative_size,
                                object_yaw=alternative_yaw,
                            )

        if self.fallback_to_sampled_grasps or self.top_down_use_sampled_yaw:
            for mode in modes:
                if not self.fallback_to_sampled_grasps and mode != "top_down":
                    continue
                angle_delta = self.top_down_angle_delta if mode == "top_down" else None
                max_solutions = self.top_down_max_solutions if mode == "top_down" else None
                self._append_grasp_attempt(
                    attempts,
                    seen,
                    mode,
                    None,
                    False,
                    f"sampled {mode} grasp",
                    angle_delta=angle_delta,
                    max_solutions=max_solutions,
                    object_shape=selected_object_shape,
                    object_size=selected_object_size,
                    object_yaw=selected_object_yaw,
                )

        if not attempts:
            mode = self._normalize_grasp_mode(self.grasp_mode) or "top_down"
            self._append_grasp_attempt(
                attempts, seen, mode, None, False, f"sampled {mode} grasp"
            )

        if not self.enable_grasp_fallback:
            return attempts[:1]
        return attempts[: self.max_grasp_attempts]

    def _use_exact_grasp_for_mode(self, grasp_mode: str) -> bool:
        return not (grasp_mode == "top_down" and self.top_down_use_sampled_yaw)

    def _set_context_grasp_metadata(self, context: TaskContext, attempt: GraspAttempt):
        if attempt.grasp_candidate is not None:
            context.selected_grasp_type = attempt.grasp_candidate.grasp_type
            context.selected_grasp_quality = float(attempt.grasp_candidate.quality)
            context.selected_grasp_source = attempt.grasp_candidate.source
        else:
            context.selected_grasp_type = f"sampled_{attempt.grasp_mode}"
            context.selected_grasp_quality = 0.0
            context.selected_grasp_source = "mtc_sampled"

    def _record_grasp_dataset_attempt(
        self,
        context: TaskContext,
        delivery_position: Point,
        attempt: GraspAttempt,
        attempt_index: int,
        total_attempts: int,
        planner_success: bool,
        planner_message: str,
        error_code: ErrorCode,
    ) -> None:
        if context.selected_target is None:
            return
        attempt_id = self.grasp_dataset_logger.record_attempt(
            source_node=self.get_name(),
            request_id=context.request_id,
            session_id=context.session_id,
            task_type=context.task_type.value,
            target_item=context.target_item,
            delivery_zone=context.delivery_zone,
            delivery_position=delivery_position,
            execute=context.execute,
            retry_count=context.retry_count,
            attempt_index=attempt_index,
            total_attempts=total_attempts,
            attempt_description=attempt.description,
            grasp_mode=attempt.grasp_mode,
            use_exact_grasp_pose=attempt.use_exact_grasp_pose,
            detection=context.selected_target,
            grasp_candidate=attempt.grasp_candidate,
            planner_success=planner_success,
            planner_message=planner_message,
            error_code=error_code.value,
            snapshot_path=context.snapshot_path,
            extra={
                "planMode": "execute" if context.execute else "plan_only",
                "useGraspCandidates": self.use_grasp_candidates,
                "fallbackEnabled": self.enable_grasp_fallback,
            },
        )
        self.get_logger().info(f"Recorded grasp dataset attempt {attempt_id}")

    @staticmethod
    def _append_grasp_attempt(
        attempts: list[GraspAttempt],
        seen: set[tuple[str, str, bool, float]],
        grasp_mode: str,
        candidate,
        use_exact_grasp_pose: bool,
        description: str,
        angle_delta: Optional[float] = None,
        max_solutions: Optional[int] = None,
        object_shape: str = "",
        object_size: Optional[Vector3] = None,
        object_yaw: Optional[float] = None,
    ):
        candidate_type = candidate.grasp_type if candidate is not None else "sampled"
        angle_key = round(float(angle_delta), 6) if angle_delta is not None else -1.0
        key = (grasp_mode, candidate_type, use_exact_grasp_pose, angle_key)
        if key in seen:
            return
        seen.add(key)
        attempts.append(
            GraspAttempt(
                grasp_mode=grasp_mode,
                grasp_candidate=candidate,
                use_exact_grasp_pose=use_exact_grasp_pose,
                description=description,
                angle_delta=angle_delta,
                max_solutions=max_solutions,
                object_shape=object_shape,
                object_size=object_size,
                object_yaw=object_yaw,
            )
        )

    def _attempt_modes(
        self, requested_grasp_mode: str, selected_label: str = ""
    ) -> list[str]:
        modes = []
        for preferred in self.grasp_selector.preferred_types_for_label(selected_label):
            mode = self._normalize_grasp_mode(preferred)
            if mode:
                modes.append(mode)
        requested = self._normalize_grasp_mode(requested_grasp_mode)
        if requested:
            modes.append(requested)
        if self.enable_grasp_fallback:
            for token in self.fallback_grasp_modes.split(","):
                mode = self._normalize_grasp_mode(token)
                if mode:
                    modes.append(mode)
        if not modes:
            modes.append("top_down")
        unique_modes = []
        for mode in modes:
            if mode not in unique_modes:
                unique_modes.append(mode)
        return unique_modes

    def _prefers_top_down_grasp(self, context: Optional[TaskContext]) -> bool:
        if context is None:
            return False
        modes = self._attempt_modes(self.grasp_mode, context.target_item)
        return bool(modes and modes[0] == "top_down")

    def _top_down_refinement_is_observable(self, selection) -> tuple[bool, str]:
        if selection is None or selection.selected is None:
            return False, "top-view correction skipped; no selected target."

        position = selection.selected.pose.pose.position
        xy_distance = (position.x * position.x + position.y * position.y) ** 0.5
        min_distance = max(0.0, self.top_down_refine_min_xy_distance)
        max_distance = max(0.0, self.top_down_refine_max_xy_distance)
        if min_distance > 0.0 and xy_distance < min_distance:
            return (
                False,
                f"top-view correction skipped; target xy radius {xy_distance:.3f}m "
                f"is below {min_distance:.3f}m.",
            )
        if max_distance > 0.0 and xy_distance > max_distance:
            return (
                False,
                f"top-view correction skipped; target xy radius {xy_distance:.3f}m "
                f"is above {max_distance:.3f}m.",
            )
        return (
            True,
            f"top-view correction enabled; target xy radius {xy_distance:.3f}m.",
        )

    def _active_view_pose_names(self, context: Optional[TaskContext] = None) -> list[str]:
        names = []
        if (
            context is not None
            and context.task_type == TaskType.RETURN_OBJECT_TO_ORIGIN
            and self.return_object_view_pose_name
        ):
            names.append(self.return_object_view_pose_name.strip())
        if self.view_pose_name:
            names.append(self.view_pose_name.strip())
        for token in self.active_view_pose_names.split(","):
            name = token.strip()
            if name:
                names.append(name)
        unique_names = []
        for name in names:
            if name and name not in unique_names:
                unique_names.append(name)
        if (
            self.top_down_refine_with_top_view
            and self._prefers_top_down_grasp(context)
            and self.top_down_refine_view_pose_name
        ):
            top_view_name = self.top_down_refine_view_pose_name.strip()
            if top_view_name in unique_names:
                unique_names.remove(top_view_name)
                insert_index = 1 if unique_names else 0
                unique_names.insert(insert_index, top_view_name)
        return unique_names

    def _ordered_active_view_pose_names(self, context: Optional[TaskContext]) -> list[str]:
        names = self._active_view_pose_names(context)
        if (
            not names
            or context is None
            or not self.active_view_rotate_on_retry
            or context.retry_count <= 0
        ):
            return names
        offset = context.retry_count % len(names)
        return names[offset:] + names[:offset]

    @staticmethod
    def _normalize_grasp_mode(grasp_mode: str) -> str:
        mode = grasp_mode.strip().casefold()
        if mode == "side":
            return "front"
        if mode in {"front", "top_down", "custom"}:
            return mode
        return ""

    def _wait_for_fresh_detections(
        self, request_time, timeout_sec: float, context: Optional[TaskContext] = None
    ) -> Optional[DetectedObjectArray]:
        deadline = self.get_clock().now() + Duration(seconds=timeout_sec)
        with self.detections_condition:
            while rclpy.ok():
                if context is not None and self._blocking_failure(context, TaskStep.DETECT_TARGET) is not None:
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
                if context is not None and self._blocking_failure(context, TaskStep.SELECT_GRASP) is not None:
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

    def _blocking_failure(
        self,
        context: TaskContext,
        step: TaskStep | str,
        check_timeout: bool = True,
    ):
        step_name = self._step_name(step)
        safety_message = self.safety_monitor.abort_message()
        if safety_message:
            self.safety_monitor.request_stop()
            message = f"Safety abort: {safety_message}"
            self._publish_event(
                context,
                TaskState.SAFETY_STOP,
                step_name,
                100.0,
                message,
                ErrorCode.SAFETY_ABORT,
            )
            return context.make_result(False, message, ErrorCode.SAFETY_ABORT, TaskState.SAFETY_STOP)

        hardware_message = self.safety_monitor.hardware_error()
        if hardware_message:
            message = f"Hardware error reported: {hardware_message}"
            self._publish_event(
                context,
                TaskState.HW_ERROR,
                TaskStep.HARDWARE_ERROR,
                100.0,
                message,
                ErrorCode.HARDWARE_ERROR,
            )
            return context.make_result(False, message, ErrorCode.HARDWARE_ERROR, TaskState.HW_ERROR)

        if check_timeout and context.timed_out():
            message = "Task timed out before completion."
            self._publish_event(
                context,
                TaskState.FAILED,
                TaskStep.TIMEOUT,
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
        check_task_timeout: bool = True,
    ):
        done = threading.Event()
        future = client.call_async(request)
        future.add_done_callback(lambda _future: done.set())

        deadline = time.monotonic() + max(0.1, timeout_sec)
        while time.monotonic() < deadline:
            if done.wait(timeout=0.05):
                break
            if (
                context is not None
                and self._blocking_failure(
                    context,
                    TaskStep.SERVICE_CALL,
                    check_timeout=check_task_timeout,
                )
                is not None
            ):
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
        selected_grasp_type: str = "",
        selected_grasp_quality: float = 0.0,
        selected_grasp_source: str = "",
        plan_mode: str = "",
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
        response.selected_grasp_type = selected_grasp_type
        response.selected_grasp_quality = float(selected_grasp_quality)
        response.selected_grasp_source = selected_grasp_source
        response.plan_mode = plan_mode or (
            ("execute" if context.execute else "plan_only") if context is not None else ""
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
