#!/usr/bin/env python3
import math
from typing import Optional

import numpy as np
import rclpy
from geometry_msgs.msg import PoseStamped, Vector3
from parametric_arm_interfaces.msg import (
    DetectedObject,
    DetectedObjectArray,
    GraspCandidate,
    GraspCandidateArray,
)
from rcl_interfaces.msg import SetParametersResult
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import CameraInfo, Image
from std_srvs.srv import SetBool
from tf2_ros import Buffer, TransformException, TransformListener
from visualization_msgs.msg import Marker, MarkerArray


CANONICAL_LABELS = {
    "bottle": "bottles",
    "orange": "oranges",
}


def canonical_label(label: str) -> str:
    normalized = str(label).strip()
    return CANONICAL_LABELS.get(normalized.casefold(), normalized)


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


def quaternion_from_euler(roll: float, pitch: float, yaw: float):
    cr = math.cos(roll * 0.5)
    sr = math.sin(roll * 0.5)
    cp = math.cos(pitch * 0.5)
    sp = math.sin(pitch * 0.5)
    cy = math.cos(yaw * 0.5)
    sy = math.sin(yaw * 0.5)
    return (
        sr * cp * cy - cr * sp * sy,
        cr * sp * cy + sr * cp * sy,
        cr * cp * sy - sr * sp * cy,
        cr * cp * cy + sr * sp * sy,
    )


def parse_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def wants_cuda_device(device) -> bool:
    text = str(device).strip().lower()
    if not text:
        return False
    return text == "cuda" or text.startswith("cuda:") or text.isdigit()


def resolve_yolo_device(device, logger) -> str:
    requested = str(device).strip() or "cpu"
    if not wants_cuda_device(requested):
        return requested

    try:
        import torch

        if torch.cuda.is_available() and torch.cuda.device_count() > 0:
            return requested
        logger.warn(
            f"Requested YOLO device={requested!r}, but CUDA is not available "
            f"(torch device_count={torch.cuda.device_count()}). Falling back to CPU."
        )
    except Exception as error:
        logger.warn(
            f"Requested YOLO device={requested!r}, but CUDA status check failed: "
            f"{error!r}. Falling back to CPU."
        )
    return "cpu"


def parse_target_labels(value) -> set[str]:
    labels_text = str(value or "")
    labels = {
        label.strip().casefold()
        for label in labels_text.split(",")
        if label.strip()
    }
    return set() if not labels or labels <= {"all", "*"} else labels


def quaternion_from_matrix(matrix: np.ndarray):
    trace = float(np.trace(matrix))
    if trace > 0.0:
        s = math.sqrt(trace + 1.0) * 2.0
        qw = 0.25 * s
        qx = (matrix[2, 1] - matrix[1, 2]) / s
        qy = (matrix[0, 2] - matrix[2, 0]) / s
        qz = (matrix[1, 0] - matrix[0, 1]) / s
    elif matrix[0, 0] > matrix[1, 1] and matrix[0, 0] > matrix[2, 2]:
        s = math.sqrt(1.0 + matrix[0, 0] - matrix[1, 1] - matrix[2, 2]) * 2.0
        qw = (matrix[2, 1] - matrix[1, 2]) / s
        qx = 0.25 * s
        qy = (matrix[0, 1] + matrix[1, 0]) / s
        qz = (matrix[0, 2] + matrix[2, 0]) / s
    elif matrix[1, 1] > matrix[2, 2]:
        s = math.sqrt(1.0 + matrix[1, 1] - matrix[0, 0] - matrix[2, 2]) * 2.0
        qw = (matrix[0, 2] - matrix[2, 0]) / s
        qx = (matrix[0, 1] + matrix[1, 0]) / s
        qy = 0.25 * s
        qz = (matrix[1, 2] + matrix[2, 1]) / s
    else:
        s = math.sqrt(1.0 + matrix[2, 2] - matrix[0, 0] - matrix[1, 1]) * 2.0
        qw = (matrix[1, 0] - matrix[0, 1]) / s
        qx = (matrix[0, 2] + matrix[2, 0]) / s
        qy = (matrix[1, 2] + matrix[2, 1]) / s
        qz = 0.25 * s
    norm = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    if norm <= 1e-9:
        return 0.0, 0.0, 0.0, 1.0
    return qx / norm, qy / norm, qz / norm, qw / norm


def quaternion_from_approach(
    approach_x: float,
    approach_y: float,
    approach_z: float,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
):
    # The physical gripper TCP points forward along local -Y. Build candidate
    # poses so -Y follows the approach vector while local Z stays as close as
    # possible to world up for stable cup grasps.
    approach = np.array([approach_x, approach_y, approach_z], dtype=np.float64)
    approach_norm = np.linalg.norm(approach)
    if approach_norm <= 1e-9:
        return 0.0, 0.0, 0.0, 1.0
    approach /= approach_norm

    y_axis = -approach
    z_hint = np.array(up_hint, dtype=np.float64)
    z_axis = z_hint - y_axis * float(np.dot(z_hint, y_axis))
    if np.linalg.norm(z_axis) <= 1e-6:
        z_hint = np.array([1.0, 0.0, 0.0], dtype=np.float64)
        z_axis = z_hint - y_axis * float(np.dot(z_hint, y_axis))
    if np.linalg.norm(z_axis) <= 1e-6:
        z_hint = np.array([0.0, 1.0, 0.0], dtype=np.float64)
        z_axis = z_hint - y_axis * float(np.dot(z_hint, y_axis))
    z_axis /= np.linalg.norm(z_axis)
    x_axis = np.cross(y_axis, z_axis)
    x_axis /= np.linalg.norm(x_axis)
    return quaternion_from_matrix(np.column_stack((x_axis, y_axis, z_axis)))


