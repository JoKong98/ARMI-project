#!/usr/bin/env python3
from typing import Optional

import numpy as np
import rclpy
from geometry_msgs.msg import PoseStamped
from parametric_arm_interfaces.msg import DetectedObjectArray
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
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


class RecognizedObjectTfMonitor(Node):
    def __init__(self):
        super().__init__("recognized_object_tf_monitor")
        self.input_topic = self.declare_parameter("input_topic", "/recognized_objects").value
        self.target_frame = self.declare_parameter("target_frame", "base_link").value
        self.warn_if_no_tf = bool(self.declare_parameter("warn_if_no_tf", True).value)

        self.tf_buffer = Buffer(cache_time=Duration(seconds=5.0))
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.subscription = self.create_subscription(
            DetectedObjectArray, self.input_topic, self._handle_detections, 10
        )
        self.get_logger().info(
            f"Monitoring {self.input_topic}; target frame is {self.target_frame}"
        )

    def _handle_detections(self, detections: DetectedObjectArray) -> None:
        if not detections.objects:
            self.get_logger().info("recognized_objects: no objects in latest message")
            return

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
