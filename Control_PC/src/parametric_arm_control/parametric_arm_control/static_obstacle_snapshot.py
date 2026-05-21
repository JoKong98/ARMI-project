#!/usr/bin/env python3
from dataclasses import dataclass
from typing import List, Optional

import numpy as np
import rclpy
from geometry_msgs.msg import Point, Pose
from moveit_msgs.msg import CollisionObject
from parametric_arm_interfaces.msg import DetectedObjectArray, GraspCandidateArray
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import PointCloud2
from sensor_msgs_py import point_cloud2
from shape_msgs.msg import SolidPrimitive
from std_msgs.msg import String
from std_srvs.srv import Trigger
from tf2_ros import Buffer, TransformException, TransformListener
from visualization_msgs.msg import Marker, MarkerArray


@dataclass
class ObjectExclusion:
    center: Point
    label: str = ""
    size_x: float = 0.0
    size_y: float = 0.0
    size_z: float = 0.0
    yaw: float = 0.0

    @property
    def has_shape(self) -> bool:
        return self.size_x > 0.0 and self.size_y > 0.0 and self.size_z > 0.0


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


class StaticObstacleSnapshot(Node):
    def __init__(self):
        super().__init__("static_obstacle_snapshot")

        self.point_cloud_topic = self.declare_parameter(
            "point_cloud_topic", "/camera/camera/depth/color/points"
        ).value
        self.target_frame = self.declare_parameter("target_frame", "base_link").value
        self.object_id = self.declare_parameter(
            "object_id", "static_obstacle_snapshot"
        ).value
        self.collision_object_topic = self.declare_parameter(
            "collision_object_topic", "/collision_object"
        ).value
        self.snapshot_service = self.declare_parameter(
            "snapshot_service", "/snapshot_static_obstacles"
        ).value
        self.clear_service = self.declare_parameter(
            "clear_service", "/clear_static_obstacles"
        ).value
        self.status_topic = self.declare_parameter(
            "status_topic", "/static_obstacle_snapshot_status"
        ).value
        self.marker_topic = self.declare_parameter(
            "marker_topic", "/static_obstacle_snapshot_markers"
        ).value
        self.detection_topic = self.declare_parameter(
            "detection_topic", "/recognized_objects"
        ).value
        self.target_exclusion_topic = self.declare_parameter(
            "target_exclusion_topic", "/local_obstacle_exclusion_targets"
        ).value
        self.grasp_candidate_topic = self.declare_parameter(
            "grasp_candidate_topic", "/grasp_candidates"
        ).value

        self.roi_x_min = float(self.declare_parameter("roi_x_min", -0.15).value)
        self.roi_x_max = float(self.declare_parameter("roi_x_max", 0.75).value)
        self.roi_y_min = float(self.declare_parameter("roi_y_min", -0.45).value)
        self.roi_y_max = float(self.declare_parameter("roi_y_max", 0.65).value)
        self.roi_z_min = float(self.declare_parameter("roi_z_min", 0.015).value)
        self.roi_z_max = float(self.declare_parameter("roi_z_max", 0.70).value)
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
        self.max_input_points = int(self.declare_parameter("max_input_points", 60000).value)
        self.min_points = int(self.declare_parameter("min_points", 50).value)
        self.voxel_size = float(self.declare_parameter("voxel_size", 0.015).value)
        self.box_padding = float(self.declare_parameter("box_padding", 0.010).value)
        self.max_boxes = int(self.declare_parameter("max_boxes", 220).value)
        self.publish_repetitions = int(self.declare_parameter("publish_repetitions", 3).value)
        self.ignore_bottom_fraction = float(
            self.declare_parameter("ignore_bottom_fraction", 0.10).value
        )
        self.ignore_right_fraction = float(
            self.declare_parameter("ignore_right_fraction", 0.40).value
        )
        self.ignore_right_bottom_fraction = float(
            self.declare_parameter("ignore_right_bottom_fraction", 0.18).value
        )
        self.exclude_detected_objects = bool(
            self.declare_parameter("exclude_detected_objects", True).value
        )
        labels_text = self.declare_parameter("exclude_labels", "all").value
        labels = {label.strip().casefold() for label in labels_text.split(",") if label.strip()}
        self.exclude_labels = set() if labels <= {"all", "*"} else labels
        self.exclusion_radius = float(self.declare_parameter("exclusion_radius", 0.085).value)
        self.exclusion_z_below = float(self.declare_parameter("exclusion_z_below", 0.040).value)
        self.exclusion_z_above = float(self.declare_parameter("exclusion_z_above", 0.120).value)
        self.use_candidate_shape_exclusion = bool(
            self.declare_parameter("use_candidate_shape_exclusion", True).value
        )
        self.exclusion_shape_padding_xy = float(
            self.declare_parameter("exclusion_shape_padding_xy", 0.040).value
        )
        self.exclusion_shape_padding_z = float(
            self.declare_parameter("exclusion_shape_padding_z", 0.040).value
        )
        self.detection_max_age_sec = float(
            self.declare_parameter("detection_max_age_sec", 10.0).value
        )

        self.tf_buffer = Buffer(cache_time=Duration(seconds=5.0))
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.latest_cloud: Optional[PointCloud2] = None
        self.latest_detections: Optional[DetectedObjectArray] = None
        self.latest_detection_time: Optional[Time] = None
        self.latest_grasp_candidates: Optional[GraspCandidateArray] = None
        self.latest_grasp_candidate_time: Optional[Time] = None

        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.cloud_subscription = self.create_subscription(
            PointCloud2, self.point_cloud_topic, self._handle_cloud, qos
        )
        self.detection_subscription = self.create_subscription(
            DetectedObjectArray, self.detection_topic, self._handle_detections, 10
        )
        exclusion_qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.target_exclusion_subscription = self.create_subscription(
            DetectedObjectArray,
            self.target_exclusion_topic,
            self._handle_detections,
            exclusion_qos,
        )
        self.grasp_candidate_subscription = self.create_subscription(
            GraspCandidateArray,
            self.grasp_candidate_topic,
            self._handle_grasp_candidates,
            10,
        )
        self.collision_publisher = self.create_publisher(
            CollisionObject, self.collision_object_topic, 10
        )
        self.status_publisher = self.create_publisher(String, self.status_topic, 10)
        self.marker_publisher = self.create_publisher(MarkerArray, self.marker_topic, 10)
        self.snapshot_server = self.create_service(
            Trigger, self.snapshot_service, self._handle_snapshot
        )
        self.clear_server = self.create_service(Trigger, self.clear_service, self._handle_clear)

        self.get_logger().info(
            f"Static obstacle snapshot ready. Call {self.snapshot_service} after the "
            f"workspace is visible; call {self.clear_service} to remove it. "
            f"Target exclusion topic: {self.target_exclusion_topic}"
        )

    def _handle_cloud(self, cloud: PointCloud2) -> None:
        self.latest_cloud = cloud

    def _handle_detections(self, detections: DetectedObjectArray) -> None:
        now = self.get_clock().now()
        if detections.objects:
            self.latest_detections = detections
            self.latest_detection_time = now
            return

        # The detector may publish empty frames between active-perception views
        # or right after the task manager has selected a target. Do not let that
        # erase the last target center before a local obstacle snapshot is taken.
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

    def _handle_grasp_candidates(self, candidates: GraspCandidateArray) -> None:
        now = self.get_clock().now()
        if candidates.candidates:
            self.latest_grasp_candidates = candidates
            self.latest_grasp_candidate_time = now
            return

        if self.latest_grasp_candidates is None:
            self.latest_grasp_candidates = candidates
            self.latest_grasp_candidate_time = now
            return
        if self.latest_grasp_candidate_time is None:
            return
        age = (now - self.latest_grasp_candidate_time).nanoseconds * 1e-9
        if age > self.detection_max_age_sec:
            self.latest_grasp_candidates = candidates
            self.latest_grasp_candidate_time = now

    def _handle_snapshot(self, _request, response):
        if self.latest_cloud is None:
            return self._finish_response(response, False, "No point cloud received yet.")

        cloud = self.latest_cloud
        source_frame = cloud.header.frame_id
        if not source_frame:
            return self._finish_response(response, False, "Latest point cloud has no frame_id.")

        try:
            transform = self.tf_buffer.lookup_transform(
                self.target_frame, source_frame, Time(), timeout=Duration(seconds=0.20)
            )
        except TransformException as error:
            return self._finish_response(
                response,
                False,
                f"Missing TF {source_frame} -> {self.target_frame}: {error}",
            )

        xyz = self._cloud_to_xyz_with_image_crop(cloud)
        if xyz.size == 0:
            return self._finish_response(response, False, "Latest point cloud has no points.")

        if self.max_input_points > 0 and xyz.shape[0] > self.max_input_points:
            step = max(1, xyz.shape[0] // self.max_input_points)
            xyz = xyz[::step]

        xyz_target = self._transform_points(xyz, transform.transform)
        candidates = self._filter_roi(xyz_target)
        before_exclusion = candidates.shape[0]
        exclusions = self._current_exclusions(self.get_clock().now())
        if exclusions:
            candidates = self._exclude_target_neighborhoods(candidates, exclusions)
        if candidates.shape[0] < self.min_points:
            return self._finish_response(
                response,
                False,
                f"Not enough obstacle points in ROI: {candidates.shape[0]} < {self.min_points}.",
            )

        centers = self._voxelize(candidates)
        collision_object = self._make_collision_object(centers)
        for _ in range(max(self.publish_repetitions, 1)):
            self.collision_publisher.publish(collision_object)

        self.marker_publisher.publish(self._make_markers(centers))
        message = (
            f"Published static obstacle snapshot '{self.object_id}' with "
            f"{centers.shape[0]} boxes from {candidates.shape[0]} ROI points "
            f"(before_target_exclusion={before_exclusion}, excluded_objects={len(exclusions)})."
        )
        self._publish_status(message)
        self.get_logger().info(message)
        return self._finish_response(response, True, message)

    def _handle_clear(self, _request, response):
        collision_object = CollisionObject()
        collision_object.header.frame_id = self.target_frame
        collision_object.id = self.object_id
        collision_object.operation = CollisionObject.REMOVE
        for _ in range(max(self.publish_repetitions, 1)):
            self.collision_publisher.publish(collision_object)

        marker_array = MarkerArray()
        marker = Marker()
        marker.action = Marker.DELETEALL
        marker_array.markers.append(marker)
        self.marker_publisher.publish(marker_array)

        message = f"Removed static obstacle snapshot '{self.object_id}'."
        self._publish_status(message)
        self.get_logger().info(message)
        return self._finish_response(response, True, message)

    @staticmethod
    def _finish_response(response, success: bool, message: str):
        response.success = success
        response.message = message
        return response

    def _publish_status(self, text: str) -> None:
        msg = String()
        msg.data = text
        self.status_publisher.publish(msg)

    @staticmethod
    def _points_to_xyz(points: np.ndarray) -> np.ndarray:
        if points.dtype.names:
            return np.stack((points["x"], points["y"], points["z"]), axis=-1).astype(np.float64, copy=False)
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

    def _current_exclusions(self, now: Time) -> List[ObjectExclusion]:
        if not self.exclude_detected_objects:
            return []

        exclusions: List[ObjectExclusion] = []
        seen_shapes = set()
        if (
            self.use_candidate_shape_exclusion
            and self.latest_grasp_candidates is not None
            and self.latest_grasp_candidate_time is not None
        ):
            age = (now - self.latest_grasp_candidate_time).nanoseconds * 1e-9
            if age <= self.detection_max_age_sec:
                for candidate in self.latest_grasp_candidates.candidates:
                    if self.exclude_labels and candidate.label.casefold() not in self.exclude_labels:
                        continue
                    size = candidate.object_size
                    if size.x <= 0.0 or size.y <= 0.0 or size.z <= 0.0:
                        continue
                    center = self._point_in_target_frame(
                        candidate.grasp_pose.pose.position,
                        candidate.grasp_pose.header.frame_id
                        or self.latest_grasp_candidates.header.frame_id,
                    )
                    if center is None:
                        continue
                    key = (
                        candidate.label.casefold(),
                        round(center.x, 3),
                        round(center.y, 3),
                        round(center.z, 3),
                    )
                    if key in seen_shapes:
                        continue
                    seen_shapes.add(key)
                    exclusions.append(
                        ObjectExclusion(
                            center=center,
                            label=candidate.label,
                            size_x=float(size.x),
                            size_y=float(size.y),
                            size_z=float(size.z),
                            yaw=float(candidate.object_yaw if candidate.has_object_yaw else 0.0),
                        )
                    )

        if self.latest_detections is None or self.latest_detection_time is None:
            return exclusions
        age = (now - self.latest_detection_time).nanoseconds * 1e-9
        if age > self.detection_max_age_sec:
            return exclusions

        for detection in self.latest_detections.objects:
            if self.exclude_labels and detection.label.casefold() not in self.exclude_labels:
                continue
            center = self._point_in_target_frame(
                detection.pose.pose.position,
                detection.pose.header.frame_id or self.latest_detections.header.frame_id,
            )
            if center is not None:
                exclusions.append(ObjectExclusion(center=center, label=detection.label))
        return exclusions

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
        self, points: np.ndarray, exclusions: List[ObjectExclusion]
    ) -> np.ndarray:
        if points.size == 0:
            return points
        keep = np.ones(points.shape[0], dtype=bool)
        radius_sq = self.exclusion_radius * self.exclusion_radius
        for exclusion in exclusions:
            dx = points[:, 0] - exclusion.center.x
            dy = points[:, 1] - exclusion.center.y
            dz = points[:, 2] - exclusion.center.z
            if exclusion.has_shape:
                cos_yaw = np.cos(exclusion.yaw)
                sin_yaw = np.sin(exclusion.yaw)
                local_x = cos_yaw * dx + sin_yaw * dy
                local_y = -sin_yaw * dx + cos_yaw * dy
                half_x = 0.5 * exclusion.size_x + self.exclusion_shape_padding_xy
                half_y = 0.5 * exclusion.size_y + self.exclusion_shape_padding_xy
                half_z = 0.5 * exclusion.size_z + self.exclusion_shape_padding_z
                near_object = (
                    (np.abs(local_x) <= half_x)
                    & (np.abs(local_y) <= half_y)
                    & (np.abs(dz) <= half_z)
                )
                keep &= ~near_object
                continue

            near_xy = (dx * dx + dy * dy) <= radius_sq
            near_z = (dz >= -self.exclusion_z_below) & (dz <= self.exclusion_z_above)
            keep &= ~(near_xy & near_z)
        return points[keep]

    def _voxelize(self, points: np.ndarray) -> np.ndarray:
        voxel_size = max(self.voxel_size, 0.005)
        voxel_indices = np.floor(points / voxel_size).astype(np.int64)
        unique_indices, counts = np.unique(voxel_indices, axis=0, return_counts=True)
        centers = (unique_indices.astype(np.float64) + 0.5) * voxel_size
        if centers.shape[0] <= self.max_boxes:
            return centers

        keep_indices = np.argsort(counts)[-self.max_boxes :]
        kept_centers = centers[keep_indices]
        kept_counts = counts[keep_indices]
        order = np.argsort(kept_counts)[::-1]
        return kept_centers[order]

    def _make_collision_object(self, centers: np.ndarray) -> CollisionObject:
        box_size = max(self.voxel_size + self.box_padding, 0.005)

        collision_object = CollisionObject()
        collision_object.header.frame_id = self.target_frame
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

    def _make_markers(self, centers: np.ndarray) -> MarkerArray:
        marker_array = MarkerArray()
        delete_all = Marker()
        delete_all.action = Marker.DELETEALL
        marker_array.markers.append(delete_all)

        stamp = self.get_clock().now().to_msg()
        box_size = max(self.voxel_size + self.box_padding, 0.005)
        for index, center in enumerate(centers):
            marker = Marker()
            marker.header.frame_id = self.target_frame
            marker.header.stamp = stamp
            marker.ns = "static_obstacle_snapshot"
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
            marker.color.r = 0.88
            marker.color.g = 0.22
            marker.color.b = 0.95
            marker.color.a = 0.50
            marker_array.markers.append(marker)
        return marker_array


def main(args: Optional[list[str]] = None) -> int:
    rclpy.init(args=args)
    node = StaticObstacleSnapshot()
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
