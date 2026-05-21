#!/usr/bin/env python3
from typing import List, Optional

import numpy as np
import rclpy
from geometry_msgs.msg import Point
from parametric_arm_interfaces.msg import DetectedObjectArray
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import PointCloud2
from sensor_msgs_py import point_cloud2
from std_msgs.msg import Header, String
from tf2_ros import Buffer, TransformException, TransformListener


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


class PlanningScenePointcloudFilter(Node):
    """Filter camera points before they enter MoveIt's Octomap.

    The raw RealSense cloud includes the object we intend to pick. MTC already
    models that object as a collision object and explicitly permits gripper
    contact with it, but the same surface in the Octomap remains an unrelated
    obstacle. This node removes recognized target-object neighborhoods from the
    planning cloud, then republishes only the reachable workspace region.
    """

    def __init__(self):
        super().__init__("planning_scene_pointcloud_filter")

        self.input_topic = self.declare_parameter(
            "input_topic", "/camera/camera/depth/color/points"
        ).value
        self.output_topic = self.declare_parameter(
            "output_topic", "/d435if/planning_points"
        ).value
        self.detection_topic = self.declare_parameter(
            "detection_topic", "/recognized_objects"
        ).value
        self.status_topic = self.declare_parameter(
            "status_topic", "/planning_scene_pointcloud_filter_status"
        ).value
        self.target_frame = self.declare_parameter("target_frame", "base_link").value

        self.roi_x_min = float(self.declare_parameter("roi_x_min", -0.10).value)
        self.roi_x_max = float(self.declare_parameter("roi_x_max", 0.65).value)
        self.roi_y_min = float(self.declare_parameter("roi_y_min", -0.55).value)
        self.roi_y_max = float(self.declare_parameter("roi_y_max", 0.55).value)
        self.roi_z_min = float(self.declare_parameter("roi_z_min", 0.015).value)
        self.roi_z_max = float(self.declare_parameter("roi_z_max", 0.65).value)
        self.max_xy_radius = float(self.declare_parameter("max_xy_radius", 0.65).value)
        self.max_3d_radius = float(self.declare_parameter("max_3d_radius", 0.75).value)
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
        self.near_self_filter_enabled = bool(
            self.declare_parameter("near_self_filter_enabled", True).value
        )
        self.near_self_y_min = float(
            self.declare_parameter("near_self_y_min", 0.055).value
        )
        self.near_self_z_max = float(
            self.declare_parameter("near_self_z_max", 0.350).value
        )
        self.ignore_bottom_fraction = float(
            self.declare_parameter("ignore_bottom_fraction", 0.0).value
        )
        self.ignore_right_fraction = float(
            self.declare_parameter("ignore_right_fraction", 0.40).value
        )
        self.ignore_right_bottom_fraction = float(
            self.declare_parameter("ignore_right_bottom_fraction", 0.18).value
        )

        self.max_points = int(self.declare_parameter("max_points", 60000).value)
        self.voxel_size = float(self.declare_parameter("voxel_size", 0.015).value)
        self.publish_rate_hz = float(self.declare_parameter("publish_rate_hz", 4.0).value)
        self.log_interval_sec = float(self.declare_parameter("log_interval_sec", 2.0).value)

        self.exclude_detected_objects = bool(
            self.declare_parameter("exclude_detected_objects", True).value
        )
        labels_text = self.declare_parameter("exclude_labels", "all").value
        labels = {label.strip().casefold() for label in labels_text.split(",") if label.strip()}
        self.exclude_labels = set() if labels <= {"all", "*"} else labels
        self.exclusion_radius = float(self.declare_parameter("exclusion_radius", 0.085).value)
        self.exclusion_z_below = float(self.declare_parameter("exclusion_z_below", 0.040).value)
        self.exclusion_z_above = float(self.declare_parameter("exclusion_z_above", 0.100).value)
        self.detection_max_age_sec = float(
            self.declare_parameter("detection_max_age_sec", 10.0).value
        )

        self.tf_buffer = Buffer(cache_time=Duration(seconds=5.0))
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.latest_detections: Optional[DetectedObjectArray] = None
        self.latest_detection_time: Optional[Time] = None
        self.last_publish_time = self.get_clock().now()
        self.last_log_time = self.get_clock().now()

        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.cloud_subscription = self.create_subscription(
            PointCloud2, self.input_topic, self._handle_cloud, qos
        )
        self.detection_subscription = self.create_subscription(
            DetectedObjectArray, self.detection_topic, self._handle_detections, 10
        )
        self.cloud_publisher = self.create_publisher(PointCloud2, self.output_topic, 10)
        self.status_publisher = self.create_publisher(String, self.status_topic, 10)

        self.get_logger().info(
            f"Planning cloud filter: {self.input_topic} -> {self.output_topic}, "
            f"target_frame={self.target_frame}, voxel={self.voxel_size:.3f}, "
            f"exclude_radius={self.exclusion_radius:.3f}"
        )

    def _handle_detections(self, detections: DetectedObjectArray) -> None:
        now = self.get_clock().now()
        if detections.objects:
            self.latest_detections = detections
            self.latest_detection_time = now
            return

        # Empty detector frames can arrive between active-perception views or
        # immediately after the task manager has selected a target and disabled
        # YOLO. Keep the last non-empty target long enough for MTC planning cloud
        # exclusion to remove the object's own pointcloud.
        if self.latest_detections is None:
            self.latest_detections = detections
            self.latest_detection_time = now
            return
        if self.latest_detection_time is None:
            return
        age = (now - self.latest_detection_time).nanoseconds * 1e-9
        if age > self.detection_max_age_sec:
            self.latest_detections = detections
            self.latest_detection_time = now

    def _handle_cloud(self, cloud: PointCloud2) -> None:
        now = self.get_clock().now()
        if (now - self.last_publish_time).nanoseconds < int(1e9 / max(self.publish_rate_hz, 0.1)):
            return

        source_frame = cloud.header.frame_id
        if not source_frame:
            self._publish_status("raw cloud has no frame_id")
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

        xyz = self._cloud_to_xyz_with_image_crop(cloud)
        if xyz.size == 0:
            self._publish_filtered(np.empty((0, 3), dtype=np.float32), cloud.header.stamp)
            self._publish_status("empty input cloud")
            return
        if xyz.shape[0] > self.max_points:
            step = max(1, xyz.shape[0] // self.max_points)
            xyz = xyz[::step]

        before_near_self = xyz.shape[0]
        xyz = self._filter_camera_near_self(xyz)
        points = self._transform_points(xyz, transform.transform)
        before_roi = points.shape[0]
        points = self._filter_roi(points)
        before_exclusion = points.shape[0]
        exclusions = self._current_exclusion_centers(now)
        if exclusions:
            points = self._exclude_target_neighborhoods(points, exclusions)
        before_voxel = points.shape[0]
        points = self._voxel_downsample(points)

        self._publish_filtered(points.astype(np.float32, copy=False), cloud.header.stamp)
        text = (
            f"planning cloud: raw={before_near_self}, near_self={before_roi}, "
            f"roi={before_exclusion}, "
            f"after_exclusion={before_voxel}, published={points.shape[0]}, "
            f"excluded_objects={len(exclusions)}"
        )
        self._publish_status(text)
        if (now - self.last_log_time).nanoseconds >= int(self.log_interval_sec * 1e9):
            self.get_logger().info(text)
            self.last_log_time = now
        self.last_publish_time = now

    @staticmethod
    def _points_to_xyz(points: np.ndarray) -> np.ndarray:
        if points.dtype.names:
            return np.stack((points["x"], points["y"], points["z"]), axis=-1).astype(
                np.float64, copy=False
            )
        return np.asarray(points, dtype=np.float64)

    def _cloud_to_xyz_with_image_crop(self, cloud: PointCloud2) -> np.ndarray:
        ignore_bottom = max(0.0, min(0.95, float(self.ignore_bottom_fraction)))
        ignore_right = max(0.0, min(0.95, float(self.ignore_right_fraction)))
        ignore_right_bottom = max(0.0, min(0.95, float(self.ignore_right_bottom_fraction)))
        if (ignore_bottom > 0.0 or (ignore_right > 0.0 and ignore_right_bottom > 0.0)) and cloud.height > 1 and cloud.width > 1:
            points = point_cloud2.read_points(
                cloud,
                field_names=["x", "y", "z"],
                skip_nans=False,
                reshape_organized_cloud=True,
            )
            xyz = self._points_to_xyz(points).reshape((-1, 3))
            height = int(cloud.height)
            width = int(cloud.width)
            finite = np.isfinite(xyz).all(axis=1).reshape((height, width))
            keep = finite
            if ignore_bottom > 0.0:
                bottom_row = int(round(height * (1.0 - ignore_bottom)))
                bottom_row = max(0, min(height, bottom_row))
                keep[bottom_row:, :] = False
            if ignore_right > 0.0 and ignore_right_bottom > 0.0:
                corner_row = int(round(height * (1.0 - ignore_right_bottom)))
                corner_col = int(round(width * (1.0 - ignore_right)))
                corner_row = max(0, min(height, corner_row))
                corner_col = max(0, min(width, corner_col))
                keep[corner_row:, corner_col:] = False
            return xyz[keep.reshape((-1,))]

        points = point_cloud2.read_points(
            cloud, field_names=["x", "y", "z"], skip_nans=True
        )
        if points.size == 0:
            return np.empty((0, 3), dtype=np.float64)
        return self._points_to_xyz(points).reshape((-1, 3))

    def _filter_camera_near_self(self, points: np.ndarray) -> np.ndarray:
        if not self.near_self_filter_enabled or points.size == 0:
            return points
        # RealSense optical point clouds use x=right, y=down, z=forward. The
        # wrist-mounted gripper appears in the lower image band and very close
        # to the camera, so remove only that near-bottom region before
        # transforming into base_link.
        keep = ~(
            (points[:, 1] >= self.near_self_y_min)
            & (points[:, 2] <= self.near_self_z_max)
        )
        return points[keep]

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

    def _current_exclusion_centers(self, now: Time) -> List[Point]:
        if not self.exclude_detected_objects or self.latest_detections is None:
            return []
        if self.latest_detection_time is None:
            return []
        age = (now - self.latest_detection_time).nanoseconds * 1e-9
        if age > self.detection_max_age_sec:
            return []

        centers: List[Point] = []
        for detection in self.latest_detections.objects:
            if self.exclude_labels and detection.label.casefold() not in self.exclude_labels:
                continue
            center = self._point_in_target_frame(
                detection.pose.pose.position,
                detection.pose.header.frame_id or self.latest_detections.header.frame_id,
            )
            if center is not None:
                centers.append(center)
        return centers

    def _point_in_target_frame(self, point: Point, source_frame: str) -> Optional[Point]:
        if not source_frame or source_frame == self.target_frame:
            return point
        try:
            transform = self.tf_buffer.lookup_transform(
                self.target_frame, source_frame, Time(), timeout=Duration(seconds=0.03)
            )
        except TransformException as error:
            self.get_logger().warn(
                f"Waiting for detection TF {source_frame} -> {self.target_frame}: {error}",
                throttle_duration_sec=2.0,
            )
            return None

        source = np.array([[point.x, point.y, point.z]], dtype=np.float64)
        target = self._transform_points(source, transform.transform)[0]
        converted = Point()
        converted.x = float(target[0])
        converted.y = float(target[1])
        converted.z = float(target[2])
        return converted

    def _exclude_target_neighborhoods(
        self, points: np.ndarray, centers: List[Point]
    ) -> np.ndarray:
        if points.size == 0:
            return points
        keep = np.ones(points.shape[0], dtype=bool)
        radius_sq = self.exclusion_radius * self.exclusion_radius
        for center in centers:
            dx = points[:, 0] - center.x
            dy = points[:, 1] - center.y
            dz = points[:, 2] - center.z
            near_xy = (dx * dx + dy * dy) <= radius_sq
            near_z = (dz >= -self.exclusion_z_below) & (dz <= self.exclusion_z_above)
            keep &= ~(near_xy & near_z)
        return points[keep]

    def _voxel_downsample(self, points: np.ndarray) -> np.ndarray:
        if points.size == 0:
            return points
        voxel_size = max(self.voxel_size, 0.0)
        if voxel_size <= 0.0:
            return points
        voxel_indices = np.floor(points / voxel_size).astype(np.int64)
        _, unique_indices = np.unique(voxel_indices, axis=0, return_index=True)
        return points[np.sort(unique_indices)]

    def _publish_filtered(self, points: np.ndarray, stamp) -> None:
        header = Header()
        header.stamp = stamp
        header.frame_id = self.target_frame
        self.cloud_publisher.publish(point_cloud2.create_cloud_xyz32(header, points.tolist()))

    def _publish_status(self, text: str) -> None:
        msg = String()
        msg.data = text
        self.status_publisher.publish(msg)


def main(args: Optional[list[str]] = None) -> int:
    rclpy.init(args=args)
    node = PlanningScenePointcloudFilter()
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
