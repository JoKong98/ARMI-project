#!/usr/bin/env python3
import os
import threading
import time
from typing import Optional

import numpy as np
import rclpy
from parametric_arm_interfaces.msg import (
    ControlTaskEvent,
    DetectedObject,
    DetectedObjectArray,
    GraspCandidate,
    GraspCandidateArray,
)
from parametric_arm_interfaces.srv import (
    ControlTask,
    GoToNamedPose,
    PickPlaceToPose,
)
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
from std_srvs.srv import Trigger


class ControlTaskE2ESmoke(Node):
    def __init__(self):
        super().__init__("control_task_e2e_smoke")
        self.callback_group = ReentrantCallbackGroup()

        self.test_mode = self.declare_parameter("test_mode", "success").value
        self.control_task_service = self.declare_parameter(
            "control_task_service", "/control_task"
        ).value
        self.detection_topic = self.declare_parameter(
            "detection_topic", "/recognized_objects"
        ).value
        self.annotated_image_topic = self.declare_parameter(
            "annotated_image_topic", "/recognized_objects/annotated_image"
        ).value
        self.grasp_candidate_topic = self.declare_parameter(
            "grasp_candidate_topic", "/grasp_candidates"
        ).value
        self.event_topic = self.declare_parameter(
            "event_topic", "/control_task_events"
        ).value
        self.safety_status_topic = self.declare_parameter(
            "safety_status_topic", "/link_z_guard_status"
        ).value
        self.target_item = self.declare_parameter("target_item", "bottle").value
        self.detected_label = self.declare_parameter("detected_label", "bottle").value
        self.timeout_sec = float(self.declare_parameter("timeout_sec", 8.0).value)
        self.request_id = self.declare_parameter("request_id", "").value
        self.session_id = self.declare_parameter("session_id", "smoke-test").value
        self.mock_view_delay_sec = float(
            self.declare_parameter("mock_view_delay_sec", 0.0).value
        )
        self.mock_pick_delay_sec = float(
            self.declare_parameter("mock_pick_delay_sec", 0.0).value
        )
        self.effective_view_delay_sec = self.mock_view_delay_sec
        if self.test_mode == "safety_abort" and self.effective_view_delay_sec <= 0.0:
            self.effective_view_delay_sec = 1.0
        self.expect_snapshot = bool(self.declare_parameter("expect_snapshot", True).value)

        self.events = []
        self.event_condition = threading.Condition()

        self.detection_publisher = self.create_publisher(
            DetectedObjectArray, self.detection_topic, 10
        )
        self.image_publisher = self.create_publisher(
            Image, self.annotated_image_topic, 10
        )
        self.grasp_candidate_publisher = self.create_publisher(
            GraspCandidateArray, self.grasp_candidate_topic, 10
        )
        self.safety_publisher = self.create_publisher(
            String, self.safety_status_topic, 10
        )
        self.create_subscription(
            ControlTaskEvent,
            self.event_topic,
            self._handle_event,
            10,
            callback_group=self.callback_group,
        )

        self.create_service(
            GoToNamedPose,
            "/go_to_named_pose",
            self._handle_named_pose,
            callback_group=self.callback_group,
        )
        self.create_service(
            PickPlaceToPose,
            "/pick_place_to_pose",
            self._handle_pick_place,
            callback_group=self.callback_group,
        )
        self.create_service(
            Trigger,
            "/stop_motion",
            self._handle_stop_motion,
            callback_group=self.callback_group,
        )
        self.control_task_client = self.create_client(
            ControlTask, self.control_task_service, callback_group=self.callback_group
        )

        self.timer = self.create_timer(0.1, self._publish_mock_inputs)

    def run(self) -> int:
        if not self.control_task_client.wait_for_service(timeout_sec=5.0):
            self.get_logger().error(f"Service unavailable: {self.control_task_service}")
            return 2

        request_id = self.request_id or f"smoke-{self.test_mode}-{int(time.time())}"
        request = ControlTask.Request()
        request.request_id = request_id
        request.session_id = self.session_id
        request.task_type = "PICK_AND_DELIVER"
        request.target_item = self.target_item
        request.delivery_zone = "patient_hand_zone"
        request.timeout_sec = self.timeout_sec
        request.max_retries = 0
        request.execute = False
        request.delivery_z_is_surface = True

        if self.test_mode == "safety_abort":
            threading.Thread(
                target=self._delayed_safety_violation,
                args=(0.3,),
                daemon=True,
            ).start()

        future = self.control_task_client.call_async(request)
        done = threading.Event()
        future.add_done_callback(lambda _future: done.set())
        if not done.wait(timeout=self.timeout_sec + 8.0):
            self.get_logger().error("Timed out waiting for /control_task response")
            return 2

        response = future.result()
        self.get_logger().info(f"ControlTask response: {response}")

        if self.test_mode == "success":
            if not response.success:
                self.get_logger().error("Expected success response")
                return 2
            if response.selected_label != self.detected_label:
                self.get_logger().error(
                    f"Expected selected_label={self.detected_label}, got {response.selected_label}"
                )
                return 2
            if self.expect_snapshot and not self._snapshot_ok(response.snapshot_path):
                self.get_logger().error(
                    f"Expected snapshot file, got {response.snapshot_path!r}"
                )
                return 2
            return 0

        if self.test_mode == "safety_abort":
            if response.success or response.error_code != "SAFETY_ABORT":
                self.get_logger().error("Expected SAFETY_ABORT failure response")
                return 2
            return 0

        self.get_logger().error(f"Unknown test_mode: {self.test_mode}")
        return 2

    def _publish_mock_inputs(self) -> None:
        now = self.get_clock().now().to_msg()

        detection = DetectedObject()
        detection.label = self.detected_label
        detection.score = 0.95
        detection.pose.header.stamp = now
        detection.pose.header.frame_id = "base_link"
        detection.pose.pose.position.x = 0.30
        detection.pose.pose.position.y = 0.16
        detection.pose.pose.position.z = -0.001
        detection.pose.pose.orientation.w = 1.0
        detection.bbox_center_x = 0.50
        detection.bbox_center_y = 0.50
        detection.bbox_width = 0.20
        detection.bbox_height = 0.20

        detections = DetectedObjectArray()
        detections.header.stamp = now
        detections.header.frame_id = "base_link"
        detections.objects.append(detection)
        self.detection_publisher.publish(detections)
        self.grasp_candidate_publisher.publish(self._make_grasp_candidates(detection, now))
        self.image_publisher.publish(self._make_image(now))

    def _make_grasp_candidates(self, detection: DetectedObject, stamp) -> GraspCandidateArray:
        candidate = GraspCandidate()
        candidate.header.stamp = stamp
        candidate.header.frame_id = "base_link"
        candidate.label = detection.label
        candidate.score = detection.score
        candidate.grasp_type = "front"
        candidate.grasp_pose = detection.pose
        candidate.pre_grasp_pose = detection.pose
        candidate.approach_vector.x = -1.0
        candidate.object_size.x = 0.06
        candidate.object_size.y = 0.08
        candidate.object_size.z = 0.10
        candidate.quality = 0.95
        candidate.source = "smoke"

        candidates = GraspCandidateArray()
        candidates.header.stamp = stamp
        candidates.header.frame_id = "base_link"
        candidates.candidates.append(candidate)
        return candidates

    def _make_image(self, stamp) -> Image:
        image = Image()
        image.header.stamp = stamp
        image.header.frame_id = "camera_color_optical_frame"
        image.height = 80
        image.width = 120
        image.encoding = "rgb8"
        image.step = image.width * 3
        canvas = np.zeros((image.height, image.width, 3), dtype=np.uint8)
        canvas[:, :, 0] = 40
        canvas[:, :, 1] = 90
        canvas[:, :, 2] = 160
        canvas[20:60, 40:80, 0] = 240
        canvas[20:60, 40:80, 1] = 220
        canvas[20:60, 40:80, 2] = 80
        image.data = canvas.tobytes()
        return image

    def _delayed_safety_violation(self, delay_sec: float) -> None:
        time.sleep(delay_sec)
        message = String()
        message.data = "violation: smoke test safety abort"
        self.safety_publisher.publish(message)

    def _handle_named_pose(self, request, response):
        if self.effective_view_delay_sec > 0.0:
            time.sleep(self.effective_view_delay_sec)
        response.success = True
        response.message = f"mock named pose reached: {request.name}"
        response.joint_names = ["base_yaw_joint"]
        response.positions = [0.0]
        return response

    def _handle_pick_place(self, request, response):
        if self.mock_pick_delay_sec > 0.0:
            time.sleep(self.mock_pick_delay_sec)
        response.success = True
        response.message = f"mock pick/place succeeded grasp_mode={request.grasp_mode}"
        return response

    def _handle_stop_motion(self, request, response):
        response.success = True
        response.message = "mock stop requested"
        return response

    def _handle_event(self, event: ControlTaskEvent) -> None:
        with self.event_condition:
            self.events.append(event)
            self.event_condition.notify_all()

    @staticmethod
    def _snapshot_ok(path: str) -> bool:
        return bool(path) and os.path.exists(path) and os.path.getsize(path) > 0


def main(args: Optional[list[str]] = None) -> int:
    rclpy.init(args=args)
    node = ControlTaskE2ESmoke()
    executor = MultiThreadedExecutor(num_threads=4)
    executor.add_node(node)
    spin_thread = threading.Thread(target=executor.spin, daemon=True)
    spin_thread.start()
    try:
        return node.run()
    finally:
        executor.shutdown()
        executor.remove_node(node)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
        spin_thread.join(timeout=1.0)


if __name__ == "__main__":
    raise SystemExit(main())
