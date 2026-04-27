#!/usr/bin/env python3
import argparse
import copy
import random
import time
import zlib
from typing import Optional, Sequence

import rclpy
from geometry_msgs.msg import Pose
from moveit_msgs.action import HybridPlanner
from moveit_msgs.msg import (
    BoundingVolume,
    CollisionObject,
    Constraints,
    JointConstraint,
    MotionSequenceItem,
    MoveItErrorCodes,
    OrientationConstraint,
    PositionConstraint,
)
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import JointState
from shape_msgs.msg import SolidPrimitive
from tf2_ros import Buffer, TransformException, TransformListener
from visualization_msgs.msg import Marker

from parametric_arm_control.hybrid_named_pose_client import (
    DEFAULT_ARM_JOINTS,
    load_named_pose,
    make_joint_constraints,
)
from parametric_arm_control.workspace_bounds import (
    add_workspace_arguments,
    make_workspace_from_args,
)


class HybridObstacleDemo(Node):
    def __init__(self, action_name: str, collision_topic: str, marker_topic: str):
        super().__init__("hybrid_obstacle_demo")
        self.client = ActionClient(self, HybridPlanner, action_name)
        self.collision_publisher = self.create_publisher(CollisionObject, collision_topic, 10)
        self.marker_publisher = self.create_publisher(Marker, marker_topic, 10)
        self.latest_joint_state: Optional[JointState] = None
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.create_subscription(JointState, "/joint_states", self._on_joint_state, 10)

    def run(self, args) -> int:
        if not self.client.wait_for_server(timeout_sec=args.server_timeout):
            raise RuntimeError(f"Hybrid Planner action server is not available: {args.action_name}")

        rng = random.Random(args.random_seed)
        trial_results = []

        for trial_index in range(1, args.trials + 1):
            trial_args = self._make_trial_args(args, trial_index, rng)
            self.get_logger().info(
                f"Trial {trial_index}/{args.trials} obstacle: id={trial_args.id} "
                f"xyz=[{trial_args.x:.3f}, {trial_args.y:.3f}, {trial_args.z:.3f}] "
                f"size=[{trial_args.size_x:.3f}, {trial_args.size_y:.3f}, {trial_args.size_z:.3f}]"
            )

            if trial_args.clear_first:
                self._publish_obstacle(trial_args, remove=True)

            if trial_args.start_pose:
                self.get_logger().info(f"Moving to start pose '{trial_args.start_pose}' before obstacle injection")
                start_joint_state = self._wait_for_joint_state(trial_args.joint_state_timeout)
                start_targets = load_named_pose(
                    trial_args.named_poses_file, trial_args.start_pose, trial_args.joint_names
                )
                start_goal = self._make_goal(
                    trial_args,
                    start_targets,
                    start_joint_state,
                    apply_carry_upright=False,
                )
                start_result = self._send_goal_and_wait(start_goal, trial_args, inject_obstacle=False)
                print(f"trial: {trial_index}")
                print(f"start_error_code: {start_result.error_code.val}")
                print(f"start_error_message: {start_result.error_message}")
                if start_result.error_code.val != MoveItErrorCodes.SUCCESS:
                    trial_results.append(start_result.error_code.val)
                    if trial_args.stop_on_failure:
                        return 2
                    continue
                time.sleep(trial_args.settle_delay)

            if trial_args.inject_mode == "before_goal":
                self._publish_obstacle(trial_args, remove=False)
                time.sleep(trial_args.obstacle_settle_delay)

            result = None
            target_poses = [trial_args.pose]
            if trial_args.via_pose:
                target_poses = [trial_args.via_pose, trial_args.pose]

            for target_index, target_pose in enumerate(target_poses):
                start_joint_state = self._wait_for_joint_state(trial_args.joint_state_timeout)
                joint_targets = load_named_pose(trial_args.named_poses_file, target_pose, trial_args.joint_names)
                goal = self._make_goal(
                    trial_args,
                    joint_targets,
                    start_joint_state,
                    apply_carry_upright=trial_args.carry_upright,
                )
                result = self._send_goal_and_wait(
                    goal,
                    trial_args,
                    inject_obstacle=trial_args.inject_mode == "during_motion" and target_index == 0,
                )
                if result.error_code.val != MoveItErrorCodes.SUCCESS:
                    break

            if trial_args.remove_after:
                if trial_args.hold_after_result > 0.0:
                    time.sleep(trial_args.hold_after_result)
                self._publish_obstacle(trial_args, remove=True)

            print(f"trial: {trial_index}")
            print(f"obstacle_id: {trial_args.id}")
            print(f"obstacle_xyz: [{trial_args.x:.3f}, {trial_args.y:.3f}, {trial_args.z:.3f}]")
            print(
                f"obstacle_size: [{trial_args.size_x:.3f}, {trial_args.size_y:.3f}, {trial_args.size_z:.3f}]"
            )
            print(f"error_code: {result.error_code.val}")
            print(f"error_message: {result.error_message}")
            trial_results.append(result.error_code.val)

            if result.error_code.val != MoveItErrorCodes.SUCCESS and trial_args.stop_on_failure:
                return 2

        success_count = sum(1 for code in trial_results if code == MoveItErrorCodes.SUCCESS)
        print(f"trials: {len(trial_results)}")
        print(f"successes: {success_count}")
        print(f"failures: {len(trial_results) - success_count}")
        return 0 if success_count == len(trial_results) else 2

    def _make_trial_args(self, args, trial_index: int, rng: random.Random):
        trial_args = copy.copy(args)
        if args.trials > 1:
            trial_args.id = f"{args.id}_{trial_index:03d}"

        if args.random_obstacle:
            trial_args.x = self._sample_range(rng, args.x_min, args.x_max, "x")
            trial_args.y = self._sample_range(rng, args.y_min, args.y_max, "y")
            trial_args.z = self._sample_range(rng, args.z_min, args.z_max, "z")

        if args.random_size:
            trial_args.size_x = self._sample_range(rng, args.size_x_min, args.size_x_max, "size_x")
            trial_args.size_y = self._sample_range(rng, args.size_y_min, args.size_y_max, "size_y")
            trial_args.size_z = self._sample_range(rng, args.size_z_min, args.size_z_max, "size_z")

        return trial_args

    @staticmethod
    def _sample_range(rng: random.Random, minimum: float, maximum: float, name: str) -> float:
        if minimum > maximum:
            raise ValueError(f"{name}_min must be <= {name}_max")
        return rng.uniform(minimum, maximum)

    def _send_goal_and_wait(self, goal: HybridPlanner.Goal, args, inject_obstacle: bool):
        send_future = self.client.send_goal_async(goal, feedback_callback=self._feedback_callback)
        rclpy.spin_until_future_complete(self, send_future, timeout_sec=args.server_timeout)
        goal_handle = send_future.result()
        if goal_handle is None or not goal_handle.accepted:
            raise RuntimeError("Hybrid Planner rejected the goal.")

        injected = False
        result_future = goal_handle.get_result_async()
        start_time = time.monotonic()
        deadline = start_time + args.result_timeout
        while rclpy.ok() and not result_future.done():
            elapsed = time.monotonic() - start_time
            if inject_obstacle and not injected and elapsed >= args.inject_delay:
                self._publish_obstacle(args, remove=False)
                injected = True
            if time.monotonic() >= deadline:
                raise TimeoutError("Timed out waiting for Hybrid Planner result.")
            rclpy.spin_once(self, timeout_sec=0.05)

        return result_future.result().result

    def _make_goal(
        self,
        args,
        joint_targets: dict[str, float],
        start_joint_state: JointState,
        apply_carry_upright: bool,
    ) -> HybridPlanner.Goal:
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
        item.req.start_state.joint_state = start_joint_state
        item.req.start_state.is_diff = False
        item.req.path_constraints = self._make_path_constraints(args, apply_carry_upright)
        item.req.goal_constraints.append(make_joint_constraints(joint_targets, args.tolerance))
        goal.motion_sequence.items.append(item)
        return goal

    def _make_path_constraints(self, args, apply_carry_upright: bool) -> Constraints:
        constraints = Constraints()
        constraints.name = "hybrid_path_constraints"

        if args.use_safety_constraints:
            safety_constraints = self._make_safety_path_constraints(args)
            constraints.joint_constraints.extend(safety_constraints.joint_constraints)
            constraints.position_constraints.extend(safety_constraints.position_constraints)

        if apply_carry_upright:
            constraints.orientation_constraints.append(self._make_carry_upright_constraint(args))

        return constraints

    def _make_safety_path_constraints(self, args) -> Constraints:
        constraints = Constraints()
        constraints.name = "stay_above_table_region"
        ranges = {
            "shoulder_pitch_joint": (args.safe_shoulder_min, args.safe_shoulder_max),
            "upper_arm_roll_joint": (args.safe_upper_arm_roll_min, args.safe_upper_arm_roll_max),
            "elbow_pitch_joint": (args.safe_elbow_min, args.safe_elbow_max),
            "forearm_roll_joint": (args.safe_forearm_roll_min, args.safe_forearm_roll_max),
            "wrist_pitch_joint": (args.safe_wrist_pitch_min, args.safe_wrist_pitch_max),
            "wrist_yaw_joint": (args.safe_wrist_yaw_min, args.safe_wrist_yaw_max),
            "tool_roll_joint": (args.safe_tool_roll_min, args.safe_tool_roll_max),
        }
        for joint_name, (minimum, maximum) in ranges.items():
            if minimum > maximum:
                raise ValueError(f"{joint_name} safety minimum must be <= maximum")
            center = (minimum + maximum) * 0.5
            joint_constraint = JointConstraint()
            joint_constraint.joint_name = joint_name
            joint_constraint.position = center
            joint_constraint.tolerance_below = center - minimum
            joint_constraint.tolerance_above = maximum - center
            joint_constraint.weight = 1.0
            constraints.joint_constraints.append(joint_constraint)

        for link_name in args.safe_cartesian_links:
            constraints.position_constraints.append(self._make_above_table_constraint(args, link_name))
        return constraints

    def _make_above_table_constraint(self, args, link_name: str) -> PositionConstraint:
        if args.safe_cartesian_z_min >= args.safe_cartesian_z_max:
            raise ValueError("safe_cartesian_z_min must be < safe_cartesian_z_max")

        region = BoundingVolume()
        primitive = SolidPrimitive()
        primitive.type = SolidPrimitive.BOX
        primitive.dimensions = [
            args.safe_cartesian_size_x,
            args.safe_cartesian_size_y,
            args.safe_cartesian_z_max - args.safe_cartesian_z_min,
        ]

        pose = Pose()
        pose.position.x = args.safe_cartesian_center_x
        pose.position.y = args.safe_cartesian_center_y
        pose.position.z = (args.safe_cartesian_z_min + args.safe_cartesian_z_max) * 0.5
        pose.orientation.w = 1.0

        region.primitives.append(primitive)
        region.primitive_poses.append(pose)

        constraint = PositionConstraint()
        constraint.header.frame_id = args.frame
        constraint.link_name = link_name
        constraint.constraint_region = region
        constraint.weight = 1.0
        return constraint

    def _make_carry_upright_constraint(self, args) -> OrientationConstraint:
        try:
            transform = self.tf_buffer.lookup_transform(args.upright_frame, args.upright_link, Time())
        except TransformException as error:
            raise RuntimeError(
                f"Cannot read current orientation for {args.upright_link} in {args.upright_frame}: {error}"
            ) from error

        constraint = OrientationConstraint()
        constraint.header.frame_id = args.upright_frame
        constraint.link_name = args.upright_link
        constraint.orientation = transform.transform.rotation
        constraint.absolute_x_axis_tolerance = args.upright_x_tolerance
        constraint.absolute_y_axis_tolerance = args.upright_y_tolerance
        constraint.absolute_z_axis_tolerance = args.upright_z_tolerance
        constraint.weight = args.upright_weight
        self.get_logger().info(
            "Carry-upright constraint: link=%s frame=%s tolerance=[%.3f, %.3f, %.3f]"
            % (
                args.upright_link,
                args.upright_frame,
                args.upright_x_tolerance,
                args.upright_y_tolerance,
                args.upright_z_tolerance,
            )
        )
        return constraint

    def _publish_obstacle(self, args, remove: bool) -> None:
        collision_object = CollisionObject()
        collision_object.header.frame_id = args.frame
        collision_object.id = args.id
        collision_object.operation = CollisionObject.REMOVE if remove else CollisionObject.ADD

        if not remove:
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
            self.collision_publisher.publish(collision_object)
            self.marker_publisher.publish(self._make_marker(args, collision_object.header.stamp, remove))
            rclpy.spin_once(self, timeout_sec=args.repeat_delay)

        action = "Removed" if remove else "Injected"
        self.get_logger().info(f"{action} collision object '{args.id}'")

    def _make_marker(self, args, stamp, remove: bool) -> Marker:
        marker = Marker()
        marker.header.frame_id = args.frame
        marker.header.stamp = stamp
        marker.ns = "collision_objects"
        marker.id = zlib.crc32(args.id.encode("utf-8")) & 0x7FFFFFFF
        marker.type = Marker.CUBE
        marker.action = Marker.DELETE if remove else Marker.ADD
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

    def _on_joint_state(self, msg: JointState) -> None:
        if msg.name and msg.position:
            self.latest_joint_state = msg

    def _wait_for_joint_state(self, timeout_sec: float) -> JointState:
        deadline = time.monotonic() + max(timeout_sec, 0.0)
        while rclpy.ok() and self.latest_joint_state is None:
            if time.monotonic() >= deadline:
                raise TimeoutError("No /joint_states received before sending Hybrid request.")
            rclpy.spin_once(self, timeout_sec=0.05)
        return self.latest_joint_state

    def _feedback_callback(self, feedback_msg) -> None:
        feedback = feedback_msg.feedback.feedback
        if feedback:
            self.get_logger().info(f"Hybrid feedback: {feedback}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Send a Hybrid named-pose goal and inject a collision box while it is running."
    )
    parser.add_argument("pose", nargs="?", default="sweep_right")
    parser.add_argument("--action-name", default="/run_hybrid_planning")
    parser.add_argument("--collision-topic", default="/collision_object")
    parser.add_argument("--marker-topic", default="/collision_object_marker")
    parser.add_argument("--planning-group", default="arm")
    parser.add_argument("--pipeline-id", default="ompl")
    parser.add_argument("--planner-id", default="")
    parser.add_argument("--named-poses-file", default="")
    parser.add_argument("--joint-names", nargs="+", default=DEFAULT_ARM_JOINTS)
    parser.add_argument("--tolerance", type=float, default=0.01)
    parser.add_argument("--planning-attempts", type=int, default=1)
    parser.add_argument("--allowed-planning-time", type=float, default=5.0)
    parser.add_argument("--max-velocity-scaling", type=float, default=0.04)
    parser.add_argument("--max-acceleration-scaling", type=float, default=0.04)
    parser.add_argument("--joint-state-timeout", type=float, default=3.0)
    parser.add_argument("--server-timeout", type=float, default=10.0)
    parser.add_argument("--result-timeout", type=float, default=60.0)
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--stop-on-failure", action="store_true")
    parser.add_argument("--random-seed", type=int, default=None)
    parser.add_argument("--random-obstacle", action="store_true")
    parser.add_argument("--random-size", action="store_true")
    parser.add_argument("--start-pose", default="sweep_left")
    parser.add_argument("--via-pose", default="sweep_center_high")
    parser.add_argument("--settle-delay", type=float, default=0.5)
    parser.add_argument(
        "--inject-mode",
        choices=["before_goal", "during_motion", "none"],
        default="before_goal",
        help=(
            "before_goal adds the obstacle before planning the target motion; "
            "during_motion injects it while executing and is experimental."
        ),
    )
    parser.add_argument("--inject-delay", type=float, default=0.35)
    parser.add_argument("--obstacle-settle-delay", type=float, default=0.6)
    parser.add_argument("--hold-after-result", type=float, default=2.0)
    parser.add_argument("--id", default="dynamic_obstacle_box")
    parser.add_argument("--frame", default="base_link")
    parser.add_argument("--x", type=float, default=0.42)
    parser.add_argument("--y", type=float, default=0.24)
    parser.add_argument("--z", type=float, default=0.16)
    parser.add_argument("--size-x", type=float, default=0.06)
    parser.add_argument("--size-y", type=float, default=0.06)
    parser.add_argument("--size-z", type=float, default=0.16)
    parser.add_argument("--x-min", type=float, default=0.30)
    parser.add_argument("--x-max", type=float, default=0.50)
    parser.add_argument("--y-min", type=float, default=0.08)
    parser.add_argument("--y-max", type=float, default=0.32)
    parser.add_argument("--z-min", type=float, default=0.10)
    parser.add_argument("--z-max", type=float, default=0.22)
    parser.add_argument("--size-x-min", type=float, default=0.04)
    parser.add_argument("--size-x-max", type=float, default=0.10)
    parser.add_argument("--size-y-min", type=float, default=0.04)
    parser.add_argument("--size-y-max", type=float, default=0.10)
    parser.add_argument("--size-z-min", type=float, default=0.12)
    parser.add_argument("--size-z-max", type=float, default=0.24)
    parser.add_argument("--use-safety-constraints", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--safe-shoulder-min", type=float, default=-1.40)
    parser.add_argument("--safe-shoulder-max", type=float, default=-0.20)
    parser.add_argument("--safe-upper-arm-roll-min", type=float, default=-1.20)
    parser.add_argument("--safe-upper-arm-roll-max", type=float, default=1.20)
    parser.add_argument("--safe-elbow-min", type=float, default=0.60)
    parser.add_argument("--safe-elbow-max", type=float, default=1.85)
    parser.add_argument("--safe-forearm-roll-min", type=float, default=-1.20)
    parser.add_argument("--safe-forearm-roll-max", type=float, default=1.20)
    parser.add_argument("--safe-wrist-pitch-min", type=float, default=-1.25)
    parser.add_argument("--safe-wrist-pitch-max", type=float, default=-0.15)
    parser.add_argument("--safe-wrist-yaw-min", type=float, default=-1.20)
    parser.add_argument("--safe-wrist-yaw-max", type=float, default=1.20)
    parser.add_argument("--safe-tool-roll-min", type=float, default=-1.20)
    parser.add_argument("--safe-tool-roll-max", type=float, default=1.20)
    parser.add_argument(
        "--safe-cartesian-links",
        nargs="+",
        default=["gripper_tcp_link", "gripper_mount_link"],
    )
    parser.add_argument("--safe-cartesian-center-x", type=float, default=0.0)
    parser.add_argument("--safe-cartesian-center-y", type=float, default=0.0)
    parser.add_argument("--safe-cartesian-size-x", type=float, default=2.0)
    parser.add_argument("--safe-cartesian-size-y", type=float, default=2.0)
    parser.add_argument("--safe-cartesian-z-min", type=float, default=0.060)
    parser.add_argument("--safe-cartesian-z-max", type=float, default=1.200)
    parser.add_argument(
        "--carry-upright",
        action="store_true",
        help=(
            "Keep the current TCP orientation during the target/via moves. "
            "Use after moving to the start/pregrasp pose for cup-like objects."
        ),
    )
    parser.add_argument("--upright-link", default="gripper_tcp_link")
    parser.add_argument("--upright-frame", default="base_link")
    parser.add_argument("--upright-x-tolerance", type=float, default=0.12)
    parser.add_argument("--upright-y-tolerance", type=float, default=0.12)
    parser.add_argument("--upright-z-tolerance", type=float, default=3.14159)
    parser.add_argument("--upright-weight", type=float, default=1.0)
    add_workspace_arguments(parser)
    parser.add_argument("--clear-first", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--keep-after", action="store_false", dest="remove_after")
    parser.set_defaults(remove_after=True)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--repeat-delay", type=float, default=0.05)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.trials < 1:
        raise SystemExit("--trials must be >= 1")
    rclpy.init()
    node = HybridObstacleDemo(args.action_name, args.collision_topic, args.marker_topic)
    try:
        return node.run(args)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
