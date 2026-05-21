#!/usr/bin/env python3
from __future__ import annotations

import os
import threading
import time
from datetime import datetime
from typing import Optional

import numpy as np
import rclpy
import yaml
from parametric_arm_interfaces.srv import GoToNamedPose
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import PointCloud2
from sensor_msgs_py import point_cloud2
from std_msgs.msg import Header, String
from std_srvs.srv import Trigger
from tf2_ros import Buffer, TransformException, TransformListener

from parametric_arm_control.static_obstacle_snapshot import quaternion_to_matrix


class EnvironmentScanRecorder(Node):
    """Collect a multi-view point-cloud map while the arm visits scan poses."""

    def __init__(self):
        super().__init__("environment_scan_recorder")
        self.callback_group = ReentrantCallbackGroup()

        self.point_cloud_topic = self.declare_parameter(
            "point_cloud_topic", "/camera/camera/depth/color/points"
        ).value
        self.target_frame = self.declare_parameter("target_frame", "base_link").value
        self.scan_service = self.declare_parameter(
            "scan_service", "/scan_environment"
        ).value
        self.start_capture_service = self.declare_parameter(
            "start_capture_service", "/start_environment_scan_capture"
        ).value
        self.stop_capture_service = self.declare_parameter(
            "stop_capture_service", "/stop_environment_scan_capture"
        ).value
        self.status_topic = self.declare_parameter(
            "status_topic", "/environment_scan_status"
        ).value
        self.named_pose_service = self.declare_parameter(
            "named_pose_service", "/go_to_named_pose"
        ).value
        raw_scan_pose_names = self.declare_parameter(
            "scan_pose_names",
            "sweep_left,sweep_center_high,sweep_right",
        ).value
        self.scan_pose_names = self._normalize_name_list(raw_scan_pose_names)
        self.pose_duration = float(self.declare_parameter("pose_duration", 4.0).value)
        self.pose_timeout_padding = float(
            self.declare_parameter("pose_timeout_padding", 18.0).value
        )
        self.settle_time_sec = float(
            self.declare_parameter("settle_time_sec", 0.5).value
        )
        self.capture_time_per_pose_sec = float(
            self.declare_parameter("capture_time_per_pose_sec", 1.0).value
        )
        self.capture_during_motion = bool(
            self.declare_parameter("capture_during_motion", True).value
        )
        self.motion_only = bool(self.declare_parameter("motion_only", False).value)
        self.capture_min_period_sec = float(
            self.declare_parameter("capture_min_period_sec", 0.10).value
        )
        self.map_dir = os.path.expanduser(
            self.declare_parameter(
                "map_dir", "/home/ascroid/robot_ws/task_logs/environment_maps"
            ).value
        )
        self.map_prefix = self.declare_parameter(
            "map_prefix", "environment_map"
        ).value
        self.save_raw_npz = bool(self.declare_parameter("save_raw_npz", True).value)
        self.save_ply = bool(self.declare_parameter("save_ply", True).value)
        self.storage_voxel_size = float(
            self.declare_parameter("storage_voxel_size", 0.005).value
        )
        self.live_preview_enabled = bool(
            self.declare_parameter("live_preview_enabled", True).value
        )
        self.live_preview_topic = self.declare_parameter(
            "live_preview_topic", "/environment_scan_preview_cloud"
        ).value
        self.live_preview_rate_hz = float(
            self.declare_parameter("live_preview_rate_hz", 2.0).value
        )
        self.live_preview_voxel_size = float(
            self.declare_parameter("live_preview_voxel_size", 0.015).value
        )
        self.live_preview_max_points = int(
            self.declare_parameter("live_preview_max_points", 120000).value
        )
        self.max_points_per_cloud = int(
            self.declare_parameter("max_points_per_cloud", 120000).value
        )
        self.max_total_points = int(
            self.declare_parameter("max_total_points", 0).value
        )
        self.ignore_bottom_fraction = float(
            self.declare_parameter("ignore_bottom_fraction", 0.10).value
        )
        self.min_saved_points = int(
            self.declare_parameter("min_saved_points", 1000).value
        )

        self.roi_x_min = float(self.declare_parameter("roi_x_min", -0.20).value)
        self.roi_x_max = float(self.declare_parameter("roi_x_max", 0.80).value)
        self.roi_y_min = float(self.declare_parameter("roi_y_min", -0.70).value)
        self.roi_y_max = float(self.declare_parameter("roi_y_max", 0.70).value)
        self.roi_z_min = float(self.declare_parameter("roi_z_min", 0.0).value)
        self.roi_z_max = float(self.declare_parameter("roi_z_max", 1.20).value)
        self.max_xy_radius = float(self.declare_parameter("max_xy_radius", 0.90).value)
        self.max_3d_radius = float(self.declare_parameter("max_3d_radius", 1.20).value)
        self.workspace_filter_enabled = bool(
            self.declare_parameter("workspace_filter_enabled", True).value
        )
        self.workspace_x_min = float(self.declare_parameter("workspace_x_min", -0.25).value)
        self.workspace_x_max = float(self.declare_parameter("workspace_x_max", 0.75).value)
        self.workspace_y_min = float(self.declare_parameter("workspace_y_min", -0.55).value)
        self.workspace_y_max = float(self.declare_parameter("workspace_y_max", 0.75).value)
        self.workspace_z_min = float(self.declare_parameter("workspace_z_min", 0.02).value)
        self.workspace_z_max = float(self.declare_parameter("workspace_z_max", 0.85).value)
        self.workspace_max_xy_radius = float(
            self.declare_parameter("workspace_max_xy_radius", 0.80).value
        )
        self.workspace_max_3d_radius = float(
            self.declare_parameter("workspace_max_3d_radius", 1.00).value
        )

        self.tf_buffer = Buffer(cache_time=Duration(seconds=10.0))
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.named_pose_client = self.create_client(
            GoToNamedPose, self.named_pose_service, callback_group=self.callback_group
        )
        self.status_publisher = self.create_publisher(String, self.status_topic, 10)
        self.live_preview_publisher = None
        self.live_preview_timer = None
        if self.live_preview_enabled:
            self.live_preview_publisher = self.create_publisher(
                PointCloud2, self.live_preview_topic, 2
            )
            preview_period = 1.0 / max(self.live_preview_rate_hz, 0.1)
            self.live_preview_timer = self.create_timer(
                preview_period,
                self._publish_live_preview,
                callback_group=self.callback_group,
            )
        self.scan_server = self.create_service(
            Trigger,
            self.scan_service,
            self._handle_scan,
            callback_group=self.callback_group,
        )
        self.start_capture_server = self.create_service(
            Trigger,
            self.start_capture_service,
            self._handle_start_capture,
            callback_group=self.callback_group,
        )
        self.stop_capture_server = self.create_service(
            Trigger,
            self.stop_capture_service,
            self._handle_stop_capture,
            callback_group=self.callback_group,
        )

        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.cloud_subscription = self.create_subscription(
            PointCloud2,
            self.point_cloud_topic,
            self._handle_cloud,
            qos,
            callback_group=self.callback_group,
        )

        self._lock = threading.Lock()
        self._scan_active = False
        self._capture_chunks: list[np.ndarray] = []
        self._received_cloud_count = 0
        self._captured_cloud_count = 0
        self._discarded_cloud_count = 0
        self._capture_limit_reached_logged = False
        self._last_capture_wall_time = 0.0
        self._latest_cloud: Optional[PointCloud2] = None
        self._manual_started_at: Optional[datetime] = None

        self.get_logger().info(
            f"Environment scan recorder ready. Call {self.scan_service}; "
            f"manual={self.start_capture_service}->{self.stop_capture_service}; "
            f"poses={self.scan_pose_names}, map_dir={self.map_dir}"
        )

    def _handle_cloud(self, cloud: PointCloud2) -> None:
        self._latest_cloud = cloud
        with self._lock:
            self._received_cloud_count += 1
            active = self._scan_active
            elapsed = time.monotonic() - self._last_capture_wall_time
            if not active or elapsed < self.capture_min_period_sec:
                return
            self._last_capture_wall_time = time.monotonic()

        points = self._cloud_to_target_points(cloud)
        if points is None or points.size == 0:
            with self._lock:
                self._discarded_cloud_count += 1
            return

        with self._lock:
            if self.max_total_points > 0:
                current_total = sum(chunk.shape[0] for chunk in self._capture_chunks)
                remaining = self.max_total_points - current_total
                if remaining <= 0:
                    self._discarded_cloud_count += 1
                    if not self._capture_limit_reached_logged:
                        self._capture_limit_reached_logged = True
                        self.get_logger().warn(
                            "Environment scan reached max_total_points=%d; "
                            "discarding additional clouds. Set max_total_points:=0 "
                            "for unlimited capture."
                            % self.max_total_points
                        )
                    return
                if points.shape[0] > remaining:
                    points = points[:remaining]
            self._capture_chunks.append(points.astype(np.float32, copy=False))
            self._captured_cloud_count += 1

    def _handle_scan(self, _request, response):
        if not self.scan_pose_names:
            return self._finish_response(response, False, "scan_pose_names is empty.")
        if not self.named_pose_client.wait_for_service(timeout_sec=2.0):
            return self._finish_response(
                response,
                False,
                f"Service is not available: {self.named_pose_service}",
            )

        with self._lock:
            if self._scan_active:
                return self._finish_response(response, False, "Environment scan is already running.")
            self._scan_active = self.capture_during_motion
            self._capture_chunks = []
            self._received_cloud_count = 0
            self._captured_cloud_count = 0
            self._discarded_cloud_count = 0
            self._capture_limit_reached_logged = False
            self._last_capture_wall_time = 0.0

        started_at = datetime.now()
        self._clear_live_preview()
        self._publish_status(f"Environment scan started: poses={self.scan_pose_names}")
        try:
            for pose_name in self.scan_pose_names:
                if self.capture_during_motion:
                    self._publish_status(f"Scanning while moving to '{pose_name}'.")
                else:
                    self._set_capture_active(False)
                success, message = self._move_to_named_pose(pose_name)
                if not success:
                    return self._finish_response(
                        response,
                        False,
                        f"Failed to reach scan pose '{pose_name}': {message}",
                    )
                if self.settle_time_sec > 0.0:
                    time.sleep(self.settle_time_sec)
                if self.capture_time_per_pose_sec > 0.0:
                    self._set_capture_active(True)
                    self._publish_status(f"Capturing at scan pose '{pose_name}'.")
                    time.sleep(self.capture_time_per_pose_sec)
                    self._set_capture_active(self.capture_during_motion)
        finally:
            with self._lock:
                self._scan_active = False
            self._publish_live_preview(force=True)

        if self.motion_only:
            message = (
                "Completed environment scan motion preview without point-cloud capture: "
                f"poses={self.scan_pose_names}"
            )
            self._publish_status(message)
            return self._finish_response(response, True, message)

        points = self._collected_points()
        if points.shape[0] < self.min_saved_points:
            return self._finish_response(
                response,
                False,
                self._not_enough_points_message(points.shape[0]),
            )

        map_points = self._voxel_downsample(points, self.storage_voxel_size)
        paths = self._save_map(points, map_points, started_at)
        message = (
            f"Saved environment map with raw_points={points.shape[0]}, "
            f"map_points={map_points.shape[0]}, clouds={self._captured_cloud_count}, "
            f"discarded_clouds={self._discarded_cloud_count}: {paths['metadata']}"
        )
        self._publish_status(message)
        self.get_logger().info(message)
        return self._finish_response(response, True, message)

    def _handle_start_capture(self, _request, response):
        with self._lock:
            if self._scan_active:
                return self._finish_response(
                    response, False, "Environment scan capture is already running."
                )
            self._scan_active = True
            self._capture_chunks = []
            self._received_cloud_count = 0
            self._captured_cloud_count = 0
            self._discarded_cloud_count = 0
            self._capture_limit_reached_logged = False
            self._last_capture_wall_time = 0.0
            self._manual_started_at = datetime.now()

        self._clear_live_preview()
        message = (
            "Manual environment scan capture started. Move the arm by hand while "
            "joint states and the depth camera remain active, then call "
            f"{self.stop_capture_service}."
        )
        self._publish_status(message)
        return self._finish_response(response, True, message)

    def _handle_stop_capture(self, _request, response):
        with self._lock:
            if not self._scan_active:
                return self._finish_response(
                    response, False, "Environment scan capture is not running."
                )
            self._scan_active = False
            started_at = self._manual_started_at or datetime.now()
            self._manual_started_at = None

        self._publish_live_preview(force=True)
        if self.motion_only:
            message = "Stopped manual environment scan preview without saving a map."
            self._publish_status(message)
            return self._finish_response(response, True, message)

        points = self._collected_points()
        if points.shape[0] < self.min_saved_points:
            return self._finish_response(
                response,
                False,
                self._not_enough_points_message(points.shape[0]),
            )

        map_points = self._voxel_downsample(points, self.storage_voxel_size)
        paths = self._save_map(points, map_points, started_at)
        message = (
            f"Saved manual environment map with raw_points={points.shape[0]}, "
            f"map_points={map_points.shape[0]}, clouds={self._captured_cloud_count}, "
            f"discarded_clouds={self._discarded_cloud_count}: {paths['metadata']}"
        )
        self._publish_status(message)
        self.get_logger().info(message)
        return self._finish_response(response, True, message)

    def _move_to_named_pose(self, pose_name: str) -> tuple[bool, str]:
        request = GoToNamedPose.Request()
        request.name = pose_name
        request.duration = self.pose_duration
        request.wait = True
        future = self.named_pose_client.call_async(request)
        deadline = time.monotonic() + max(self.pose_duration + self.pose_timeout_padding, 5.0)
        while rclpy.ok() and not future.done() and time.monotonic() < deadline:
            time.sleep(0.02)
        if not future.done():
            return False, "timed out waiting for named pose service response"
        result = future.result()
        if result is None:
            return False, "named pose service returned no response"
        return bool(result.success), result.message

    def _cloud_to_target_points(self, cloud: PointCloud2) -> Optional[np.ndarray]:
        source_frame = cloud.header.frame_id
        if not source_frame:
            return None
        try:
            stamp = Time.from_msg(cloud.header.stamp)
            transform = self.tf_buffer.lookup_transform(
                self.target_frame,
                source_frame,
                stamp,
                timeout=Duration(seconds=0.20),
            )
        except TransformException as error:
            self.get_logger().warn(
                f"Skipping cloud; missing TF {source_frame} -> {self.target_frame}: {error}",
                throttle_duration_sec=2.0,
            )
            return None

        xyz = self._cloud_to_xyz_with_image_crop(cloud)
        if xyz.size == 0:
            return None
        if xyz.shape[0] > self.max_points_per_cloud:
            step = max(1, xyz.shape[0] // self.max_points_per_cloud)
            xyz = xyz[::step]
        transformed = self._transform_points(xyz, transform.transform)
        return self._filter_roi(transformed)

    def _cloud_to_xyz_with_image_crop(self, cloud: PointCloud2) -> np.ndarray:
        ignore_bottom = max(0.0, min(0.95, float(self.ignore_bottom_fraction)))
        if ignore_bottom > 0.0 and cloud.height > 1 and cloud.width > 1:
            points = point_cloud2.read_points(
                cloud,
                field_names=["x", "y", "z"],
                skip_nans=False,
                reshape_organized_cloud=True,
            )
            cutoff_row = int(round(int(cloud.height) * (1.0 - ignore_bottom)))
            cutoff_row = max(0, min(int(cloud.height), cutoff_row))
            points = points[:cutoff_row, :]
            xyz = self._points_to_xyz(points).reshape((-1, 3))
            finite = np.isfinite(xyz).all(axis=1)
            return xyz[finite]

        points = point_cloud2.read_points(
            cloud, field_names=["x", "y", "z"], skip_nans=True
        )
        if points.size == 0:
            return np.empty((0, 3), dtype=np.float64)
        return self._points_to_xyz(points).reshape((-1, 3))

    def _collected_points(self) -> np.ndarray:
        with self._lock:
            if not self._capture_chunks:
                return np.empty((0, 3), dtype=np.float64)
            return np.concatenate(self._capture_chunks, axis=0)

    def _not_enough_points_message(self, point_count: int) -> str:
        with self._lock:
            received = self._received_cloud_count
            captured_clouds = self._captured_cloud_count
            discarded = self._discarded_cloud_count
        if received == 0:
            return (
                f"Only captured {point_count} point(s); need at least "
                f"{self.min_saved_points}. No PointCloud2 messages were received "
                f"on {self.point_cloud_topic} while capture was active."
            )
        return (
            f"Only captured {point_count} point(s); need at least {self.min_saved_points}. "
            f"Received_clouds={received}, accepted_clouds={captured_clouds}, "
            f"discarded_clouds={discarded}. Check TF to {self.target_frame} and ROI/workspace filters."
        )

    def _publish_live_preview(self, force: bool = False) -> None:
        if not self.live_preview_enabled or self.live_preview_publisher is None:
            return

        with self._lock:
            active = self._scan_active
            if not force and not active:
                return
            if not self._capture_chunks:
                points = np.empty((0, 3), dtype=np.float64)
            else:
                points = np.concatenate(self._capture_chunks, axis=0)

        if points.size:
            points = self._voxel_downsample(points, self.live_preview_voxel_size)
            if self.live_preview_max_points > 0 and points.shape[0] > self.live_preview_max_points:
                step = max(1, points.shape[0] // self.live_preview_max_points)
                points = points[::step]

        self._publish_preview_points(points)

    def _clear_live_preview(self) -> None:
        if not self.live_preview_enabled or self.live_preview_publisher is None:
            return
        self._publish_preview_points(np.empty((0, 3), dtype=np.float64))

    def _publish_preview_points(self, points: np.ndarray) -> None:
        header = Header()
        header.stamp = self.get_clock().now().to_msg()
        header.frame_id = self.target_frame
        cloud = point_cloud2.create_cloud_xyz32(
            header,
            points.astype(np.float32, copy=False).tolist(),
        )
        self.live_preview_publisher.publish(cloud)

    def _set_capture_active(self, active: bool) -> None:
        with self._lock:
            self._scan_active = active
            if active:
                self._last_capture_wall_time = 0.0

    def _save_map(
        self, raw_points: np.ndarray, map_points: np.ndarray, started_at: datetime
    ) -> dict[str, str]:
        os.makedirs(self.map_dir, exist_ok=True)
        stamp = started_at.strftime("%Y%m%d_%H%M%S")
        base_path = os.path.join(self.map_dir, f"{self.map_prefix}_{stamp}")
        paths = {"metadata": f"{base_path}.yaml"}
        if self.save_raw_npz:
            paths["npz"] = f"{base_path}.npz"
            np.savez_compressed(
                paths["npz"],
                raw_points=raw_points.astype(np.float32),
                map_points=map_points.astype(np.float32),
            )
        if self.save_ply:
            paths["ply"] = f"{base_path}.ply"
            self._write_ascii_ply(paths["ply"], map_points)
        metadata = {
            "target_frame": self.target_frame,
            "point_cloud_topic": self.point_cloud_topic,
            "scan_pose_names": list(self.scan_pose_names),
            "started_at": started_at.isoformat(timespec="seconds"),
            "raw_point_count": int(raw_points.shape[0]),
            "map_point_count": int(map_points.shape[0]),
            "storage_voxel_size": float(self.storage_voxel_size),
            "max_points_per_cloud": int(self.max_points_per_cloud),
            "max_total_points": int(self.max_total_points),
            "captured_cloud_count": int(self._captured_cloud_count),
            "received_cloud_count": int(self._received_cloud_count),
            "discarded_cloud_count": int(self._discarded_cloud_count),
            "roi": {
                "x": [self.roi_x_min, self.roi_x_max],
                "y": [self.roi_y_min, self.roi_y_max],
                "z": [self.roi_z_min, self.roi_z_max],
                "max_xy_radius": self.max_xy_radius,
                "max_3d_radius": self.max_3d_radius,
            },
            "workspace_filter": {
                "enabled": self.workspace_filter_enabled,
                "x": [self.workspace_x_min, self.workspace_x_max],
                "y": [self.workspace_y_min, self.workspace_y_max],
                "z": [self.workspace_z_min, self.workspace_z_max],
                "max_xy_radius": self.workspace_max_xy_radius,
                "max_3d_radius": self.workspace_max_3d_radius,
            },
            "files": {key: value for key, value in paths.items() if key != "metadata"},
        }
        with open(paths["metadata"], "w", encoding="utf-8") as stream:
            yaml.safe_dump(metadata, stream, sort_keys=False, allow_unicode=True)
        return paths

    @staticmethod
    def _finish_response(response, success: bool, message: str):
        response.success = success
        response.message = message
        return response

    def _publish_status(self, text: str) -> None:
        message = String()
        message.data = text
        self.status_publisher.publish(message)
        self.get_logger().info(text)

    @staticmethod
    def _normalize_name_list(value) -> list[str]:
        if isinstance(value, str):
            tokens = value.split(",")
        else:
            tokens = list(value)
        return [str(token).strip() for token in tokens if str(token).strip()]

    @staticmethod
    def _points_to_xyz(points: np.ndarray) -> np.ndarray:
        if points.dtype.names:
            return np.stack((points["x"], points["y"], points["z"]), axis=-1).astype(
                np.float64, copy=False
            )
        return np.asarray(points, dtype=np.float64)

    @staticmethod
    def _transform_points(points: np.ndarray, transform) -> np.ndarray:
        translation = np.array(
            [transform.translation.x, transform.translation.y, transform.translation.z],
            dtype=np.float64,
        )
        rotation = quaternion_to_matrix(
            transform.rotation.x,
            transform.rotation.y,
            transform.rotation.z,
            transform.rotation.w,
        )
        return points @ rotation.T + translation

    def _filter_roi(self, points: np.ndarray) -> np.ndarray:
        finite = np.isfinite(points).all(axis=1)
        mask = (
            finite
            & (points[:, 0] >= self.roi_x_min)
            & (points[:, 0] <= self.roi_x_max)
            & (points[:, 1] >= self.roi_y_min)
            & (points[:, 1] <= self.roi_y_max)
            & (points[:, 2] >= self.roi_z_min)
            & (points[:, 2] <= self.roi_z_max)
        )
        if self.max_xy_radius > 0.0:
            mask &= np.linalg.norm(points[:, :2], axis=1) <= self.max_xy_radius
        if self.max_3d_radius > 0.0:
            mask &= np.linalg.norm(points, axis=1) <= self.max_3d_radius
        if self.workspace_filter_enabled:
            mask &= (
                (points[:, 0] >= self.workspace_x_min)
                & (points[:, 0] <= self.workspace_x_max)
                & (points[:, 1] >= self.workspace_y_min)
                & (points[:, 1] <= self.workspace_y_max)
                & (points[:, 2] >= self.workspace_z_min)
                & (points[:, 2] <= self.workspace_z_max)
            )
            if self.workspace_max_xy_radius > 0.0:
                mask &= (
                    np.linalg.norm(points[:, :2], axis=1)
                    <= self.workspace_max_xy_radius
                )
            if self.workspace_max_3d_radius > 0.0:
                mask &= np.linalg.norm(points, axis=1) <= self.workspace_max_3d_radius
        return points[mask]

    @staticmethod
    def _voxel_downsample(points: np.ndarray, voxel_size: float) -> np.ndarray:
        if voxel_size <= 0.0 or points.size == 0:
            return points
        voxel_indices = np.floor(points / voxel_size).astype(np.int64)
        _, unique_indices = np.unique(voxel_indices, axis=0, return_index=True)
        return points[np.sort(unique_indices)]

    @staticmethod
    def _write_ascii_ply(path: str, points: np.ndarray) -> None:
        with open(path, "w", encoding="ascii") as stream:
            stream.write("ply\n")
            stream.write("format ascii 1.0\n")
            stream.write(f"element vertex {points.shape[0]}\n")
            stream.write("property float x\n")
            stream.write("property float y\n")
            stream.write("property float z\n")
            stream.write("end_header\n")
            np.savetxt(stream, points, fmt="%.6f %.6f %.6f")


def main(args=None):
    rclpy.init(args=args)
    node = EnvironmentScanRecorder()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        executor.shutdown()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
