#!/usr/bin/env python3
import threading
from typing import Optional

import rclpy
from geometry_msgs.msg import Point
from parametric_arm_interfaces.msg import (
    DetectedObject,
    DetectedObjectArray,
    GraspCandidateArray,
)
from parametric_arm_interfaces.srv import (
    GoToNamedPose,
    PickDetectedObject,
    PickPlaceToPose,
)
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node

from parametric_arm_control.grasp_candidate_selector import GraspCandidateSelector


class DetectedObjectPickServer(Node):
    def __init__(self):
        super().__init__("detected_object_pick_server")
        self.callback_group = ReentrantCallbackGroup()

        self.detection_topic = self.declare_parameter(
            "detection_topic", "/recognized_objects"
        ).value
        self.grasp_candidate_topic = self.declare_parameter(
            "grasp_candidate_topic", "/grasp_candidates"
        ).value
        self.service_name = self.declare_parameter(
            "service_name", "/pick_detected_object"
        ).value
        self.pick_place_service = self.declare_parameter(
            "pick_place_service", "/pick_place_to_pose"
        ).value
        self.named_pose_service = self.declare_parameter(
            "named_pose_service", "/go_to_named_pose"
        ).value
        self.use_grasp_candidates = bool(
            self.declare_parameter("use_grasp_candidates", True).value
        )
        self.use_exact_grasp_pose = bool(
            self.declare_parameter("use_exact_grasp_pose", True).value
        )
        self.grasp_candidate_timeout = float(
            self.declare_parameter("grasp_candidate_timeout", 0.5).value
        )
        self.min_grasp_quality = float(
            self.declare_parameter("min_grasp_quality", 0.0).value
        )
        self.max_grasp_position_distance = float(
            self.declare_parameter("max_grasp_position_distance", 0.18).value
        )

        self.latest_detections: Optional[DetectedObjectArray] = None
        self.latest_detection_time = None
        self.detections_condition = threading.Condition()
        self.latest_grasp_candidates: Optional[GraspCandidateArray] = None
        self.latest_grasp_candidate_time = None
        self.grasp_candidates_condition = threading.Condition()
        self.grasp_selector = GraspCandidateSelector(
            min_quality=self.min_grasp_quality,
            max_position_distance=self.max_grasp_position_distance,
        )

        self.detection_subscription = self.create_subscription(
            DetectedObjectArray,
            self.detection_topic,
            self._handle_detections,
            10,
            callback_group=self.callback_group,
        )
        self.grasp_candidate_subscription = self.create_subscription(
            GraspCandidateArray,
            self.grasp_candidate_topic,
            self._handle_grasp_candidates,
            10,
            callback_group=self.callback_group,
        )
        self.pick_place_client = self.create_client(
            PickPlaceToPose, self.pick_place_service, callback_group=self.callback_group
        )
        self.named_pose_client = self.create_client(
            GoToNamedPose, self.named_pose_service, callback_group=self.callback_group
        )
        self.service = self.create_service(
            PickDetectedObject,
            self.service_name,
            self._handle_pick_request,
            callback_group=self.callback_group,
        )

        self.get_logger().info(
            f"Ready on {self.service_name}; listening for detections on "
            f"{self.detection_topic}, grasps on {self.grasp_candidate_topic}"
        )

    def _handle_detections(self, detections: DetectedObjectArray) -> None:
        with self.detections_condition:
            self.latest_detections = detections
            self.latest_detection_time = self.get_clock().now()
            self.detections_condition.notify_all()

    def _handle_grasp_candidates(self, candidates: GraspCandidateArray) -> None:
        with self.grasp_candidates_condition:
            self.latest_grasp_candidates = candidates
            self.latest_grasp_candidate_time = self.get_clock().now()
            self.grasp_candidates_condition.notify_all()

    def _handle_pick_request(
        self, request: PickDetectedObject.Request, response: PickDetectedObject.Response
    ) -> PickDetectedObject.Response:
        requested_label = request.label.strip()
        detection_timeout = request.detection_timeout if request.detection_timeout > 0.0 else 3.0

        if request.view_pose_name.strip():
            view_response = self._move_to_view_pose(request)
            if view_response is None or not view_response.success:
                response.success = False
                response.object_found = False
                response.message = (
                    view_response.message
                    if view_response is not None
                    else "Failed to move to the requested view pose."
                )
                return response

        request_time = self.get_clock().now()
        detections = self._wait_for_fresh_detections(request_time, detection_timeout)
        if detections is None:
            response.success = False
            response.object_found = False
            response.message = (
                f"No fresh detection received on {self.detection_topic} within "
                f"{detection_timeout:.1f}s."
            )
            return response

        match = self._select_detection(detections, requested_label, request.min_score)
        if match is None:
            response.success = False
            response.object_found = False
            if requested_label:
                response.message = f"No detected object matched label '{requested_label}'."
            else:
                response.message = "No detected object passed the score threshold."
            return response

        response.object_found = True
        response.detected_label = match.label
        response.score = match.score
        response.object_position = self._copy_point(match.pose.pose.position)
        grasp_candidate = self._select_grasp_candidate(requested_label, match, request_time)

        pick_response = self._call_pick_place(request, match, grasp_candidate)
        if pick_response is None:
            response.success = False
            response.message = f"Service is not available: {self.pick_place_service}"
            return response

        response.success = pick_response.success
        response.message = pick_response.message
        return response

    def _move_to_view_pose(self, request: PickDetectedObject.Request):
        if not self.named_pose_client.wait_for_service(timeout_sec=2.0):
            return None
        view_request = GoToNamedPose.Request()
        view_request.name = request.view_pose_name.strip()
        view_request.duration = request.view_pose_duration if request.view_pose_duration > 0.0 else 5.0
        view_request.wait = True
        return self._call_service(self.named_pose_client, view_request, view_request.duration + 10.0)

    def _wait_for_fresh_detections(
        self, request_time, timeout_sec: float
    ) -> Optional[DetectedObjectArray]:
        deadline = self.get_clock().now() + Duration(seconds=timeout_sec)
        with self.detections_condition:
            while rclpy.ok():
                if (
                    self.latest_detections is not None
                    and self.latest_detection_time is not None
                    and self.latest_detection_time >= request_time
                ):
                    return self.latest_detections
                remaining = (deadline - self.get_clock().now()).nanoseconds / 1e9
                if remaining <= 0.0:
                    return None
                self.detections_condition.wait(timeout=min(remaining, 0.1))
        return None

    def _wait_for_fresh_grasp_candidates(
        self, request_time, timeout_sec: float
    ) -> Optional[GraspCandidateArray]:
        deadline = self.get_clock().now() + Duration(seconds=timeout_sec)
        with self.grasp_candidates_condition:
            while rclpy.ok():
                if (
                    self.latest_grasp_candidates is not None
                    and self.latest_grasp_candidate_time is not None
                    and self.latest_grasp_candidate_time >= request_time
                ):
                    return self.latest_grasp_candidates
                remaining = (deadline - self.get_clock().now()).nanoseconds / 1e9
                if remaining <= 0.0:
                    return None
                self.grasp_candidates_condition.wait(timeout=min(remaining, 0.05))
        return None

    @staticmethod
    def _select_detection(
        detections: DetectedObjectArray, requested_label: str, min_score: float
    ) -> Optional[DetectedObject]:
        label = requested_label.casefold()
        matches = []
        for detection in detections.objects:
            if detection.score < min_score:
                continue
            if label and detection.label.casefold() != label:
                continue
            matches.append(detection)
        if not matches:
            return None
        return max(matches, key=lambda detection: detection.score)

    def _call_pick_place(
        self,
        request: PickDetectedObject.Request,
        detection: DetectedObject,
        grasp_candidate,
    ) -> Optional[PickPlaceToPose.Response]:
        if not self.pick_place_client.wait_for_service(timeout_sec=2.0):
            return None

        pick_request = PickPlaceToPose.Request()
        pick_request.place_position = request.place_position
        pick_request.place_z_is_surface = request.place_z_is_surface
        pick_request.override_object_position = True
        pick_request.object_position = self._copy_point(detection.pose.pose.position)
        pick_request.object_z_is_surface = request.object_z_is_surface
        pick_request.execute = request.execute
        pick_request.execute_delay = request.execute_delay
        pick_request.publish_solution = request.publish_solution
        pick_request.grasp_mode = self.grasp_selector.to_mtc_grasp_mode(
            grasp_candidate, request.grasp_mode
        )
        if self.use_exact_grasp_pose and grasp_candidate is not None:
            pick_request.override_grasp_pose = True
            pick_request.grasp_pose = grasp_candidate.grasp_pose
            pick_request.pre_grasp_pose = grasp_candidate.pre_grasp_pose
        pick_request.angle_delta = request.angle_delta
        pick_request.max_solutions = request.max_solutions
        return self._call_service(self.pick_place_client, pick_request, 120.0)

    def _select_grasp_candidate(
        self, requested_label: str, detection: DetectedObject, request_time
    ):
        if not self.use_grasp_candidates:
            return None
        candidates = self._wait_for_fresh_grasp_candidates(
            request_time, self.grasp_candidate_timeout
        )
        result = self.grasp_selector.select(candidates, requested_label, detection)
        if result.selected is not None:
            self.get_logger().info(result.reason)
        else:
            self.get_logger().info(
                f"{result.reason} Falling back to requested grasp_mode."
            )
        return result.selected

    @staticmethod
    def _copy_point(point: Point) -> Point:
        copied = Point()
        copied.x = point.x
        copied.y = point.y
        copied.z = point.z
        return copied

    @staticmethod
    def _call_service(client, request, timeout_sec: float):
        done = threading.Event()
        future = client.call_async(request)
        future.add_done_callback(lambda _future: done.set())
        if not done.wait(timeout=max(timeout_sec, 0.1)):
            return None
        try:
            return future.result()
        except Exception:
            return None


def main(args: Optional[list[str]] = None) -> int:
    rclpy.init(args=args)
    node = DetectedObjectPickServer()
    executor = MultiThreadedExecutor(num_threads=4)
    executor.add_node(node)
    try:
        executor.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        executor.remove_node(node)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
