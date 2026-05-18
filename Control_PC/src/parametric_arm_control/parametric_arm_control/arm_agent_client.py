#!/usr/bin/env python3
import argparse
from typing import List, Optional, Sequence, Tuple

import rclpy
from geometry_msgs.msg import PoseStamped
from parametric_arm_interfaces.srv import (
    ControlTask,
    GetJointAngles,
    GoToJointTarget,
    GoToNamedPose,
    GoToPose,
    PickDetectedObject,
    PickPlaceToPose,
)
from rclpy.node import Node
from std_srvs.srv import Trigger


class ArmAgentClient(Node):
    def __init__(self):
        super().__init__("parametric_arm_agent_client")
        self.named_pose_client = self.create_client(GoToNamedPose, "/go_to_named_pose")
        self.joint_target_client = self.create_client(
            GoToJointTarget, "/go_to_joint_target"
        )
        self.pose_client = self.create_client(GoToPose, "/go_to_pose")
        self.pick_detected_client = self.create_client(
            PickDetectedObject, "/pick_detected_object"
        )
        self.pick_place_client = self.create_client(PickPlaceToPose, "/pick_place_to_pose")
        self.control_task_client = self.create_client(ControlTask, "/control_task")
        self.joint_state_client = self.create_client(GetJointAngles, "/get_joint_angles")
        self.stop_client = self.create_client(Trigger, "/stop_motion")

    def call_named(self, name: str, duration: float, wait: bool):
        request = GoToNamedPose.Request()
        request.name = name
        request.duration = duration
        request.wait = wait
        return self._call(self.named_pose_client, request)

    def call_joints(self, targets: Sequence[Tuple[str, float]], duration: float, wait: bool):
        request = GoToJointTarget.Request()
        request.joint_names = [name for name, _ in targets]
        request.positions = [position for _, position in targets]
        request.duration = duration
        request.wait = wait
        return self._call(self.joint_target_client, request)

    def call_pose(self, args):
        request = GoToPose.Request()
        request.target = PoseStamped()
        request.target.header.frame_id = args.frame
        request.target.pose.position.x = args.x
        request.target.pose.position.y = args.y
        request.target.pose.position.z = args.z
        request.target.pose.orientation.x = args.qx
        request.target.pose.orientation.y = args.qy
        request.target.pose.orientation.z = args.qz
        request.target.pose.orientation.w = args.qw
        request.pose_link = args.link
        request.position_tolerance = args.position_tolerance
        request.orientation_tolerance = args.orientation_tolerance
        request.plan_only = args.plan_only
        request.wait = args.wait
        return self._call(self.pose_client, request, timeout_sec=args.timeout)

    def call_pick_place(self, args):
        request = PickPlaceToPose.Request()
        request.place_position.x = args.x
        request.place_position.y = args.y
        request.place_position.z = args.z
        request.place_z_is_surface = not args.place_z_is_center
        object_values = (args.object_x, args.object_y, args.object_z)
        if any(value is not None for value in object_values) and not all(
            value is not None for value in object_values
        ):
            raise RuntimeError(
                "Provide all of --object-x, --object-y, --object-z, or none of them"
            )
        request.override_object_position = args.object_x is not None
        if request.override_object_position:
            request.object_position.x = args.object_x
            request.object_position.y = args.object_y
            request.object_position.z = args.object_z
            request.object_z_is_surface = not args.object_z_is_center
        request.execute = not args.plan_only
        request.execute_delay = args.execute_delay
        request.publish_solution = args.publish_solution
        request.grasp_mode = args.grasp_mode
        request.angle_delta = args.angle_delta
        request.max_solutions = args.max_solutions
        return self._call(self.pick_place_client, request, timeout_sec=args.timeout)

    def call_pick_detected(self, args):
        request = PickDetectedObject.Request()
        request.label = args.label
        request.place_position.x = args.x
        request.place_position.y = args.y
        request.place_position.z = args.z
        request.place_z_is_surface = not args.place_z_is_center
        request.object_z_is_surface = args.object_z_is_surface
        request.execute = not args.plan_only
        request.execute_delay = args.execute_delay
        request.publish_solution = args.publish_solution
        request.view_pose_name = args.view_pose_name
        request.view_pose_duration = args.view_pose_duration
        request.detection_timeout = args.detection_timeout
        request.min_score = args.min_score
        request.grasp_mode = args.grasp_mode
        request.angle_delta = args.angle_delta
        request.max_solutions = args.max_solutions
        return self._call(self.pick_detected_client, request, timeout_sec=args.timeout)

    def call_task(self, args):
        request = ControlTask.Request()
        request.request_id = args.request_id
        request.session_id = args.session_id
        request.task_type = args.task_type
        request.target_item = args.target_item
        request.delivery_zone = args.delivery_zone
        request.delivery_position.x = args.x
        request.delivery_position.y = args.y
        request.delivery_position.z = args.z
        request.delivery_z_is_surface = not args.delivery_z_is_center
        request.timeout_sec = args.timeout_sec
        request.max_retries = args.max_retries
        request.execute = not args.plan_only
        return self._call(self.control_task_client, request, timeout_sec=args.call_timeout)

    def call_state(self, joint_names: Sequence[str]):
        request = GetJointAngles.Request()
        request.joint_names = list(joint_names)
        return self._call(self.joint_state_client, request)

    def call_stop(self):
        return self._call(self.stop_client, Trigger.Request())

    def _call(self, client, request, timeout_sec: float = 30.0):
        if not client.wait_for_service(timeout_sec=3.0):
            raise RuntimeError(f"Service is not available: {client.srv_name}")

        future = client.call_async(request)
        rclpy.spin_until_future_complete(self, future, timeout_sec=timeout_sec)
        if not future.done():
            raise TimeoutError(f"Timed out waiting for service response: {client.srv_name}")
        return future.result()


