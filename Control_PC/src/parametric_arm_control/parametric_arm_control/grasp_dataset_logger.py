#!/usr/bin/env python3
import argparse
import json
import os
import time
import uuid
from typing import Any, Optional

from geometry_msgs.msg import Point


class GraspDatasetLogger:
    """Append-only JSONL logger for grasp learning data.

    Each planning or execution attempt is recorded as one sample. Hardware success
    is intentionally left unlabeled so real-world trials can be annotated later.
    """

    SCHEMA_VERSION = "grasp_attempt_v1"

    def __init__(
        self,
        node,
        enabled: bool = True,
        dataset_dir: str = "/home/ascroid/robot_ws/task_logs/grasp_dataset",
        attempts_file: str = "grasp_attempts.jsonl",
        labels_file: str = "grasp_labels.jsonl",
    ):
        self.node = node
        self.enabled = bool(enabled)
        self.dataset_dir = os.path.expanduser(dataset_dir)
        self.attempts_path = os.path.join(self.dataset_dir, attempts_file)
        self.labels_path = os.path.join(self.dataset_dir, labels_file)
        if self.enabled:
            os.makedirs(self.dataset_dir, exist_ok=True)

    def record_attempt(
        self,
        *,
        source_node: str,
        request_id: str,
        session_id: str = "",
        task_type: str = "",
        target_item: str = "",
        delivery_zone: str = "",
        delivery_position: Optional[Point] = None,
        execute: bool = False,
        retry_count: int = 0,
        attempt_index: int = 1,
        total_attempts: int = 1,
        attempt_description: str = "",
        grasp_mode: str = "",
        use_exact_grasp_pose: bool = False,
        detection: Any = None,
        grasp_candidate: Any = None,
        planner_success: bool = False,
        planner_message: str = "",
        error_code: str = "",
        snapshot_path: str = "",
        extra: Optional[dict] = None,
    ) -> str:
        attempt_id = str(uuid.uuid4())
        payload = {
            "schemaVersion": self.SCHEMA_VERSION,
            "kind": "grasp_attempt",
            "attemptId": attempt_id,
            "timeUnix": time.time(),
            "rosTime": self._ros_time_dict(),
            "sourceNode": source_node,
            "requestId": request_id,
            "sessionId": session_id,
            "taskType": task_type,
            "targetItem": target_item,
            "deliveryZone": delivery_zone,
            "deliveryPosition": self._point_to_dict(delivery_position),
            "execute": bool(execute),
            "retryCount": int(retry_count),
            "attemptIndex": int(attempt_index),
            "totalAttempts": int(total_attempts),
            "attemptDescription": attempt_description,
            "graspMode": grasp_mode,
            "useExactGraspPose": bool(use_exact_grasp_pose),
            "detectedObject": self._detected_object_to_dict(detection),
            "graspCandidate": self._grasp_candidate_to_dict(grasp_candidate),
            "plannerSuccess": bool(planner_success),
            "plannerMessage": planner_message,
            "errorCode": error_code,
            "snapshotPath": snapshot_path,
            "labelStatus": "unlabeled",
            "humanLabel": "",
            "hardwareSuccess": None,
            "hardwareNotes": "",
            "extra": extra or {},
        }
        self._append_jsonl(self.attempts_path, payload)
        return attempt_id

    def record_label(
        self,
        *,
        attempt_id: str,
        label: str,
        notes: str = "",
        operator: str = "",
        extra: Optional[dict] = None,
    ) -> None:
        normalized = label.strip().casefold()
        if normalized not in {"success", "failure", "unknown"}:
            raise ValueError("label must be one of: success, failure, unknown")
        payload = {
            "schemaVersion": "grasp_label_v1",
            "kind": "grasp_label",
            "attemptId": attempt_id,
            "timeUnix": time.time(),
            "label": normalized,
            "hardwareSuccess": normalized == "success" if normalized != "unknown" else None,
            "operator": operator,
            "notes": notes,
            "extra": extra or {},
        }
        self._append_jsonl(self.labels_path, payload)

    def _append_jsonl(self, path: str, payload: dict) -> None:
        if not self.enabled:
            return
        try:
            with open(path, "a", encoding="utf-8") as file:
                file.write(json.dumps(payload, sort_keys=True) + "\n")
        except OSError as error:
            self.node.get_logger().warn(f"Failed to write grasp dataset log {path}: {error}")

    def _ros_time_dict(self) -> dict:
        try:
            stamp = self.node.get_clock().now().to_msg()
            return {"sec": int(stamp.sec), "nanosec": int(stamp.nanosec)}
        except Exception:
            return {"sec": 0, "nanosec": 0}

    @classmethod
    def _detected_object_to_dict(cls, detection: Any) -> Optional[dict]:
        if detection is None:
            return None
        return {
            "label": getattr(detection, "label", ""),
            "score": float(getattr(detection, "score", 0.0)),
            "pose": cls._pose_stamped_to_dict(getattr(detection, "pose", None)),
            "bbox": {
                "centerX": float(getattr(detection, "bbox_center_x", 0.0)),
                "centerY": float(getattr(detection, "bbox_center_y", 0.0)),
                "width": float(getattr(detection, "bbox_width", 0.0)),
                "height": float(getattr(detection, "bbox_height", 0.0)),
            },
        }

    @classmethod
    def _grasp_candidate_to_dict(cls, candidate: Any) -> Optional[dict]:
        if candidate is None:
            return None
        return {
            "label": getattr(candidate, "label", ""),
            "score": float(getattr(candidate, "score", 0.0)),
            "graspType": getattr(candidate, "grasp_type", ""),
            "quality": float(getattr(candidate, "quality", 0.0)),
            "source": getattr(candidate, "source", ""),
            "graspPose": cls._pose_stamped_to_dict(getattr(candidate, "grasp_pose", None)),
            "preGraspPose": cls._pose_stamped_to_dict(getattr(candidate, "pre_grasp_pose", None)),
            "approachVector": cls._vector_to_dict(getattr(candidate, "approach_vector", None)),
            "objectSize": cls._vector_to_dict(getattr(candidate, "object_size", None)),
        }

    @classmethod
    def _pose_stamped_to_dict(cls, pose_stamped: Any) -> Optional[dict]:
        if pose_stamped is None:
            return None
        header = getattr(pose_stamped, "header", None)
        pose = getattr(pose_stamped, "pose", None)
        if pose is None:
            return None
        return {
            "frameId": getattr(header, "frame_id", "") if header is not None else "",
            "stamp": cls._stamp_to_dict(getattr(header, "stamp", None)),
            "position": cls._point_to_dict(getattr(pose, "position", None)),
            "orientation": cls._quaternion_to_dict(getattr(pose, "orientation", None)),
        }

    @staticmethod
    def _stamp_to_dict(stamp: Any) -> dict:
        if stamp is None:
            return {"sec": 0, "nanosec": 0}
        return {"sec": int(getattr(stamp, "sec", 0)), "nanosec": int(getattr(stamp, "nanosec", 0))}

    @staticmethod
    def _point_to_dict(point: Any) -> Optional[dict]:
        if point is None:
            return None
        return {
            "x": float(getattr(point, "x", 0.0)),
            "y": float(getattr(point, "y", 0.0)),
            "z": float(getattr(point, "z", 0.0)),
        }

    @staticmethod
    def _vector_to_dict(vector: Any) -> Optional[dict]:
        if vector is None:
            return None
        return {
            "x": float(getattr(vector, "x", 0.0)),
            "y": float(getattr(vector, "y", 0.0)),
            "z": float(getattr(vector, "z", 0.0)),
        }

    @staticmethod
    def _quaternion_to_dict(quaternion: Any) -> Optional[dict]:
        if quaternion is None:
            return None
        return {
            "x": float(getattr(quaternion, "x", 0.0)),
            "y": float(getattr(quaternion, "y", 0.0)),
            "z": float(getattr(quaternion, "z", 0.0)),
            "w": float(getattr(quaternion, "w", 1.0)),
        }


