#!/usr/bin/env python3
from typing import Optional

import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from geometry_msgs.msg import PoseStamped
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import PointCloud2
from sensor_msgs_py import point_cloud2
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener
from visualization_msgs.msg import Marker, MarkerArray


def quaternion_to_matrix(x: float, y: float, z: float, w: float) -> np.ndarray:
    norm = x * x + y * y + z * z + w * w
    if norm == 0.0:
        return np.eye(3)
    scale = 2.0 / norm
    xx = x * x * scale
    yy = y * y * scale
    zz = z * z * scale
    xy = x * y * scale
    xz = x * z * scale
    yz = y * z * scale
    wx = w * x * scale
    wy = w * y * scale
    wz = w * z * scale
    return np.array(
        [
            [1.0 - yy - zz, xy - wz, xz + wy],
            [xy + wz, 1.0 - xx - zz, yz - wx],
            [xz - wy, yz + wx, 1.0 - xx - yy],
        ],
        dtype=np.float64,
    )


class PointcloudObstacleMonitor(Node):
    def __init__(self):
        super().__init__("pointcloud_obstacle_monitor")

        self.point_cloud_topic = self.declare_parameter(
            "point_cloud_topic", "/camera/camera/depth/color/points"
        ).value
        self.target_frame = self.declare_parameter("target_frame", "base_link").value
        self.status_topic = self.declare_parameter("status_topic", "/obstacle_status").value
        self.marker_topic = self.declare_parameter("marker_topic", "/obstacle_markers").value
        self.nearest_pose_topic = self.declare_parameter(
            "nearest_pose_topic", "/nearest_obstacle_pose"
        ).value

        self.roi_x_min = float(self.declare_parameter("roi_x_min", -0.15).value)
        self.roi_x_max = float(self.declare_parameter("roi_x_max", 0.75).value)
        self.roi_y_min = float(self.declare_parameter("roi_y_min", -0.45).value)
        self.roi_y_max = float(self.declare_parameter("roi_y_max", 0.65).value)
        self.roi_z_min = float(self.declare_parameter("roi_z_min", 0.015).value)
        self.roi_z_max = float(self.declare_parameter("roi_z_max", 0.70).value)
        self.max_xy_radius = float(self.declare_parameter("max_xy_radius", 0.65).value)
        self.max_3d_radius = float(self.declare_parameter("max_3d_radius", 0.75).value)
        self.max_points = int(self.declare_parameter("max_points", 40000).value)
        self.min_points = int(self.declare_parameter("min_points", 30).value)
        self.voxel_size = float(self.declare_parameter("voxel_size", 0.060).value)
        self.max_markers = int(self.declare_parameter("max_markers", 250).value)
        self.publish_rate_hz = float(self.declare_parameter("publish_rate_hz", 2.0).value)
        self.log_interval_sec = float(self.declare_parameter("log_interval_sec", 2.0).value)
        self.marker_lifetime_sec = float(self.declare_parameter("marker_lifetime_sec", 0.80).value)

        self.tf_buffer = Buffer(cache_time=Duration(seconds=5.0))
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.last_publish_time = self.get_clock().now()
        self.last_log_time = self.get_clock().now()

        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.subscription = self.create_subscription(
            PointCloud2, self.point_cloud_topic, self._handle_cloud, qos
        )
        self.status_publisher = self.create_publisher(String, self.status_topic, 10)
        self.marker_publisher = self.create_publisher(MarkerArray, self.marker_topic, 10)
        self.nearest_pose_publisher = self.create_publisher(PoseStamped, self.nearest_pose_topic, 10)

        self.get_logger().info(
            f"Monitoring obstacles from {self.point_cloud_topic} in {self.target_frame}; "
            f"ROI x=[{self.roi_x_min:.2f}, {self.roi_x_max:.2f}], "
            f"y=[{self.roi_y_min:.2f}, {self.roi_y_max:.2f}], "
            f"z=[{self.roi_z_min:.2f}, {self.roi_z_max:.2f}], "
            f"max_xy_radius={self.max_xy_radius:.2f}, max_3d_radius={self.max_3d_radius:.2f}"
        )

    def _handle_cloud(self, cloud: PointCloud2) -> None:
        now = self.get_clock().now()
        if (now - self.last_publish_time).nanoseconds < int(1e9 / max(self.publish_rate_hz, 0.1)):
            return

        source_frame = cloud.header.frame_id
        if not source_frame:
            self._publish_status("point cloud has no frame_id")
            return

        try:
            transform = self.tf_buffer.lookup_transform(
                self.target_frame, source_frame, Time(), timeout=Duration(seconds=0.05)
            )
        except TransformException as error:
            self.get_logger().warn(
                f"Waiting for TF {source_frame} -> {self.target_frame}: {error}",
                throttle_duration_sec=2.0,
            )
            return

        points = point_cloud2.read_points(
            cloud, field_names=["x", "y", "z"], skip_nans=True
        )
        if points.size == 0:
            self._publish_empty("no point cloud points")
            return

        xyz = self._points_to_xyz(points)
        if xyz.size == 0:
            self._publish_empty("no xyz point cloud points")
            return
        if xyz.shape[0] > self.max_points:
            step = max(1, xyz.shape[0] // self.max_points)
            xyz = xyz[::step]

        xyz_target = self._transform_points(xyz, transform.transform)
        candidates = self._filter_roi(xyz_target)
        if candidates.shape[0] < self.min_points:
            self._publish_empty(f"clear: points={candidates.shape[0]}")
            self.last_publish_time = now
            return

        voxels = self._voxelize(candidates)
        nearest = self._nearest_point(candidates)
        self.nearest_pose_publisher.publish(self._make_nearest_pose(nearest))
        self.marker_publisher.publish(self._make_markers(voxels, nearest))

        xy_distance = float(np.linalg.norm(nearest[:2]))
        text = (
            f"obstacles: points={candidates.shape[0]}, voxels={voxels.shape[0]}, "
            f"nearest=[{nearest[0]:.3f}, {nearest[1]:.3f}, {nearest[2]:.3f}], "
            f"xy_distance={xy_distance:.3f}"
        )
        self._publish_status(text)
        if (now - self.last_log_time).nanoseconds >= int(self.log_interval_sec * 1e9):
            self.get_logger().info(text)
            self.last_log_time = now
        self.last_publish_time = now

    @staticmethod
    def _points_to_xyz(points: np.ndarray) -> np.ndarray:
        if points.dtype.names:
            return np.stack((points["x"], points["y"], points["z"]), axis=-1).astype(np.float64, copy=False)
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
        return points[mask]

    def _voxelize(self, points: np.ndarray) -> np.ndarray:
        voxel_size = max(self.voxel_size, 0.005)
        voxel_indices = np.floor(points / voxel_size).astype(np.int64)
        unique_indices, counts = np.unique(voxel_indices, axis=0, return_counts=True)
        centers = (unique_indices.astype(np.float64) + 0.5) * voxel_size
        if centers.shape[0] <= self.max_markers:
            return centers

        keep_indices = np.argsort(counts)[-self.max_markers :]
        kept_centers = centers[keep_indices]
        kept_counts = counts[keep_indices]
        order = np.argsort(kept_counts)[::-1]
        return kept_centers[order]

    @staticmethod
    def _nearest_point(points: np.ndarray) -> np.ndarray:
        distances = np.linalg.norm(points, axis=1)
        return points[int(np.argmin(distances))]

    def _publish_empty(self, text: str) -> None:
        self._publish_status(text)
        marker_array = MarkerArray()
        marker = Marker()
        marker.action = Marker.DELETEALL
        marker_array.markers.append(marker)
        self.marker_publisher.publish(marker_array)

    def _publish_status(self, text: str) -> None:
        msg = String()
        msg.data = text
        self.status_publisher.publish(msg)

    def _make_nearest_pose(self, nearest: np.ndarray) -> PoseStamped:
        pose = PoseStamped()
        pose.header.frame_id = self.target_frame
        pose.header.stamp = self.get_clock().now().to_msg()
        pose.pose.position.x = float(nearest[0])
        pose.pose.position.y = float(nearest[1])
        pose.pose.position.z = float(nearest[2])
        pose.pose.orientation.w = 1.0
        return pose

    def _make_markers(self, voxels: np.ndarray, nearest: np.ndarray) -> MarkerArray:
        marker_array = MarkerArray()

        delete_all = Marker()
        delete_all.action = Marker.DELETEALL
        marker_array.markers.append(delete_all)

        stamp = self.get_clock().now().to_msg()
        lifetime_nsec = int(max(self.marker_lifetime_sec, 0.05) * 1e9)

        for index, center in enumerate(voxels):
            marker = Marker()
            marker.header.frame_id = self.target_frame
            marker.header.stamp = stamp
            marker.ns = "obstacle_voxels"
            marker.id = index
            marker.type = Marker.CUBE
            marker.action = Marker.ADD
            marker.pose.position.x = float(center[0])
            marker.pose.position.y = float(center[1])
            marker.pose.position.z = float(center[2])
            marker.pose.orientation.w = 1.0
            marker.scale.x = self.voxel_size
            marker.scale.y = self.voxel_size
            marker.scale.z = self.voxel_size
            marker.color.r = 1.0
            marker.color.g = 0.62
            marker.color.b = 0.08
            marker.color.a = 0.35
            marker.lifetime.nanosec = lifetime_nsec % 1_000_000_000
            marker.lifetime.sec = lifetime_nsec // 1_000_000_000
            marker_array.markers.append(marker)

        nearest_marker = Marker()
        nearest_marker.header.frame_id = self.target_frame
        nearest_marker.header.stamp = stamp
        nearest_marker.ns = "nearest_obstacle"
        nearest_marker.id = 0
        nearest_marker.type = Marker.SPHERE
        nearest_marker.action = Marker.ADD
        nearest_marker.pose.position.x = float(nearest[0])
        nearest_marker.pose.position.y = float(nearest[1])
        nearest_marker.pose.position.z = float(nearest[2])
        nearest_marker.pose.orientation.w = 1.0
        nearest_marker.scale.x = 0.045
        nearest_marker.scale.y = 0.045
        nearest_marker.scale.z = 0.045
        nearest_marker.color.r = 1.0
        nearest_marker.color.g = 0.05
        nearest_marker.color.b = 0.03
        nearest_marker.color.a = 0.95
        nearest_marker.lifetime.nanosec = lifetime_nsec % 1_000_000_000
        nearest_marker.lifetime.sec = lifetime_nsec // 1_000_000_000
        marker_array.markers.append(nearest_marker)
        return marker_array


def main(args: Optional[list[str]] = None) -> int:
    rclpy.init(args=args)
    node = PointcloudObstacleMonitor()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
