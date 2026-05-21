#!/usr/bin/env python3
from __future__ import annotations

import glob
import os
import threading
from pathlib import Path
from typing import Optional

import numpy as np
import rclpy
import yaml
from geometry_msgs.msg import Pose
from moveit_msgs.msg import CollisionObject, PlanningScene
from moveit_msgs.srv import ApplyPlanningScene
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from shape_msgs.msg import SolidPrimitive
from std_msgs.msg import String
from std_srvs.srv import Trigger
from visualization_msgs.msg import Marker, MarkerArray


class EnvironmentMapCollisionLoader(Node):
    """Load a saved environment scan map into the MoveIt planning scene."""

    def __init__(self):
        super().__init__("environment_map_collision_loader")
        self.callback_group = ReentrantCallbackGroup()

        self.map_path = os.path.expanduser(
            str(self.declare_parameter("map_path", "").value)
        )
        self.map_dir = os.path.expanduser(
            str(
                self.declare_parameter(
                    "map_dir", "/home/ascroid/robot_ws/task_logs/environment_maps"
                ).value
            )
        )
        self.target_frame_override = str(
            self.declare_parameter("target_frame", "").value
        )
        self.object_id = str(
            self.declare_parameter("object_id", "environment_static_map").value
        )
        self.apply_service = str(
            self.declare_parameter("apply_service", "/apply_planning_scene").value
        )
        self.collision_object_topic = str(
            self.declare_parameter("collision_object_topic", "/collision_object").value
        )
        self.marker_topic = str(
            self.declare_parameter("marker_topic", "/environment_map_collision_markers").value
        )
        self.status_topic = str(
            self.declare_parameter("status_topic", "/environment_map_collision_status").value
        )
        self.apply_map_service = str(
            self.declare_parameter("apply_map_service", "/apply_environment_map").value
        )
        self.clear_map_service = str(
            self.declare_parameter("clear_map_service", "/clear_environment_map").value
        )
        self.voxel_size = float(self.declare_parameter("voxel_size", 0.025).value)
        self.box_padding = float(self.declare_parameter("box_padding", 0.002).value)
        self.max_boxes = int(self.declare_parameter("max_boxes", 500).value)
        self.min_points = int(self.declare_parameter("min_points", 100).value)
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
        self.publish_repetitions = int(
            self.declare_parameter("publish_repetitions", 3).value
        )
        self.apply_scene_timeout_sec = float(
            self.declare_parameter("apply_scene_timeout_sec", 2.0).value
        )
        self.require_apply_service = bool(
            self.declare_parameter("require_apply_service", False).value
        )
        self.auto_apply_on_start = bool(
            self.declare_parameter("auto_apply_on_start", False).value
        )

        self.collision_publisher = self.create_publisher(
            CollisionObject, self.collision_object_topic, 10
        )
        self.marker_publisher = self.create_publisher(MarkerArray, self.marker_topic, 10)
        self.status_publisher = self.create_publisher(String, self.status_topic, 10)
        self.apply_scene_client = self.create_client(
            ApplyPlanningScene, self.apply_service, callback_group=self.callback_group
        )
        self.apply_server = self.create_service(
            Trigger,
            self.apply_map_service,
            self._handle_apply,
            callback_group=self.callback_group,
        )
        self.clear_server = self.create_service(
            Trigger,
            self.clear_map_service,
            self._handle_clear,
            callback_group=self.callback_group,
        )

        self.get_logger().info(
            f"Environment map collision loader ready. apply={self.apply_map_service}, "
            f"clear={self.clear_map_service}, map_dir={self.map_dir}"
        )
        if self.auto_apply_on_start:
            self.create_timer(1.0, self._auto_apply_once, callback_group=self.callback_group)
            self._auto_apply_done = False
        else:
            self._auto_apply_done = True

    def _auto_apply_once(self) -> None:
        if self._auto_apply_done:
            return
        self._auto_apply_done = True
        success, message = self._apply_map()
        if success:
            self.get_logger().info(message)
        else:
            self.get_logger().warn(message)

    def _handle_apply(self, _request, response):
        success, message = self._apply_map()
        response.success = success
        response.message = message
        return response

    def _handle_clear(self, _request, response):
        collision_object = CollisionObject()
        collision_object.header.frame_id = self.target_frame_override or "base_link"
        collision_object.id = self.object_id
        collision_object.operation = CollisionObject.REMOVE
        self._publish_collision_object(collision_object)
        self._apply_collision_object(collision_object)
        self._publish_markers(np.empty((0, 3), dtype=np.float64), collision_object.header.frame_id)
        message = f"Removed environment map collision object '{self.object_id}'."
        self._publish_status(message)
        response.success = True
        response.message = message
        return response

    def _apply_map(self) -> tuple[bool, str]:
        metadata_path = self._resolve_metadata_path()
        if metadata_path is None:
            return False, f"No environment map metadata found in {self.map_dir}."

        try:
            metadata = self._load_metadata(metadata_path)
            points = self._load_map_points(metadata_path, metadata)
            points = self._filter_workspace(points)
        except (OSError, ValueError, yaml.YAMLError) as error:
            return False, f"Failed to load environment map '{metadata_path}': {error}"

        if points.shape[0] < self.min_points:
            return (
                False,
                f"Environment map has too few points: {points.shape[0]} < {self.min_points}.",
            )

        centers = self._voxelize(points)
        target_frame = (
            self.target_frame_override
            or str(metadata.get("target_frame") or "base_link")
        )
        collision_object = self._make_collision_object(centers, target_frame)
        self._publish_collision_object(collision_object)
        applied = self._apply_collision_object(collision_object)
        self._publish_markers(centers, target_frame)

        if not applied and self.require_apply_service:
            return False, f"Failed to apply environment map through {self.apply_service}."

        message = (
            f"Applied environment map '{metadata_path}' as '{self.object_id}' with "
            f"points={points.shape[0]}, boxes={centers.shape[0]}, "
            f"voxel={self.voxel_size:.3f}m."
        )
        if not applied:
            message += f" Published on {self.collision_object_topic}; apply service unavailable."
        self._publish_status(message)
        return True, message

    def _resolve_metadata_path(self) -> Optional[str]:
        if self.map_path:
            path = os.path.expanduser(self.map_path)
            if os.path.isdir(path):
                return self._latest_metadata(path)
            return path
        return self._latest_metadata(self.map_dir)

    @staticmethod
    def _latest_metadata(directory: str) -> Optional[str]:
        candidates = glob.glob(os.path.join(os.path.expanduser(directory), "*.yaml"))
        if not candidates:
            return None
        return max(candidates, key=os.path.getmtime)

    @staticmethod
    def _load_metadata(path: str) -> dict:
        with open(path, "r", encoding="utf-8") as stream:
            data = yaml.safe_load(stream) or {}
        if not isinstance(data, dict):
            raise ValueError("metadata root is not a mapping")
        return data

    def _load_map_points(self, metadata_path: str, metadata: dict) -> np.ndarray:
        files = metadata.get("files") or {}
        npz_path = self._resolve_data_file(metadata_path, files.get("npz"))
        if npz_path:
            with np.load(npz_path) as data:
                if "map_points" not in data:
                    raise ValueError(f"{npz_path} does not contain 'map_points'")
                return np.asarray(data["map_points"], dtype=np.float64)

        ply_path = self._resolve_data_file(metadata_path, files.get("ply"))
        if ply_path:
            return self._read_ascii_ply(ply_path)

        raise ValueError("metadata has neither npz nor ply map file")

    @staticmethod
    def _resolve_data_file(metadata_path: str, value) -> Optional[str]:
        if not value:
            return None
        path = Path(os.path.expanduser(str(value)))
        if not path.is_absolute():
            path = Path(metadata_path).parent / path
        return str(path)

    @staticmethod
    def _read_ascii_ply(path: str) -> np.ndarray:
        with open(path, "r", encoding="ascii") as stream:
            lines = stream.readlines()
        try:
            start = lines.index("end_header\n") + 1
        except ValueError as error:
            raise ValueError(f"{path} is not an ASCII PLY written by the scanner") from error
        if start >= len(lines):
            return np.empty((0, 3), dtype=np.float64)
        return np.loadtxt(lines[start:], dtype=np.float64).reshape((-1, 3))

    def _voxelize(self, points: np.ndarray) -> np.ndarray:
        finite_points = points[np.isfinite(points).all(axis=1)]
        if finite_points.size == 0:
            return finite_points.reshape((0, 3))
        voxel_size = max(self.voxel_size, 0.005)
        voxel_indices = np.floor(finite_points / voxel_size).astype(np.int64)
        unique_indices, counts = np.unique(voxel_indices, axis=0, return_counts=True)
        centers = (unique_indices.astype(np.float64) + 0.5) * voxel_size
        if centers.shape[0] <= self.max_boxes:
            return centers

        keep_indices = np.argsort(counts)[-self.max_boxes :]
        kept_centers = centers[keep_indices]
        kept_counts = counts[keep_indices]
        order = np.argsort(kept_counts)[::-1]
        return kept_centers[order]

    def _filter_workspace(self, points: np.ndarray) -> np.ndarray:
        if not self.workspace_filter_enabled or points.size == 0:
            return points
        finite = np.isfinite(points).all(axis=1)
        mask = (
            finite
            & (points[:, 0] >= self.workspace_x_min)
            & (points[:, 0] <= self.workspace_x_max)
            & (points[:, 1] >= self.workspace_y_min)
            & (points[:, 1] <= self.workspace_y_max)
            & (points[:, 2] >= self.workspace_z_min)
            & (points[:, 2] <= self.workspace_z_max)
        )
        if self.workspace_max_xy_radius > 0.0:
            mask &= np.linalg.norm(points[:, :2], axis=1) <= self.workspace_max_xy_radius
        if self.workspace_max_3d_radius > 0.0:
            mask &= np.linalg.norm(points, axis=1) <= self.workspace_max_3d_radius
        return points[mask]

    def _make_collision_object(self, centers: np.ndarray, target_frame: str) -> CollisionObject:
        box_size = max(self.voxel_size + self.box_padding, 0.005)
        collision_object = CollisionObject()
        collision_object.header.frame_id = target_frame
        collision_object.id = self.object_id
        collision_object.operation = CollisionObject.ADD

        for center in centers:
            primitive = SolidPrimitive()
            primitive.type = SolidPrimitive.BOX
            primitive.dimensions = [box_size, box_size, box_size]

            pose = Pose()
            pose.position.x = float(center[0])
            pose.position.y = float(center[1])
            pose.position.z = float(center[2])
            pose.orientation.w = 1.0

            collision_object.primitives.append(primitive)
            collision_object.primitive_poses.append(pose)
        return collision_object

    def _publish_collision_object(self, collision_object: CollisionObject) -> None:
        for _ in range(max(self.publish_repetitions, 1)):
            self.collision_publisher.publish(collision_object)

    def _apply_collision_object(self, collision_object: CollisionObject) -> bool:
        if not self.apply_scene_client.wait_for_service(
            timeout_sec=max(self.apply_scene_timeout_sec, 0.0)
        ):
            self.get_logger().warn(
                f"ApplyPlanningScene service unavailable: {self.apply_service}",
                throttle_duration_sec=5.0,
            )
            return False

        scene = PlanningScene()
        scene.is_diff = True
        scene.world.collision_objects.append(collision_object)
        request = ApplyPlanningScene.Request()
        request.scene = scene
        future = self.apply_scene_client.call_async(request)
        if not self._wait_for_future(future, self.apply_scene_timeout_sec):
            return False
        result = future.result()
        return bool(result and result.success)

    def _publish_markers(self, centers: np.ndarray, target_frame: str) -> None:
        marker_array = MarkerArray()
        delete_all = Marker()
        delete_all.action = Marker.DELETEALL
        marker_array.markers.append(delete_all)

        stamp = self.get_clock().now().to_msg()
        box_size = max(self.voxel_size + self.box_padding, 0.005)
        for index, center in enumerate(centers):
            marker = Marker()
            marker.header.frame_id = target_frame
            marker.header.stamp = stamp
            marker.ns = "environment_map_collision"
            marker.id = index
            marker.type = Marker.CUBE
            marker.action = Marker.ADD
            marker.pose.position.x = float(center[0])
            marker.pose.position.y = float(center[1])
            marker.pose.position.z = float(center[2])
            marker.pose.orientation.w = 1.0
            marker.scale.x = box_size
            marker.scale.y = box_size
            marker.scale.z = box_size
            marker.color.r = 0.15
            marker.color.g = 0.72
            marker.color.b = 0.95
            marker.color.a = 0.45
            marker_array.markers.append(marker)
        self.marker_publisher.publish(marker_array)

    def _publish_status(self, text: str) -> None:
        message = String()
        message.data = text
        self.status_publisher.publish(message)
        self.get_logger().info(text)

    @staticmethod
    def _wait_for_future(future, timeout_sec: float) -> bool:
        if future.done():
            return True
        done = threading.Event()
        future.add_done_callback(lambda _: done.set())
        return done.wait(timeout=max(timeout_sec, 0.0))


def main(args=None):
    rclpy.init(args=args)
    node = EnvironmentMapCollisionLoader()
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
