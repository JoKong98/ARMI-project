import os

from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, LogInfo, OpaqueFunction
from launch.actions import ExecuteProcess
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def optional_realsense_launch(context, *args, **kwargs):
    use_realsense = LaunchConfiguration("use_realsense").perform(context)
    if use_realsense.lower() not in ("1", "true", "yes", "on"):
        return []

    try:
        realsense_share = get_package_share_directory("realsense2_camera")
    except PackageNotFoundError:
        return [
            LogInfo(
                msg=(
                    "use_realsense:=true was requested, but package "
                    "'realsense2_camera' is not installed."
                )
            )
        ]

    return [
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(realsense_share, "launch", "rs_launch.py")
            ),
            launch_arguments={
                "camera_name": "camera",
                "camera_namespace": "camera",
                "base_frame_id": "link",
                "enable_color": "true",
                "enable_depth": "true",
                "align_depth.enable": "true",
                "pointcloud.enable": LaunchConfiguration("realsense_pointcloud"),
                "pointcloud.ordered_pc": LaunchConfiguration("realsense_ordered_pointcloud"),
                "rgb_camera.color_profile": LaunchConfiguration("realsense_color_profile"),
                "depth_module.depth_profile": LaunchConfiguration("realsense_depth_profile"),
                "initial_reset": LaunchConfiguration("realsense_initial_reset"),
                "log_level": LaunchConfiguration("realsense_log_level"),
            }.items(),
        )
    ]


