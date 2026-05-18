#!/usr/bin/env python3
import json
import os
import threading
import time
from typing import Iterable, Optional

from geometry_msgs.msg import Point


class ObjectMemoryStore:
    """Small JSON-backed store for remembered object origin poses."""

    def __init__(self, path: str):
        self.path = os.path.expanduser(str(path))
        self._lock = threading.Lock()

    def remember_origin(
        self,
        keys: Iterable[str],
        label: str,
        point: Point,
        frame_id: str,
        request_id: str,
        session_id: str,
        stored_at: str,
    ) -> None:
        clean_keys = self._unique_normalized(keys)
        if not clean_keys:
            return

        record = {
            "label": str(label or ""),
            "frameId": str(frame_id or "base_link"),
            "originalPose": self._point_to_dict(point),
            "sourceRequestId": str(request_id or ""),
            "sessionId": str(session_id or ""),
            "storedAt": str(stored_at or ""),
            "updatedUnix": time.time(),
        }

        with self._lock:
            data = self._load_unlocked()
            objects = data.setdefault("objects", {})
            for key in clean_keys:
                objects[key] = dict(record, key=key)
            self._save_unlocked(data)

    def lookup_origin(self, keys: Iterable[str]) -> Optional[dict]:
        with self._lock:
            objects = self._load_unlocked().get("objects", {})
            for key in self._unique_normalized(keys):
                record = objects.get(key)
                if isinstance(record, dict):
                    return record
        return None

    def mark_returned(self, keys: Iterable[str], request_id: str) -> None:
        with self._lock:
            data = self._load_unlocked()
            objects = data.setdefault("objects", {})
            changed = False
            for key in self._unique_normalized(keys):
                record = objects.get(key)
                if not isinstance(record, dict):
                    continue
                record["storedAt"] = "original"
                record["lastReturnRequestId"] = str(request_id or "")
                record["returnedUnix"] = time.time()
                changed = True
            if changed:
                self._save_unlocked(data)

    @staticmethod
    def point_from_record(record: dict) -> Optional[Point]:
        pose = record.get("originalPose") if isinstance(record, dict) else None
        if not isinstance(pose, dict):
            return None
        try:
            point = Point()
            point.x = float(pose["x"])
            point.y = float(pose["y"])
            point.z = float(pose["z"])
            return point
        except (KeyError, TypeError, ValueError):
            return None

    @classmethod
    def lookup_keys(cls, target_item: str, labels: Iterable[str]) -> list[str]:
        return [target_item, *labels]

    @staticmethod
    def _normalize(value: str) -> str:
        return " ".join(str(value or "").strip().casefold().split())

    @classmethod
    def _unique_normalized(cls, values: Iterable[str]) -> list[str]:
        seen = set()
        keys = []
        for value in values:
            key = cls._normalize(value)
            if not key or key in seen:
                continue
            seen.add(key)
            keys.append(key)
        return keys

    @staticmethod
    def _point_to_dict(point: Point) -> dict:
        return {
            "x": float(point.x),
            "y": float(point.y),
            "z": float(point.z),
        }

    def _load_unlocked(self) -> dict:
        if not self.path or not os.path.exists(self.path):
            return {"objects": {}}
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                data.setdefault("objects", {})
                return data
        except (OSError, json.JSONDecodeError):
            pass
        return {"objects": {}}

    def _save_unlocked(self, data: dict) -> None:
        directory = os.path.dirname(self.path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        temp_path = f"{self.path}.tmp"
        with open(temp_path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temp_path, self.path)