class _ConsoleNode:
    class _Logger:
        @staticmethod
        def warn(message: str) -> None:
            print(f"warn: {message}")

    @staticmethod
    def get_logger():
        return _ConsoleNode._Logger()

    class _Clock:
        class _Now:
            @staticmethod
            def to_msg():
                class _Stamp:
                    sec = 0
                    nanosec = 0

                return _Stamp()

        @staticmethod
        def now():
            return _ConsoleNode._Clock._Now()

    @staticmethod
    def get_clock():
        return _ConsoleNode._Clock()


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Append a human hardware label for a recorded grasp attempt."
    )
    parser.add_argument("--dataset-dir", default="/home/ascroid/robot_ws/task_logs/grasp_dataset")
    parser.add_argument("--attempt-id", required=True)
    parser.add_argument("--label", required=True, choices=["success", "failure", "unknown"])
    parser.add_argument("--notes", default="")
    parser.add_argument("--operator", default="")
    args = parser.parse_args(argv)

    logger = GraspDatasetLogger(_ConsoleNode(), enabled=True, dataset_dir=args.dataset_dir)
    logger.record_label(
        attempt_id=args.attempt_id,
        label=args.label,
        notes=args.notes,
        operator=args.operator,
    )
    print(f"labeled {args.attempt_id} as {args.label}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
