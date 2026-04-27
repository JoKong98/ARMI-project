#!/usr/bin/env python3
import argparse
import os
from typing import Optional, Sequence

import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory
from moveit_msgs.action import HybridPlanner
from moveit_msgs.msg import Constraints, JointConstraint, MotionSequenceItem, MoveItErrorCodes
from rclpy.action import ActionClient
from rclpy.node import Node
from sensor_msgs.msg import JointState

from parametric_arm_control.workspace_bounds import (
    add_workspace_arguments,
    make_workspace_from_args,
)


DEFAULT_ARM_JOINTS = [
    "base_yaw_joint",
    "shoulder_pitch_joint",
    "upper_arm_roll_joint",
    "elbow_pitch_joint",
    "forearm_roll_joint",
    "wrist_pitch_joint",
    "wrist_yaw_joint",
    "tool_roll_joint",
]


class HybridNamedPoseClient(Node):
    def __init__(self, action_name: str):
        super().__init__("hybrid_named_pose_client")
        self.client = ActionClient(self, HybridPlanner, action_name)
        self.latest_joint_state: Optional[JointState] = None
        self.create_subscription(JointState, "/joint_states", self._on_joint_state, 10)

    def send_goal(self, args):
        if not self.client.wait_for_server(timeout_sec=args.server_timeout):
            raise RuntimeError(f"Hybrid Planner action server is not available: {args.action_name}")

        joint_targets = load_named_pose(args.named_poses_file, args.pose, args.joint_names)
        start_joint_state = self._wait_for_joint_state(args.joint_state_timeout)
        goal = HybridPlanner.Goal()
        goal.planning_group = args.planning_group

        item = MotionSequenceItem()
        item.blend_radius = 0.0
        item.req.group_name = args.planning_group
        item.req.pipeline_id = args.pipeline_id
        item.req.planner_id = args.planner_id
        item.req.num_planning_attempts = args.planning_attempts
        item.req.allowed_planning_time = args.allowed_planning_time
        item.req.max_velocity_scaling_factor = args.max_velocity_scaling
        item.req.max_acceleration_scaling_factor = args.max_acceleration_scaling
        item.req.workspace_parameters = make_workspace_from_args(args)
        if start_joint_state is not None:
            item.req.start_state.joint_state = start_joint_state
            item.req.start_state.is_diff = False
        item.req.goal_constraints.append(make_joint_constraints(joint_targets, args.tolerance))
        goal.motion_sequence.items.append(item)

        future = self.client.send_goal_async(goal, feedback_callback=self._feedback_callback)
        rclpy.spin_until_future_complete(self, future, timeout_sec=args.server_timeout)
        goal_handle = future.result()
        if goal_handle is None or not goal_handle.accepted:
            raise RuntimeError("Hybrid Planner rejected the goal.")

        result_future = goal_handle.get_result_async()
        rclpy.spin_until_future_complete(self, result_future, timeout_sec=args.result_timeout)
        if not result_future.done():
            raise TimeoutError("Timed out waiting for Hybrid Planner result.")
        return result_future.result().result

    def _on_joint_state(self, msg: JointState) -> None:
        if msg.name and msg.position:
            self.latest_joint_state = msg

    def _wait_for_joint_state(self, timeout_sec: float) -> Optional[JointState]:
        deadline = self.get_clock().now().nanoseconds + int(max(timeout_sec, 0.0) * 1e9)
        while rclpy.ok() and self.latest_joint_state is None:
            if self.get_clock().now().nanoseconds >= deadline:
                self.get_logger().warn("No /joint_states received; sending Hybrid request without explicit start_state.")
                return None
            rclpy.spin_once(self, timeout_sec=0.05)
        return self.latest_joint_state

    def _feedback_callback(self, feedback_msg):
        feedback = feedback_msg.feedback.feedback
        if feedback:
            self.get_logger().info(f"Hybrid feedback: {feedback}")


def load_named_pose(path: str, pose_name: str, requested_joints: Sequence[str]) -> dict[str, float]:
    named_poses_file = path
    if not named_poses_file:
        named_poses_file = os.path.join(
            get_package_share_directory("parametric_arm_control"),
            "config",
            "named_poses.yaml",
        )

    with open(named_poses_file, "r", encoding="utf-8") as stream:
        data = yaml.safe_load(stream)

    poses = data.get("poses", {})
    if pose_name not in poses:
        raise RuntimeError(
            f"Unknown named pose '{pose_name}'. Available: {', '.join(sorted(poses))}"
        )

    pose_data = poses[pose_name]
    file_joint_names = list(data.get("joint_names", []))
    pose_joint_names = list(pose_data.get("joint_names", file_joint_names))
    pose_positions = [float(value) for value in pose_data.get("positions", [])]
    if len(pose_joint_names) != len(pose_positions):
        raise RuntimeError(
            f"Named pose '{pose_name}' has {len(pose_positions)} positions for "
            f"{len(pose_joint_names)} joints."
        )

    pose_targets = dict(zip(pose_joint_names, pose_positions))
    missing = [joint for joint in requested_joints if joint not in pose_targets]
    if missing:
        raise RuntimeError(
            f"Named pose '{pose_name}' does not define arm joint(s): {', '.join(missing)}"
        )
    return {joint: pose_targets[joint] for joint in requested_joints}


def make_joint_constraints(joint_targets: dict[str, float], tolerance: float) -> Constraints:
    constraints = Constraints()
    constraints.name = "hybrid_named_pose_goal"
    for joint_name, position in joint_targets.items():
        joint_constraint = JointConstraint()
        joint_constraint.joint_name = joint_name
        joint_constraint.position = position
        joint_constraint.tolerance_above = tolerance
        joint_constraint.tolerance_below = tolerance
        joint_constraint.weight = 1.0
        constraints.joint_constraints.append(joint_constraint)
    return constraints


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Send a named arm pose to MoveIt Hybrid Planning."
    )
    parser.add_argument("pose", help="Named pose from parametric_arm_control/config/named_poses.yaml")
    parser.add_argument("--action-name", default="/run_hybrid_planning")
    parser.add_argument("--planning-group", default="arm")
    parser.add_argument("--pipeline-id", default="ompl")
    parser.add_argument("--planner-id", default="")
    parser.add_argument("--named-poses-file", default="")
    parser.add_argument("--joint-names", nargs="+", default=DEFAULT_ARM_JOINTS)
    parser.add_argument("--tolerance", type=float, default=0.01)
    parser.add_argument("--planning-attempts", type=int, default=1)
    parser.add_argument("--allowed-planning-time", type=float, default=5.0)
    parser.add_argument("--max-velocity-scaling", type=float, default=0.05)
    parser.add_argument("--max-acceleration-scaling", type=float, default=0.05)
    parser.add_argument("--server-timeout", type=float, default=10.0)
    parser.add_argument("--result-timeout", type=float, default=60.0)
    parser.add_argument("--joint-state-timeout", type=float, default=3.0)
    add_workspace_arguments(parser)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    rclpy.init()
    node = HybridNamedPoseClient(args.action_name)
    try:
        result = node.send_goal(args)
        print(f"error_code: {result.error_code.val}")
        print(f"error_message: {result.error_message}")
        return 0 if result.error_code.val == MoveItErrorCodes.SUCCESS else 2
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
