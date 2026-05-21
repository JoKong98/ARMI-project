from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.substitutions import LaunchConfiguration


def _ros_param(name: str):
    return ["-p", [name, ":=", LaunchConfiguration(name)]]


def generate_launch_description():
    venv_python_arg = DeclareLaunchArgument(
        "venv_python",
        default_value="/home/ascroid/robot_ws/.venv_yolo/bin/python",
        description="Python interpreter with torch and ultralytics installed.",
    )
    model_path_arg = DeclareLaunchArgument(
        "model_path",
        default_value="/home/ascroid/robot_ws/models/yolo11n.pt",
        description="Ultralytics YOLO model path or model name.",
    )
    color_topic_arg = DeclareLaunchArgument(
        "color_topic",
        default_value="/camera/camera/color/image_raw",
        description="Color image topic aligned with the depth image.",
    )
    depth_topic_arg = DeclareLaunchArgument(
        "depth_topic",
        default_value="/camera/camera/aligned_depth_to_color/image_raw",
        description="Depth image topic aligned to the color camera.",
    )
    camera_info_topic_arg = DeclareLaunchArgument(
        "camera_info_topic",
        default_value="/camera/camera/color/camera_info",
        description="Color camera info topic.",
    )
    output_topic_arg = DeclareLaunchArgument(
        "output_topic",
        default_value="/recognized_objects",
        description="DetectedObjectArray output topic.",
    )
    marker_topic_arg = DeclareLaunchArgument(
        "marker_topic",
        default_value="/recognized_object_markers",
        description="Visualization marker output topic for detected objects.",
    )
    grasp_candidate_topic_arg = DeclareLaunchArgument(
        "grasp_candidate_topic",
        default_value="/grasp_candidates",
        description="GraspCandidateArray output topic generated from YOLO/depth objects.",
    )
    grasp_marker_topic_arg = DeclareLaunchArgument(
        "grasp_marker_topic",
        default_value="/grasp_candidate_markers",
        description="Visualization marker output topic for candidate grasp poses.",
    )
    annotated_image_topic_arg = DeclareLaunchArgument(
        "annotated_image_topic",
        default_value="/recognized_objects/annotated_image",
        description="Annotated RGB image topic with YOLO boxes and depth.",
    )
    target_frame_arg = DeclareLaunchArgument(
        "target_frame",
        default_value="base_link",
        description="Frame for published object poses.",
    )
    device_arg = DeclareLaunchArgument(
        "device",
        default_value="cuda:0",
        description="Ultralytics device, for example cuda:0 or cpu.",
    )
    detection_mode_arg = DeclareLaunchArgument(
        "detection_mode",
        default_value="auto",
        description=(
            "YOLO depth mode: auto uses masks when available, segment requires/prefer "
            "segmentation masks, detect forces bbox-only depth."
        ),
    )
    confidence_threshold_arg = DeclareLaunchArgument(
        "confidence_threshold",
        default_value="0.40",
        description="YOLO confidence threshold.",
    )
    image_size_arg = DeclareLaunchArgument(
        "image_size",
        default_value="640",
        description="YOLO inference image size.",
    )
    publish_rate_hz_arg = DeclareLaunchArgument(
        "publish_rate_hz",
        default_value="5.0",
        description="Maximum inference publish rate.",
    )
    detection_enabled_arg = DeclareLaunchArgument(
        "detection_enabled",
        default_value="false",
        description="Start YOLO inference enabled. Task manager can enable it on demand.",
    )
    enable_service_name_arg = DeclareLaunchArgument(
        "enable_service_name",
        default_value="/yolo_detection/set_enabled",
        description="std_srvs/SetBool service used to enable or disable YOLO inference.",
    )
    publish_annotated_image_arg = DeclareLaunchArgument(
        "publish_annotated_image",
        default_value="true",
        description="Publish an annotated RGB image stream for debugging.",
    )
    target_labels_arg = DeclareLaunchArgument(
        "target_labels",
        default_value="all",
        description="Comma-separated labels to publish, or all for no label filter.",
    )
    depth_roi_scale_arg = DeclareLaunchArgument(
        "depth_roi_scale",
        default_value="0.35",
        description="Central fraction of each YOLO box used for median depth lookup.",
    )
    mask_min_pixels_arg = DeclareLaunchArgument(
        "mask_min_pixels",
        default_value="25",
        description="Minimum valid depth pixels inside a segmentation mask.",
    )
    mask_erode_pixels_arg = DeclareLaunchArgument(
        "mask_erode_pixels",
        default_value="2",
        description="Mask erosion radius in pixels before depth lookup.",
    )
    mask_fallback_to_box_arg = DeclareLaunchArgument(
        "mask_fallback_to_box",
        default_value="true",
        description="Fall back to bbox depth when mask depth is invalid.",
    )
    mask_overlay_alpha_arg = DeclareLaunchArgument(
        "mask_overlay_alpha",
        default_value="0.35",
        description="Alpha for segmentation mask overlay on the annotated image.",
    )
    object_size_use_depth_points_arg = DeclareLaunchArgument(
        "object_size_use_depth_points",
        default_value="true",
        description="Estimate object_size from mask/bbox depth points instead of only YOLO bbox pixels.",
    )
    object_size_min_points_arg = DeclareLaunchArgument(
        "object_size_min_points",
        default_value="40",
        description="Minimum valid depth points required for depth-point object size estimation.",
    )
    object_size_max_points_arg = DeclareLaunchArgument(
        "object_size_max_points",
        default_value="2500",
        description="Maximum valid depth points sampled for object size estimation.",
    )
    object_size_depth_tolerance_arg = DeclareLaunchArgument(
        "object_size_depth_tolerance",
        default_value="0.12",
        description="Depth window around the median object depth used for size estimation.",
    )
    object_yaw_min_aspect_ratio_arg = DeclareLaunchArgument(
        "object_yaw_min_aspect_ratio",
        default_value="1.20",
        description="Minimum xy PCA aspect ratio before publishing object yaw.",
    )
    min_object_height_arg = DeclareLaunchArgument(
        "min_object_height",
        default_value="0.010",
        description="Minimum reported object_size.z for collision geometry.",
    )
    max_object_height_arg = DeclareLaunchArgument(
        "max_object_height",
        default_value="0.250",
        description="Maximum reported object_size.z for collision geometry.",
    )
    publish_grasp_candidates_arg = DeclareLaunchArgument(
        "publish_grasp_candidates",
        default_value="true",
        description="Publish rule-based grasp candidates from each detected object.",
    )
    max_grasp_candidates_per_object_arg = DeclareLaunchArgument(
        "max_grasp_candidates_per_object",
        default_value="3",
        description="Maximum grasp candidates to publish per detected object.",
    )
    pre_grasp_distance_arg = DeclareLaunchArgument(
        "pre_grasp_distance",
        default_value="0.10",
        description="Distance from grasp pose to pre-grasp pose along the approach vector.",
    )
    top_down_height_offset_arg = DeclareLaunchArgument(
        "top_down_height_offset",
        default_value="0.08",
        description="Z offset above the detected object center for top-down grasp candidates.",
    )
    side_grasp_offset_arg = DeclareLaunchArgument(
        "side_grasp_offset",
        default_value="0.12",
        description="XY offset from object center for side/front grasp candidates.",
    )
    side_grasp_height_bias_arg = DeclareLaunchArgument(
        "side_grasp_height_bias",
        default_value="0.03",
        description="Additional z offset for side/front grasp candidates.",
    )
    min_side_grasp_height_arg = DeclareLaunchArgument(
        "min_side_grasp_height",
        default_value="0.035",
        description="Minimum estimated object height used when grasp candidates report object_size.",
    )
    min_depth_m_arg = DeclareLaunchArgument(
        "min_depth_m",
        default_value="0.05",
        description="Minimum valid object depth in meters.",
    )
    max_depth_m_arg = DeclareLaunchArgument(
        "max_depth_m",
        default_value="3.00",
        description="Maximum valid object depth in meters.",
    )

    process = ExecuteProcess(
        cmd=[
            LaunchConfiguration("venv_python"),
            "-m",
            "parametric_arm_control.yolo_depth_detector",
            "--ros-args",
            *_ros_param("model_path"),
            *_ros_param("color_topic"),
            *_ros_param("depth_topic"),
            *_ros_param("camera_info_topic"),
            *_ros_param("output_topic"),
            *_ros_param("marker_topic"),
            *_ros_param("grasp_candidate_topic"),
            *_ros_param("grasp_marker_topic"),
            *_ros_param("annotated_image_topic"),
            *_ros_param("target_frame"),
            *_ros_param("device"),
            *_ros_param("detection_mode"),
            *_ros_param("confidence_threshold"),
            *_ros_param("image_size"),
            *_ros_param("publish_rate_hz"),
            *_ros_param("detection_enabled"),
            *_ros_param("enable_service_name"),
            *_ros_param("publish_annotated_image"),
            *_ros_param("target_labels"),
            *_ros_param("depth_roi_scale"),
            *_ros_param("mask_min_pixels"),
            *_ros_param("mask_erode_pixels"),
            *_ros_param("mask_fallback_to_box"),
            *_ros_param("mask_overlay_alpha"),
            *_ros_param("object_size_use_depth_points"),
            *_ros_param("object_size_min_points"),
            *_ros_param("object_size_max_points"),
            *_ros_param("object_size_depth_tolerance"),
            *_ros_param("object_yaw_min_aspect_ratio"),
            *_ros_param("min_object_height"),
            *_ros_param("max_object_height"),
            *_ros_param("publish_grasp_candidates"),
            *_ros_param("max_grasp_candidates_per_object"),
            *_ros_param("pre_grasp_distance"),
            *_ros_param("top_down_height_offset"),
            *_ros_param("side_grasp_offset"),
            *_ros_param("side_grasp_height_bias"),
            *_ros_param("min_side_grasp_height"),
            *_ros_param("min_depth_m"),
            *_ros_param("max_depth_m"),
        ],
        output="screen",
    )

    return LaunchDescription(
        [
            venv_python_arg,
            model_path_arg,
            color_topic_arg,
            depth_topic_arg,
            camera_info_topic_arg,
            output_topic_arg,
            marker_topic_arg,
            grasp_candidate_topic_arg,
            grasp_marker_topic_arg,
            annotated_image_topic_arg,
            target_frame_arg,
            device_arg,
            detection_mode_arg,
            confidence_threshold_arg,
            image_size_arg,
            publish_rate_hz_arg,
            detection_enabled_arg,
            enable_service_name_arg,
            publish_annotated_image_arg,
            target_labels_arg,
            depth_roi_scale_arg,
            mask_min_pixels_arg,
            mask_erode_pixels_arg,
            mask_fallback_to_box_arg,
            mask_overlay_alpha_arg,
            object_size_use_depth_points_arg,
            object_size_min_points_arg,
            object_size_max_points_arg,
            object_size_depth_tolerance_arg,
            object_yaw_min_aspect_ratio_arg,
            min_object_height_arg,
            max_object_height_arg,
            publish_grasp_candidates_arg,
            max_grasp_candidates_per_object_arg,
            pre_grasp_distance_arg,
            top_down_height_offset_arg,
            side_grasp_offset_arg,
            side_grasp_height_bias_arg,
            min_side_grasp_height_arg,
            min_depth_m_arg,
            max_depth_m_arg,
            process,
        ]
    )
