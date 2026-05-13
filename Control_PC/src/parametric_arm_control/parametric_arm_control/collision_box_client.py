#!/usr/bin/env python3
import argparse
import zlib
from typing import Optional, Sequence

import rclpy
from geometry_msgs.msg import Pose
from moveit_msgs.msg import CollisionObject
from rclpy.node import Node
from shape_msgs.msg import SolidPrimitive
from visualization_msgs.msg import Marker


class CollisionBoxClient(Node):
    def __init__(self, topic: str, marker_topic: str):
        super().__init__("collision_box_client")
        self.publisher = self.create_publisher(CollisionObject, topic, 10)
        self.marker_publisher = self.create_publisher(Marker, marker_topic, 10)

    def publish_box(self, args) -> CollisionObject:
        collision_object = CollisionObject()
        collision_object.header.frame_id = args.frame
        collision_object.id = args.id
        collision_object.operation = (
            CollisionObject.REMOVE if args.remove else CollisionObject.ADD
        )

        if not args.remove:
            primitive = SolidPrimitive()
            primitive.type = SolidPrimitive.BOX
            primitive.dimensions = [args.size_x, args.size_y, args.size_z]

            pose = Pose()
            pose.position.x = args.x
            pose.position.y = args.y
            pose.position.z = args.z
            pose.orientation.w = 1.0

            collision_object.primitives.append(primitive)
            collision_object.primitive_poses.append(pose)

        for _ in range(max(args.repetitions, 1)):
            collision_object.header.stamp = self.get_clock().now().to_msg()
            self.publisher.publish(collision_object)
            self.marker_publisher.publish(self._make_marker(args, collision_object.header.stamp))
            rclpy.spin_once(self, timeout_sec=args.repeat_delay)
        return collision_object

    def _make_marker(self, args, stamp) -> Marker:
        marker = Marker()
        marker.header.frame_id = args.frame
        marker.header.stamp = stamp
        marker.ns = "collision_objects"
        marker.id = zlib.crc32(args.id.encode("utf-8")) & 0x7FFFFFFF
        marker.type = Marker.CUBE
        marker.action = Marker.DELETE if args.remove else Marker.ADD
        marker.pose.position.x = args.x
        marker.pose.position.y = args.y
        marker.pose.position.z = args.z
        marker.pose.orientation.w = 1.0
        marker.scale.x = args.size_x
        marker.scale.y = args.size_y
        marker.scale.z = args.size_z
        marker.color.r = 1.0
        marker.color.g = 0.12
        marker.color.b = 0.02
        marker.color.a = 0.80
        return marker


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Add or remove a simple box collision object in the MoveIt planning scene."
    )
    parser.add_argument("--topic", default="/collision_object")
    parser.add_argument("--marker-topic", default="/collision_object_marker")
    parser.add_argument("--id", default="manual_obstacle_box")
    parser.add_argument("--frame", default="base_link")
    parser.add_argument("--x", type=float, default=0.32)
    parser.add_argument("--y", type=float, default=0.12)
    parser.add_argument("--z", type=float, default=0.12)
    parser.add_argument("--size-x", type=float, default=0.08)
    parser.add_argument("--size-y", type=float, default=0.08)
    parser.add_argument("--size-z", type=float, default=0.24)
    parser.add_argument("--remove", action="store_true")
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--repeat-delay", type=float, default=0.10)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    rclpy.init()
    node = CollisionBoxClient(args.topic, args.marker_topic)
    try:
        collision_object = node.publish_box(args)
        action = "removed" if args.remove else "added"
        print(
            f"{action}: id={collision_object.id} frame={collision_object.header.frame_id} "
            f"topic={args.topic}"
        )
        return 0
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
