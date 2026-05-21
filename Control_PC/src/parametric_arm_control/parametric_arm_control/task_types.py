#!/usr/bin/env python3
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

from geometry_msgs.msg import Point
from parametric_arm_interfaces.msg import DetectedObject


class TaskType(str, Enum):
    PICK_AND_DELIVER = "PICK_AND_DELIVER"
    RETURN_OBJECT_TO_ORIGIN = "RETURN_OBJECT_TO_ORIGIN"
    RETURN_HOME = "RETURN_HOME"
    EMERGENCY_STOP = "EMERGENCY_STOP"
    RECOVER_FROM_ESTOP = "RECOVER_FROM_ESTOP"


class TaskState(str, Enum):
    HW_ERROR = "HW_ERROR"
    SAFETY_STOP = "SAFETY_STOP"
    READY = "READY"
    RECEIVED = "RECEIVED"
    VALIDATED = "VALIDATED"
    MOVING_TO_VIEW = "MOVING_TO_VIEW"
    DETECTING = "DETECTING"
    PENDING = "PENDING"
    TARGET_SELECTED = "TARGET_SELECTED"
    PLANNING = "PLANNING"
    EXECUTING = "EXECUTING"
    PICKED = "PICKED"
    DELIVERING = "DELIVERING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELED = "CANCELED"
    WAITING_CONFIRMATION = "WAITING_CONFIRMATION"


class TaskStep(str, Enum):
    REQUEST_RECEIVED = "request_received"
    VALIDATION_FAILED = "validation_failed"
    VALIDATED = "validated"
    PRECHECK = "precheck"
    TASK_RETRY = "retry"
    LOOKUP_OBJECT_ORIGIN = "lookup_object_origin"
    MOVE_TO_VIEW_POSE = "move_to_view_pose"
    ACTIVE_PERCEPTION_START = "active_perception_start"
    DETECT_TARGET = "detect_target"
    SELECT_GRASP = "select_grasp"
    TARGET_AMBIGUOUS = "target_ambiguous"
    TARGET_SELECTED = "target_selected"
    GRASP_CANDIDATE_SELECTED = "grasp_candidate_selected"
    GRASP_CANDIDATE_FALLBACK = "grasp_candidate_fallback"
    PLAN_PICK_PLACE = "plan_pick_place"
    EXECUTE_PICK_PLACE = "execute_pick_place"
    PLAN_ONLY_PICK_PLACE = "plan_only_pick_place"
    GRASP_ATTEMPT_FAILED = "grasp_attempt_failed"
    FAILED = "failed"
    RETURN_HOME = "return_home"
    RETURN_HOME_FAILED = "return_home_failed"
    EMERGENCY_STOP = "emergency_stop"
    EMERGENCY_STOP_SENT = "emergency_stop_sent"
    RECOVER_FROM_ESTOP = "recover_from_estop"
    RECOVER_FROM_ESTOP_SENT = "recover_from_estop_sent"
    HARDWARE_ERROR = "hardware_error"
    TIMEOUT = "timeout"
    SERVICE_CALL = "service_call"
    COMPLETED = "completed"


class ErrorCode(str, Enum):
    NONE = ""
    INVALID_REQUEST = "INVALID_REQUEST"
    UNSUPPORTED_TASK = "UNSUPPORTED_TASK"
    ROBOT_NOT_READY = "ROBOT_NOT_READY"
    DETECTION_TIMEOUT = "DETECTION_TIMEOUT"
    TARGET_NOT_FOUND = "TARGET_NOT_FOUND"
    TARGET_AMBIGUOUS = "TARGET_AMBIGUOUS"
    MULTIPLE_TARGETS = "MULTIPLE_TARGETS"
    DEPTH_ESTIMATION_FAILED = "DEPTH_ESTIMATION_FAILED"
    UNREACHABLE_TARGET = "UNREACHABLE_TARGET"
    GRASP_FAILED = "GRASP_FAILED"
    COLLISION_RISK = "COLLISION_RISK"
    DELIVERY_POSE_INVALID = "DELIVERY_POSE_INVALID"
    MOTION_FAILED = "MOTION_FAILED"
    CONTROL_TIMEOUT = "CONTROL_TIMEOUT"
    HARDWARE_ERROR = "HW_ERROR"
    SAFETY_ABORT = "SAFETY_ABORT"
    ESTOP_TRIGGERED = "ESTOP_TRIGGERED"
    USER_CONFIRMATION_REQUIRED = "USER_CONFIRMATION_REQUIRED"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    ROS_ERROR = "ROS_ERROR"


