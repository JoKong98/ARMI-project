#!/usr/bin/env python3
import threading
from dataclasses import dataclass
from typing import Dict, Optional

@dataclass
class TaskContext:
    control_request_id: str
    mission_id: int
    request_id: int
    session_id: int
    robot_id: str
    task_type: str
    ros_request_id: str  # This matches the request_id in ROS messages
    ros_session_id: str

class ControlTaskContextStore:
    def __init__(self):
        self._lock = threading.Lock()
        # Map ros_request_id -> TaskContext
        self._ros_id_map: Dict[str, TaskContext] = {}
        # Map control_request_id -> TaskContext
        self._control_id_map: Dict[str, TaskContext] = {}

    def save(self, context: TaskContext):
        with self._lock:
            self._ros_id_map[context.ros_request_id] = context
            self._control_id_map[context.control_request_id] = context

    def find_by_ros_request_id(self, ros_request_id: str) -> Optional[TaskContext]:
        with self._lock:
            return self._ros_id_map.get(ros_request_id)

    def find_by_control_request_id(self, control_request_id: str) -> Optional[TaskContext]:
        with self._lock:
            return self._control_id_map.get(control_request_id)

    def remove_by_control_request_id(self, control_request_id: str):
        with self._lock:
            context = self._control_id_map.pop(control_request_id, None)
            if context:
                self._ros_id_map.pop(context.ros_request_id, None)

    def remove_by_ros_request_id(self, ros_request_id: str):
        with self._lock:
            context = self._ros_id_map.pop(ros_request_id, None)
            if context:
                self._control_id_map.pop(context.control_request_id, None)