def generate_launch_description():
    package_share = get_package_share_directory("parametric_arm_control")
    yolo_launch = os.path.join(package_share, "launch", "yolo_depth_detector.launch.py")
    bridge_launch = os.path.join(package_share, "launch", "detected_object_pick_server.launch.py")
    task_manager_launch = os.path.join(package_share, "launch", "task_manager.launch.py")
    grpc_spring_bridge_launch = os.path.join(package_share, "launch", "grpc_spring_bridge.launch.py")
    monitor_launch = os.path.join(package_share, "launch", "recognized_object_tf_monitor.launch.py")
    obstacle_monitor_launch = os.path.join(package_share, "launch", "obstacle_monitor.launch.py")

    model_path_arg = DeclareLaunchArgument(
        "model_path",
        default_value="/home/ascroid/robot_ws/models/yolo11n.pt",
        description="Ultralytics YOLO model path or model name.",
    )
    target_labels_arg = DeclareLaunchArgument(
        "target_labels",
        default_value="all",
        description="Comma-separated labels to publish, or all for no label filter.",
    )
    device_arg = DeclareLaunchArgument(
        "device",
        default_value="cuda:0",
        description="Ultralytics device, for example cuda:0 or cpu.",
    )
    detection_mode_arg = DeclareLaunchArgument(
        "detection_mode",
        default_value="auto",
        description="YOLO depth mode: auto, segment, or detect.",
    )
    detection_topic_arg = DeclareLaunchArgument(
        "detection_topic",
        default_value="/recognized_objects",
        description="DetectedObjectArray topic shared by YOLO and the pick bridge.",
    )
    target_frame_arg = DeclareLaunchArgument(
        "target_frame",
        default_value="base_link",
        description="Frame for published object poses. Use camera_color_optical_frame for camera-only tests.",
    )
    annotated_image_topic_arg = DeclareLaunchArgument(
        "annotated_image_topic",
        default_value="/recognized_objects/annotated_image",
        description="Annotated RGB image topic with YOLO boxes and depth.",
    )
    grasp_candidate_topic_arg = DeclareLaunchArgument(
        "grasp_candidate_topic",
        default_value="/grasp_candidates",
        description="Grasp candidates generated from detected objects.",
    )
    publish_grasp_candidates_arg = DeclareLaunchArgument(
        "publish_grasp_candidates",
        default_value="true",
        description="Publish rule-based grasp candidates from YOLO/depth results.",
    )
    grasp_mode_arg = DeclareLaunchArgument(
        "grasp_mode",
        default_value="front",
        description="Preferred grasp mode for pick attempts: front, top_down, or custom.",
    )
    use_exact_grasp_pose_arg = DeclareLaunchArgument(
        "use_exact_grasp_pose",
        default_value="true",
        description="Forward the selected grasp candidate pose to MTC pick/place.",
    )
    enable_active_perception_arg = DeclareLaunchArgument(
        "enable_active_perception",
        default_value="true",
        description="Move through named view poses and select the best detection before picking.",
    )
    active_view_pose_names_arg = DeclareLaunchArgument(
        "active_view_pose_names",
        default_value="front,top,left-to-right,right-to-left",
        description="Comma-separated named poses to use for active perception.",
    )
    active_view_pose_duration_arg = DeclareLaunchArgument(
        "active_view_pose_duration",
        default_value="8.0",
        description="Seconds to wait for each named view pose motion.",
    )
    active_view_detection_timeout_arg = DeclareLaunchArgument(
        "active_view_detection_timeout",
        default_value="3.0",
        description="Seconds to observe detections from each active perception view.",
    )
    active_view_fail_on_motion_error_arg = DeclareLaunchArgument(
        "active_view_fail_on_motion_error",
        default_value="false",
        description="Abort active perception if a named view pose cannot be reached.",
    )
    active_view_rotate_on_retry_arg = DeclareLaunchArgument(
        "active_view_rotate_on_retry",
        default_value="false",
        description="Start active perception from the next named view pose on each task retry.",
    )
    return_object_view_pose_name_arg = DeclareLaunchArgument(
        "return_object_view_pose_name",
        default_value="return_object_view",
        description="Named pose to observe from first during RETURN_OBJECT_TO_ORIGIN tasks.",
    )
    retry_on_perception_errors_arg = DeclareLaunchArgument(
        "retry_on_perception_errors",
        default_value="false",
        description="Retry the whole task loop after perception failures when the request allows retries.",
    )
    enable_grasp_fallback_arg = DeclareLaunchArgument(
        "enable_grasp_fallback",
        default_value="true",
        description="Try alternate grasp modes when the first MTC pick/place plan fails.",
    )
    fallback_grasp_modes_arg = DeclareLaunchArgument(
        "fallback_grasp_modes",
        default_value="top_down",
        description="Comma-separated fallback grasp modes after the requested mode.",
    )
    fallback_to_sampled_grasps_arg = DeclareLaunchArgument(
        "fallback_to_sampled_grasps",
        default_value="true",
        description="Try sampled MTC grasps if exact YOLO grasp poses fail.",
    )
    max_grasp_attempts_arg = DeclareLaunchArgument(
        "max_grasp_attempts",
        default_value="3",
        description="Maximum grasp planning attempts per detected object request.",
    )
    angle_delta_arg = DeclareLaunchArgument(
        "angle_delta",
        default_value="6.283185",
        description="Yaw sampling step forwarded to MTC sampled grasps, in radians.",
    )
    min_detection_hits_arg = DeclareLaunchArgument(
        "min_detection_hits",
        default_value="1",
        description="Minimum matching detection frames before the pick bridge selects a target.",
    )
    detection_settle_time_arg = DeclareLaunchArgument(
        "detection_settle_time",
        default_value="0.8",
        description="Minimum seconds to observe detections before early pick target selection.",
    )
    label_grasp_preferences_arg = DeclareLaunchArgument(
        "label_grasp_preferences",
        default_value=(
            "cell_phone|cell phone|phone|mobile phone|remote_control|remote|"
            "remote control|tissue|comb|book|orange|oranges:top_down,front,side;"
            "cup|bottles|bottle|water bottle|drinks|mug|can:front,side,top_down"
        ),
        description=(
            "Semicolon-separated label grasp preference rules. "
            "Example: cell_phone|comb:top_down,front;cup|bottles:front,side,top_down"
        ),
    )
    grasp_dataset_log_enabled_arg = DeclareLaunchArgument(
        "grasp_dataset_log_enabled",
        default_value="true",
        description="Write grasp attempt JSONL samples for later real-world labeling.",
    )
    grasp_dataset_dir_arg = DeclareLaunchArgument(
        "grasp_dataset_dir",
        default_value="/home/ascroid/robot_ws/task_logs/grasp_dataset",
        description="Directory where grasp learning samples are stored.",
    )
    object_memory_path_arg = DeclareLaunchArgument(
        "object_memory_path",
        default_value="/home/ascroid/robot_ws/task_logs/object_memory.json",
        description="JSON file used to remember object origin poses for RETURN_OBJECT_TO_ORIGIN.",
    )
    confidence_threshold_arg = DeclareLaunchArgument(
        "confidence_threshold",
        default_value="0.40",
        description="YOLO confidence threshold.",
    )
    publish_rate_hz_arg = DeclareLaunchArgument(
        "publish_rate_hz",
        default_value="5.0",
        description="Maximum YOLO inference publish rate.",
    )
    yolo_detection_enabled_arg = DeclareLaunchArgument(
        "yolo_detection_enabled",
        default_value="false",
        description="Start YOLO inference enabled before a task requests detection.",
    )
    manage_yolo_detection_arg = DeclareLaunchArgument(
        "manage_yolo_detection",
        default_value="true",
        description="Enable YOLO only while the task manager is actively detecting.",
    )
    yolo_detection_enable_service_arg = DeclareLaunchArgument(
        "yolo_detection_enable_service",
        default_value="/yolo_detection/set_enabled",
        description="std_srvs/SetBool service used to enable or disable YOLO inference.",
    )
    manage_yolo_target_labels_arg = DeclareLaunchArgument(
        "manage_yolo_target_labels",
        default_value="true",
        description="Update YOLO target_labels from each gRPC target_item before detecting.",
    )
    yolo_target_parameter_service_arg = DeclareLaunchArgument(
        "yolo_target_parameter_service",
        default_value="/yolo_depth_detector/set_parameters",
        description="rcl_interfaces/SetParameters service for YOLO target_labels.",
    )
    max_depth_m_arg = DeclareLaunchArgument(
        "max_depth_m",
        default_value="3.00",
        description="Maximum valid object depth in meters.",
    )
    object_size_use_depth_points_arg = DeclareLaunchArgument(
        "object_size_use_depth_points",
        default_value="true",
        description="Estimate YOLO object_size from segmentation/depth points.",
    )
    object_size_depth_tolerance_arg = DeclareLaunchArgument(
        "object_size_depth_tolerance",
        default_value="0.12",
        description="Depth window around median object depth for object_size estimation.",
    )
    object_yaw_min_aspect_ratio_arg = DeclareLaunchArgument(
        "object_yaw_min_aspect_ratio",
        default_value="1.20",
        description="Minimum xy PCA aspect ratio before using object yaw.",
    )
    min_object_height_arg = DeclareLaunchArgument(
        "min_object_height",
        default_value="0.010",
        description="Minimum reported object height for collision geometry.",
    )
    use_realsense_arg = DeclareLaunchArgument(
        "use_realsense",
        default_value="false",
        description="Start the RealSense camera wrapper in this launch.",
    )
    realsense_color_profile_arg = DeclareLaunchArgument(
        "realsense_color_profile",
        default_value="640,480,30",
        description="RealSense color stream profile.",
    )
    realsense_depth_profile_arg = DeclareLaunchArgument(
        "realsense_depth_profile",
        default_value="640,480,30",
        description="RealSense depth stream profile.",
    )
    realsense_initial_reset_arg = DeclareLaunchArgument(
        "realsense_initial_reset",
        default_value="true",
        description="Reset RealSense before opening streams.",
    )
    realsense_pointcloud_arg = DeclareLaunchArgument(
        "realsense_pointcloud",
        default_value="true",
        description="Enable RealSense point cloud for MoveIt obstacle updates.",
    )
    realsense_ordered_pointcloud_arg = DeclareLaunchArgument(
        "realsense_ordered_pointcloud",
        default_value="false",
        description="Publish an ordered RealSense point cloud.",
    )
    realsense_log_level_arg = DeclareLaunchArgument(
        "realsense_log_level",
        default_value="info",
        description="RealSense ROS wrapper log level.",
    )
    realsense_apply_white_balance_arg = DeclareLaunchArgument(
        "realsense_apply_white_balance",
        default_value="false",
        description="Apply fixed RealSense RGB white balance after the camera node starts.",
    )
    realsense_camera_node_name_arg = DeclareLaunchArgument(
        "realsense_camera_node_name",
        default_value="/camera/camera",
        description="RealSense node name whose parameter service receives camera options.",
    )
    realsense_enable_auto_white_balance_arg = DeclareLaunchArgument(
        "realsense_enable_auto_white_balance",
        default_value="false",
        description="Set RealSense rgb_camera.enable_auto_white_balance.",
    )
    realsense_white_balance_arg = DeclareLaunchArgument(
        "realsense_white_balance",
        default_value="4600",
        description="Fixed RealSense rgb_camera.white_balance value in Kelvin-like raw units.",
    )
    realsense_option_timeout_sec_arg = DeclareLaunchArgument(
        "realsense_option_timeout_sec",
        default_value="20.0",
        description="Seconds to wait for RealSense parameter service before giving up.",
    )
    use_image_viewer_arg = DeclareLaunchArgument(
        "use_image_viewer",
        default_value="false",
        description="Open rqt_image_view for the annotated YOLO stream.",
    )
    use_tf_monitor_arg = DeclareLaunchArgument(
        "use_tf_monitor",
        default_value="true",
        description="Print recognized object poses in target_frame while testing.",
    )
    use_pipeline_obstacle_monitor_arg = DeclareLaunchArgument(
        "use_pipeline_obstacle_monitor",
        default_value="false",
        description="Publish simple point-cloud obstacle status and RViz markers.",
    )
    use_task_manager_arg = DeclareLaunchArgument(
        "use_task_manager",
        default_value="true",
        description="Start the high-level Control Task Manager.",
    )
    use_grpc_spring_bridge_arg = DeclareLaunchArgument(
        "use_grpc_spring_bridge",
        default_value="true",
        description="Start the outbound Spring gRPC bridge for /control_task.",
    )
    spring_grpc_host_arg = DeclareLaunchArgument(
        "spring_grpc_host",
        default_value="k14a208.p.ssafy.io:443",
        description="Spring Gateway gRPC host:port.",
    )
    use_secure_channel_arg = DeclareLaunchArgument(
        "use_secure_channel",
        default_value="true",
        description="Use TLS for the outbound Spring gRPC bridge.",
    )
    robot_id_arg = DeclareLaunchArgument(
        "robot_id",
        default_value="ROB-001",
        description="Control PC robot id registered to Spring.",
    )
    idle_heartbeat_interval_sec_arg = DeclareLaunchArgument(
        "idle_heartbeat_interval_sec",
        default_value="0.1",
        description="How often the Spring bridge repeats the latest task/IDLE status.",
    )
    idle_after_terminal_delay_sec_arg = DeclareLaunchArgument(
        "idle_after_terminal_delay_sec",
        default_value="5.0",
        description="Delay before IDLE can be sent after a terminal task event.",
    )
    spring_event_log_path_arg = DeclareLaunchArgument(
        "spring_event_log_path",
        default_value="/home/ascroid/robot_ws/task_logs/spring_bridge_events.jsonl",
        description="JSONL log path for Spring bridge queued/dequeued task events.",
    )
    obstacle_point_cloud_topic_arg = DeclareLaunchArgument(
        "obstacle_point_cloud_topic",
        default_value="/camera/camera/depth/color/points",
        description="PointCloud2 topic for obstacle monitoring.",
    )
    obstacle_target_frame_arg = DeclareLaunchArgument(
        "obstacle_target_frame",
        default_value="base_link",
        description="Target frame for obstacle monitoring. Use camera_color_optical_frame for camera-only tests.",
    )
    obstacle_roi_x_min_arg = DeclareLaunchArgument("obstacle_roi_x_min", default_value="-0.10")
    obstacle_roi_x_max_arg = DeclareLaunchArgument("obstacle_roi_x_max", default_value="0.65")
    obstacle_roi_y_min_arg = DeclareLaunchArgument("obstacle_roi_y_min", default_value="-0.55")
    obstacle_roi_y_max_arg = DeclareLaunchArgument("obstacle_roi_y_max", default_value="0.55")
    obstacle_roi_z_min_arg = DeclareLaunchArgument("obstacle_roi_z_min", default_value="0.015")
    obstacle_roi_z_max_arg = DeclareLaunchArgument("obstacle_roi_z_max", default_value="0.65")
    obstacle_max_xy_radius_arg = DeclareLaunchArgument(
        "obstacle_max_xy_radius",
        default_value="0.65",
        description="Maximum horizontal obstacle distance from obstacle_target_frame.",
    )
    obstacle_max_3d_radius_arg = DeclareLaunchArgument(
        "obstacle_max_3d_radius",
        default_value="0.75",
        description="Maximum 3D obstacle distance from obstacle_target_frame.",
    )
    local_obstacle_snapshot_enabled_arg = DeclareLaunchArgument(
        "local_obstacle_snapshot_enabled",
        default_value="false",
        description="Capture local point-cloud collision boxes before pick planning.",
    )
    local_obstacle_snapshot_service_arg = DeclareLaunchArgument(
        "local_obstacle_snapshot_service",
        default_value="/snapshot_local_obstacles",
        description="Trigger service that applies the local obstacle snapshot.",
    )
    local_obstacle_clear_service_arg = DeclareLaunchArgument(
        "local_obstacle_clear_service",
        default_value="/clear_local_obstacles",
        description="Trigger service that removes the local obstacle snapshot.",
    )
    local_obstacle_snapshot_timeout_sec_arg = DeclareLaunchArgument(
        "local_obstacle_snapshot_timeout_sec",
        default_value="1.5",
        description="Seconds to wait for local obstacle snapshot capture.",
    )
    local_obstacle_clear_after_task_arg = DeclareLaunchArgument(
        "local_obstacle_clear_after_task",
        default_value="true",
        description="Clear local obstacle boxes after the pick task.",
    )
    local_obstacle_fail_on_error_arg = DeclareLaunchArgument(
        "local_obstacle_fail_on_error",
        default_value="false",
        description="Fail the task if local obstacle capture fails.",
    )

    yolo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(yolo_launch),
        launch_arguments={
            "model_path": LaunchConfiguration("model_path"),
            "target_labels": LaunchConfiguration("target_labels"),
            "device": LaunchConfiguration("device"),
            "detection_mode": LaunchConfiguration("detection_mode"),
            "output_topic": LaunchConfiguration("detection_topic"),
            "target_frame": LaunchConfiguration("target_frame"),
            "annotated_image_topic": LaunchConfiguration("annotated_image_topic"),
            "grasp_candidate_topic": LaunchConfiguration("grasp_candidate_topic"),
            "publish_grasp_candidates": LaunchConfiguration("publish_grasp_candidates"),
            "confidence_threshold": LaunchConfiguration("confidence_threshold"),
            "publish_rate_hz": LaunchConfiguration("publish_rate_hz"),
            "detection_enabled": LaunchConfiguration("yolo_detection_enabled"),
            "enable_service_name": LaunchConfiguration("yolo_detection_enable_service"),
            "max_depth_m": LaunchConfiguration("max_depth_m"),
            "object_size_use_depth_points": LaunchConfiguration("object_size_use_depth_points"),
            "object_size_depth_tolerance": LaunchConfiguration("object_size_depth_tolerance"),
            "object_yaw_min_aspect_ratio": LaunchConfiguration("object_yaw_min_aspect_ratio"),
            "min_object_height": LaunchConfiguration("min_object_height"),
        }.items(),
    )
    bridge = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(bridge_launch),
        launch_arguments={
            "detection_topic": LaunchConfiguration("detection_topic"),
            "pick_service_name": "/pick_detected_object",
            "grasp_candidate_topic": LaunchConfiguration("grasp_candidate_topic"),
            "use_grasp_candidates": LaunchConfiguration("publish_grasp_candidates"),
            "use_exact_grasp_pose": LaunchConfiguration("use_exact_grasp_pose"),
            "enable_active_perception": LaunchConfiguration("enable_active_perception"),
            "active_view_pose_names": LaunchConfiguration("active_view_pose_names"),
            "active_view_pose_duration": LaunchConfiguration("active_view_pose_duration"),
            "active_view_detection_timeout": LaunchConfiguration("active_view_detection_timeout"),
            "active_view_fail_on_motion_error": LaunchConfiguration("active_view_fail_on_motion_error"),
            "enable_grasp_fallback": LaunchConfiguration("enable_grasp_fallback"),
            "fallback_grasp_modes": LaunchConfiguration("fallback_grasp_modes"),
            "fallback_to_sampled_grasps": LaunchConfiguration("fallback_to_sampled_grasps"),
            "max_grasp_attempts": LaunchConfiguration("max_grasp_attempts"),
            "angle_delta": LaunchConfiguration("angle_delta"),
            "min_detection_hits": LaunchConfiguration("min_detection_hits"),
            "detection_settle_time": LaunchConfiguration("detection_settle_time"),
            "label_grasp_preferences": LaunchConfiguration("label_grasp_preferences"),
            "grasp_dataset_log_enabled": LaunchConfiguration("grasp_dataset_log_enabled"),
            "grasp_dataset_dir": LaunchConfiguration("grasp_dataset_dir"),
            "local_obstacle_snapshot_enabled": LaunchConfiguration(
                "local_obstacle_snapshot_enabled"
            ),
            "local_obstacle_snapshot_service": LaunchConfiguration(
                "local_obstacle_snapshot_service"
            ),
            "local_obstacle_clear_service": LaunchConfiguration("local_obstacle_clear_service"),
            "local_obstacle_snapshot_timeout_sec": LaunchConfiguration(
                "local_obstacle_snapshot_timeout_sec"
            ),
            "local_obstacle_clear_after_task": LaunchConfiguration(
                "local_obstacle_clear_after_task"
            ),
            "local_obstacle_fail_on_error": LaunchConfiguration("local_obstacle_fail_on_error"),
        }.items(),
    )
    task_manager = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(task_manager_launch),
        launch_arguments={
            "detection_topic": LaunchConfiguration("detection_topic"),
            "grasp_candidate_topic": LaunchConfiguration("grasp_candidate_topic"),
            "snapshot_image_topic": LaunchConfiguration("annotated_image_topic"),
            "manage_yolo_detection": LaunchConfiguration("manage_yolo_detection"),
            "yolo_detection_enable_service": LaunchConfiguration("yolo_detection_enable_service"),
            "manage_yolo_target_labels": LaunchConfiguration("manage_yolo_target_labels"),
            "yolo_target_parameter_service": LaunchConfiguration(
                "yolo_target_parameter_service"
            ),
            "use_grasp_candidates": LaunchConfiguration("publish_grasp_candidates"),
            "use_exact_grasp_pose": LaunchConfiguration("use_exact_grasp_pose"),
            "grasp_mode": LaunchConfiguration("grasp_mode"),
            "enable_active_perception": LaunchConfiguration("enable_active_perception"),
            "active_view_pose_names": LaunchConfiguration("active_view_pose_names"),
            "active_view_pose_duration": LaunchConfiguration("active_view_pose_duration"),
            "active_view_detection_timeout": LaunchConfiguration("active_view_detection_timeout"),
            "active_view_fail_on_motion_error": LaunchConfiguration("active_view_fail_on_motion_error"),
            "active_view_rotate_on_retry": LaunchConfiguration("active_view_rotate_on_retry"),
            "return_object_view_pose_name": LaunchConfiguration("return_object_view_pose_name"),
            "retry_on_perception_errors": LaunchConfiguration("retry_on_perception_errors"),
            "enable_grasp_fallback": LaunchConfiguration("enable_grasp_fallback"),
            "fallback_grasp_modes": LaunchConfiguration("fallback_grasp_modes"),
            "fallback_to_sampled_grasps": LaunchConfiguration("fallback_to_sampled_grasps"),
            "max_grasp_attempts": LaunchConfiguration("max_grasp_attempts"),
            "min_detection_hits": LaunchConfiguration("min_detection_hits"),
            "detection_settle_time": LaunchConfiguration("detection_settle_time"),
            "label_grasp_preferences": LaunchConfiguration("label_grasp_preferences"),
            "grasp_dataset_log_enabled": LaunchConfiguration("grasp_dataset_log_enabled"),
            "grasp_dataset_dir": LaunchConfiguration("grasp_dataset_dir"),
            "object_memory_path": LaunchConfiguration("object_memory_path"),
            "local_obstacle_snapshot_enabled": LaunchConfiguration(
                "local_obstacle_snapshot_enabled"
            ),
            "local_obstacle_snapshot_service": LaunchConfiguration(
                "local_obstacle_snapshot_service"
            ),
            "local_obstacle_clear_service": LaunchConfiguration("local_obstacle_clear_service"),
            "local_obstacle_snapshot_timeout_sec": LaunchConfiguration(
                "local_obstacle_snapshot_timeout_sec"
            ),
            "local_obstacle_clear_after_task": LaunchConfiguration(
                "local_obstacle_clear_after_task"
            ),
            "local_obstacle_fail_on_error": LaunchConfiguration("local_obstacle_fail_on_error"),
        }.items(),
        condition=IfCondition(LaunchConfiguration("use_task_manager")),
    )
    grpc_spring_bridge = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(grpc_spring_bridge_launch),
        launch_arguments={
            "spring_grpc_host": LaunchConfiguration("spring_grpc_host"),
            "use_secure_channel": LaunchConfiguration("use_secure_channel"),
            "robot_id": LaunchConfiguration("robot_id"),
            "idle_heartbeat_interval_sec": LaunchConfiguration("idle_heartbeat_interval_sec"),
            "idle_after_terminal_delay_sec": LaunchConfiguration("idle_after_terminal_delay_sec"),
            "spring_event_log_path": LaunchConfiguration("spring_event_log_path"),
        }.items(),
        condition=IfCondition(LaunchConfiguration("use_grpc_spring_bridge")),
    )
    monitor = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(monitor_launch),
        launch_arguments={
            "input_topic": LaunchConfiguration("detection_topic"),
            "target_frame": LaunchConfiguration("target_frame"),
        }.items(),
        condition=IfCondition(LaunchConfiguration("use_tf_monitor")),
    )
    viewer = ExecuteProcess(
        cmd=[
            "ros2",
            "run",
            "rqt_image_view",
            "rqt_image_view",
            LaunchConfiguration("annotated_image_topic"),
        ],
        output="screen",
        condition=IfCondition(LaunchConfiguration("use_image_viewer")),
    )
    obstacle_monitor = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(obstacle_monitor_launch),
        launch_arguments={
            "point_cloud_topic": LaunchConfiguration("obstacle_point_cloud_topic"),
            "target_frame": LaunchConfiguration("obstacle_target_frame"),
            "roi_x_min": LaunchConfiguration("obstacle_roi_x_min"),
            "roi_x_max": LaunchConfiguration("obstacle_roi_x_max"),
            "roi_y_min": LaunchConfiguration("obstacle_roi_y_min"),
            "roi_y_max": LaunchConfiguration("obstacle_roi_y_max"),
            "roi_z_min": LaunchConfiguration("obstacle_roi_z_min"),
            "roi_z_max": LaunchConfiguration("obstacle_roi_z_max"),
            "max_xy_radius": LaunchConfiguration("obstacle_max_xy_radius"),
            "max_3d_radius": LaunchConfiguration("obstacle_max_3d_radius"),
        }.items(),
        condition=IfCondition(LaunchConfiguration("use_pipeline_obstacle_monitor")),
    )
    realsense_option_setter = Node(
        package="parametric_arm_control",
        executable="realsense_option_setter",
        name="realsense_option_setter",
        output="screen",
        parameters=[
            {
                "camera_node_name": LaunchConfiguration("realsense_camera_node_name"),
                "apply_white_balance": True,
                "enable_auto_white_balance": ParameterValue(
                    LaunchConfiguration("realsense_enable_auto_white_balance"),
                    value_type=bool,
                ),
                "white_balance": ParameterValue(
                    LaunchConfiguration("realsense_white_balance"), value_type=int
                ),
                "timeout_sec": ParameterValue(
                    LaunchConfiguration("realsense_option_timeout_sec"), value_type=float
                ),
            }
        ],
        condition=IfCondition(LaunchConfiguration("realsense_apply_white_balance")),
    )
    robot_health_monitor_node = Node(
        package="parametric_arm_control",
        executable="robot_health_monitor",
        name="robot_health_monitor",
        output="screen",
        parameters=[
            {
                "health_topic": "/robot_health",
                "control_task_service": "/control_task",
                "require_camera": True,
                "color_topic": "/camera/camera/color/image_raw",
                "depth_topic": "/camera/camera/aligned_depth_to_color/image_raw",
                "camera_timeout_sec": 5.0,
                "require_diagnostics": True,
                "diagnostics_topic": "/dynamixel_diagnostics",
                "diagnostics_timeout_sec": 2.0,
                "ignored_diagnostics_motor_ids": "9",
                "ignored_diagnostics_joints": "gripper_finger_joint",
                "startup_grace_sec": 20.0,
                "check_period_sec": 1.0,
                "publish_unchanged_period_sec": 10.0,
            }
        ],
    )

    return LaunchDescription(
        [
            model_path_arg,
            target_labels_arg,
            device_arg,
            detection_mode_arg,
            detection_topic_arg,
            target_frame_arg,
            annotated_image_topic_arg,
            grasp_candidate_topic_arg,
            publish_grasp_candidates_arg,
            grasp_mode_arg,
            use_exact_grasp_pose_arg,
            enable_active_perception_arg,
            active_view_pose_names_arg,
            active_view_pose_duration_arg,
            active_view_detection_timeout_arg,
            active_view_fail_on_motion_error_arg,
            active_view_rotate_on_retry_arg,
            return_object_view_pose_name_arg,
            retry_on_perception_errors_arg,
            enable_grasp_fallback_arg,
            fallback_grasp_modes_arg,
            fallback_to_sampled_grasps_arg,
            max_grasp_attempts_arg,
            angle_delta_arg,
            min_detection_hits_arg,
            detection_settle_time_arg,
            label_grasp_preferences_arg,
            grasp_dataset_log_enabled_arg,
            grasp_dataset_dir_arg,
            object_memory_path_arg,
            confidence_threshold_arg,
            publish_rate_hz_arg,
            yolo_detection_enabled_arg,
            manage_yolo_detection_arg,
            yolo_detection_enable_service_arg,
            manage_yolo_target_labels_arg,
            yolo_target_parameter_service_arg,
            max_depth_m_arg,
            object_size_use_depth_points_arg,
            object_size_depth_tolerance_arg,
            object_yaw_min_aspect_ratio_arg,
            min_object_height_arg,
            use_realsense_arg,
            realsense_color_profile_arg,
            realsense_depth_profile_arg,
            realsense_initial_reset_arg,
            realsense_pointcloud_arg,
            realsense_ordered_pointcloud_arg,
            realsense_log_level_arg,
            realsense_apply_white_balance_arg,
            realsense_camera_node_name_arg,
            realsense_enable_auto_white_balance_arg,
            realsense_white_balance_arg,
            realsense_option_timeout_sec_arg,
            use_image_viewer_arg,
            use_tf_monitor_arg,
            use_pipeline_obstacle_monitor_arg,
            use_task_manager_arg,
            use_grpc_spring_bridge_arg,
            spring_grpc_host_arg,
            use_secure_channel_arg,
            robot_id_arg,
            idle_heartbeat_interval_sec_arg,
            idle_after_terminal_delay_sec_arg,
            spring_event_log_path_arg,
            obstacle_point_cloud_topic_arg,
            obstacle_target_frame_arg,
            obstacle_roi_x_min_arg,
            obstacle_roi_x_max_arg,
            obstacle_roi_y_min_arg,
            obstacle_roi_y_max_arg,
            obstacle_roi_z_min_arg,
            obstacle_roi_z_max_arg,
            obstacle_max_xy_radius_arg,
            obstacle_max_3d_radius_arg,
            local_obstacle_snapshot_enabled_arg,
            local_obstacle_snapshot_service_arg,
            local_obstacle_clear_service_arg,
            local_obstacle_snapshot_timeout_sec_arg,
            local_obstacle_clear_after_task_arg,
            local_obstacle_fail_on_error_arg,
            OpaqueFunction(function=optional_realsense_launch),
            yolo,
            bridge,
            task_manager,
            grpc_spring_bridge,
            monitor,
            viewer,
            obstacle_monitor,
            realsense_option_setter,
            robot_health_monitor_node,
        ]
    )