ERROR_CODE_GUIDANCE = {
    ErrorCode.INVALID_REQUEST: {
        "retryable": False,
        "summary": "The request payload is incomplete or malformed.",
    },
    ErrorCode.UNSUPPORTED_TASK: {
        "retryable": False,
        "summary": "The requested task type is not supported by the Control PC.",
    },
    ErrorCode.ROBOT_NOT_READY: {
        "retryable": True,
        "summary": "The robot is busy or not ready to accept a new task.",
    },
    ErrorCode.DETECTION_TIMEOUT: {
        "retryable": True,
        "summary": "No fresh detection was observed before the perception timeout expired.",
    },
    ErrorCode.TARGET_NOT_FOUND: {
        "retryable": True,
        "summary": "The requested object label could not be matched in current detections.",
    },
    ErrorCode.TARGET_AMBIGUOUS: {
        "retryable": None,
        "summary": "Multiple candidate objects match and the task requires a disambiguation step.",
    },
    ErrorCode.MULTIPLE_TARGETS: {
        "retryable": None,
        "summary": "More than one valid target exists and selection policy could not decide safely.",
    },
    ErrorCode.DEPTH_ESTIMATION_FAILED: {
        "retryable": True,
        "summary": "Depth or 3D position estimation failed for the selected target.",
    },
    ErrorCode.UNREACHABLE_TARGET: {
        "retryable": None,
        "summary": "The object or approach path is kinematically unreachable for the current arm state.",
    },
    ErrorCode.GRASP_FAILED: {
        "retryable": None,
        "summary": "Perception succeeded, but grasp generation or grasp contact feasibility failed.",
    },
    ErrorCode.COLLISION_RISK: {
        "retryable": None,
        "summary": "The requested motion is blocked by a collision or unsafe contact risk.",
    },
    ErrorCode.DELIVERY_POSE_INVALID: {
        "retryable": False,
        "summary": "The delivery/place pose is invalid or cannot be planned safely.",
    },
    ErrorCode.MOTION_FAILED: {
        "retryable": None,
        "summary": "Motion planning or execution failed for a reason that was not classified more specifically.",
    },
    ErrorCode.CONTROL_TIMEOUT: {
        "retryable": True,
        "summary": "A required ROS service or controller response timed out.",
    },
    ErrorCode.HARDWARE_ERROR: {
        "retryable": False,
        "summary": "The robot or actuator layer reported a hardware fault.",
    },
    ErrorCode.SAFETY_ABORT: {
        "retryable": False,
        "summary": "Safety monitor aborted the task due to a violation or hazardous state.",
    },
    ErrorCode.ESTOP_TRIGGERED: {
        "retryable": False,
        "summary": "Emergency stop was triggered and operator intervention is required.",
    },
    ErrorCode.USER_CONFIRMATION_REQUIRED: {
        "retryable": None,
        "summary": "The task is waiting for an external user or supervisor decision.",
    },
    ErrorCode.SERVICE_UNAVAILABLE: {
        "retryable": True,
        "summary": "A required ROS or adapter service is currently unavailable.",
    },
    ErrorCode.ROS_ERROR: {
        "retryable": None,
        "summary": "An internal ROS-side exception occurred inside the adapter or task pipeline.",
    },
}


@dataclass
class TaskResult:
    success: bool = False
    result: str = "FAIL"
    status: TaskState = TaskState.FAILED
    error_code: ErrorCode = ErrorCode.NONE
    message: str = ""
    retry_count: int = 0
    execution_time_ms: int = 0
    selected_label: str = ""
    selected_score: float = 0.0
    selected_position: Point = field(default_factory=Point)
    snapshot_path: str = ""
    selected_grasp_type: str = ""
    selected_grasp_quality: float = 0.0
    selected_grasp_source: str = ""
    plan_mode: str = ""


@dataclass
class TaskContext:
    request_id: str
    session_id: str
    task_type: TaskType
    target_item: str = ""
    delivery_zone: str = ""
    delivery_position: Point = field(default_factory=Point)
    delivery_z_is_surface: bool = True
    timeout_sec: float = 200.0
    max_retries: int = 0
    execute: bool = True
    state: TaskState = TaskState.RECEIVED
    current_step: str = ""
    retry_count: int = 0
    error_code: ErrorCode = ErrorCode.NONE
    message: str = ""
    selected_target: Optional[DetectedObject] = None
    selected_target_view_pose_name: str = ""
    alternative_targets: List[DetectedObject] = field(default_factory=list)
    snapshot_path: str = ""
    selected_grasp_type: str = ""
    selected_grasp_quality: float = 0.0
    selected_grasp_source: str = ""
    start_time: float = field(default_factory=time.monotonic)

    @classmethod
    def from_request(cls, request) -> "TaskContext":
        request_id = request.request_id.strip() or str(uuid.uuid4())
        raw_task_type = request.task_type.strip().upper()
        task_type = TaskType(raw_task_type)
        timeout_sec = float(request.timeout_sec) if request.timeout_sec > 0.0 else 200.0
        return cls(
            request_id=request_id,
            session_id=request.session_id.strip(),
            task_type=task_type,
            target_item=request.target_item.strip(),
            delivery_zone=request.delivery_zone.strip(),
            delivery_position=request.delivery_position,
            delivery_z_is_surface=bool(request.delivery_z_is_surface),
            timeout_sec=timeout_sec,
            max_retries=max(0, int(request.max_retries)),
            execute=bool(request.execute),
        )

    def elapsed_ms(self) -> int:
        return int((time.monotonic() - self.start_time) * 1000.0)

    def deadline(self) -> float:
        return self.start_time + max(0.1, self.timeout_sec)

    def timed_out(self) -> bool:
        return time.monotonic() >= self.deadline()

    def make_result(
        self,
        success: bool,
        message: str,
        error_code: ErrorCode = ErrorCode.NONE,
        status: Optional[TaskState] = None,
    ) -> TaskResult:
        selected = self.selected_target
        return TaskResult(
            success=success,
            result="SUCCESS" if success else "FAIL",
            status=status or (TaskState.COMPLETED if success else TaskState.FAILED),
            error_code=error_code,
            message=message,
            retry_count=self.retry_count,
            execution_time_ms=self.elapsed_ms(),
            selected_label=selected.label if selected is not None else "",
            selected_score=float(selected.score) if selected is not None else 0.0,
            selected_position=selected.pose.pose.position if selected is not None else Point(),
            snapshot_path=self.snapshot_path,
            selected_grasp_type=self.selected_grasp_type,
            selected_grasp_quality=float(self.selected_grasp_quality),
            selected_grasp_source=self.selected_grasp_source,
            plan_mode="execute" if self.execute else "plan_only",
        )