def parse_joint_targets(values: Sequence[str]) -> List[Tuple[str, float]]:
    targets = []
    for value in values:
        if "=" not in value:
            raise argparse.ArgumentTypeError(
                f"Joint target '{value}' must use the form joint_name=position_rad"
            )
        name, raw_position = value.split("=", 1)
        try:
            position = float(raw_position)
        except ValueError as error:
            raise argparse.ArgumentTypeError(
                f"Joint target '{value}' has a non-numeric position"
            ) from error
        targets.append((name, position))
    return targets


def print_response(response) -> None:
    for field_name in response.get_fields_and_field_types():
        value = getattr(response, field_name)
        print(f"{field_name}: {value}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Small CLI for agent-facing arm command services."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    named = subparsers.add_parser("named", help="Move to a configured named pose.")
    named.add_argument("name")
    named.add_argument("--duration", type=float, default=5.0)
    named.add_argument("--no-wait", action="store_false", dest="wait")
    named.set_defaults(wait=True)

    joints = subparsers.add_parser("joints", help="Send joint_name=position_rad targets.")
    joints.add_argument("targets", nargs="+")
    joints.add_argument("--duration", type=float, default=5.0)
    joints.add_argument("--no-wait", action="store_false", dest="wait")
    joints.set_defaults(wait=True)

    pose = subparsers.add_parser("pose", help="Plan or move to an end-effector pose.")
    pose.add_argument("--frame", default="base_link")
    pose.add_argument("--link", default="")
    pose.add_argument("--x", type=float, required=True)
    pose.add_argument("--y", type=float, required=True)
    pose.add_argument("--z", type=float, required=True)
    pose.add_argument("--qx", type=float, default=0.0)
    pose.add_argument("--qy", type=float, default=0.0)
    pose.add_argument("--qz", type=float, default=0.0)
    pose.add_argument("--qw", type=float, default=1.0)
    pose.add_argument("--position-tolerance", type=float, default=0.01)
    pose.add_argument("--orientation-tolerance", type=float, default=0.10)
    pose.add_argument("--plan-only", action="store_true")
    pose.add_argument("--no-wait", action="store_false", dest="wait")
    pose.add_argument("--timeout", type=float, default=30.0)
    pose.set_defaults(wait=True)

    pick_place = subparsers.add_parser(
        "pick-place", help="Pick the sample object and place it at a requested coordinate."
    )
    pick_place.add_argument("--x", type=float, required=True, help="Target place x in base_link.")
    pick_place.add_argument("--y", type=float, required=True, help="Target place y in base_link.")
    pick_place.add_argument(
        "--z",
        type=float,
        required=True,
        help="Target place surface z by default; use --place-z-is-center for object-center z.",
    )
    pick_place.add_argument("--place-z-is-center", action="store_true")
    pick_place.add_argument("--object-x", type=float)
    pick_place.add_argument("--object-y", type=float)
    pick_place.add_argument("--object-z", type=float)
    pick_place.add_argument("--object-z-is-center", action="store_true")
    pick_place.add_argument("--plan-only", action="store_true")
    pick_place.add_argument("--execute-delay", type=float, default=0.0)
    pick_place.add_argument("--publish-solution", action="store_true")
    pick_place.add_argument("--grasp-mode", default="top_down")
    pick_place.add_argument("--angle-delta", type=float, default=6.283185)
    pick_place.add_argument("--max-solutions", type=int, default=1)
    pick_place.add_argument("--timeout", type=float, default=90.0)

    pick_detected = subparsers.add_parser(
        "pick-detected",
        help="Pick a YOLO/depth recognized object and place it at a requested coordinate.",
    )
    pick_detected.add_argument("label", help="Detected object label to pick, such as bottle.")
    pick_detected.add_argument("--x", type=float, required=True, help="Target place x in base_link.")
    pick_detected.add_argument("--y", type=float, required=True, help="Target place y in base_link.")
    pick_detected.add_argument(
        "--z",
        type=float,
        required=True,
        help="Target place surface z by default; use --place-z-is-center for object-center z.",
    )
    pick_detected.add_argument("--place-z-is-center", action="store_true")
    pick_detected.add_argument(
        "--object-z-is-center",
        dest="object_z_is_surface",
        action="store_false",
        default=False,
        help="Treat the detected object z as an object-center z. This is the default.",
    )
    pick_detected.add_argument(
        "--object-z-is-surface",
        dest="object_z_is_surface",
        action="store_true",
        help="Treat the detected object z as a support/top surface z and add half object height.",
    )
    pick_detected.add_argument("--plan-only", action="store_true")
    pick_detected.add_argument("--execute-delay", type=float, default=0.0)
    pick_detected.add_argument("--publish-solution", action="store_true")
    pick_detected.add_argument("--view-pose-name", default="front")
    pick_detected.add_argument("--view-pose-duration", type=float, default=5.0)
    pick_detected.add_argument("--detection-timeout", type=float, default=3.0)
    pick_detected.add_argument("--min-score", type=float, default=0.40)
    pick_detected.add_argument("--grasp-mode", default="top_down")
    pick_detected.add_argument("--angle-delta", type=float, default=6.283185)
    pick_detected.add_argument("--max-solutions", type=int, default=1)
    pick_detected.add_argument("--timeout", type=float, default=120.0)

    task = subparsers.add_parser(
        "task",
        help="Send an upper-system style control task request to /control_task.",
    )
    task.add_argument(
        "task_type",
        choices=[
            "PICK_AND_DELIVER",
            "RETURN_OBJECT_TO_ORIGIN",
            "RETURN_HOME",
            "EMERGENCY_STOP",
            "RECOVER_FROM_ESTOP",
        ],
    )
    task.add_argument("--request-id", default="")
    task.add_argument("--session-id", default="")
    task.add_argument("--target-item", default="")
    task.add_argument("--delivery-zone", default="patient_hand_zone")
    task.add_argument("--x", type=float, default=0.0)
    task.add_argument("--y", type=float, default=0.0)
    task.add_argument("--z", type=float, default=0.0)
    task.add_argument("--delivery-z-is-center", action="store_true")
    task.add_argument("--timeout-sec", type=float, default=30.0)
    task.add_argument("--max-retries", type=int, default=0)
    task.add_argument("--plan-only", action="store_true")
    task.add_argument("--call-timeout", type=float, default=120.0)

    state = subparsers.add_parser("state", help="Read current joint angles.")
    state.add_argument("joint_names", nargs="*")

    subparsers.add_parser("stop", help="Cancel the last tracked motion goal.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    rclpy.init()
    node = ArmAgentClient()
    try:
        if args.command == "named":
            response = node.call_named(args.name, args.duration, args.wait)
        elif args.command == "joints":
            response = node.call_joints(
                parse_joint_targets(args.targets), args.duration, args.wait
            )
        elif args.command == "pose":
            response = node.call_pose(args)
        elif args.command == "pick-place":
            response = node.call_pick_place(args)
        elif args.command == "pick-detected":
            response = node.call_pick_detected(args)
        elif args.command == "task":
            response = node.call_task(args)
        elif args.command == "state":
            response = node.call_state(args.joint_names)
        elif args.command == "stop":
            response = node.call_stop()
        else:
            raise RuntimeError(f"Unknown command: {args.command}")

        print_response(response)
        return 0 if getattr(response, "success", True) else 2
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
