#!/usr/bin/env python3
from typing import Optional

import rclpy
from parametric_arm_interfaces.msg import DetectedObject, DetectedObjectArray
from rclpy.node import Node


class MockDetectedObjectPublisher(Node):
    def __init__(self):
        super().__init__("mock_detected_object_publisher")
        self.topic = self.declare_parameter("topic", "/recognized_objects").value
        self.frame_id = self.declare_parameter("frame_id", "base_link").value
        self.label = self.declare_parameter("label", "bottle").value
        self.score = float(self.declare_parameter("score", 0.90).value)
        self.x = float(self.declare_parameter("x", 0.300).value)
        self.y = float(self.declare_parameter("y", 0.160).value)
        self.z = float(self.declare_parameter("z", -0.001).value)
        self.rate_hz = float(self.declare_parameter("rate_hz", 5.0).value)

        self.publisher = self.create_publisher(DetectedObjectArray, self.topic, 10)
        self.timer = self.create_timer(1.0 / max(self.rate_hz, 0.1), self._publish)
        self.get_logger().info(
            f"Publishing mock '{self.label}' detections on {self.topic} at "
            f"x={self.x:.3f}, y={self.y:.3f}, z={self.z:.3f}"
        )

    def _publish(self) -> None:
        now = self.get_clock().now().to_msg()
        detection = DetectedObject()
        detection.label = self.label
        detection.score = self.score
        detection.pose.header.stamp = now
        detection.pose.header.frame_id = self.frame_id
        detection.pose.pose.position.x = self.x
        detection.pose.pose.position.y = self.y
        detection.pose.pose.position.z = self.z
        detection.pose.pose.orientation.w = 1.0
        detection.bbox_center_x = 0.5
        detection.bbox_center_y = 0.5
        detection.bbox_width = 0.2
        detection.bbox_height = 0.2

        detections = DetectedObjectArray()
        detections.header.stamp = now
        detections.header.frame_id = self.frame_id
        detections.objects.append(detection)
        self.publisher.publish(detections)


def main(args: Optional[list[str]] = None) -> int:
    rclpy.init(args=args)
    node = MockDetectedObjectPublisher()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
