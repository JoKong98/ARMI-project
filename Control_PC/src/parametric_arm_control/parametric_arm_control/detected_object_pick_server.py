#!/usr/bin/env python3
from dataclasses import dataclass
import threading
from typing import Optional
import uuid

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

from parametric_arm_control.grasp_dataset_logger import GraspDatasetLogger
from parametric_arm_control.grasp_candidate_selector import GraspCandidateSelector


@dataclass
class GraspAttempt:
    grasp_mode: str
    grasp_candidate: object | None
    use_exact_grasp_pose: bool
    description: str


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
        self.enable_active_perception = bool(
            self.declare_parameter("enable_active_perception", False).value
        )
        self.active_view_pose_names = str(
            self.declare_parameter("active_view_pose_names", "").value
        )
        self.active_view_pose_duration = float(
            self.declare_parameter("active_view_pose_duration", 5.0).value
        )
        self.active_view_detection_timeout = float(
            self.declare_parameter("active_view_detection_timeout", 1.5).value
        )
        self.active_view_fail_on_motion_error = bool(
            self.declare_parameter("active_view_fail_on_motion_error", False).value
        )
        self.use_grasp_candidates = bool(
            self.declare_parameter("use_grasp_candidates", True).value
        )
        self.use_exact_grasp_pose = bool(
            self.declare_parameter("use_exact_grasp_pose", True).value
        )
        self.enable_grasp_fallback = bool(
            self.declare_parameter("enable_grasp_fallback", True).value
        )
        self.fallback_grasp_modes = str(
            self.declare_parameter("fallback_grasp_modes", "top_down").value
        )
        self.fallback_to_sampled_grasps = bool(
            self.declare_parameter("fallback_to_sampled_grasps", True).value
        )
        self.max_grasp_attempts = max(
            1, int(self.declare_parameter("max_grasp_attempts", 3).value)
        )
        self.grasp_candidate_timeout = float(
            self.declare_parameter("grasp_candidate_timeout", 0.5).value
        )
        self.min_detection_hits = max(
            1, int(self.declare_parameter("min_detection_hits", 1).value)
        )
        self.detection_settle_time = max(
            0.0, float(self.declare_parameter("detection_settle_time", 0.8).value)
        )
        self.min_grasp_quality = float(
            self.declare_parameter("min_grasp_quality", 0.0).value
        )
        self.max_grasp_position_distance = float(
            self.declare_parameter("max_grasp_position_distance", 0.18).value
        )
        self.label_grasp_preferences = str(
            self.declare_parameter(
                "label_grasp_preferences",
                "cell_phone|cell phone|phone|mobile phone|remote_control|remote|"
                "remote control|tissue|comb|book|orange|oranges:top_down,front,side;"
                "cup|bottles|bottle|water bottle|drinks|mug|can:front,side,top_down",
            ).value
        )
        self.grasp_dataset_log_enabled = bool(
            self.declare_parameter("grasp_dataset_log_enabled", True).value
        )
        self.grasp_dataset_dir = self.declare_parameter(
            "grasp_dataset_dir", "/home/ascroid/robot_ws/task_logs/grasp_dataset"
        ).value

        self.latest_detections: Optional[DetectedObjectArray] = None
        self.latest_detection_time = None
        self.detections_condition = threading.Condition()
        self.latest_grasp_candidates: Optional[GraspCandidateArray] = None
        self.latest_grasp_candidate_time = None
        self.grasp_candidates_condition = threading.Condition()
        self.grasp_selector = GraspCandidateSelector(
            min_quality=self.min_grasp_quality,
            max_position_distance=self.max_grasp_position_distance,
            label_grasp_preferences=self.label_grasp_preferences,
        )
        self.grasp_dataset_logger = GraspDatasetLogger(
            self,
            enabled=self.grasp_dataset_log_enabled,
            dataset_dir=self.grasp_dataset_dir,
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
        request_id = f"direct-pick-{uuid.uuid4()}"
        requested_label = request.label.strip()
        detection_timeout = request.detection_timeout if request.detection_timeout > 0.0 else 3.0

        if request.view_pose_name.strip() and not self.enable_active_perception:
            view_response = self._move_to_named_pose(
                request.view_pose_name.strip(),
                request.view_pose_duration if request.view_pose_duration > 0.0 else 5.0,
            )
            if view_response is None or not view_response.success:
                response.success = False
                response.object_found = False
                response.message = (
                    view_response.message
                    if view_response is not None
                    else "Failed to move to the requested view pose."
                )
                return response

        match, detection_summary, selection_time = self._select_detection_for_request(
            request, requested_label, detection_timeout
        )
        if match is None:
            response.success = False
            response.object_found = False
            if requested_label:
                response.message = (
                    f"No detected object matched label '{requested_label}'. "
                    f"{detection_summary}"
                )
            else:
                response.message = (
                    "No detected object passed the score threshold. "
                    f"{detection_summary}"
                )
            return response

        self.get_logger().info(
            f"Selected detection {match.label} score={match.score:.2f} at "
            f"x={match.pose.pose.position.x:.3f} "
            f"y={match.pose.pose.position.y:.3f} "
            f"z={match.pose.pose.position.z:.3f}. {detection_summary}"
        )
        response.object_found = True
        response.detected_label = match.label
        response.score = match.score
        response.object_position = self._copy_point(match.pose.pose.position)
        grasp_candidates = self._wait_for_grasp_candidates_if_enabled(selection_time)
        attempts = self._build_grasp_attempts(
            request, requested_label, match, grasp_candidates
        )

        failure_messages = []
        for index, attempt in enumerate(attempts, start=1):
            self.get_logger().info(
                f"Pick attempt {index}/{len(attempts)}: {attempt.description}"
            )
            pick_response = self._call_pick_place(request, match, attempt)
            if pick_response is None:
                self._record_grasp_dataset_attempt(
                    request_id,
                    request,
                    requested_label,
                    match,
                    attempt,
                    index,
                    len(attempts),
                    False,
                    f"Service is not available: {self.pick_place_service}",
                    "SERVICE_UNAVAILABLE",
                )
                response.success = False
                response.message = f"Service is not available: {self.pick_place_service}"
                return response
            if pick_response.success:
                self._record_grasp_dataset_attempt(
                    request_id,
                    request,
                    requested_label,
                    match,
                    attempt,
                    index,
                    len(attempts),
                    True,
                    pick_response.message,
                    "",
                )
                response.success = True
                response.message = (
                    f"{pick_response.message} "
                    f"(grasp attempt: {attempt.description})"
                )
                return response
            self._record_grasp_dataset_attempt(
                request_id,
                request,
                requested_label,
                match,
                attempt,
                index,
                len(attempts),
                False,
                pick_response.message,
                "MOTION_FAILED",
            )
            failure_messages.append(f"{attempt.description}: {pick_response.message}")

        response.success = False
        response.message = "All grasp attempts failed. " + " | ".join(failure_messages)
        return response

    def _record_grasp_dataset_attempt(
        self,
        request_id: str,
        request: PickDetectedObject.Request,
        requested_label: str,
        detection: DetectedObject,
        attempt: GraspAttempt,
        attempt_index: int,
        total_attempts: int,
        planner_success: bool,
        planner_message: str,
        error_code: str,
    ) -> None:
        attempt_id = self.grasp_dataset_logger.record_attempt(
            source_node=self.get_name(),
            request_id=request_id,
            session_id="",
            task_type="PICK_DETECTED_OBJECT",
            target_item=requested_label,
            delivery_zone="",
            delivery_position=request.place_position,
            execute=request.execute,
            retry_count=0,
            attempt_index=attempt_index,
            total_attempts=total_attempts,
            attempt_description=attempt.description,
            grasp_mode=attempt.grasp_mode,
            use_exact_grasp_pose=attempt.use_exact_grasp_pose,
            detection=detection,
            grasp_candidate=attempt.grasp_candidate,
            planner_success=planner_success,
            planner_message=planner_message,
            error_code=error_code,
            extra={
                "placeZIsSurface": bool(request.place_z_is_surface),
                "objectZIsSurface": bool(request.object_z_is_surface),
                "publishSolution": bool(request.publish_solution),
                "angleDelta": float(request.angle_delta),
                "maxSolutions": int(request.max_solutions),
            },
        )
        self.get_logger().info(f"Recorded grasp dataset attempt {attempt_id}")

    def _move_to_named_pose(self, pose_name: str, duration: float):
        if not self.named_pose_client.wait_for_service(timeout_sec=2.0):
            return None
        view_request = GoToNamedPose.Request()
        view_request.name = pose_name
        view_request.duration = duration
        view_request.wait = True
        return self._call_service(
            self.named_pose_client, view_request, max(view_request.duration + 18.0, 25.0)
        )

    def _select_detection_for_request(
        self,
        request: PickDetectedObject.Request,
        requested_label: str,
        detection_timeout: float,
    ):
        view_poses = self._active_view_pose_names(request.view_pose_name)
        if self.enable_active_perception and view_poses:
            return self._select_detection_from_active_views(
                view_poses, request, requested_label, detection_timeout
            )
        request_time = self.get_clock().now()
        self.get_logger().info(
            f"Waiting up to {detection_timeout:.1f}s for "
            f"label='{requested_label if requested_label else 'any'}' "
            f"min_score={request.min_score:.2f} "
            f"(min_hits={self.min_detection_hits}, "
            f"settle={self.detection_settle_time:.1f}s)."
        )
        match, summary = self._wait_for_best_detection(
            request_time, detection_timeout, requested_label, request.min_score
        )
        return match, summary, request_time

    def _select_detection_from_active_views(
        self,
        view_poses: list[str],
        request: PickDetectedObject.Request,
        requested_label: str,
        detection_timeout: float,
    ):
        best_match: Optional[DetectedObject] = None
        best_summary = ""
        best_request_time = self.get_clock().now()
        summaries = []
        timeout = (
            self.active_view_detection_timeout
            if self.active_view_detection_timeout > 0.0
            else detection_timeout
        )
        duration = (
            request.view_pose_duration
            if request.view_pose_duration > 0.0
            else self.active_view_pose_duration
        )

        self.get_logger().info(
            f"Active perception enabled: views={view_poses}, "
            f"view_duration={duration:.1f}s, detection_timeout={timeout:.1f}s."
        )
        for pose_name in view_poses:
            self.get_logger().info(f"Active perception moving to view '{pose_name}'.")
            view_response = self._move_to_named_pose(pose_name, duration)
            if view_response is None or not view_response.success:
                message = (
                    view_response.message
                    if view_response is not None
                    else f"View pose service unavailable for '{pose_name}'."
                )
                summaries.append(f"{pose_name}: motion failed ({message})")
                self.get_logger().warning(
                    f"Active perception view '{pose_name}' failed: {message}"
                )
                if self.active_view_fail_on_motion_error:
                    break
                continue

            request_time = self.get_clock().now()
            match, summary = self._wait_for_best_detection(
                request_time, timeout, requested_label, request.min_score
            )
            summaries.append(f"{pose_name}: {summary}")
            if match is None:
                continue
            if best_match is None or match.score > best_match.score:
                best_match = match
                best_summary = f"Selected from view '{pose_name}'. {summary}"
                best_request_time = request_time

        if best_match is not None:
            return best_match, best_summary, best_request_time
        return None, "Active perception found no target. " + " | ".join(summaries), best_request_time

    def _active_view_pose_names(self, request_view_pose_name: str) -> list[str]:
        names = []
        request_name = request_view_pose_name.strip()
        if request_name:
            names.append(request_name)
        for token in self.active_view_pose_names.split(","):
            name = token.strip()
            if name:
                names.append(name)

        unique_names = []
        for name in names:
            if name not in unique_names:
                unique_names.append(name)
        return unique_names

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

    def _wait_for_best_detection(
        self,
        request_time,
        timeout_sec: float,
        requested_label: str,
        min_score: float,
    ) -> tuple[Optional[DetectedObject], str]:
        deadline = self.get_clock().now() + Duration(seconds=timeout_sec)
        settle_deadline = self.get_clock().now() + Duration(
            seconds=min(self.detection_settle_time, timeout_sec)
        )
        best_match: Optional[DetectedObject] = None
        fresh_messages = 0
        matching_hits = 0
        last_processed_stamp_ns: Optional[int] = None
        start_time = self.get_clock().now()
        next_progress_log_sec = 1.0

        with self.detections_condition:
            while rclpy.ok():
                now = self.get_clock().now()
                if (
                    self.latest_detections is not None
                    and self.latest_detection_time is not None
                    and self.latest_detection_time >= request_time
                    and self.latest_detection_time.nanoseconds != last_processed_stamp_ns
                ):
                    fresh_messages += 1
                    last_processed_stamp_ns = self.latest_detection_time.nanoseconds
                    match = self._select_detection(
                        self.latest_detections, requested_label, min_score
                    )
                    if match is not None:
                        matching_hits += 1
                        if best_match is None or match.score > best_match.score:
                            best_match = match

                    if (
                        best_match is not None
                        and matching_hits >= self.min_detection_hits
                        and now >= settle_deadline
                    ):
                        break

                elapsed = (now - start_time).nanoseconds / 1e9
                if elapsed >= next_progress_log_sec:
                    best_text = (
                        f"{best_match.label}:{best_match.score:.2f}"
                        if best_match is not None
                        else "none"
                    )
                    self.get_logger().info(
                        f"Still observing detections: {elapsed:.1f}s elapsed, "
                        f"fresh={fresh_messages}, hits={matching_hits}, "
                        f"best={best_text}."
                    )
                    next_progress_log_sec += 1.0

                remaining = (deadline - now).nanoseconds / 1e9
                if remaining <= 0.0:
                    break
                self.detections_condition.wait(timeout=min(remaining, 0.1))

        summary = (
            f"Observed {fresh_messages} fresh detection message(s), "
            f"{matching_hits} matching hit(s) over {timeout_sec:.1f}s "
            f"(min_hits={self.min_detection_hits}, settle={self.detection_settle_time:.1f}s)."
        )
        return best_match, summary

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
        attempt: GraspAttempt,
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
        pick_request.grasp_mode = attempt.grasp_mode
        if attempt.use_exact_grasp_pose and attempt.grasp_candidate is not None:
            pick_request.override_grasp_pose = True
            pick_request.grasp_pose = attempt.grasp_candidate.grasp_pose
            pick_request.pre_grasp_pose = attempt.grasp_candidate.pre_grasp_pose
        pick_request.angle_delta = request.angle_delta
        pick_request.max_solutions = request.max_solutions
        return self._call_service(self.pick_place_client, pick_request, 120.0)

    def _wait_for_grasp_candidates_if_enabled(self, request_time):
        if not self.use_grasp_candidates:
            return None
        return self._wait_for_fresh_grasp_candidates(
            request_time, self.grasp_candidate_timeout
        )

    def _build_grasp_attempts(
        self,
        request: PickDetectedObject.Request,
        requested_label: str,
        detection: DetectedObject,
        candidates: Optional[GraspCandidateArray],
    ) -> list[GraspAttempt]:
        modes = self._attempt_modes(
            request.grasp_mode, detection.label or requested_label
        )
        attempts: list[GraspAttempt] = []
        seen: set[tuple[str, str, bool]] = set()

        if self.use_exact_grasp_pose and self.use_grasp_candidates:
            for mode in modes:
                candidate = self._select_grasp_candidate_for_mode(
                    candidates, requested_label, detection, mode
                )
                if candidate is None:
                    continue
                mtc_mode = self.grasp_selector.to_mtc_grasp_mode(candidate, mode)
                description = (
                    f"exact {candidate.grasp_type} grasp "
                    f"quality={candidate.quality:.2f} mode={mtc_mode}"
                )
                self._append_attempt(
                    attempts, seen, mtc_mode, candidate, True, description
                )

        if self.fallback_to_sampled_grasps:
            for mode in modes:
                description = f"sampled {mode} grasp"
                self._append_attempt(attempts, seen, mode, None, False, description)

        if not attempts:
            mode = self._normalize_grasp_mode(request.grasp_mode) or "top_down"
            self._append_attempt(
                attempts, seen, mode, None, False, f"sampled {mode} grasp"
            )

        if not self.enable_grasp_fallback:
            return attempts[:1]
        return attempts[: self.max_grasp_attempts]

    def _select_grasp_candidate_for_mode(
        self,
        candidates: Optional[GraspCandidateArray],
        requested_label: str,
        detection: DetectedObject,
        grasp_mode: str,
    ):
        if candidates is None:
            return None
        preferred = self._preferred_grasp_mode(grasp_mode)
        result = self.grasp_selector.select(
            candidates, requested_label, detection, preferred
        )
        ranked = [result.selected, *result.alternatives] if result.selected else []
        if not ranked:
            self.get_logger().info(
                f"{result.reason} No exact candidate for fallback mode '{grasp_mode}'."
            )
            return None
        for candidate in ranked:
            if preferred == "front" and candidate.grasp_type not in {"front", "side"}:
                continue
            if preferred == "top_down" and candidate.grasp_type != "top_down":
                continue
            self.get_logger().info(
                f"Selected grasp {candidate.grasp_type} "
                f"quality={candidate.quality:.2f} source={candidate.source} "
                f"for fallback mode '{grasp_mode}'."
            )
            return candidate
        self.get_logger().info(
            f"{result.reason} No exact candidate for fallback mode '{grasp_mode}'."
        )
        return None

    @staticmethod
    def _append_attempt(
        attempts: list[GraspAttempt],
        seen: set[tuple[str, str, bool]],
        grasp_mode: str,
        candidate,
        use_exact_grasp_pose: bool,
        description: str,
    ) -> None:
        candidate_type = candidate.grasp_type if candidate is not None else "sampled"
        key = (grasp_mode, candidate_type, use_exact_grasp_pose)
        if key in seen:
            return
        seen.add(key)
        attempts.append(
            GraspAttempt(
                grasp_mode=grasp_mode,
                grasp_candidate=candidate,
                use_exact_grasp_pose=use_exact_grasp_pose,
                description=description,
            )
        )

    def _attempt_modes(
        self, requested_grasp_mode: str, selected_label: str = ""
    ) -> list[str]:
        modes = []
        for preferred in self.grasp_selector.preferred_types_for_label(selected_label):
            mode = self._normalize_grasp_mode(preferred)
            if mode:
                modes.append(mode)
        requested = self._normalize_grasp_mode(requested_grasp_mode)
        if requested:
            modes.append(requested)
        if self.enable_grasp_fallback:
            for token in self.fallback_grasp_modes.split(","):
                mode = self._normalize_grasp_mode(token)
                if mode:
                    modes.append(mode)
        if not modes:
            modes.append("top_down")
        unique_modes = []
        for mode in modes:
            if mode not in unique_modes:
                unique_modes.append(mode)
        return unique_modes

    @staticmethod
    def _normalize_grasp_mode(grasp_mode: str) -> str:
        mode = grasp_mode.strip().casefold()
        if mode == "side":
            return "front"
        if mode in {"front", "top_down", "custom"}:
            return mode
        return ""

    @staticmethod
    def _preferred_grasp_mode(grasp_mode: str) -> str:
        mode = DetectedObjectPickServer._normalize_grasp_mode(grasp_mode)
        if mode in {"front", "top_down"}:
            return mode
        return ""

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
