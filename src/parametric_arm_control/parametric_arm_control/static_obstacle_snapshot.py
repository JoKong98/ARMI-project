#!/usr/bin/env python3
from typing import Optional

import numpy as np
import rclpy
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import PointCloud2
from sensor_msgs_py import point_cloud2
from shape_msgs.msg import SolidPrimitive
from std_msgs.msg import String
from std_srvs.srv import Trigger
from tf2_ros import Buffer, TransformException, TransformListener
from visualization_msgs.msg import Marker, MarkerArray

from geometry_msgs.msg import Pose
from moveit_msgs.msg import CollisionObject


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

        self.roi_x_min = float(self.declare_parameter("roi_x_min", -0.15).value)
        self.roi_x_max = float(self.declare_parameter("roi_x_max", 0.75).value)
        self.roi_y_min = float(self.declare_parameter("roi_y_min", -0.45).value)
        self.roi_y_max = float(self.declare_parameter("roi_y_max", 0.65).value)
        self.roi_z_min = float(self.declare_parameter("roi_z_min", 0.015).value)
        self.roi_z_max = float(self.declare_parameter("roi_z_max", 0.70).value)
        self.max_xy_radius = float(self.declare_parameter("max_xy_radius", 0.65).value)
        self.max_3d_radius = float(self.declare_parameter("max_3d_radius", 0.75).value)
        self.max_input_points = int(self.declare_parameter("max_input_points", 60000).value)
        self.min_points = int(self.declare_parameter("min_points", 50).value)
        self.voxel_size = float(self.declare_parameter("voxel_size", 0.080).value)
        self.box_padding = float(self.declare_parameter("box_padding", 0.010).value)
        self.max_boxes = int(self.declare_parameter("max_boxes", 220).value)
        self.publish_repetitions = int(self.declare_parameter("publish_repetitions", 3).value)

        self.tf_buffer = Buffer(cache_time=Duration(seconds=5.0))
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.latest_cloud: Optional[PointCloud2] = None

        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.cloud_subscription = self.create_subscription(
            PointCloud2, self.point_cloud_topic, self._handle_cloud, qos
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
            f"workspace is visible; call {self.clear_service} to remove it."
        )

    def _handle_cloud(self, cloud: PointCloud2) -> None:
        self.latest_cloud = cloud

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

        points = point_cloud2.read_points(cloud, field_names=["x", "y", "z"], skip_nans=True)
        if points.size == 0:
            return self._finish_response(response, False, "Latest point cloud has no points.")

        xyz = self._points_to_xyz(points)
        if xyz.size == 0:
            return self._finish_response(response, False, "Latest point cloud has no xyz points.")
        if xyz.shape[0] > self.max_input_points:
            step = max(1, xyz.shape[0] // self.max_input_points)
            xyz = xyz[::step]

        xyz_target = self._transform_points(xyz, transform.transform)
        candidates = self._filter_roi(xyz_target)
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
            f"{centers.shape[0]} boxes from {candidates.shape[0]} ROI points."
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
