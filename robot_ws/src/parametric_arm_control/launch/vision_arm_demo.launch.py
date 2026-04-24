import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    moveit_launch = os.path.join(
        get_package_share_directory("parametric_arm_moveit_config"),
        "launch",
        "demo.launch.py",
    )
    mtc_launch = os.path.join(
        get_package_share_directory("parametric_arm_mtc"),
        "launch",
        "pick_place.launch.py",
    )
    vision_launch = os.path.join(
        get_package_share_directory("parametric_arm_control"),
        "launch",
        "vision_pick_pipeline.launch.py",
    )
    servo_launch = os.path.join(
        get_package_share_directory("parametric_arm_moveit_config"),
        "launch",
        "servo.launch.py",
    )
    hybrid_planning_launch = os.path.join(
        get_package_share_directory("parametric_arm_moveit_config"),
        "launch",
        "hybrid_planning.launch.py",
    )
    obstacle_monitor_launch = os.path.join(
        get_package_share_directory("parametric_arm_control"),
        "launch",
        "obstacle_monitor.launch.py",
    )
    static_obstacle_snapshot_launch = os.path.join(
        get_package_share_directory("parametric_arm_control"),
        "launch",
        "static_obstacle_snapshot.launch.py",
    )

    use_rviz_arg = DeclareLaunchArgument(
        "use_rviz",
        default_value="true",
        description="Start RViz with the MoveIt motion planning display.",
    )
    use_image_viewer_arg = DeclareLaunchArgument(
        "use_image_viewer",
        default_value="true",
        description="Open rqt_image_view for the annotated YOLO stream.",
    )
    use_servo_arg = DeclareLaunchArgument(
        "use_servo",
        default_value="false",
        description="Start the MoveIt Servo scaffold for later reactive avoidance tests.",
    )
    use_hybrid_planning_arg = DeclareLaunchArgument(
        "use_hybrid_planning",
        default_value="false",
        description="Start the MoveIt Hybrid Planning components.",
    )
    use_mtc_arg = DeclareLaunchArgument(
        "use_mtc",
        default_value="true",
        description="Start the MTC pick/place service.",
    )
    use_perception_arg = DeclareLaunchArgument(
        "use_perception",
        default_value="true",
        description="Start YOLO/depth perception and detected-object pick bridge.",
    )
    use_realsense_camera_arg = DeclareLaunchArgument(
        "use_realsense_camera",
        default_value="true",
        description="Start the RealSense camera wrapper from the MoveIt demo launch.",
    )
    use_ros2_control_arg = DeclareLaunchArgument(
        "use_ros2_control",
        default_value="true",
        description="Start ros2_control from the included MoveIt demo launch.",
    )
    use_arduino_bridge_arg = DeclareLaunchArgument(
        "use_arduino_bridge",
        default_value="false",
        description="Start the Arduino serial bridge from the included MoveIt demo launch.",
    )
    arduino_serial_port_arg = DeclareLaunchArgument(
        "arduino_serial_port",
        default_value="/dev/ttyACM0",
        description="USB serial device for the Arduino command console.",
    )
    arduino_serial_baudrate_arg = DeclareLaunchArgument(
        "arduino_serial_baudrate",
        default_value="115200",
        description="USB serial baudrate for the Arduino command console.",
    )
    arduino_dry_run_arg = DeclareLaunchArgument(
        "arduino_dry_run",
        default_value="false",
        description="Print Arduino commands without opening a serial port.",
    )
    arduino_trajectory_mode_arg = DeclareLaunchArgument(
        "arduino_trajectory_mode",
        default_value="timed_points",
        description="Arduino bridge mode: timed_points or final_point.",
    )
    arduino_command_interval_sec_arg = DeclareLaunchArgument(
        "arduino_command_interval_sec",
        default_value="1.0",
        description="Minimum interval between Arduino angles commands.",
    )
    arduino_state_feedback_required_arg = DeclareLaunchArgument(
        "arduino_state_feedback_required",
        default_value="true",
        description=(
            "Require Arduino state stream packets before accepting trajectory goals. "
            "Set false for pre-assembly open-loop motor smoke tests."
        ),
    )
    arduino_ready_state_packets_required_arg = DeclareLaunchArgument(
        "arduino_ready_state_packets_required",
        default_value="3",
        description="How many valid Arduino state packets are required before the bridge reports ready.",
    )
    arduino_use_joint_offsets_arg = DeclareLaunchArgument(
        "arduino_use_joint_offsets",
        default_value="true",
        description=(
            "Apply joint offset mapping so motor 0 deg matches the assembled neutral pose. "
            "Set false for direct 1:1 motor-degree bench calibration."
        ),
    )
    arduino_open_loop_joint_state_tracking_arg = DeclareLaunchArgument(
        "arduino_open_loop_joint_state_tracking",
        default_value="true",
        description=(
            "When state feedback is disabled, update /joint_states from commanded samples. "
            "Set false if you want RViz to stop pretending the arm reached the target."
        ),
    )
    use_obstacle_monitor_arg = DeclareLaunchArgument(
        "use_obstacle_monitor",
        default_value="true",
        description="Publish obstacle status and RViz markers from the RealSense point cloud.",
    )
    use_static_obstacle_snapshot_arg = DeclareLaunchArgument(
        "use_static_obstacle_snapshot",
        default_value="true",
        description="Start services for capturing a persistent static obstacle snapshot.",
    )
    use_link_z_guard_arg = DeclareLaunchArgument(
        "use_link_z_guard",
        default_value="true",
        description="Stop/hold execution if critical end-effector links dip below the table guard height.",
    )
    use_grpc_task_server_arg = DeclareLaunchArgument(
        "use_grpc_task_server",
        default_value="false",
        description="Start the Spring/AI Agent gRPC adapter for /control_task.",
    )
    grpc_port_arg = DeclareLaunchArgument(
        "grpc_port",
        default_value="50051",
        description="gRPC adapter port.",
    )
    link_z_guard_min_z_arg = DeclareLaunchArgument(
        "link_z_guard_min_z",
        default_value="0.030",
        description="Minimum allowed z for critical end-effector link frames in base_link.",
    )
    model_path_arg = DeclareLaunchArgument(
        "model_path",
        default_value="/home/ascroid/robot_ws/models/yolo11n.pt",
        description="Ultralytics YOLO model path or model name.",
    )
    target_labels_arg = DeclareLaunchArgument(
        "target_labels",
        default_value="all",
        description="Comma-separated YOLO labels to publish, or all for no label filter.",
    )
    detection_mode_arg = DeclareLaunchArgument(
        "detection_mode",
        default_value="auto",
        description="YOLO depth mode: auto, segment, or detect.",
    )
    publish_grasp_candidates_arg = DeclareLaunchArgument(
        "publish_grasp_candidates",
        default_value="true",
        description="Publish rule-based grasp candidates from YOLO/depth results.",
    )
    use_exact_grasp_pose_arg = DeclareLaunchArgument(
        "use_exact_grasp_pose",
        default_value="true",
        description="Forward selected grasp candidate poses to MTC pick/place.",
    )
    enable_active_perception_arg = DeclareLaunchArgument(
        "enable_active_perception",
        default_value="false",
        description="Move through named view poses and select the best detection before picking.",
    )
    active_view_pose_names_arg = DeclareLaunchArgument(
        "active_view_pose_names",
        default_value="",
        description="Comma-separated named poses to use for active perception.",
    )
    active_view_pose_duration_arg = DeclareLaunchArgument(
        "active_view_pose_duration",
        default_value="5.0",
        description="Seconds to wait for each named view pose motion.",
    )
    active_view_detection_timeout_arg = DeclareLaunchArgument(
        "active_view_detection_timeout",
        default_value="1.5",
        description="Seconds to observe detections from each active perception view.",
    )
    active_view_fail_on_motion_error_arg = DeclareLaunchArgument(
        "active_view_fail_on_motion_error",
        default_value="false",
        description="Abort active perception if a named view pose cannot be reached.",
    )
    active_view_rotate_on_retry_arg = DeclareLaunchArgument(
        "active_view_rotate_on_retry",
        default_value="true",
        description="Start active perception from the next named view pose on each task retry.",
    )
    active_view_detection_weight_arg = DeclareLaunchArgument(
        "active_view_detection_weight",
        default_value="1.0",
        description="Active perception score weight for detection confidence.",
    )
    active_view_grasp_weight_arg = DeclareLaunchArgument(
        "active_view_grasp_weight",
        default_value="0.7",
        description="Active perception score weight for selected grasp quality.",
    )
    active_view_distance_weight_arg = DeclareLaunchArgument(
        "active_view_distance_weight",
        default_value="0.15",
        description="Active perception score weight for nearer target positions.",
    )
    active_view_segment_bonus_arg = DeclareLaunchArgument(
        "active_view_segment_bonus",
        default_value="0.15",
        description="Active perception score bonus for segment-mask grasp candidates.",
    )
    enable_grasp_fallback_arg = DeclareLaunchArgument(
        "enable_grasp_fallback",
        default_value="true",
        description="Try alternate grasp modes when the first MTC pick/place plan fails.",
    )
    fallback_grasp_modes_arg = DeclareLaunchArgument(
        "fallback_grasp_modes",
        default_value="front,top_down",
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
    min_detection_hits_arg = DeclareLaunchArgument(
        "min_detection_hits",
        default_value="1",
        description="Minimum matching detection frames before selecting a pick target.",
    )
    detection_settle_time_arg = DeclareLaunchArgument(
        "detection_settle_time",
        default_value="0.8",
        description="Minimum seconds to observe detections before early pick target selection.",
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
    target_frame_arg = DeclareLaunchArgument(
        "target_frame",
        default_value="base_link",
        description="Frame for YOLO/depth object poses.",
    )
    confidence_threshold_arg = DeclareLaunchArgument(
        "confidence_threshold",
        default_value="0.40",
        description="YOLO confidence threshold.",
    )
    publish_rate_hz_arg = DeclareLaunchArgument(
        "publish_rate_hz",
        default_value="3.0",
        description="Maximum YOLO inference publish rate.",
    )
    execute_arg = DeclareLaunchArgument(
        "execute",
        default_value="false",
        description="Default MTC execute setting; service requests can override it.",
    )
    execute_delay_arg = DeclareLaunchArgument(
        "execute_delay",
        default_value="0.0",
        description="Default delay before MTC execution.",
    )
    grasp_mode_arg = DeclareLaunchArgument(
        "grasp_mode",
        default_value="top_down",
        description="Default MTC grasp mode.",
    )
    max_solutions_arg = DeclareLaunchArgument(
        "max_solutions",
        default_value="1",
        description="Default maximum number of MTC solutions.",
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
    realsense_ordered_pointcloud_arg = DeclareLaunchArgument(
        "realsense_ordered_pointcloud",
        default_value="false",
        description="Publish an ordered RealSense point cloud.",
    )
    use_workspace_table_arg = DeclareLaunchArgument(
        "use_workspace_table",
        default_value="true",
        description="Add the tabletop collision object to the planning scene.",
    )
    workspace_floor_enabled_arg = DeclareLaunchArgument(
        "workspace_floor_enabled",
        default_value="true",
        description="Add a wide lower guard plane to the planning scene.",
    )
    workspace_floor_z_arg = DeclareLaunchArgument(
        "workspace_floor_z",
        default_value="-0.021",
        description="Floor guard collision box center z in base_link.",
    )
    workspace_floor_size_x_arg = DeclareLaunchArgument(
        "workspace_floor_size_x",
        default_value="3.000",
        description="Floor guard collision box size in x, in meters.",
    )
    workspace_floor_size_y_arg = DeclareLaunchArgument(
        "workspace_floor_size_y",
        default_value="3.000",
        description="Floor guard collision box size in y, in meters.",
    )
    upper_arm_length_arg = DeclareLaunchArgument(
        "upper_arm_length",
        default_value="0.280",
        description="Distance from shoulder pitch joint to elbow pitch joint, in meters.",
    )
    forearm_to_ee_length_arg = DeclareLaunchArgument(
        "forearm_to_ee_length",
        default_value="0.220",
        description="Distance from elbow pitch joint to end-effector center, in meters.",
    )
    hybrid_planner_logic_arg = DeclareLaunchArgument(
        "hybrid_planner_logic",
        default_value="moveit_hybrid_planning/ReplanInvalidatedTrajectory",
        description=(
            "Hybrid Planning manager logic plugin. Use "
            "moveit_hybrid_planning/SinglePlanExecution for first smoke tests."
        ),
    )
    obstacle_point_cloud_topic_arg = DeclareLaunchArgument(
        "obstacle_point_cloud_topic",
        default_value="/camera/camera/depth/color/points",
        description=(
            "Raw camera point cloud used as input for planning-scene filtering."
        ),
    )
    use_planning_pointcloud_filter_arg = DeclareLaunchArgument(
        "use_planning_pointcloud_filter",
        default_value="true",
        description=(
            "Publish a filtered planning cloud that removes recognized target objects "
            "before MoveIt Octomap consumes it."
        ),
    )
    planning_point_cloud_topic_arg = DeclareLaunchArgument(
        "planning_point_cloud_topic",
        default_value="/d435if/planning_points",
        description="Filtered point cloud topic consumed by MoveIt sensors_3d.yaml.",
    )
    pointcloud_filter_exclusion_radius_arg = DeclareLaunchArgument(
        "pointcloud_filter_exclusion_radius",
        default_value="0.085",
        description="XY radius around recognized objects removed from the planning cloud.",
    )
    pointcloud_filter_exclusion_z_below_arg = DeclareLaunchArgument(
        "pointcloud_filter_exclusion_z_below",
        default_value="0.040",
        description="Lower z margin around recognized objects removed from planning cloud.",
    )
    pointcloud_filter_exclusion_z_above_arg = DeclareLaunchArgument(
        "pointcloud_filter_exclusion_z_above",
        default_value="0.100",
        description="Upper z margin around recognized objects removed from planning cloud.",
    )
    pointcloud_filter_voxel_size_arg = DeclareLaunchArgument(
        "pointcloud_filter_voxel_size",
        default_value="0.015",
        description="Downsample voxel size for the MoveIt planning cloud.",
    )
    obstacle_roi_x_min_arg = DeclareLaunchArgument("obstacle_roi_x_min", default_value="-0.10")
    obstacle_roi_x_max_arg = DeclareLaunchArgument("obstacle_roi_x_max", default_value="0.65")
    obstacle_roi_y_min_arg = DeclareLaunchArgument("obstacle_roi_y_min", default_value="-0.55")
    obstacle_roi_y_max_arg = DeclareLaunchArgument("obstacle_roi_y_max", default_value="0.55")
    obstacle_roi_z_min_arg = DeclareLaunchArgument(
        "obstacle_roi_z_min",
        default_value="0.015",
        description="Obstacle ROI lower z in base_link; keep just above the tabletop.",
    )
    obstacle_roi_z_max_arg = DeclareLaunchArgument("obstacle_roi_z_max", default_value="0.65")
    obstacle_max_xy_radius_arg = DeclareLaunchArgument(
        "obstacle_max_xy_radius",
        default_value="0.65",
        description="Maximum horizontal obstacle distance from base_link.",
    )
    obstacle_max_3d_radius_arg = DeclareLaunchArgument(
        "obstacle_max_3d_radius",
        default_value="0.75",
        description="Maximum 3D obstacle distance from base_link.",
    )
    obstacle_voxel_size_arg = DeclareLaunchArgument(
        "obstacle_voxel_size",
        default_value="0.020",
        description="RViz obstacle marker voxel size in meters.",
    )
    obstacle_max_markers_arg = DeclareLaunchArgument(
        "obstacle_max_markers",
        default_value="320",
        description="Maximum RViz obstacle voxel markers.",
    )
    static_obstacle_voxel_size_arg = DeclareLaunchArgument(
        "static_obstacle_voxel_size",
        default_value="0.025",
        description="Collision box voxel size for the static obstacle snapshot.",
    )
    static_obstacle_box_padding_arg = DeclareLaunchArgument(
        "static_obstacle_box_padding",
        default_value="0.002",
        description="Extra padding added to static obstacle collision boxes.",
    )
    static_obstacle_max_boxes_arg = DeclareLaunchArgument(
        "static_obstacle_max_boxes",
        default_value="320",
        description="Maximum number of boxes in the static obstacle snapshot.",
    )

    moveit = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(moveit_launch),
        launch_arguments={
            "use_rviz": LaunchConfiguration("use_rviz"),
            "use_command_server": "true",
            "use_realsense_camera": LaunchConfiguration("use_realsense_camera"),
            "use_ros2_control": LaunchConfiguration("use_ros2_control"),
            "use_arduino_bridge": LaunchConfiguration("use_arduino_bridge"),
            "arduino_serial_port": LaunchConfiguration("arduino_serial_port"),
            "arduino_serial_baudrate": LaunchConfiguration("arduino_serial_baudrate"),
            "arduino_dry_run": LaunchConfiguration("arduino_dry_run"),
            "arduino_trajectory_mode": LaunchConfiguration("arduino_trajectory_mode"),
            "arduino_command_interval_sec": LaunchConfiguration("arduino_command_interval_sec"),
            "arduino_state_feedback_required": LaunchConfiguration("arduino_state_feedback_required"),
            "arduino_ready_state_packets_required": LaunchConfiguration("arduino_ready_state_packets_required"),
            "arduino_use_joint_offsets": LaunchConfiguration("arduino_use_joint_offsets"),
            "arduino_open_loop_joint_state_tracking": LaunchConfiguration("arduino_open_loop_joint_state_tracking"),
            "upper_arm_length": LaunchConfiguration("upper_arm_length"),
            "forearm_to_ee_length": LaunchConfiguration("forearm_to_ee_length"),
            "realsense_color_profile": LaunchConfiguration("realsense_color_profile"),
            "realsense_depth_profile": LaunchConfiguration("realsense_depth_profile"),
            "realsense_ordered_pointcloud": LaunchConfiguration("realsense_ordered_pointcloud"),
            "use_workspace_table": LaunchConfiguration("use_workspace_table"),
            "workspace_floor_enabled": LaunchConfiguration("workspace_floor_enabled"),
            "workspace_floor_z": LaunchConfiguration("workspace_floor_z"),
            "workspace_floor_size_x": LaunchConfiguration("workspace_floor_size_x"),
            "workspace_floor_size_y": LaunchConfiguration("workspace_floor_size_y"),
        }.items(),
    )
    mtc = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(mtc_launch),
        launch_arguments={
            "start_demo": "false",
            "service_mode": "true",
            "execute": LaunchConfiguration("execute"),
            "execute_delay": LaunchConfiguration("execute_delay"),
            "publish_solution": "false",
            "grasp_mode": LaunchConfiguration("grasp_mode"),
            "max_solutions": LaunchConfiguration("max_solutions"),
        }.items(),
        condition=IfCondition(LaunchConfiguration("use_mtc")),
    )
    vision = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(vision_launch),
        launch_arguments={
            "use_realsense": "false",
            "model_path": LaunchConfiguration("model_path"),
            "target_labels": LaunchConfiguration("target_labels"),
            "detection_mode": LaunchConfiguration("detection_mode"),
            "publish_grasp_candidates": LaunchConfiguration("publish_grasp_candidates"),
            "use_exact_grasp_pose": LaunchConfiguration("use_exact_grasp_pose"),
            "enable_active_perception": LaunchConfiguration("enable_active_perception"),
            "active_view_pose_names": LaunchConfiguration("active_view_pose_names"),
            "active_view_pose_duration": LaunchConfiguration("active_view_pose_duration"),
            "active_view_detection_timeout": LaunchConfiguration("active_view_detection_timeout"),
            "active_view_fail_on_motion_error": LaunchConfiguration("active_view_fail_on_motion_error"),
            "active_view_rotate_on_retry": LaunchConfiguration("active_view_rotate_on_retry"),
            "active_view_detection_weight": LaunchConfiguration("active_view_detection_weight"),
            "active_view_grasp_weight": LaunchConfiguration("active_view_grasp_weight"),
            "active_view_distance_weight": LaunchConfiguration("active_view_distance_weight"),
            "active_view_segment_bonus": LaunchConfiguration("active_view_segment_bonus"),
            "enable_grasp_fallback": LaunchConfiguration("enable_grasp_fallback"),
            "fallback_grasp_modes": LaunchConfiguration("fallback_grasp_modes"),
            "fallback_to_sampled_grasps": LaunchConfiguration("fallback_to_sampled_grasps"),
            "max_grasp_attempts": LaunchConfiguration("max_grasp_attempts"),
            "min_detection_hits": LaunchConfiguration("min_detection_hits"),
            "detection_settle_time": LaunchConfiguration("detection_settle_time"),
            "grasp_dataset_log_enabled": LaunchConfiguration("grasp_dataset_log_enabled"),
            "grasp_dataset_dir": LaunchConfiguration("grasp_dataset_dir"),
            "target_frame": LaunchConfiguration("target_frame"),
            "confidence_threshold": LaunchConfiguration("confidence_threshold"),
            "publish_rate_hz": LaunchConfiguration("publish_rate_hz"),
            "use_image_viewer": LaunchConfiguration("use_image_viewer"),
            "use_tf_monitor": "true",
            "use_pipeline_obstacle_monitor": "false",
            "use_grpc_task_server": LaunchConfiguration("use_grpc_task_server"),
            "grpc_port": LaunchConfiguration("grpc_port"),
        }.items(),
        condition=IfCondition(LaunchConfiguration("use_perception")),
    )
    servo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(servo_launch),
        condition=IfCondition(LaunchConfiguration("use_servo")),
    )
    hybrid_planning = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(hybrid_planning_launch),
        launch_arguments={
            "upper_arm_length": LaunchConfiguration("upper_arm_length"),
            "forearm_to_ee_length": LaunchConfiguration("forearm_to_ee_length"),
            "planner_logic_plugin_name": LaunchConfiguration("hybrid_planner_logic"),
        }.items(),
        condition=IfCondition(LaunchConfiguration("use_hybrid_planning")),
    )
    planning_pointcloud_filter = Node(
        package="parametric_arm_control",
        executable="planning_scene_pointcloud_filter",
        name="planning_scene_pointcloud_filter",
        output="screen",
        parameters=[
            {
                "input_topic": LaunchConfiguration("obstacle_point_cloud_topic"),
                "output_topic": LaunchConfiguration("planning_point_cloud_topic"),
                "detection_topic": "/recognized_objects",
                "target_frame": "base_link",
                "roi_x_min": ParameterValue(LaunchConfiguration("obstacle_roi_x_min"), value_type=float),
                "roi_x_max": ParameterValue(LaunchConfiguration("obstacle_roi_x_max"), value_type=float),
                "roi_y_min": ParameterValue(LaunchConfiguration("obstacle_roi_y_min"), value_type=float),
                "roi_y_max": ParameterValue(LaunchConfiguration("obstacle_roi_y_max"), value_type=float),
                "roi_z_min": ParameterValue(LaunchConfiguration("obstacle_roi_z_min"), value_type=float),
                "roi_z_max": ParameterValue(LaunchConfiguration("obstacle_roi_z_max"), value_type=float),
                "max_xy_radius": ParameterValue(
                    LaunchConfiguration("obstacle_max_xy_radius"), value_type=float
                ),
                "max_3d_radius": ParameterValue(
                    LaunchConfiguration("obstacle_max_3d_radius"), value_type=float
                ),
                "voxel_size": ParameterValue(
                    LaunchConfiguration("pointcloud_filter_voxel_size"), value_type=float
                ),
                "exclusion_radius": ParameterValue(
                    LaunchConfiguration("pointcloud_filter_exclusion_radius"), value_type=float
                ),
                "exclusion_z_below": ParameterValue(
                    LaunchConfiguration("pointcloud_filter_exclusion_z_below"), value_type=float
                ),
                "exclusion_z_above": ParameterValue(
                    LaunchConfiguration("pointcloud_filter_exclusion_z_above"), value_type=float
                ),
                "exclude_labels": LaunchConfiguration("target_labels"),
            }
        ],
        condition=IfCondition(LaunchConfiguration("use_planning_pointcloud_filter")),
    )
    obstacle_monitor = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(obstacle_monitor_launch),
        launch_arguments={
            "point_cloud_topic": LaunchConfiguration("planning_point_cloud_topic"),
            "target_frame": "base_link",
            "roi_x_min": LaunchConfiguration("obstacle_roi_x_min"),
            "roi_x_max": LaunchConfiguration("obstacle_roi_x_max"),
            "roi_y_min": LaunchConfiguration("obstacle_roi_y_min"),
            "roi_y_max": LaunchConfiguration("obstacle_roi_y_max"),
            "roi_z_min": LaunchConfiguration("obstacle_roi_z_min"),
            "roi_z_max": LaunchConfiguration("obstacle_roi_z_max"),
            "max_xy_radius": LaunchConfiguration("obstacle_max_xy_radius"),
            "max_3d_radius": LaunchConfiguration("obstacle_max_3d_radius"),
            "voxel_size": LaunchConfiguration("obstacle_voxel_size"),
            "max_markers": LaunchConfiguration("obstacle_max_markers"),
        }.items(),
        condition=IfCondition(LaunchConfiguration("use_obstacle_monitor")),
    )
    static_obstacle_snapshot = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(static_obstacle_snapshot_launch),
        launch_arguments={
            "point_cloud_topic": LaunchConfiguration("planning_point_cloud_topic"),
            "target_frame": "base_link",
            "roi_x_min": LaunchConfiguration("obstacle_roi_x_min"),
            "roi_x_max": LaunchConfiguration("obstacle_roi_x_max"),
            "roi_y_min": LaunchConfiguration("obstacle_roi_y_min"),
            "roi_y_max": LaunchConfiguration("obstacle_roi_y_max"),
            "roi_z_min": LaunchConfiguration("obstacle_roi_z_min"),
            "roi_z_max": LaunchConfiguration("obstacle_roi_z_max"),
            "max_xy_radius": LaunchConfiguration("obstacle_max_xy_radius"),
            "max_3d_radius": LaunchConfiguration("obstacle_max_3d_radius"),
            "voxel_size": LaunchConfiguration("static_obstacle_voxel_size"),
            "box_padding": LaunchConfiguration("static_obstacle_box_padding"),
            "max_boxes": LaunchConfiguration("static_obstacle_max_boxes"),
        }.items(),
        condition=IfCondition(LaunchConfiguration("use_static_obstacle_snapshot")),
    )
    link_z_guard = Node(
        package="parametric_arm_control",
        executable="link_z_guard",
        name="link_z_guard",
        output="screen",
        parameters=[
            {
                "base_frame": "base_link",
                "min_z": ParameterValue(
                    LaunchConfiguration("link_z_guard_min_z"), value_type=float
                ),
                "link_names": [
                    "gripper_tcp_link",
                    "ee_center_link",
                ],
                "hold_topic": "/arm_controller/joint_trajectory",
                "stop_service": "/stop_motion",
                "status_topic": "/link_z_guard_status",
            }
        ],
        condition=IfCondition(LaunchConfiguration("use_link_z_guard")),
    )

    return LaunchDescription(
        [
            use_rviz_arg,
            use_image_viewer_arg,
            use_servo_arg,
            use_hybrid_planning_arg,
            use_mtc_arg,
            use_perception_arg,
            use_realsense_camera_arg,
            use_ros2_control_arg,
            use_arduino_bridge_arg,
            arduino_serial_port_arg,
            arduino_serial_baudrate_arg,
            arduino_dry_run_arg,
            arduino_trajectory_mode_arg,
            arduino_command_interval_sec_arg,
            arduino_state_feedback_required_arg,
            arduino_ready_state_packets_required_arg,
            arduino_use_joint_offsets_arg,
            arduino_open_loop_joint_state_tracking_arg,
            use_obstacle_monitor_arg,
            use_static_obstacle_snapshot_arg,
            use_link_z_guard_arg,
            use_grpc_task_server_arg,
            grpc_port_arg,
            link_z_guard_min_z_arg,
            model_path_arg,
            target_labels_arg,
            detection_mode_arg,
            publish_grasp_candidates_arg,
            use_exact_grasp_pose_arg,
            enable_active_perception_arg,
            active_view_pose_names_arg,
            active_view_pose_duration_arg,
            active_view_detection_timeout_arg,
            active_view_fail_on_motion_error_arg,
            active_view_rotate_on_retry_arg,
            active_view_detection_weight_arg,
            active_view_grasp_weight_arg,
            active_view_distance_weight_arg,
            active_view_segment_bonus_arg,
            enable_grasp_fallback_arg,
            fallback_grasp_modes_arg,
            fallback_to_sampled_grasps_arg,
            max_grasp_attempts_arg,
            min_detection_hits_arg,
            detection_settle_time_arg,
            grasp_dataset_log_enabled_arg,
            grasp_dataset_dir_arg,
            target_frame_arg,
            confidence_threshold_arg,
            publish_rate_hz_arg,
            execute_arg,
            execute_delay_arg,
            grasp_mode_arg,
            max_solutions_arg,
            realsense_color_profile_arg,
            realsense_depth_profile_arg,
            realsense_ordered_pointcloud_arg,
            use_workspace_table_arg,
            workspace_floor_enabled_arg,
            workspace_floor_z_arg,
            workspace_floor_size_x_arg,
            workspace_floor_size_y_arg,
            upper_arm_length_arg,
            forearm_to_ee_length_arg,
            hybrid_planner_logic_arg,
            obstacle_point_cloud_topic_arg,
            use_planning_pointcloud_filter_arg,
            planning_point_cloud_topic_arg,
            pointcloud_filter_exclusion_radius_arg,
            pointcloud_filter_exclusion_z_below_arg,
            pointcloud_filter_exclusion_z_above_arg,
            pointcloud_filter_voxel_size_arg,
            obstacle_roi_x_min_arg,
            obstacle_roi_x_max_arg,
            obstacle_roi_y_min_arg,
            obstacle_roi_y_max_arg,
            obstacle_roi_z_min_arg,
            obstacle_roi_z_max_arg,
            obstacle_max_xy_radius_arg,
            obstacle_max_3d_radius_arg,
            obstacle_voxel_size_arg,
            obstacle_max_markers_arg,
            static_obstacle_voxel_size_arg,
            static_obstacle_box_padding_arg,
            static_obstacle_max_boxes_arg,
            moveit,
            mtc,
            vision,
            servo,
            hybrid_planning,
            planning_pointcloud_filter,
            obstacle_monitor,
            static_obstacle_snapshot,
            link_z_guard,
        ]
    )
