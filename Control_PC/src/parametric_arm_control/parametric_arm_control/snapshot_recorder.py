#!/usr/bin/env python3
import os
import re
import threading
import time
from typing import Optional

import numpy as np
from sensor_msgs.msg import Image

from parametric_arm_control.task_types import TaskContext, TaskState


class SnapshotRecorder:
    def __init__(
        self,
        node,
        image_topic: str = "/recognized_objects/annotated_image",
        snapshot_dir: str = "/home/ascroid/robot_ws/task_logs/snapshots",
        enabled: bool = True,
    ):
        self.node = node
        self.enabled = bool(enabled)
        self.snapshot_dir = os.path.expanduser(snapshot_dir)
        self._lock = threading.Lock()
        self._latest_image: Optional[Image] = None

        if self.enabled:
            os.makedirs(self.snapshot_dir, exist_ok=True)
            self.subscription = node.create_subscription(
                Image, image_topic, self._handle_image, 10
            )
        else:
            self.subscription = None

    def save_snapshot(self, context: TaskContext, state: TaskState) -> str:
        if not self.enabled:
            return ""

        with self._lock:
            image = self._latest_image
        if image is None:
            return ""

        filename = (
            f"{int(time.time() * 1000)}_"
            f"{self._safe_name(context.request_id)}_"
            f"{self._safe_name(state.value)}.png"
        )
        path = os.path.join(self.snapshot_dir, filename)
        try:
            array = self._image_to_array(image)
            self._write_png(path, array, image.encoding)
            return path
        except Exception as error:
            self.node.get_logger().warn(f"Failed to save snapshot: {error}")
            return ""

    def _handle_image(self, image: Image) -> None:
        with self._lock:
            self._latest_image = image

    @staticmethod
    def _image_to_array(image: Image) -> np.ndarray:
        encoding = image.encoding.lower()
        channels = 1
        dtype = np.uint8
        if encoding in ("rgb8", "bgr8"):
            channels = 3
        elif encoding in ("rgba8", "bgra8"):
            channels = 4
        elif encoding in ("mono8", "8uc1"):
            channels = 1
        elif encoding in ("mono16", "16uc1"):
            channels = 1
            dtype = np.uint16
        else:
            raise ValueError(f"Unsupported snapshot image encoding: {image.encoding}")

        expected_row_bytes = image.width * channels * np.dtype(dtype).itemsize
        raw = np.frombuffer(image.data, dtype=dtype)
        if image.step == expected_row_bytes:
            if channels == 1:
                return raw.reshape((image.height, image.width)).copy()
            return raw.reshape((image.height, image.width, channels)).copy()

        row_items = image.step // np.dtype(dtype).itemsize
        padded = raw.reshape((image.height, row_items))
        cropped = padded[:, : image.width * channels]
        if channels == 1:
            return cropped.reshape((image.height, image.width)).copy()
        return cropped.reshape((image.height, image.width, channels)).copy()

    @staticmethod
    def _write_png(path: str, array: np.ndarray, encoding: str) -> None:
        try:
            import cv2
        except ImportError as error:
            raise RuntimeError("OpenCV is required to write PNG snapshots") from error

        encoding = encoding.lower()
        output = array
        if encoding == "rgb8":
            output = cv2.cvtColor(array, cv2.COLOR_RGB2BGR)
        elif encoding == "rgba8":
            output = cv2.cvtColor(array, cv2.COLOR_RGBA2BGRA)
        elif encoding in ("bgr8", "bgra8", "mono8", "8uc1", "mono16", "16uc1"):
            output = array
        else:
            raise ValueError(f"Unsupported snapshot image encoding: {encoding}")

        if not cv2.imwrite(path, output):
            raise RuntimeError(f"cv2.imwrite returned false for {path}")

    @staticmethod
    def _safe_name(value: str) -> str:
        cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", value.strip())
        return cleaned[:80] if cleaned else "task"

