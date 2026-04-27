#!/usr/bin/env python3
import json
import os
import time
from typing import Optional

from parametric_arm_interfaces.msg import ControlTaskEvent

from parametric_arm_control.task_types import ErrorCode, TaskContext, TaskResult, TaskState


class ResultPublisher:
    def __init__(
        self,
        node,
        topic: str = "/control_task_events",
        log_enabled: bool = True,
        log_dir: str = "/home/ascroid/robot_ws/task_logs",
    ):
        self.node = node
        self.publisher = node.create_publisher(ControlTaskEvent, topic, 10)
        self.log_enabled = bool(log_enabled)
        self.log_dir = os.path.expanduser(log_dir)
        self.event_log_path = os.path.join(self.log_dir, "control_task_events.jsonl")
        self.result_log_path = os.path.join(self.log_dir, "control_task_results.jsonl")
        if self.log_enabled:
            os.makedirs(self.log_dir, exist_ok=True)

    def publish(
        self,
        context: TaskContext,
        state: TaskState,
        step: str,
        progress: float,
        message: str,
        error_code: ErrorCode = ErrorCode.NONE,
    ) -> None:
        context.state = state
        context.current_step = step
        context.message = message
        context.error_code = error_code

        event = ControlTaskEvent()
        event.header.stamp = self.node.get_clock().now().to_msg()
        event.request_id = context.request_id
        event.session_id = context.session_id
        event.task_type = context.task_type.value
        event.task_status = state.value
        event.current_step = step
        event.progress_percent = float(max(0.0, min(100.0, progress)))
        event.message = message
        event.error_code = error_code.value
        event.retry_count = int(context.retry_count)
        event.selected_grasp_type = context.selected_grasp_type
        event.selected_grasp_quality = float(context.selected_grasp_quality)
        event.selected_grasp_source = context.selected_grasp_source
        event.plan_mode = "execute" if context.execute else "plan_only"
        if context.selected_target is not None:
            event.selected_label = context.selected_target.label
            event.selected_score = float(context.selected_target.score)
            event.selected_position = context.selected_target.pose.pose.position
        event.snapshot_path = context.snapshot_path
        self.publisher.publish(event)
        self._append_jsonl(
            self.event_log_path,
            {
                "kind": "event",
                "time_unix": time.time(),
                "requestId": event.request_id,
                "sessionId": event.session_id,
                "taskType": event.task_type,
                "taskStatus": event.task_status,
                "currentStep": event.current_step,
                "progressPercent": event.progress_percent,
                "message": event.message,
                "errorCode": event.error_code,
                "selectedLabel": event.selected_label,
                "selectedScore": event.selected_score,
                "selectedPosition": self._point_to_dict(event.selected_position),
                "snapshotPath": event.snapshot_path,
                "retryCount": event.retry_count,
                "selectedGraspType": event.selected_grasp_type,
                "selectedGraspQuality": event.selected_grasp_quality,
                "selectedGraspSource": event.selected_grasp_source,
                "planMode": event.plan_mode,
            },
        )

    def publish_result(self, context: TaskContext, result: TaskResult) -> None:
        self._append_jsonl(
            self.result_log_path,
            {
                "kind": "result",
                "time_unix": time.time(),
                "requestId": context.request_id,
                "sessionId": context.session_id,
                "taskType": context.task_type.value,
                "success": result.success,
                "result": result.result,
                "taskStatus": result.status.value,
                "errorCode": result.error_code.value,
                "message": result.message,
                "selectedLabel": result.selected_label,
                "selectedScore": result.selected_score,
                "selectedPosition": self._point_to_dict(result.selected_position),
                "snapshotPath": result.snapshot_path,
                "retryCount": result.retry_count,
                "executionTimeMs": result.execution_time_ms,
                "selectedGraspType": result.selected_grasp_type,
                "selectedGraspQuality": result.selected_grasp_quality,
                "selectedGraspSource": result.selected_grasp_source,
                "planMode": result.plan_mode,
            },
        )

    def _append_jsonl(self, path: str, payload: dict) -> None:
        if not self.log_enabled:
            return
        try:
            with open(path, "a", encoding="utf-8") as file:
                file.write(json.dumps(payload, sort_keys=True) + "\n")
        except OSError as error:
            self.node.get_logger().warn(f"Failed to write task log {path}: {error}")

    @staticmethod
    def _point_to_dict(point) -> dict:
        return {"x": float(point.x), "y": float(point.y), "z": float(point.z)}
