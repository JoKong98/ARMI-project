#!/usr/bin/env python3
import math
import os
import threading
from typing import Dict, Iterable, List, Optional, Tuple

import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory
from builtin_interfaces.msg import Duration
from control_msgs.action import FollowJointTrajectory
from geometry_msgs.msg import PoseStamped
from moveit_msgs.action import MoveGroup
from moveit_msgs.msg import Constraints, JointConstraint, OrientationConstraint, PositionConstraint
from moveit_msgs.msg import MoveItErrorCodes
from parametric_arm_interfaces.srv import (
    GetJointAngles,
    GoToJointTarget,
    GoToNamedPose,
    GoToPose,
)
from rclpy.action import ActionClient
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from sensor_msgs.msg import JointState
from shape_msgs.msg import SolidPrimitive
from std_srvs.srv import Trigger
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

from parametric_arm_control.workspace_bounds import (
    declare_workspace_parameters,
    make_workspace_from_node,
)


class ArmCommandServer(Node):
    def __init__(self):
        super().__init__("parametric_arm_command_server")
        self.callback_group = ReentrantCallbackGroup()

        self.declare_parameter("controller_action", "/arm_controller/follow_joint_trajectory")
        self.declare_parameter(
            "gripper_controller_action", "/gripper_controller/follow_joint_trajectory"
        )
        self.declare_parameter("move_group_action", "/move_action")
        self.declare_parameter("planning_group", "arm")
        self.declare_parameter("end_effector_link", "gripper_tcp_link")
        self.declare_parameter("default_frame_id", "base_link")
        self.declare_parameter("named_poses_file", "")
        self.declare_parameter("default_duration", 3.0)
        self.declare_parameter("min_duration", 1.0)
        self.declare_parameter("max_safe_velocity", 0.5)
        self.declare_parameter("max_velocity_scaling_factor", 1.0)
        self.declare_parameter("max_acceleration_scaling_factor", 1.0)
        self.declare_parameter("allowed_planning_time", 5.0)
        self.declare_parameter("position_tolerance", 0.01)
        self.declare_parameter("orientation_tolerance", 0.10)
        declare_workspace_parameters(self)
        self.declare_parameter(
            "joint_names",
            [
                "base_yaw_joint",
                "shoulder_pitch_joint",
                "upper_arm_roll_joint",
                "elbow_pitch_joint",
                "forearm_roll_joint",
                "wrist_pitch_joint",
                "wrist_yaw_joint",
                "tool_roll_joint",
                "gripper_finger_joint",
            ],
        )
        self.declare_parameter(
            "arm_joint_names",
            [
                "base_yaw_joint",
                "shoulder_pitch_joint",
                "upper_arm_roll_joint",
                "elbow_pitch_joint",
                "forearm_roll_joint",
                "wrist_pitch_joint",
                "wrist_yaw_joint",
                "tool_roll_joint",
            ],
        )
        self.declare_parameter("gripper_joint_names", ["gripper_finger_joint"])

        self.controller_action = self.get_parameter("controller_action").value
        self.gripper_controller_action = self.get_parameter(
            "gripper_controller_action"
        ).value
        self.move_group_action = self.get_parameter("move_group_action").value
        self.planning_group = self.get_parameter("planning_group").value
        self.end_effector_link = self.get_parameter("end_effector_link").value
        self.default_frame_id = self.get_parameter("default_frame_id").value
        self.default_duration = float(self.get_parameter("default_duration").value)
        self.min_duration = float(self.get_parameter("min_duration").value)
        self.max_safe_velocity = float(self.get_parameter("max_safe_velocity").value)
        self.max_velocity_scaling = float(
            self.get_parameter("max_velocity_scaling_factor").value
        )
        self.max_acceleration_scaling = float(
            self.get_parameter("max_acceleration_scaling_factor").value
        )
        self.allowed_planning_time = float(
            self.get_parameter("allowed_planning_time").value
        )
        self.position_tolerance = float(self.get_parameter("position_tolerance").value)
        self.orientation_tolerance = float(
            self.get_parameter("orientation_tolerance").value
        )
        self.joint_names = list(self.get_parameter("joint_names").value)
        self.arm_joint_names = list(self.get_parameter("arm_joint_names").value)
        self.gripper_joint_names = list(self.get_parameter("gripper_joint_names").value)

        self.current_positions: Dict[str, float] = {}
        self.last_goal_handle = None
        self.named_poses = self._load_named_poses()

        self.trajectory_client = ActionClient(
            self,
            FollowJointTrajectory,
            self.controller_action,
            callback_group=self.callback_group,
        )
        self.gripper_trajectory_client = ActionClient(
            self,
            FollowJointTrajectory,
            self.gripper_controller_action,
            callback_group=self.callback_group,
        )
        self.move_group_client = ActionClient(
            self,
            MoveGroup,
            self.move_group_action,
            callback_group=self.callback_group,
        )

        self.create_subscription(
            JointState,
            "/joint_states",
            self._on_joint_state,
            10,
            callback_group=self.callback_group,
        )

        self.create_service(
            GoToJointTarget,
            "go_to_joint_target",
            self._handle_go_to_joint_target,
            callback_group=self.callback_group,
        )
        self.create_service(
            GoToNamedPose,
            "go_to_named_pose",
            self._handle_go_to_named_pose,
            callback_group=self.callback_group,
        )
        self.create_service(
            GoToPose,
            "go_to_pose",
            self._handle_go_to_pose,
            callback_group=self.callback_group,
        )
        self.create_service(
            GetJointAngles,
            "get_joint_angles",
            self._handle_get_joint_angles,
            callback_group=self.callback_group,
        )
        self.create_service(
            Trigger,
            "stop_motion",
            self._handle_stop_motion,
            callback_group=self.callback_group,
        )

        self.get_logger().info(
            "Arm command services are ready: go_to_joint_target, go_to_named_pose, "
            "go_to_pose, get_joint_angles, stop_motion"
        )

    def _load_named_poses(self) -> Dict[str, Tuple[List[str], List[float]]]:
        configured = self.get_parameter("named_poses_file").value
        path = configured
        if not path:
            path = os.path.join(
                get_package_share_directory("parametric_arm_control"),
                "config",
                "named_poses.yaml",
            )

        with open(path, "r", encoding="utf-8") as stream:
            data = yaml.safe_load(stream)

        file_joint_names = list(data.get("joint_names", []))
        unknown_file_joints = [joint for joint in file_joint_names if joint not in self.joint_names]
        if unknown_file_joints:
            raise RuntimeError(
                f"Named pose file has unknown joints: {', '.join(unknown_file_joints)}"
            )

        poses = {}
        for name, pose_data in data.get("poses", {}).items():
            pose_joint_names = list(pose_data.get("joint_names", file_joint_names))
            unknown = [joint for joint in pose_joint_names if joint not in self.joint_names]
            if unknown:
                raise RuntimeError(
                    f"Named pose '{name}' has unknown joints: {', '.join(unknown)}"
                )
            positions = [float(value) for value in pose_data.get("positions", [])]
            if len(positions) != len(pose_joint_names):
                raise RuntimeError(
                    f"Named pose '{name}' has {len(positions)} positions, expected "
                    f"{len(pose_joint_names)}"
                )
            poses[name] = (pose_joint_names, positions)

        return poses

    def _on_joint_state(self, msg: JointState) -> None:
        for name, position in zip(msg.name, msg.position):
            self.current_positions[name] = float(position)

    def _handle_get_joint_angles(self, request, response):
        names = list(request.joint_names) if request.joint_names else self.joint_names
        missing = [name for name in names if name not in self.current_positions]
        response.joint_names = names
        response.positions = [self.current_positions.get(name, math.nan) for name in names]
        response.success = not missing
        response.message = (
            "ok" if not missing else f"No joint state yet for: {', '.join(missing)}"
        )
        return response

    def _handle_go_to_named_pose(self, request, response):
        if request.name not in self.named_poses:
            response.success = False
            response.message = (
                f"Unknown named pose '{request.name}'. Available: "
                f"{', '.join(sorted(self.named_poses))}"
            )
            return response

        pose_joint_names, pose_positions = self.named_poses[request.name]
        try:
            joint_names, positions = self._validate_joint_target(
                pose_joint_names, pose_positions
            )
        except ValueError as error:
            response.success = False
            response.message = str(error)
            return response

        duration = float(request.duration) if request.duration > 0.0 else 0.0
        success, message = self._send_partitioned_joint_trajectory(
            joint_names, positions, duration, request.wait
        )
        response.success = success
        response.message = message
        response.joint_names = joint_names
        response.positions = positions
        return response

    def _handle_go_to_joint_target(self, request, response):
        try:
            joint_names, positions = self._validate_joint_target(
                request.joint_names, request.positions
            )
        except ValueError as error:
            response.success = False
            response.message = str(error)
            return response

        success, message = self._send_partitioned_joint_trajectory(
            joint_names, positions, float(request.duration), request.wait
        )
        response.success = success
        response.message = message
        response.joint_names = joint_names
        response.positions = positions
        return response

    def _handle_go_to_pose(self, request, response):
        pose_link = request.pose_link or self.end_effector_link
        pose = request.target
        if not pose.header.frame_id:
            pose.header.frame_id = self.default_frame_id

        position_tolerance = (
            float(request.position_tolerance)
            if request.position_tolerance > 0.0
            else self.position_tolerance
        )
        orientation_tolerance = (
            float(request.orientation_tolerance)
            if request.orientation_tolerance > 0.0
            else self.orientation_tolerance
        )

        success, message, names, positions = self._send_move_group_pose_goal(
            pose,
            pose_link,
            position_tolerance,
            orientation_tolerance,
            plan_only=request.plan_only,
            wait=request.wait,
        )
        response.success = success
        response.message = message
        response.joint_names = names
        response.positions = positions
        return response

    def _handle_stop_motion(self, request, response):
        if self.last_goal_handle is None:
            response.success = True
            response.message = "No active trajectory goal to cancel."
            return response

        cancel_future = self.last_goal_handle.cancel_goal_async()
        response.success = self._wait_for_future(cancel_future, timeout_sec=2.0)
        response.message = "Cancel requested." if response.success else "Cancel timed out."
        return response

    def _validate_joint_target(
        self, requested_names: Iterable[str], requested_positions: Iterable[float]
    ) -> Tuple[List[str], List[float]]:
        requested_names = list(requested_names)
        requested_positions = [float(position) for position in requested_positions]
        if len(requested_names) != len(requested_positions):
            raise ValueError("joint_names and positions must have the same length")
        if not requested_names:
            raise ValueError("At least one joint target is required")

        unknown = [name for name in requested_names if name not in self.joint_names]
        if unknown:
            raise ValueError(f"Unknown joint names: {', '.join(unknown)}")

        return requested_names, requested_positions

    def _send_partitioned_joint_trajectory(
        self,
        joint_names: List[str],
        target_positions: List[float],
        duration: float,
        wait: bool,
    ) -> Tuple[bool, str]:
        targets = dict(zip(joint_names, target_positions))
        unknown = [
            name
            for name in joint_names
            if name not in self.arm_joint_names and name not in self.gripper_joint_names
        ]
        if unknown:
            return False, f"No controller configured for: {', '.join(unknown)}"

        partitions = []
        arm_names = [name for name in joint_names if name in self.arm_joint_names]
        if arm_names:
            partitions.append(
                (
                    "arm",
                    self.trajectory_client,
                    self.controller_action,
                    arm_names,
                    [targets[name] for name in arm_names],
                )
            )
        gripper_names = [name for name in joint_names if name in self.gripper_joint_names]
        if gripper_names:
            partitions.append(
                (
                    "gripper",
                    self.gripper_trajectory_client,
                    self.gripper_controller_action,
                    gripper_names,
                    [targets[name] for name in gripper_names],
                )
            )

        messages = []
        for label, client, action_name, names, positions in partitions:
            success, message = self._send_joint_trajectory(
                client,
                action_name,
                names,
                positions,
                duration,
                wait,
            )
            messages.append(f"{label}: {message}")
            if not success:
                return False, "; ".join(messages)
        return True, "; ".join(messages)

    def _send_joint_trajectory(
        self,
        client: ActionClient,
        action_name: str,
        joint_names: List[str],
        target_positions: List[float],
        duration: float,
        wait: bool,
    ) -> Tuple[bool, str]:
        if not client.wait_for_server(timeout_sec=2.0):
            return False, f"Controller action server not available: {action_name}"

        duration = self._duration_for_target(joint_names, target_positions, duration)

        trajectory = JointTrajectory()
        trajectory.joint_names = joint_names
        point = JointTrajectoryPoint()
        point.positions = target_positions
        point.time_from_start = self._duration_msg(duration)
        trajectory.points.append(point)

        goal = FollowJointTrajectory.Goal()
        goal.trajectory = trajectory

        send_future = client.send_goal_async(goal)
        if not self._wait_for_future(send_future, timeout_sec=2.0):
            return False, "Timed out while sending trajectory goal"

        goal_handle = send_future.result()
        if not goal_handle.accepted:
            return False, "Trajectory goal was rejected"

        self.last_goal_handle = goal_handle
        if not wait:
            return True, f"Trajectory accepted; duration={duration:.3f}s"

        result_future = goal_handle.get_result_async()
        if not self._wait_for_future(
            result_future, timeout_sec=max(duration + 12.0, 15.0)
        ):
            return False, "Timed out while waiting for trajectory result"

        result = result_future.result().result
        if result.error_code == FollowJointTrajectory.Result.SUCCESSFUL:
            return True, "Trajectory completed" + self._target_error_summary(
                joint_names, target_positions
            )
        return False, f"Trajectory failed with error_code={result.error_code}: {result.error_string}"

    def _send_move_group_pose_goal(
        self,
        pose: PoseStamped,
        pose_link: str,
        position_tolerance: float,
        orientation_tolerance: float,
        plan_only: bool,
        wait: bool,
    ) -> Tuple[bool, str, List[str], List[float]]:
        if not self.move_group_client.wait_for_server(timeout_sec=2.0):
            return False, f"MoveGroup action server not available: {self.move_group_action}", [], []

        goal = MoveGroup.Goal()
        goal.request.group_name = self.planning_group
        goal.request.pipeline_id = "ompl"
        goal.request.num_planning_attempts = 5
        goal.request.allowed_planning_time = self.allowed_planning_time
        goal.request.max_velocity_scaling_factor = self.max_velocity_scaling
        goal.request.max_acceleration_scaling_factor = self.max_acceleration_scaling
        goal.request.workspace_parameters = make_workspace_from_node(self)
        goal.request.start_state.is_diff = True
        goal.request.goal_constraints = [
            self._pose_constraints(
                pose, pose_link, position_tolerance, orientation_tolerance
            )
        ]
        goal.planning_options.planning_scene_diff.is_diff = True
        goal.planning_options.planning_scene_diff.robot_state.is_diff = True
        goal.planning_options.plan_only = bool(plan_only)
        goal.planning_options.replan = True
        goal.planning_options.replan_attempts = 2

        send_future = self.move_group_client.send_goal_async(goal)
        if not self._wait_for_future(send_future, timeout_sec=2.0):
            return False, "Timed out while sending MoveGroup goal", [], []

        goal_handle = send_future.result()
        if not goal_handle.accepted:
            return False, "MoveGroup goal was rejected", [], []

        if not wait:
            return True, "MoveGroup goal accepted", [], []

        result_future = goal_handle.get_result_async()
        if not self._wait_for_future(
            result_future, timeout_sec=self.allowed_planning_time + 20.0
        ):
            return False, "Timed out while waiting for MoveGroup result", [], []

        result = result_future.result().result
        names, positions = self._final_trajectory_point(result)
        if result.error_code.val == MoveItErrorCodes.SUCCESS:
            return (
                True,
                "MoveGroup planning/execution succeeded"
                + self._target_error_summary(names, positions),
                names,
                positions,
            )
        return (
            False,
            f"MoveGroup failed with error_code={result.error_code.val}: "
            f"{result.error_code.message}",
            names,
            positions,
        )

    def _pose_constraints(
        self,
        pose: PoseStamped,
        pose_link: str,
        position_tolerance: float,
        orientation_tolerance: float,
    ) -> Constraints:
        constraints = Constraints()

        primitive = SolidPrimitive()
        primitive.type = SolidPrimitive.SPHERE
        primitive.dimensions = [position_tolerance]

        position = PositionConstraint()
        position.header = pose.header
        position.link_name = pose_link
        position.constraint_region.primitives = [primitive]
        position.constraint_region.primitive_poses = [pose.pose]
        position.weight = 1.0
        constraints.position_constraints.append(position)

        orientation = OrientationConstraint()
        orientation.header = pose.header
        orientation.link_name = pose_link
        orientation.orientation = pose.pose.orientation
        orientation.absolute_x_axis_tolerance = orientation_tolerance
        orientation.absolute_y_axis_tolerance = orientation_tolerance
        orientation.absolute_z_axis_tolerance = orientation_tolerance
        orientation.weight = 1.0
        constraints.orientation_constraints.append(orientation)

        return constraints

    def _final_trajectory_point(self, result) -> Tuple[List[str], List[float]]:
        trajectory = result.executed_trajectory.joint_trajectory
        if not trajectory.points:
            trajectory = result.planned_trajectory.joint_trajectory
        if not trajectory.points:
            return [], []
        return list(trajectory.joint_names), list(trajectory.points[-1].positions)

    def _target_error_summary(
        self, joint_names: List[str], target_positions: List[float]
    ) -> str:
        if not joint_names or not target_positions:
            return ""

        errors = []
        for name, target in zip(joint_names, target_positions):
            actual = self.current_positions.get(name)
            if actual is None:
                continue
            errors.append((abs(actual - target), name, actual, target))

        if not errors:
            return "; final joint error unavailable: no /joint_states yet"

        max_error, worst_name, actual, target = max(errors, key=lambda item: item[0])
        return (
            "; final max joint error="
            f"{max_error:.4f} rad ({math.degrees(max_error):.2f} deg)"
            f" at {worst_name}: actual={actual:.4f}, target={target:.4f}"
        )

    def _duration_for_target(
        self, joint_names: List[str], target_positions: List[float], requested: float
    ) -> float:
        if requested > 0.0:
            return max(requested, self.min_duration)

        deltas = []
        for name, target in zip(joint_names, target_positions):
            current = self.current_positions.get(name)
            if current is not None:
                deltas.append(abs(target - current))
        dynamic_duration = (
            max(deltas) / self.max_safe_velocity
            if deltas and self.max_safe_velocity > 0.0
            else 0.0
        )
        return max(self.default_duration, self.min_duration, dynamic_duration)

    @staticmethod
    def _duration_msg(seconds: float) -> Duration:
        whole = int(seconds)
        return Duration(sec=whole, nanosec=int((seconds - whole) * 1_000_000_000))

    @staticmethod
    def _wait_for_future(future, timeout_sec: float) -> bool:
        if future.done():
            return True
        done = threading.Event()
        future.add_done_callback(lambda _: done.set())
        return done.wait(timeout=timeout_sec)


def main(args: Optional[List[str]] = None):
    rclpy.init(args=args)
    node = ArmCommandServer()
    executor = MultiThreadedExecutor(num_threads=4)
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        executor.shutdown()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
