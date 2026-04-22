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
    RETURN_HOME = "RETURN_HOME"
    EMERGENCY_STOP = "EMERGENCY_STOP"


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


@dataclass
class TaskContext:
    request_id: str
    session_id: str
    task_type: TaskType
    target_item: str = ""
    delivery_zone: str = ""
    delivery_position: Point = field(default_factory=Point)
    delivery_z_is_surface: bool = True
    timeout_sec: float = 30.0
    max_retries: int = 0
    execute: bool = True
    state: TaskState = TaskState.RECEIVED
    current_step: str = ""
    retry_count: int = 0
    error_code: ErrorCode = ErrorCode.NONE
    message: str = ""
    selected_target: Optional[DetectedObject] = None
    alternative_targets: List[DetectedObject] = field(default_factory=list)
    snapshot_path: str = ""
    start_time: float = field(default_factory=time.monotonic)

    @classmethod
    def from_request(cls, request) -> "TaskContext":
        request_id = request.request_id.strip() or str(uuid.uuid4())
        raw_task_type = request.task_type.strip().upper()
        task_type = TaskType(raw_task_type)
        timeout_sec = float(request.timeout_sec) if request.timeout_sec > 0.0 else 30.0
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
        )
