#!/usr/bin/env python3
from typing import Optional

import numpy as np
import rclpy
from geometry_msgs.msg import Point, PoseStamped
from parametric_arm_interfaces.msg import DetectedObjectArray
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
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


def parse_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


class RecognizedObjectTfMonitor(Node):
    def __init__(self):
        super().__init__("recognized_object_tf_monitor")
        self.input_topic = self.declare_parameter("input_topic", "/recognized_objects").value
        self.target_frame = self.declare_parameter("target_frame", "base_link").value
        self.warn_if_no_tf = parse_bool(
            self.declare_parameter("warn_if_no_tf", True).value
        )
        self.publish_markers = parse_bool(
            self.declare_parameter("publish_markers", True).value
        )
        self.marker_topic = self.declare_parameter(
            "marker_topic", "/recognized_object_center_markers"
        ).value
        self.marker_scale = float(self.declare_parameter("marker_scale", 0.025).value)
        self.marker_text_scale = float(
            self.declare_parameter("marker_text_scale", 0.035).value
        )
        self.marker_text_z_offset = float(
            self.declare_parameter("marker_text_z_offset", 0.045).value
        )
        self.marker_lifetime_sec = float(
            self.declare_parameter("marker_lifetime_sec", 0.8).value
        )

        self.tf_buffer = Buffer(cache_time=Duration(seconds=5.0))
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.subscription = self.create_subscription(
            DetectedObjectArray, self.input_topic, self._handle_detections, 10
        )
        self.marker_publisher = None
        if self.publish_markers:
            self.marker_publisher = self.create_publisher(
                MarkerArray, self.marker_topic, 10
            )
        self.get_logger().info(
            f"Monitoring {self.input_topic}; target frame is {self.target_frame}"
        )
        if self.marker_publisher is not None:
            self.get_logger().info(
                f"Publishing RViz object center markers on {self.marker_topic}"
            )

    def _handle_detections(self, detections: DetectedObjectArray) -> None:
        marker_array = self._make_marker_array()

        if not detections.objects:
            self.get_logger().info("recognized_objects: no objects in latest message")
            self._publish_markers(marker_array)
            return

        marker_id = 0
        for detection in detections.objects:
            pose = detection.pose
            transformed = pose
            if pose.header.frame_id != self.target_frame:
                transformed = self._transform_pose(pose, self.target_frame)
                if transformed is None:
                    continue

            point = transformed.pose.position
            self.get_logger().info(
                f"{detection.label} score={detection.score:.2f} "
                f"{transformed.header.frame_id}: "
                f"x={point.x:.3f}, y={point.y:.3f}, z={point.z:.3f}"
            )
            self._append_center_markers(marker_array, marker_id, detection, transformed)
            marker_id += 1

        self._publish_markers(marker_array)

    def _transform_pose(self, pose: PoseStamped, target_frame: str) -> Optional[PoseStamped]:
        source_frame = pose.header.frame_id
        if not source_frame:
            return None
        try:
            transform = self.tf_buffer.lookup_transform(
                target_frame, source_frame, Time(), timeout=Duration(seconds=0.05)
            )
        except TransformException as error:
            if self.warn_if_no_tf:
                self.get_logger().warn(
                    f"Cannot transform {source_frame} -> {target_frame}: {error}",
                    throttle_duration_sec=2.0,
                )
            return None

        point = np.array(
            [pose.pose.position.x, pose.pose.position.y, pose.pose.position.z],
            dtype=np.float64,
        )
        translation = np.array(
            [
                transform.transform.translation.x,
                transform.transform.translation.y,
                transform.transform.translation.z,
            ],
            dtype=np.float64,
        )
        rotation = quaternion_to_matrix(
            transform.transform.rotation.x,
            transform.transform.rotation.y,
            transform.transform.rotation.z,
            transform.transform.rotation.w,
        )
        transformed = rotation @ point + translation

        output = PoseStamped()
        output.header.stamp = pose.header.stamp
        output.header.frame_id = target_frame
        output.pose.position.x = float(transformed[0])
        output.pose.position.y = float(transformed[1])
        output.pose.position.z = float(transformed[2])
        output.pose.orientation.w = 1.0
        return output

    def _make_marker_array(self) -> MarkerArray:
        marker_array = MarkerArray()
        delete_all = Marker()
        delete_all.header.frame_id = self.target_frame
        delete_all.action = Marker.DELETEALL
        marker_array.markers.append(delete_all)
        return marker_array

    def _publish_markers(self, marker_array: MarkerArray) -> None:
        if self.marker_publisher is not None:
            self.marker_publisher.publish(marker_array)

    def _apply_lifetime(self, marker: Marker) -> None:
        seconds = max(0.0, self.marker_lifetime_sec)
        marker.lifetime.sec = int(seconds)
        marker.lifetime.nanosec = int((seconds - int(seconds)) * 1_000_000_000)

    def _append_center_markers(
        self,
        marker_array: MarkerArray,
        marker_id: int,
        detection,
        transformed: PoseStamped,
    ) -> None:
        point = transformed.pose.position

        sphere = Marker()
        sphere.header = transformed.header
        sphere.ns = "recognized_object_center"
        sphere.id = marker_id
        sphere.type = Marker.SPHERE
        sphere.action = Marker.ADD
        sphere.pose = transformed.pose
        sphere.pose.orientation.x = 0.0
        sphere.pose.orientation.y = 0.0
        sphere.pose.orientation.z = 0.0
        sphere.pose.orientation.w = 1.0
        sphere.scale.x = self.marker_scale
        sphere.scale.y = self.marker_scale
        sphere.scale.z = self.marker_scale
        sphere.color.r = 1.0
        sphere.color.g = 0.88
        sphere.color.b = 0.05
        sphere.color.a = 0.95
        self._apply_lifetime(sphere)
        marker_array.markers.append(sphere)

        text = Marker()
        text.header = transformed.header
        text.ns = "recognized_object_center_label"
        text.id = 1000 + marker_id
        text.type = Marker.TEXT_VIEW_FACING
        text.action = Marker.ADD
        text.pose = transformed.pose
        text.pose.position.z += self.marker_text_z_offset
        text.pose.orientation.x = 0.0
        text.pose.orientation.y = 0.0
        text.pose.orientation.z = 0.0
        text.pose.orientation.w = 1.0
        text.scale.z = self.marker_text_scale
        text.color.r = 1.0
        text.color.g = 1.0
        text.color.b = 1.0
        text.color.a = 0.95
        text.text = (
            f"{detection.label} {detection.score:.2f}\n"
            f"x={point.x:.3f} y={point.y:.3f} z={point.z:.3f}"
        )
        self._apply_lifetime(text)
        marker_array.markers.append(text)

        stem = Marker()
        stem.header = transformed.header
        stem.ns = "recognized_object_center_stem"
        stem.id = 2000 + marker_id
        stem.type = Marker.LINE_LIST
        stem.action = Marker.ADD
        stem.scale.x = max(0.003, self.marker_scale * 0.12)
        stem.color.r = 1.0
        stem.color.g = 0.88
        stem.color.b = 0.05
        stem.color.a = 0.70
        top = Point()
        top.x = point.x
        top.y = point.y
        top.z = point.z
        bottom = Point()
        bottom.x = point.x
        bottom.y = point.y
        bottom.z = 0.0
        stem.points = [top, bottom]
        self._apply_lifetime(stem)
        marker_array.markers.append(stem)


def main(args: Optional[list[str]] = None) -> int:
    rclpy.init(args=args)
    node = RecognizedObjectTfMonitor()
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
