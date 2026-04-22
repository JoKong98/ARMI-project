#!/usr/bin/env python3
from typing import Optional

import numpy as np
import rclpy
from geometry_msgs.msg import PoseStamped
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import PointCloud2
from sensor_msgs_py import point_cloud2
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener
from visualization_msgs.msg import Marker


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


class PointcloudObjectLocator(Node):
    def __init__(self):
        super().__init__("pointcloud_object_locator")

        self.point_cloud_topic = self.declare_parameter(
            "point_cloud_topic", "/camera/camera/depth/color/points"
        ).value
        self.target_frame = self.declare_parameter("target_frame", "base_link").value
        self.detected_pose_topic = self.declare_parameter(
            "detected_pose_topic", "/detected_object_pose"
        ).value
        self.marker_topic = self.declare_parameter(
            "marker_topic", "/detected_object_marker"
        ).value
        self.status_topic = self.declare_parameter(
            "status_topic", "/detected_object_status"
        ).value

        self.table_surface_z = float(self.declare_parameter("table_surface_z", -0.001).value)
        self.object_center_z = float(self.declare_parameter("object_center_z", 0.035).value)
        self.publish_surface_z = bool(self.declare_parameter("publish_surface_z", True).value)
        self.min_height_above_surface = float(
            self.declare_parameter("min_height_above_surface", 0.015).value
        )
        self.max_height_above_surface = float(
            self.declare_parameter("max_height_above_surface", 0.160).value
        )
        self.roi_x_min = float(self.declare_parameter("roi_x_min", 0.08).value)
        self.roi_x_max = float(self.declare_parameter("roi_x_max", 0.65).value)
        self.roi_y_min = float(self.declare_parameter("roi_y_min", -0.18).value)
        self.roi_y_max = float(self.declare_parameter("roi_y_max", 0.48).value)
        self.max_points = int(self.declare_parameter("max_points", 20000).value)
        self.min_candidate_points = int(self.declare_parameter("min_candidate_points", 40).value)
        self.publish_rate_hz = float(self.declare_parameter("publish_rate_hz", 5.0).value)
        self.cluster_bin_size = float(self.declare_parameter("cluster_bin_size", 0.035).value)
        self.cluster_radius = float(self.declare_parameter("cluster_radius", 0.075).value)
        self.smoothing_alpha = float(self.declare_parameter("smoothing_alpha", 0.35).value)

        self.tf_buffer = Buffer(cache_time=Duration(seconds=5.0))
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.last_publish_time = self.get_clock().now()
        self.smoothed_xy: Optional[np.ndarray] = None

        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.subscription = self.create_subscription(
            PointCloud2, self.point_cloud_topic, self._handle_cloud, qos
        )
        self.pose_publisher = self.create_publisher(PoseStamped, self.detected_pose_topic, 10)
        self.marker_publisher = self.create_publisher(Marker, self.marker_topic, 10)
        self.status_publisher = self.create_publisher(String, self.status_topic, 10)

        self.get_logger().info(
            f"Listening for point clouds on {self.point_cloud_topic} and publishing detected object poses on "
            f"{self.detected_pose_topic}"
        )

    def _handle_cloud(self, cloud: PointCloud2) -> None:
        now = self.get_clock().now()
        if (now - self.last_publish_time).nanoseconds < int(1e9 / max(self.publish_rate_hz, 0.1)):
            return

        source_frame = cloud.header.frame_id
        if not source_frame:
            self.get_logger().warn("Received a point cloud without frame_id")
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
            return
        xyz = self._points_to_xyz(points)
        if xyz.size == 0:
            return
        if xyz.shape[0] > self.max_points:
            step = max(1, xyz.shape[0] // self.max_points)
            xyz = xyz[::step]

        xyz_base = self._transform_points(xyz, transform.transform)
        candidates = self._filter_candidates(xyz_base)
        if candidates.shape[0] < self.min_candidate_points:
            self._publish_status(f"not enough points: {candidates.shape[0]}")
            self.get_logger().debug(f"Not enough object candidate points: {candidates.shape[0]}")
            return

        cluster = self._select_dense_cluster(candidates)
        if cluster.shape[0] < self.min_candidate_points:
            self._publish_status(f"cluster too small: {cluster.shape[0]} / candidates {candidates.shape[0]}")
            return

        center_xy = self._smooth_xy(np.median(cluster[:, :2], axis=0))
        pose = PoseStamped()
        pose.header.frame_id = self.target_frame
        pose.header.stamp = self.get_clock().now().to_msg()
        pose.pose.position.x = float(center_xy[0])
        pose.pose.position.y = float(center_xy[1])
        pose.pose.position.z = self.table_surface_z if self.publish_surface_z else self.object_center_z
        pose.pose.orientation.w = 1.0

        self.pose_publisher.publish(pose)
        self.marker_publisher.publish(self._make_marker(pose, cluster.shape[0]))
        self._publish_status(
            f"detected x={pose.pose.position.x:.3f}, y={pose.pose.position.y:.3f}, "
            f"z={pose.pose.position.z:.3f}, points={cluster.shape[0]}, candidates={candidates.shape[0]}"
        )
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

    def _filter_candidates(self, points: np.ndarray) -> np.ndarray:
        z_min = self.table_surface_z + self.min_height_above_surface
        z_max = self.table_surface_z + self.max_height_above_surface
        mask = (
            (points[:, 0] >= self.roi_x_min)
            & (points[:, 0] <= self.roi_x_max)
            & (points[:, 1] >= self.roi_y_min)
            & (points[:, 1] <= self.roi_y_max)
            & (points[:, 2] >= z_min)
            & (points[:, 2] <= z_max)
        )
        return points[mask]

    def _select_dense_cluster(self, candidates: np.ndarray) -> np.ndarray:
        bin_size = max(self.cluster_bin_size, 0.005)
        xy = candidates[:, :2]
        bins = np.floor(xy / bin_size).astype(np.int64)
        _unique_bins, inverse, counts = np.unique(
            bins, axis=0, return_inverse=True, return_counts=True
        )
        best_index = int(np.argmax(counts))
        dense_seed = candidates[inverse == best_index]
        seed_center = np.median(dense_seed[:, :2], axis=0)
        distances = np.linalg.norm(xy - seed_center, axis=1)
        cluster = candidates[distances <= max(self.cluster_radius, bin_size)]
        if cluster.shape[0] >= self.min_candidate_points:
            return cluster
        return dense_seed

    def _smooth_xy(self, xy: np.ndarray) -> np.ndarray:
        alpha = min(max(self.smoothing_alpha, 0.0), 1.0)
        if self.smoothed_xy is None or alpha >= 1.0:
            self.smoothed_xy = xy
        elif alpha > 0.0:
            self.smoothed_xy = alpha * xy + (1.0 - alpha) * self.smoothed_xy
        return self.smoothed_xy

    def _publish_status(self, text: str) -> None:
        msg = String()
        msg.data = text
        self.status_publisher.publish(msg)

    def _make_marker(self, pose: PoseStamped, point_count: int) -> Marker:
        marker = Marker()
        marker.header = pose.header
        marker.ns = "detected_object"
        marker.id = 0
        marker.type = Marker.SPHERE
        marker.action = Marker.ADD
        marker.pose = pose.pose
        marker.pose.position.z = self.object_center_z
        marker.scale.x = 0.055
        marker.scale.y = 0.055
        marker.scale.z = 0.055
        marker.color.r = 0.08
        marker.color.g = 0.34
        marker.color.b = 0.92
        marker.color.a = 0.85
        marker.lifetime.sec = 1
        marker.text = str(point_count)
        return marker


def main(args: Optional[list[str]] = None) -> int:
    rclpy.init(args=args)
    node = PointcloudObjectLocator()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