class YoloDepthDetector(Node):
    def __init__(self):
        super().__init__("yolo_depth_detector")

        self.model_path = self.declare_parameter("model_path", "yolo11n.pt").value
        self.color_topic = self.declare_parameter(
            "color_topic", "/camera/camera/color/image_raw"
        ).value
        self.depth_topic = self.declare_parameter(
            "depth_topic", "/camera/camera/aligned_depth_to_color/image_raw"
        ).value
        self.camera_info_topic = self.declare_parameter(
            "camera_info_topic", "/camera/camera/color/camera_info"
        ).value
        self.output_topic = self.declare_parameter(
            "output_topic", "/recognized_objects"
        ).value
        self.marker_topic = self.declare_parameter(
            "marker_topic", "/recognized_object_markers"
        ).value
        self.grasp_candidate_topic = self.declare_parameter(
            "grasp_candidate_topic", "/grasp_candidates"
        ).value
        self.grasp_marker_topic = self.declare_parameter(
            "grasp_marker_topic", "/grasp_candidate_markers"
        ).value
        self.annotated_image_topic = self.declare_parameter(
            "annotated_image_topic", "/recognized_objects/annotated_image"
        ).value
        self.target_frame = self.declare_parameter("target_frame", "base_link").value
        self.device = resolve_yolo_device(
            self.declare_parameter("device", "0").value, self.get_logger()
        )
        self.detection_mode = (
            self.declare_parameter("detection_mode", "auto").value.strip().casefold()
        )
        if self.detection_mode not in {"auto", "segment", "detect"}:
            self.get_logger().warn(
                f"Unknown detection_mode={self.detection_mode!r}; using auto."
            )
            self.detection_mode = "auto"
        self.confidence_threshold = float(self.declare_parameter("confidence_threshold", 0.40).value)
        self.image_size = int(self.declare_parameter("image_size", 640).value)
        self.publish_rate_hz = float(self.declare_parameter("publish_rate_hz", 5.0).value)
        self.detection_enabled = parse_bool(
            self.declare_parameter("detection_enabled", True).value
        )
        self.enable_service_name = self.declare_parameter(
            "enable_service_name", "/yolo_detection/set_enabled"
        ).value
        self.publish_annotated_image = parse_bool(
            self.declare_parameter("publish_annotated_image", True).value
        )
        self.depth_roi_scale = float(self.declare_parameter("depth_roi_scale", 0.35).value)
        self.mask_min_pixels = int(self.declare_parameter("mask_min_pixels", 25).value)
        self.mask_erode_pixels = int(self.declare_parameter("mask_erode_pixels", 2).value)
        self.mask_fallback_to_box = parse_bool(
            self.declare_parameter("mask_fallback_to_box", True).value
        )
        self.mask_overlay_alpha = float(
            self.declare_parameter("mask_overlay_alpha", 0.35).value
        )
        self.object_size_use_depth_points = parse_bool(
            self.declare_parameter("object_size_use_depth_points", True).value
        )
        self.object_size_min_points = int(
            self.declare_parameter("object_size_min_points", 40).value
        )
        self.object_size_max_points = int(
            self.declare_parameter("object_size_max_points", 2500).value
        )
        self.object_size_depth_tolerance = float(
            self.declare_parameter("object_size_depth_tolerance", 0.12).value
        )
        self.object_size_percentile_low = float(
            self.declare_parameter("object_size_percentile_low", 5.0).value
        )
        self.object_size_percentile_high = float(
            self.declare_parameter("object_size_percentile_high", 95.0).value
        )
        self.object_yaw_min_aspect_ratio = float(
            self.declare_parameter("object_yaw_min_aspect_ratio", 1.20).value
        )
        self.min_object_height = float(
            self.declare_parameter("min_object_height", 0.010).value
        )
        self.max_object_height = float(
            self.declare_parameter("max_object_height", 0.250).value
        )
        self.publish_grasp_candidates = parse_bool(
            self.declare_parameter("publish_grasp_candidates", True).value
        )
        self.max_grasp_candidates_per_object = int(
            self.declare_parameter("max_grasp_candidates_per_object", 3).value
        )
        self.pre_grasp_distance = float(
            self.declare_parameter("pre_grasp_distance", 0.10).value
        )
        self.top_down_height_offset = float(
            self.declare_parameter("top_down_height_offset", 0.08).value
        )
        self.side_grasp_offset = float(
            self.declare_parameter("side_grasp_offset", 0.0).value
        )
        self.side_grasp_height_bias = float(
            self.declare_parameter("side_grasp_height_bias", 0.0).value
        )
        self.min_side_grasp_height = float(
            self.declare_parameter("min_side_grasp_height", 0.035).value
        )
        self.min_depth_m = float(self.declare_parameter("min_depth_m", 0.05).value)
        self.max_depth_m = float(self.declare_parameter("max_depth_m", 3.00).value)
        labels_text = self.declare_parameter("target_labels", "all").value
        self.target_labels = parse_target_labels(labels_text)
        self.add_on_set_parameters_callback(self._handle_parameter_update)

        self.latest_depth: Optional[Image] = None
        self.latest_camera_info: Optional[CameraInfo] = None
        self.last_publish_time = self.get_clock().now()
        self.last_marker_count = 0
        self.last_grasp_marker_count = 0
        self.inference_count = 0

        self.last_result = None
        self.last_result_depth_image: Optional[np.ndarray] = None

        self.tf_buffer = Buffer(cache_time=Duration(seconds=5.0))
        self.tf_listener = TransformListener(self.tf_buffer, self)

        self.color_subscription = self.create_subscription(
            Image, self.color_topic, self._handle_color, 10
        )
        self.depth_subscription = self.create_subscription(
            Image, self.depth_topic, self._handle_depth, 10
        )
        self.camera_info_subscription = self.create_subscription(
            CameraInfo, self.camera_info_topic, self._handle_camera_info, 10
        )
        self.detection_publisher = self.create_publisher(
            DetectedObjectArray, self.output_topic, 10
        )
        self.marker_publisher = self.create_publisher(MarkerArray, self.marker_topic, 10)
        self.grasp_candidate_publisher = self.create_publisher(
            GraspCandidateArray, self.grasp_candidate_topic, 10
        )
        self.grasp_marker_publisher = self.create_publisher(
            MarkerArray, self.grasp_marker_topic, 10
        )
        self.annotated_image_publisher = self.create_publisher(
            Image, self.annotated_image_topic, 10
        )
        self.enable_service = self.create_service(
            SetBool, self.enable_service_name, self._handle_set_enabled
        )

        self.get_logger().info(f"Loading YOLO model: {self.model_path}")
        from ultralytics import YOLO

        self.model = YOLO(self.model_path)
        self.get_logger().info(
            f"Listening on color={self.color_topic}, depth={self.depth_topic}, "
            f"camera_info={self.camera_info_topic}; publishing {self.output_topic}; "
            f"detection_mode={self.detection_mode}, enabled={self.detection_enabled}"
        )

    def _handle_parameter_update(self, parameters):
        for parameter in parameters:
            if parameter.name == "target_labels":
                self.target_labels = parse_target_labels(parameter.value)
                labels_text = (
                    ",".join(sorted(self.target_labels))
                    if self.target_labels
                    else "all"
                )
                self.get_logger().info(f"YOLO target_labels updated: {labels_text}")
        return SetParametersResult(successful=True)

    def _handle_depth(self, depth: Image) -> None:
        self.latest_depth = depth

    def _handle_camera_info(self, camera_info: CameraInfo) -> None:
        self.latest_camera_info = camera_info

    def _handle_color(self, color: Image) -> None:
        if not self.detection_enabled:
            return

        now = self.get_clock().now()

        try:
            color_image = self._image_to_rgb(color)
        except ValueError as error:
            self.get_logger().warn(str(error), throttle_duration_sec=2.0)
            return

        can_infer = True
        if (now - self.last_publish_time).nanoseconds < int(1e9 / max(self.publish_rate_hz, 0.1)):
            can_infer = False
        if self.latest_depth is None or self.latest_camera_info is None:
            can_infer = False

        if can_infer:
            try:
                depth_image = self._depth_to_meters(self.latest_depth)
            except ValueError as error:
                self.get_logger().warn(str(error), throttle_duration_sec=2.0)
                depth_image = None

            if depth_image is not None:
                result = self.model.predict(
                    source=color_image,
                    imgsz=self.image_size,
                    conf=self.confidence_threshold,
                    device=self.device,
                    verbose=False,
                )[0]
                self.last_result = result
                self.last_result_depth_image = depth_image
                self._publish_detections_and_markers(result, depth_image, color)
                self.inference_count += 1
                self.last_publish_time = now

        if self.publish_annotated_image:
            annotated = self._make_overlay_from_latest(color_image, color)
            self.annotated_image_publisher.publish(annotated)

    def _publish_detections_and_markers(self, result, depth_image: np.ndarray, color: Image) -> None:
        raw_detection_count = 0 if result.boxes is None else len(result.boxes)
        detections = DetectedObjectArray()
        detections.header.stamp = color.header.stamp
        detections.header.frame_id = self.target_frame
        grasp_candidates = GraspCandidateArray()
        grasp_candidates.header = detections.header

        markers = MarkerArray()
        grasp_markers = MarkerArray()
        grasp_marker_id = 0
        for index, detection_info in enumerate(self._detections_from_result(result, depth_image)):
            detection, source, object_size, object_yaw = detection_info
            pose = self._pose_from_detection(detection)
            if pose is None:
                continue
            detection.pose = pose
            detections.objects.append(detection)
            markers.markers.append(self._make_marker(detection, index, color.header.stamp))
            if self.publish_grasp_candidates:
                candidates = self._make_grasp_candidates(
                    detection, object_size, object_yaw, source
                )
                grasp_candidates.candidates.extend(candidates)
                for candidate in candidates:
                    grasp_markers.markers.append(
                        self._make_grasp_marker(candidate, grasp_marker_id, color.header.stamp)
                    )
                    grasp_marker_id += 1

        for marker_id in range(len(markers.markers), self.last_marker_count):
            markers.markers.append(self._delete_marker(marker_id, color.header.stamp))
        self.last_marker_count = len(detections.objects)
        for marker_id in range(
            len(grasp_markers.markers), self.last_grasp_marker_count
        ):
            grasp_markers.markers.append(
                self._delete_grasp_marker(marker_id, color.header.stamp)
            )
        self.last_grasp_marker_count = grasp_marker_id

        self.detection_publisher.publish(detections)
        self.marker_publisher.publish(markers)
        if self.publish_grasp_candidates:
            self.grasp_candidate_publisher.publish(grasp_candidates)
            self.grasp_marker_publisher.publish(grasp_markers)

        if self.inference_count <= 5 or self.inference_count % 10 == 0:
            labels = ", ".join(
                f"{detection.label}:{detection.score:.2f}" for detection in detections.objects
            )
            self.get_logger().info(
                f"YOLO raw={raw_detection_count}, published={len(detections.objects)}"
                + (f" [{labels}]" if labels else "")
            )

    def _handle_set_enabled(
        self, request: SetBool.Request, response: SetBool.Response
    ) -> SetBool.Response:
        requested = bool(request.data)
        if requested == self.detection_enabled:
            response.success = True
            response.message = (
                "YOLO detection already enabled."
                if requested
                else "YOLO detection already disabled."
            )
            return response

        self.detection_enabled = requested
        if requested:
            self.last_publish_time = self.get_clock().now() - Duration(seconds=10.0)
            response.message = "YOLO detection enabled."
        else:
            self._clear_outputs()
            response.message = "YOLO detection disabled."
        response.success = True
        self.get_logger().info(response.message)
        return response

    def _clear_outputs(self) -> None:
        self.last_result = None
        self.last_result_depth_image = None

        stamp = self.get_clock().now().to_msg()
        detections = DetectedObjectArray()
        detections.header.stamp = stamp
        detections.header.frame_id = self.target_frame
        self.detection_publisher.publish(detections)

        markers = MarkerArray()
        for marker_id in range(self.last_marker_count):
            markers.markers.append(self._delete_marker(marker_id, stamp))
        self.marker_publisher.publish(markers)
        self.last_marker_count = 0

        if self.publish_grasp_candidates:
            candidates = GraspCandidateArray()
            candidates.header = detections.header
            self.grasp_candidate_publisher.publish(candidates)

            grasp_markers = MarkerArray()
            for marker_id in range(self.last_grasp_marker_count):
                grasp_markers.markers.append(self._delete_grasp_marker(marker_id, stamp))
            self.grasp_marker_publisher.publish(grasp_markers)
            self.last_grasp_marker_count = 0

    def _make_overlay_from_latest(self, image: np.ndarray, source: Image) -> Image:
        if self.last_result is None:
            return self._rgb_array_to_image(image, source)
        return self._make_annotated_image(
            image,
            self.last_result,
            self.last_result_depth_image,
            source,
        )

    def _detections_from_result(self, result, depth_image: np.ndarray):
        if result.boxes is None or len(result.boxes) == 0:
            return []

        names = result.names
        boxes = result.boxes.xyxy.cpu().numpy()
        scores = result.boxes.conf.cpu().numpy()
        classes = result.boxes.cls.cpu().numpy().astype(int)
        masks = self._masks_from_result(result, depth_image.shape[:2])
        detections = []

        for index, (xyxy, score, class_id) in enumerate(zip(boxes, scores, classes)):
            raw_label = str(names.get(int(class_id), int(class_id))) if isinstance(names, dict) else str(class_id)
            label = canonical_label(raw_label)
            if self.target_labels and label.casefold() not in self.target_labels:
                continue
            mask = masks[index] if masks is not None and index < len(masks) else None
            depth_center = self._depth_and_center_for_detection(depth_image, xyxy, mask)
            if depth_center is None:
                continue
            depth, center_x, center_y, source = depth_center
            x1, y1, x2, y2 = xyxy
            detection = DetectedObject()
            detection.label = label
            detection.score = float(score)
            detection.pose.header.frame_id = self.latest_depth.header.frame_id
            detection.pose.header.stamp = self.latest_depth.header.stamp
            detection.pose.pose.position.z = depth
            detection.pose.pose.orientation.w = 1.0
            detection.bbox_center_x = float(center_x)
            detection.bbox_center_y = float(center_y)
            detection.bbox_width = float(max(0.0, x2 - x1))
            detection.bbox_height = float(max(0.0, y2 - y1))
            object_size, object_yaw = self._estimate_object_geometry(
                detection,
                depth,
                depth_image=depth_image,
                xyxy=xyxy,
                mask=mask,
                source=source,
            )
            detections.append((detection, source, object_size, object_yaw))
        return detections

    def _make_annotated_image(self, image: np.ndarray, result, depth_image: Optional[np.ndarray], source: Image) -> Image:
        import cv2

        annotated = image.copy()
        if result.boxes is not None and len(result.boxes) > 0:
            names = result.names
            boxes = result.boxes.xyxy.cpu().numpy()
            scores = result.boxes.conf.cpu().numpy()
            classes = result.boxes.cls.cpu().numpy().astype(int)
            masks = self._masks_from_result(result, annotated.shape[:2])
            for index, (xyxy, score, class_id) in enumerate(zip(boxes, scores, classes)):
                raw_label = str(names.get(int(class_id), int(class_id))) if isinstance(names, dict) else str(class_id)
                label = canonical_label(raw_label)
                if self.target_labels and label.casefold() not in self.target_labels:
                    continue
                mask = masks[index] if masks is not None and index < len(masks) else None
                depth_center = (
                    self._depth_and_center_for_detection(depth_image, xyxy, mask)
                    if depth_image is not None
                    else None
                )
                depth = depth_center[0] if depth_center is not None else None
                depth_source = depth_center[3] if depth_center is not None else "none"
                x1, y1, x2, y2 = [int(round(value)) for value in xyxy]
                x1 = max(0, min(annotated.shape[1] - 1, x1))
                x2 = max(0, min(annotated.shape[1] - 1, x2))
                y1 = max(0, min(annotated.shape[0] - 1, y1))
                y2 = max(0, min(annotated.shape[0] - 1, y2))
                uses_mask = depth_source == "segment_mask"
                color = (40, 170, 255) if uses_mask else (20, 220, 80)
                if depth is None:
                    color = (255, 190, 30)
                if uses_mask:
                    self._draw_mask_overlay(annotated, mask, color)
                depth_text = f"{depth:.2f}m" if depth is not None else "no depth"
                mode_text = "seg" if depth_source == "segment_mask" else "box"
                text = f"{label} {float(score):.2f} {depth_text} {mode_text}"
                cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
                if depth_center is not None:
                    center_x = int(round(depth_center[1]))
                    center_y = int(round(depth_center[2]))
                    cv2.drawMarker(
                        annotated,
                        (center_x, center_y),
                        color,
                        markerType=cv2.MARKER_CROSS,
                        markerSize=14,
                        thickness=2,
                    )
                cv2.putText(
                    annotated,
                    text,
                    (x1, max(18, y1 - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    color,
                    2,
                    cv2.LINE_AA,
                )

        return self._rgb_array_to_image(annotated, source)

    @staticmethod
    def _rgb_array_to_image(image: np.ndarray, source: Image) -> Image:
        output = Image()
        output.header = source.header
        output.height = int(image.shape[0])
        output.width = int(image.shape[1])
        output.encoding = "rgb8"
        output.is_bigendian = False
        output.step = int(image.shape[1] * 3)
        output.data = image.astype(np.uint8, copy=False).tobytes()
        return output

    def _pose_from_detection(self, detection: DetectedObject) -> Optional[PoseStamped]:
        camera_info = self.latest_camera_info
        if camera_info is None:
            return None

        fx = camera_info.k[0]
        fy = camera_info.k[4]
        cx = camera_info.k[2]
        cy = camera_info.k[5]
        if fx == 0.0 or fy == 0.0:
            return None

        z = detection.pose.pose.position.z
        x = (detection.bbox_center_x - cx) * z / fx
        y = (detection.bbox_center_y - cy) * z / fy

        pose = PoseStamped()
        pose.header = detection.pose.header
        pose.pose.position.x = float(x)
        pose.pose.position.y = float(y)
        pose.pose.position.z = float(z)
        pose.pose.orientation.w = 1.0

        if self.target_frame and pose.header.frame_id != self.target_frame:
            return self._transform_pose(pose, self.target_frame)
        return pose

    def _transform_pose(self, pose: PoseStamped, target_frame: str) -> Optional[PoseStamped]:
        source_frame = pose.header.frame_id
        if not source_frame:
            return None
        try:
            transform = self.tf_buffer.lookup_transform(
                target_frame, source_frame, Time(), timeout=Duration(seconds=0.05)
            )
        except TransformException as error:
            self.get_logger().warn(
                f"Waiting for TF {source_frame} -> {target_frame}: {error}",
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

    def _depth_and_center_for_detection(
        self,
        depth_image: np.ndarray,
        xyxy: np.ndarray,
        mask: Optional[np.ndarray],
    ) -> Optional[tuple[float, float, float, str]]:
        if self.detection_mode != "detect" and mask is not None:
            depth_center = self._median_depth_and_center_in_mask(depth_image, mask)
            if depth_center is not None:
                return (*depth_center, "segment_mask")
            if self.detection_mode == "segment" and not self.mask_fallback_to_box:
                return None
        depth_center = self._median_depth_and_center_in_box(depth_image, xyxy)
        if depth_center is None:
            return None
        return (*depth_center, "bbox")

    def _median_depth_and_center_in_box(
        self, depth_image: np.ndarray, xyxy: np.ndarray
    ) -> Optional[tuple[float, float, float]]:
        height, width = depth_image.shape[:2]
        x1, y1, x2, y2 = xyxy
        center_x = (x1 + x2) * 0.5
        center_y = (y1 + y2) * 0.5
        half_w = max((x2 - x1) * self.depth_roi_scale * 0.5, 2.0)
        half_h = max((y2 - y1) * self.depth_roi_scale * 0.5, 2.0)
        x_min = int(max(0, np.floor(center_x - half_w)))
        x_max = int(min(width, np.ceil(center_x + half_w)))
        y_min = int(max(0, np.floor(center_y - half_h)))
        y_max = int(min(height, np.ceil(center_y + half_h)))
        if x_min >= x_max or y_min >= y_max:
            return None

        roi = depth_image[y_min:y_max, x_min:x_max]
        valid = roi[np.isfinite(roi) & (roi >= self.min_depth_m) & (roi <= self.max_depth_m)]
        if valid.size == 0:
            return None
        return float(np.median(valid)), float(center_x), float(center_y)

    def _median_depth_and_center_in_mask(
        self, depth_image: np.ndarray, mask: np.ndarray
    ) -> Optional[tuple[float, float, float]]:
        object_mask = mask.astype(bool, copy=False)
        if self.mask_erode_pixels > 0:
            import cv2

            kernel_size = self.mask_erode_pixels * 2 + 1
            kernel = np.ones((kernel_size, kernel_size), dtype=np.uint8)
            object_mask = cv2.erode(object_mask.astype(np.uint8), kernel, iterations=1).astype(bool)

        valid_mask = (
            object_mask
            & np.isfinite(depth_image)
            & (depth_image >= self.min_depth_m)
            & (depth_image <= self.max_depth_m)
        )
        if int(np.count_nonzero(valid_mask)) < max(1, self.mask_min_pixels):
            return None
        ys, xs = np.nonzero(valid_mask)
        depths = depth_image[valid_mask]
        return float(np.median(depths)), float(np.median(xs)), float(np.median(ys))

    def _estimate_object_geometry(
        self,
        detection: DetectedObject,
        depth_m: float,
        depth_image: Optional[np.ndarray] = None,
        xyxy: Optional[np.ndarray] = None,
        mask: Optional[np.ndarray] = None,
        source: str = "",
    ) -> tuple[Vector3, Optional[float]]:
        if self.object_size_use_depth_points and depth_image is not None and xyxy is not None:
            geometry = self._estimate_object_geometry_from_depth_points(
                detection,
                depth_m,
                depth_image,
                xyxy,
                mask,
                source,
            )
            if geometry is not None:
                return geometry
        return self._estimate_object_size_from_bbox(detection, depth_m), None

    def _estimate_object_size_from_bbox(
        self, detection: DetectedObject, depth_m: float
    ) -> Vector3:
        camera_info = self.latest_camera_info
        size = Vector3()
        if camera_info is None:
            return size
        fx = camera_info.k[0]
        fy = camera_info.k[4]
        if fx == 0.0 or fy == 0.0:
            return size
        size.x = float(max(0.0, detection.bbox_width) * depth_m / fx)
        size.y = float(max(0.0, detection.bbox_height) * depth_m / fy)
        size.z = float(
            max(
                self.min_object_height,
                min(max(self.min_side_grasp_height, min(size.x, size.y, 0.12)), self.max_object_height),
            )
        )
        return size

    def _estimate_object_geometry_from_depth_points(
        self,
        detection: DetectedObject,
        depth_m: float,
        depth_image: np.ndarray,
        xyxy: np.ndarray,
        mask: Optional[np.ndarray],
        source: str,
    ) -> Optional[tuple[Vector3, Optional[float]]]:
        camera_info = self.latest_camera_info
        if camera_info is None:
            return None
        fx = float(camera_info.k[0])
        fy = float(camera_info.k[4])
        cx = float(camera_info.k[2])
        cy = float(camera_info.k[5])
        if fx == 0.0 or fy == 0.0:
            return None

        valid_mask = self._object_size_pixel_mask(depth_image, xyxy, mask, depth_m, source)
        if int(np.count_nonzero(valid_mask)) < max(1, self.object_size_min_points):
            return None

        ys, xs = np.nonzero(valid_mask)
        if xs.size > self.object_size_max_points > 0:
            step = max(1, xs.size // self.object_size_max_points)
            xs = xs[::step]
            ys = ys[::step]

        depths = depth_image[ys, xs].astype(np.float64, copy=False)
        camera_points = np.column_stack(
            (
                (xs.astype(np.float64) - cx) * depths / fx,
                (ys.astype(np.float64) - cy) * depths / fy,
                depths,
            )
        )
        points = self._transform_points_for_size(camera_points, detection.pose.header.frame_id)
        if points.shape[0] < max(1, self.object_size_min_points):
            return None

        object_yaw = self._object_yaw_from_points(points)
        measurement_points = points
        if object_yaw is not None:
            measurement_points = points.copy()
            cos_yaw = math.cos(-object_yaw)
            sin_yaw = math.sin(-object_yaw)
            x = points[:, 0] * cos_yaw - points[:, 1] * sin_yaw
            y = points[:, 0] * sin_yaw + points[:, 1] * cos_yaw
            measurement_points[:, 0] = x
            measurement_points[:, 1] = y

        low = min(max(self.object_size_percentile_low, 0.0), 49.0)
        high = max(min(self.object_size_percentile_high, 100.0), 51.0)
        lower = np.percentile(measurement_points, low, axis=0)
        upper = np.percentile(measurement_points, high, axis=0)
        extents = np.maximum(upper - lower, 0.0)

        size = Vector3()
        size.x = float(extents[0])
        size.y = float(extents[1])
        size.z = float(min(max(extents[2], self.min_object_height), self.max_object_height))
        if size.x <= 0.0 or size.y <= 0.0 or size.z <= 0.0:
            return None
        return size, object_yaw

    def _object_yaw_from_points(self, points: np.ndarray) -> Optional[float]:
        if points.shape[0] < max(2, self.object_size_min_points):
            return None
        xy = points[:, :2]
        centered = xy - np.mean(xy, axis=0)
        covariance = centered.T @ centered / max(1, centered.shape[0] - 1)
        eigenvalues, eigenvectors = np.linalg.eigh(covariance)
        order = np.argsort(eigenvalues)
        major_value = float(eigenvalues[order[-1]])
        minor_value = float(eigenvalues[order[0]])
        if major_value <= 1e-12:
            return None
        aspect = math.sqrt(max(major_value, 0.0) / max(minor_value, 1e-12))
        if aspect < max(1.0, self.object_yaw_min_aspect_ratio):
            return None
        axis = eigenvectors[:, order[-1]]
        yaw = math.atan2(float(axis[1]), float(axis[0]))
        while yaw > math.pi * 0.5:
            yaw -= math.pi
        while yaw <= -math.pi * 0.5:
            yaw += math.pi
        return yaw

    def _object_size_pixel_mask(
        self,
        depth_image: np.ndarray,
        xyxy: np.ndarray,
        mask: Optional[np.ndarray],
        median_depth_m: float,
        source: str,
    ) -> np.ndarray:
        height, width = depth_image.shape[:2]
        if source == "segment_mask" and mask is not None:
            pixel_mask = mask.astype(bool, copy=False)
            if self.mask_erode_pixels > 0:
                import cv2

                kernel_size = self.mask_erode_pixels * 2 + 1
                kernel = np.ones((kernel_size, kernel_size), dtype=np.uint8)
                pixel_mask = cv2.erode(pixel_mask.astype(np.uint8), kernel, iterations=1).astype(bool)
        else:
            x1, y1, x2, y2 = xyxy
            x_min = int(max(0, np.floor(x1)))
            x_max = int(min(width, np.ceil(x2)))
            y_min = int(max(0, np.floor(y1)))
            y_max = int(min(height, np.ceil(y2)))
            pixel_mask = np.zeros(depth_image.shape[:2], dtype=bool)
            if x_min < x_max and y_min < y_max:
                pixel_mask[y_min:y_max, x_min:x_max] = True

        valid_mask = (
            pixel_mask
            & np.isfinite(depth_image)
            & (depth_image >= self.min_depth_m)
            & (depth_image <= self.max_depth_m)
        )
        if self.object_size_depth_tolerance > 0.0 and median_depth_m > 0.0:
            valid_mask &= np.abs(depth_image - median_depth_m) <= self.object_size_depth_tolerance
        return valid_mask

    def _transform_points_for_size(self, points: np.ndarray, source_frame: str) -> np.ndarray:
        if not self.target_frame or not source_frame or source_frame == self.target_frame:
            return points
        try:
            transform = self.tf_buffer.lookup_transform(
                self.target_frame, source_frame, Time(), timeout=Duration(seconds=0.05)
            )
        except TransformException:
            return points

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
        return points @ rotation.T + translation

    def _make_grasp_candidates(
        self,
        detection: DetectedObject,
        object_size: Vector3,
        object_yaw: Optional[float],
        source: str,
    ) -> list[GraspCandidate]:
        candidates = [
            self._make_top_down_grasp(detection, object_size, object_yaw, source),
            self._make_side_grasp(detection, object_size, object_yaw, source, "front", 1.0, 0.0),
            self._make_side_grasp(detection, object_size, object_yaw, source, "side", 0.0, -1.0),
        ]
        candidates = [candidate for candidate in candidates if candidate is not None]
        candidates.sort(key=lambda candidate: candidate.quality, reverse=True)
        limit = max(1, self.max_grasp_candidates_per_object)
        return candidates[:limit]

    def _make_top_down_grasp(
        self,
        detection: DetectedObject,
        object_size: Vector3,
        object_yaw: Optional[float],
        source: str,
    ) -> GraspCandidate:
        grasp = self._candidate_base(detection, object_size, object_yaw, "top_down", source)
        grasp.approach_vector.x = 0.0
        grasp.approach_vector.y = 0.0
        grasp.approach_vector.z = -1.0
        grasp.grasp_pose.pose.position.z += self.top_down_height_offset
        grasp.pre_grasp_pose = self._offset_pose(
            grasp.grasp_pose, grasp.approach_vector, -self.pre_grasp_distance
        )
        qx, qy, qz, qw = quaternion_from_approach(0.0, 0.0, -1.0)
        grasp.grasp_pose.pose.orientation.x = qx
        grasp.grasp_pose.pose.orientation.y = qy
        grasp.grasp_pose.pose.orientation.z = qz
        grasp.grasp_pose.pose.orientation.w = qw
        grasp.pre_grasp_pose.pose.orientation = grasp.grasp_pose.pose.orientation
        grasp.quality = float(
            detection.score
            * (1.0 if source == "segment_mask" else 0.82)
            * self._label_grasp_weight(detection.label, "top_down")
        )
        return grasp

    def _make_side_grasp(
        self,
        detection: DetectedObject,
        object_size: Vector3,
        object_yaw: Optional[float],
        source: str,
        grasp_type: str,
        approach_x: float,
        approach_y: float,
    ) -> GraspCandidate:
        grasp = self._candidate_base(detection, object_size, object_yaw, grasp_type, source)
        grasp.approach_vector.x = float(approach_x)
        grasp.approach_vector.y = float(approach_y)
        grasp.approach_vector.z = 0.0
        norm = math.hypot(grasp.approach_vector.x, grasp.approach_vector.y)
        if norm <= 1e-9:
            return None
        grasp.approach_vector.x /= norm
        grasp.approach_vector.y /= norm
        grasp.grasp_pose.pose.position.x -= grasp.approach_vector.x * self.side_grasp_offset
        grasp.grasp_pose.pose.position.y -= grasp.approach_vector.y * self.side_grasp_offset
        grasp.grasp_pose.pose.position.z += self.side_grasp_height_bias
        grasp.pre_grasp_pose = self._offset_pose(
            grasp.grasp_pose, grasp.approach_vector, -self.pre_grasp_distance
        )
        qx, qy, qz, qw = quaternion_from_approach(
            grasp.approach_vector.x,
            grasp.approach_vector.y,
            grasp.approach_vector.z,
        )
        grasp.grasp_pose.pose.orientation.x = qx
        grasp.grasp_pose.pose.orientation.y = qy
        grasp.grasp_pose.pose.orientation.z = qz
        grasp.grasp_pose.pose.orientation.w = qw
        grasp.pre_grasp_pose.pose.orientation = grasp.grasp_pose.pose.orientation
        grasp.quality = float(
            detection.score
            * (1.0 if source == "segment_mask" else 0.75)
            * self._label_grasp_weight(detection.label, grasp_type)
        )
        return grasp

    def _candidate_base(
        self,
        detection: DetectedObject,
        object_size: Vector3,
        object_yaw: Optional[float],
        grasp_type: str,
        source: str,
    ) -> GraspCandidate:
        candidate = GraspCandidate()
        candidate.header = detection.pose.header
        candidate.label = detection.label
        candidate.score = detection.score
        candidate.grasp_type = grasp_type
        candidate.grasp_pose = self._copy_pose_stamped(detection.pose)
        candidate.pre_grasp_pose = self._copy_pose_stamped(detection.pose)
        candidate.object_size = object_size
        candidate.has_object_yaw = object_yaw is not None
        candidate.object_yaw = float(object_yaw if object_yaw is not None else 0.0)
        candidate.source = source
        return candidate

    @staticmethod
    def _offset_pose(
        pose: PoseStamped, approach: Vector3, distance: float
    ) -> PoseStamped:
        output = YoloDepthDetector._copy_pose_stamped(pose)
        output.pose.position.x += approach.x * distance
        output.pose.position.y += approach.y * distance
        output.pose.position.z += approach.z * distance
        return output

    @staticmethod
    def _copy_pose_stamped(pose: PoseStamped) -> PoseStamped:
        copied = PoseStamped()
        copied.header = pose.header
        copied.pose.position.x = pose.pose.position.x
        copied.pose.position.y = pose.pose.position.y
        copied.pose.position.z = pose.pose.position.z
        copied.pose.orientation.x = pose.pose.orientation.x
        copied.pose.orientation.y = pose.pose.orientation.y
        copied.pose.orientation.z = pose.pose.orientation.z
        copied.pose.orientation.w = pose.pose.orientation.w
        return copied

    @staticmethod
    def _label_grasp_weight(label: str, grasp_type: str) -> float:
        normalized = canonical_label(label).casefold().replace("_", " ")
        if normalized in {"cup", "bottles", "bottle", "water bottle", "drinks", "mug", "can"}:
            return 1.0 if grasp_type in {"front", "side"} else 0.88
        if normalized in {
            "remote",
            "remote_control",
            "remote control",
            "cell_phone",
            "cell phone",
            "phone",
            "mobile phone",
            "tissue",
            "book",
            "comb",
            "orange",
            "oranges",
        }:
            return 1.0 if grasp_type == "top_down" else 0.80
        return 0.95 if grasp_type == "top_down" else 0.85

    def _masks_from_result(
        self, result, image_shape: tuple[int, int]
    ) -> Optional[list[np.ndarray]]:
        if self.detection_mode == "detect":
            return None
        result_masks = getattr(result, "masks", None)
        if result_masks is None or result_masks.data is None:
            if self.detection_mode == "segment":
                self.get_logger().warn(
                    "detection_mode:=segment was requested, but this YOLO result "
                    "has no masks. Use a segmentation model such as yolo11n-seg.pt "
                    "or switch to detection_mode:=auto/detect.",
                    throttle_duration_sec=3.0,
                )
            return None

        raw_masks = result_masks.data.cpu().numpy()
        target_height, target_width = image_shape
        masks = []
        for raw_mask in raw_masks:
            mask = raw_mask > 0.5
            if mask.shape[:2] != (target_height, target_width):
                import cv2

                mask = cv2.resize(
                    mask.astype(np.uint8),
                    (target_width, target_height),
                    interpolation=cv2.INTER_NEAREST,
                ).astype(bool)
            masks.append(mask)
        return masks

    def _draw_mask_overlay(
        self, image: np.ndarray, mask: np.ndarray, color: tuple[int, int, int]
    ) -> None:
        if mask.shape[:2] != image.shape[:2]:
            return
        alpha = max(0.0, min(1.0, self.mask_overlay_alpha))
        if alpha <= 0.0:
            return
        color_array = np.array(color, dtype=np.float32)
        image[mask] = (
            image[mask].astype(np.float32) * (1.0 - alpha) + color_array * alpha
        ).astype(np.uint8)

    @staticmethod
    def _image_to_rgb(image: Image) -> np.ndarray:
        channels_by_encoding = {
            "bgr8": 3,
            "rgb8": 3,
            "bgra8": 4,
            "rgba8": 4,
            "mono8": 1,
        }
        if image.encoding not in channels_by_encoding:
            raise ValueError(f"Unsupported color image encoding: {image.encoding}")
        channels = channels_by_encoding[image.encoding]
        array = np.frombuffer(image.data, dtype=np.uint8)
        if channels == 1:
            row_width = image.step // channels
            array = array.reshape((image.height, row_width))[:, : image.width]
            return np.stack([array, array, array], axis=-1).copy()
        row_width = image.step // channels
        array = array.reshape((image.height, row_width, channels))[:, : image.width, :]
        if image.encoding == "rgb8":
            return array.copy()
        if image.encoding == "rgba8":
            return array[:, :, :3].copy()
        if image.encoding == "bgra8":
            return array[:, :, [2, 1, 0]].copy()
        if image.encoding == "bgr8":
            return array[:, :, ::-1].copy()
        return array.copy()

    @staticmethod
    def _depth_to_meters(image: Image) -> np.ndarray:
        if image.encoding == "16UC1":
            dtype = np.uint16
            scale = 0.001
        elif image.encoding == "32FC1":
            dtype = np.float32
            scale = 1.0
        else:
            raise ValueError(f"Unsupported depth image encoding: {image.encoding}")
        item_size = np.dtype(dtype).itemsize
        row_width = image.step // item_size
        array = np.frombuffer(image.data, dtype=dtype).reshape((image.height, row_width))[:, : image.width]
        return array.astype(np.float32, copy=False) * scale

    def _make_marker(self, detection: DetectedObject, marker_id: int, stamp) -> Marker:
        marker = Marker()
        marker.header.frame_id = detection.pose.header.frame_id
        marker.header.stamp = stamp
        marker.ns = "recognized_objects"
        marker.id = marker_id
        marker.type = Marker.SPHERE
        marker.action = Marker.ADD
        marker.pose = detection.pose.pose
        marker.scale.x = 0.055
        marker.scale.y = 0.055
        marker.scale.z = 0.055
        marker.color.r = 0.92
        marker.color.g = 0.28
        marker.color.b = 0.08
        marker.color.a = 0.85
        marker.lifetime.sec = 1
        marker.text = f"{detection.label} {detection.score:.2f}"
        return marker

    def _make_grasp_marker(
        self, candidate: GraspCandidate, marker_id: int, stamp
    ) -> Marker:
        marker = Marker()
        marker.header.frame_id = candidate.grasp_pose.header.frame_id
        marker.header.stamp = stamp
        marker.ns = "grasp_candidates"
        marker.id = marker_id
        marker.type = Marker.ARROW
        marker.action = Marker.ADD
        marker.pose = candidate.grasp_pose.pose
        marker.scale.x = 0.090
        marker.scale.y = 0.018
        marker.scale.z = 0.018
        if candidate.grasp_type == "top_down":
            marker.color.r = 0.10
            marker.color.g = 0.55
            marker.color.b = 1.00
        elif candidate.grasp_type == "front":
            marker.color.r = 0.95
            marker.color.g = 0.45
            marker.color.b = 0.10
        else:
            marker.color.r = 0.65
            marker.color.g = 0.20
            marker.color.b = 0.95
        marker.color.a = max(0.25, min(0.95, float(candidate.quality)))
        marker.lifetime.sec = 1
        marker.text = (
            f"{candidate.label} {candidate.grasp_type} "
            f"{candidate.quality:.2f} {candidate.source}"
        )
        return marker

    def _delete_marker(self, marker_id: int, stamp) -> Marker:
        marker = Marker()
        marker.header.frame_id = self.target_frame
        marker.header.stamp = stamp
        marker.ns = "recognized_objects"
        marker.id = marker_id
        marker.action = Marker.DELETE
        return marker

    def _delete_grasp_marker(self, marker_id: int, stamp) -> Marker:
        marker = Marker()
        marker.header.frame_id = self.target_frame
        marker.header.stamp = stamp
        marker.ns = "grasp_candidates"
        marker.id = marker_id
        marker.action = Marker.DELETE
        return marker


def main(args: Optional[list[str]] = None) -> int:
    rclpy.init(args=args)
    node = YoloDepthDetector()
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
