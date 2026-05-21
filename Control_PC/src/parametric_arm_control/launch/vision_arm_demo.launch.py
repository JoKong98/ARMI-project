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
    environment_scan_recorder_launch = os.path.join(
        get_package_share_directory("parametric_arm_control"),
        "launch",
        "environment_scan_recorder.launch.py",
    )
    environment_map_collision_loader_launch = os.path.join(
        get_package_share_directory("parametric_arm_control"),
        "launch",
        "environment_map_collision_loader.launch.py",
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
    use_realsense_tf_tuner_arg = DeclareLaunchArgument(
        "use_realsense_tf_tuner",
        default_value="false",
        description=(
            "Publish a live-tunable d435if_camera_link -> camera_link TF override "
            "for empirical RealSense frame calibration."
        ),
    )
    use_environment_scan_recorder_arg = DeclareLaunchArgument(
        "use_environment_scan_recorder",
        default_value="false",
        description="Start services for manual/pose-based environment point-cloud mapping.",
    )
    use_environment_map_collision_loader_arg = DeclareLaunchArgument(
        "use_environment_map_collision_loader",
        default_value="false",
        description="Start services that load saved environment maps into MoveIt's planning scene.",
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
    arduino_serial_connect_attempts_arg = DeclareLaunchArgument(
        "arduino_serial_connect_attempts",
        default_value="8",
        description="How many times to retry opening the Arduino serial port.",
    )
    arduino_serial_connect_retry_delay_sec_arg = DeclareLaunchArgument(
        "arduino_serial_connect_retry_delay_sec",
        default_value="1.5",
        description="Seconds to wait between Arduino serial open attempts.",
    )
    arduino_serial_open_settle_sec_arg = DeclareLaunchArgument(
        "arduino_serial_open_settle_sec",
        default_value="0.5",
        description="Seconds to wait after serial open before sending commands.",
    )
    arduino_state_stream_interval_ms_arg = DeclareLaunchArgument(
        "arduino_state_stream_interval_ms",
        default_value="200",
        description="Arduino state stream interval in milliseconds.",
    )
    arduino_gripper_close_pwm_raw_arg = DeclareLaunchArgument(
        "arduino_gripper_close_pwm_raw",
        default_value="885",
        description="Raw PWM used while closing the Arduino-controlled gripper.",
    )
    arduino_action_profile_move_time_ms_arg = DeclareLaunchArgument(
        "arduino_action_profile_move_time_ms",
        default_value="3000",
        description="Higher values make MoveIt action trajectories slower.",
    )
    arduino_action_profile_acc_time_ms_arg = DeclareLaunchArgument(
        "arduino_action_profile_acc_time_ms",
        default_value="1500",
        description="Higher values make MoveIt action acceleration gentler.",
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
        default_value="0.05",
        description=(
            "Minimum interval between Arduino angles commands. Lower values make "
            "MoveIt trajectories denser, but can make real Dynamixels buzz if each "
            "small waypoint resets the motor's time-based profile."
        ),
    )
    arduino_goal_completion_timeout_sec_arg = DeclareLaunchArgument(
        "arduino_goal_completion_timeout_sec",
        default_value="6.0",
        description=(
            "Seconds to wait for Arduino state feedback after the final sampled "
            "command. Keep this longer than the Arduino time-based move profile."
        ),
    )
    arduino_state_feedback_required_arg = DeclareLaunchArgument(
        "arduino_state_feedback_required",
        default_value="false",
        description=(
            "Require Arduino state stream packets and final-position feedback before "
            "accepting trajectory goals. Default false for hardware bring-up demos."
        ),
    )
    arduino_ready_state_packets_required_arg = DeclareLaunchArgument(
        "arduino_ready_state_packets_required",
        default_value="3",
        description="How many valid Arduino state packets are required before the bridge reports ready.",
    )
    arduino_startup_home_on_connect_arg = DeclareLaunchArgument(
        "arduino_startup_home_on_connect",
        default_value="false",
        description=(
            "Send Arduino home once after serial connect and wait for state packets. "
            "This moves real hardware, so keep false unless the arm is clear."
        ),
    )
    arduino_startup_home_ready_timeout_sec_arg = DeclareLaunchArgument(
        "arduino_startup_home_ready_timeout_sec",
        default_value="8.0",
        description="Seconds to wait for state packets after startup home.",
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
    use_local_obstacle_snapshot_arg = DeclareLaunchArgument(
        "use_local_obstacle_snapshot",
        default_value="false",
        description="Start a task-scoped point-cloud obstacle snapshot service.",
    )
    use_link_z_guard_arg = DeclareLaunchArgument(
        "use_link_z_guard",
        default_value="true",
        description="Stop/hold execution if critical end-effector links dip below the table guard height.",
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
    use_exact_grasp_pose_arg = DeclareLaunchArgument(
        "use_exact_grasp_pose",
        default_value="false",
        description="Forward selected grasp candidate poses to MTC pick/place.",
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
        default_value="false",
        description="Try alternate grasp modes when the first MTC pick/place plan fails.",
    )
    fallback_grasp_modes_arg = DeclareLaunchArgument(
        "fallback_grasp_modes",
        default_value="top_down",
        description="Comma-separated fallback grasp modes after the requested mode.",
    )
    fallback_to_sampled_grasps_arg = DeclareLaunchArgument(
        "fallback_to_sampled_grasps",
        default_value="false",
        description="Try sampled MTC grasps if exact YOLO grasp poses fail.",
    )
    max_grasp_attempts_arg = DeclareLaunchArgument(
        "max_grasp_attempts",
        default_value="1",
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
    label_grasp_preferences_arg = DeclareLaunchArgument(
        "label_grasp_preferences",
        default_value=(
            "cell_phone|cell phone|phone|mobile phone|remote_control|remote|"
            "remote control|tissue|comb|book|orange|oranges:top_down,front,side;"
            "cup|bottles|bottle|water bottle|drinks|mug|can:front,side"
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
        default_value="front",
        description="Default MTC grasp mode.",
    )
    max_solutions_arg = DeclareLaunchArgument(
        "max_solutions",
        default_value="1",
        description="Default maximum number of MTC solutions.",
    )
    angle_delta_arg = DeclareLaunchArgument(
        "angle_delta",
        default_value="6.283185",
        description="Yaw sampling step for sampled grasp candidates, in radians.",
    )
    front_angle_delta_arg = DeclareLaunchArgument(
        "front_angle_delta",
        default_value="0.0",
        description="Yaw sampling step used by MTC when grasp_mode is front, in radians.",
    )
    return_approximate_ik_solutions_arg = DeclareLaunchArgument(
        "return_approximate_ik_solutions",
        default_value="true",
        description="Allow bounded approximate IK solutions for MTC grasp/place stages.",
    )
    approximate_ik_position_tolerance_arg = DeclareLaunchArgument(
        "approximate_ik_position_tolerance",
        default_value="0.010",
        description="Maximum accepted approximate IK position error in meters.",
    )
    approximate_ik_orientation_tolerance_arg = DeclareLaunchArgument(
        "approximate_ik_orientation_tolerance",
        default_value="0.0872665",
        description="Maximum accepted approximate IK orientation error in radians.",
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
    realsense_apply_white_balance_arg = DeclareLaunchArgument(
        "realsense_apply_white_balance",
        default_value="true",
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
    realsense_base_x_arg = DeclareLaunchArgument(
        "realsense_base_x",
        default_value="0.0",
        description="Fine-tune RealSense data frame x offset from camera mesh, in meters.",
    )
    realsense_base_y_arg = DeclareLaunchArgument(
        "realsense_base_y",
        default_value="-0.042",
        description="Fine-tune RealSense data frame y offset from camera mesh, in meters.",
    )
    realsense_base_z_arg = DeclareLaunchArgument(
        "realsense_base_z",
        default_value="0.0",
        description="Fine-tune RealSense data frame z offset from camera mesh, in meters.",
    )
    realsense_base_roll_arg = DeclareLaunchArgument(
        "realsense_base_roll",
        default_value="0.0",
        description="Fine-tune RealSense data frame roll, in radians.",
    )
    realsense_base_pitch_arg = DeclareLaunchArgument(
        "realsense_base_pitch",
        default_value="0.0",
        description="Fine-tune RealSense data frame pitch, in radians.",
    )
    realsense_base_yaw_arg = DeclareLaunchArgument(
        "realsense_base_yaw",
        default_value="-1.570796",
        description="Fine-tune RealSense data frame yaw, in radians.",
    )
    use_workspace_table_arg = DeclareLaunchArgument(
        "use_workspace_table",
        default_value="false",
        description=(
            "Add the tabletop collision object to the planning scene. Disabled by "
            "default for Fusion CAD bring-up until the real table pose is measured."
        ),
    )
    workspace_floor_enabled_arg = DeclareLaunchArgument(
        "workspace_floor_enabled",
        default_value="true",
        description="Add a wide lower guard plane to the planning scene.",
    )
    workspace_floor_z_arg = DeclareLaunchArgument(
        "workspace_floor_z",
        default_value="-0.201",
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
    base_yaw_joint_x_arg = DeclareLaunchArgument(
        "base_yaw_joint_x",
        default_value="0.01425",
        description="Base yaw joint x origin relative to base_motor_link, in meters.",
    )
    base_yaw_joint_y_arg = DeclareLaunchArgument(
        "base_yaw_joint_y",
        default_value="-0.02",
        description="Base yaw joint y origin relative to base_motor_link, in meters.",
    )
    base_yaw_joint_z_arg = DeclareLaunchArgument(
        "base_yaw_joint_z",
        default_value="-0.006",
        description="Base yaw joint z origin relative to base_motor_link, in meters.",
    )
    wrist_pitch_joint_y_shortening_arg = DeclareLaunchArgument(
        "wrist_pitch_joint_y_shortening",
        default_value="0.0",
        description=(
            "Temporary reach-study offset that moves joint 6 toward joint 5, in meters. "
            "Set to 0.070 to preview a 7 cm shorter link before changing CAD."
        ),
    )
    gripper_tcp_x_arg = DeclareLaunchArgument(
        "gripper_tcp_x",
        default_value="0.0",
        description="Gripper TCP x offset from the gripper motor/mount frame, in meters.",
    )
    gripper_tcp_y_arg = DeclareLaunchArgument(
        "gripper_tcp_y",
        default_value="-0.070",
        description="Gripper TCP y offset from the gripper motor/mount frame, in meters.",
    )
    gripper_tcp_z_arg = DeclareLaunchArgument(
        "gripper_tcp_z",
        default_value="0.020",
        description="Gripper TCP z offset from the gripper motor/mount frame, in meters.",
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
        default_value="false",
        description=(
            "Publish a filtered planning cloud that removes recognized target objects "
            "before MoveIt Octomap consumes it. Keep this off when MoveIt Octomap is disabled."
        ),
    )
    planning_point_cloud_topic_arg = DeclareLaunchArgument(
        "planning_point_cloud_topic",
        default_value="/d435if/planning_points",
        description="Filtered point cloud topic for optional MoveIt Octomap input.",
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
    pointcloud_filter_exclude_labels_arg = DeclareLaunchArgument(
        "pointcloud_filter_exclude_labels",
        default_value="all",
        description="Recognized object labels removed from the planning cloud.",
    )
    pointcloud_filter_detection_max_age_sec_arg = DeclareLaunchArgument(
        "pointcloud_filter_detection_max_age_sec",
        default_value="10.0",
        description="How long the planning cloud filter keeps the last non-empty recognized target.",
    )
    pointcloud_filter_near_self_enabled_arg = DeclareLaunchArgument(
        "pointcloud_filter_near_self_enabled",
        default_value="true",
        description=(
            "Remove the close lower image band from the planning cloud so the "
            "wrist gripper does not enter MoveIt's Octomap."
        ),
    )
    pointcloud_filter_near_self_y_min_arg = DeclareLaunchArgument(
        "pointcloud_filter_near_self_y_min",
        default_value="0.055",
        description=(
            "Camera optical-frame y threshold for near self filtering. Positive y "
            "is down in the image."
        ),
    )
    pointcloud_filter_near_self_z_max_arg = DeclareLaunchArgument(
        "pointcloud_filter_near_self_z_max",
        default_value="0.350",
        description="Camera optical-frame forward distance for near self filtering.",
    )
    pointcloud_filter_ignore_right_fraction_arg = DeclareLaunchArgument(
        "pointcloud_filter_ignore_right_fraction",
        default_value="0.40",
        description="Right-side image-column fraction ignored in the bottom-right planning cloud crop.",
    )
    pointcloud_filter_ignore_right_bottom_fraction_arg = DeclareLaunchArgument(
        "pointcloud_filter_ignore_right_bottom_fraction",
        default_value="0.18",
        description="Bottom image-row fraction used with pointcloud_filter_ignore_right_fraction.",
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
    local_obstacle_snapshot_service_arg = DeclareLaunchArgument(
        "local_obstacle_snapshot_service",
        default_value="/snapshot_local_obstacles",
        description="Trigger service that applies task-scoped local obstacle boxes.",
    )
    local_obstacle_exclusion_topic_arg = DeclareLaunchArgument(
        "local_obstacle_exclusion_topic",
        default_value="/local_obstacle_exclusion_targets",
        description="Selected target topic used to remove target points from local obstacle snapshots.",
    )
    local_obstacle_clear_service_arg = DeclareLaunchArgument(
        "local_obstacle_clear_service",
        default_value="/clear_local_obstacles",
        description="Trigger service that removes task-scoped local obstacle boxes.",
    )
    local_obstacle_voxel_size_arg = DeclareLaunchArgument(
        "local_obstacle_voxel_size",
        default_value="0.015",
        description="Collision box voxel size for task-scoped local obstacle boxes.",
    )
    local_obstacle_box_padding_arg = DeclareLaunchArgument(
        "local_obstacle_box_padding",
        default_value="0.002",
        description="Extra padding for task-scoped local obstacle boxes.",
    )
    local_obstacle_max_boxes_arg = DeclareLaunchArgument(
        "local_obstacle_max_boxes",
        default_value="800",
        description="Maximum task-scoped local obstacle boxes.",
    )
    local_obstacle_min_points_arg = DeclareLaunchArgument(
        "local_obstacle_min_points",
        default_value="40",
        description="Minimum ROI points required for a local obstacle snapshot.",
    )
    local_obstacle_ignore_bottom_fraction_arg = DeclareLaunchArgument(
        "local_obstacle_ignore_bottom_fraction",
        default_value="0.10",
        description="Bottom image-row fraction ignored by local obstacle snapshots.",
    )
    local_obstacle_ignore_right_fraction_arg = DeclareLaunchArgument(
        "local_obstacle_ignore_right_fraction",
        default_value="0.40",
        description="Right-side image-column fraction ignored in the bottom-right local obstacle crop.",
    )
    local_obstacle_ignore_right_bottom_fraction_arg = DeclareLaunchArgument(
        "local_obstacle_ignore_right_bottom_fraction",
        default_value="0.18",
        description="Bottom image-row fraction used with local_obstacle_ignore_right_fraction.",
    )
    local_obstacle_exclusion_radius_arg = DeclareLaunchArgument(
        "local_obstacle_exclusion_radius",
        default_value="0.140",
        description="XY radius around detected target excluded from local obstacles.",
    )
    local_obstacle_exclusion_z_below_arg = DeclareLaunchArgument(
        "local_obstacle_exclusion_z_below",
        default_value="0.160",
        description="Meters below detected target excluded from local obstacles.",
    )
    local_obstacle_exclusion_z_above_arg = DeclareLaunchArgument(
        "local_obstacle_exclusion_z_above",
        default_value="0.180",
        description="Meters above detected target excluded from local obstacles.",
    )
    local_obstacle_use_candidate_shape_exclusion_arg = DeclareLaunchArgument(
        "local_obstacle_use_candidate_shape_exclusion",
        default_value="true",
        description="Use grasp candidate object_size/object_yaw to remove target-shaped local obstacle points.",
    )
    local_obstacle_exclusion_shape_padding_xy_arg = DeclareLaunchArgument(
        "local_obstacle_exclusion_shape_padding_xy",
        default_value="0.040",
        description="XY padding around target object size for shaped local obstacle exclusion.",
    )
    local_obstacle_exclusion_shape_padding_z_arg = DeclareLaunchArgument(
        "local_obstacle_exclusion_shape_padding_z",
        default_value="0.040",
        description="Z padding around target object size for shaped local obstacle exclusion.",
    )
    local_obstacle_snapshot_timeout_sec_arg = DeclareLaunchArgument(
        "local_obstacle_snapshot_timeout_sec",
        default_value="1.5",
        description="Seconds task nodes wait for local obstacle snapshot capture.",
    )
    local_obstacle_fail_on_error_arg = DeclareLaunchArgument(
        "local_obstacle_fail_on_error",
        default_value="false",
        description="Fail task requests if local obstacle snapshot capture fails.",
    )
    environment_map_dir_arg = DeclareLaunchArgument(
        "environment_map_dir",
        default_value="/home/ascroid/robot_ws/task_logs/environment_maps",
        description="Directory where environment scan maps are saved and loaded.",
    )
    environment_scan_pose_names_arg = DeclareLaunchArgument(
        "environment_scan_pose_names",
        default_value="sweep_left,sweep_center_high,sweep_right",
        description="Comma-separated named poses used by automatic environment scan.",
    )
    environment_scan_point_cloud_topic_arg = DeclareLaunchArgument(
        "environment_scan_point_cloud_topic",
        default_value="/camera/camera/depth/color/points",
        description=(
            "PointCloud2 topic recorded by the environment scan. Use the raw "
            "RealSense cloud by default so mapping does not depend on the optional "
            "planning point-cloud filter."
        ),
    )
    environment_scan_storage_voxel_size_arg = DeclareLaunchArgument(
        "environment_scan_storage_voxel_size",
        default_value="0.005",
        description="Saved map downsample size in meters.",
    )
    environment_scan_live_preview_enabled_arg = DeclareLaunchArgument(
        "environment_scan_live_preview_enabled",
        default_value="true",
        description="Publish the accumulated environment scan map live for RViz.",
    )
    environment_scan_live_preview_topic_arg = DeclareLaunchArgument(
        "environment_scan_live_preview_topic",
        default_value="/environment_scan_preview_cloud",
        description="PointCloud2 topic for live environment scan preview.",
    )
    environment_scan_live_preview_rate_hz_arg = DeclareLaunchArgument(
        "environment_scan_live_preview_rate_hz",
        default_value="2.0",
        description="Publish rate for live environment scan preview.",
    )
    environment_scan_live_preview_voxel_size_arg = DeclareLaunchArgument(
        "environment_scan_live_preview_voxel_size",
        default_value="0.015",
        description="Live preview downsample size in meters.",
    )
    environment_scan_live_preview_max_points_arg = DeclareLaunchArgument(
        "environment_scan_live_preview_max_points",
        default_value="120000",
        description="Maximum points per live environment scan preview cloud.",
    )
    environment_scan_max_points_per_cloud_arg = DeclareLaunchArgument(
        "environment_scan_max_points_per_cloud",
        default_value="120000",
        description="Maximum points kept from each incoming environment scan cloud.",
    )
    environment_scan_max_total_points_arg = DeclareLaunchArgument(
        "environment_scan_max_total_points",
        default_value="0",
        description="Maximum raw points retained for one environment scan. Use 0 for unlimited.",
    )
    environment_scan_ignore_bottom_fraction_arg = DeclareLaunchArgument(
        "environment_scan_ignore_bottom_fraction",
        default_value="0.10",
        description="Fraction of bottom image rows ignored when recording organized PointCloud2 maps.",
    )
    environment_scan_motion_only_arg = DeclareLaunchArgument(
        "environment_scan_motion_only",
        default_value="false",
        description="Preview scan poses without saving point-cloud maps.",
    )
    environment_map_path_arg = DeclareLaunchArgument(
        "environment_map_path",
        default_value="",
        description="Specific environment map metadata YAML. Empty loads latest in environment_map_dir.",
    )
    environment_map_voxel_size_arg = DeclareLaunchArgument(
        "environment_map_voxel_size",
        default_value="0.025",
        description="Collision voxel size used when applying a saved environment map.",
    )
    environment_map_box_padding_arg = DeclareLaunchArgument(
        "environment_map_box_padding",
        default_value="0.002",
        description="Padding added to each loaded environment collision box.",
    )
    environment_map_max_boxes_arg = DeclareLaunchArgument(
        "environment_map_max_boxes",
        default_value="500",
        description="Maximum loaded environment collision boxes.",
    )
    environment_map_auto_apply_arg = DeclareLaunchArgument(
        "environment_map_auto_apply",
        default_value="false",
        description="Automatically apply the latest saved environment map after startup.",
    )
    workspace_filter_enabled_arg = DeclareLaunchArgument(
        "workspace_filter_enabled",
        default_value="true",
        description="Drop point-cloud/map points outside the robot arm's reachable workspace.",
    )
    workspace_x_min_arg = DeclareLaunchArgument("workspace_x_min", default_value="-0.25")
    workspace_x_max_arg = DeclareLaunchArgument("workspace_x_max", default_value="0.75")
    workspace_y_min_arg = DeclareLaunchArgument("workspace_y_min", default_value="-0.55")
    workspace_y_max_arg = DeclareLaunchArgument("workspace_y_max", default_value="0.75")
    workspace_z_min_arg = DeclareLaunchArgument("workspace_z_min", default_value="0.02")
    workspace_z_max_arg = DeclareLaunchArgument("workspace_z_max", default_value="0.85")
    workspace_max_xy_radius_arg = DeclareLaunchArgument(
        "workspace_max_xy_radius",
        default_value="0.80",
        description="Maximum horizontal distance kept in environment point clouds.",
    )
    workspace_max_3d_radius_arg = DeclareLaunchArgument(
        "workspace_max_3d_radius",
        default_value="1.00",
        description="Maximum 3D distance kept in environment point clouds.",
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
            "arduino_serial_connect_attempts": LaunchConfiguration(
                "arduino_serial_connect_attempts"
            ),
            "arduino_serial_connect_retry_delay_sec": LaunchConfiguration(
                "arduino_serial_connect_retry_delay_sec"
            ),
            "arduino_serial_open_settle_sec": LaunchConfiguration(
                "arduino_serial_open_settle_sec"
            ),
            "arduino_state_stream_interval_ms": LaunchConfiguration(
                "arduino_state_stream_interval_ms"
            ),
            "arduino_gripper_close_pwm_raw": LaunchConfiguration(
                "arduino_gripper_close_pwm_raw"
            ),
            "arduino_action_profile_move_time_ms": LaunchConfiguration(
                "arduino_action_profile_move_time_ms"
            ),
            "arduino_action_profile_acc_time_ms": LaunchConfiguration(
                "arduino_action_profile_acc_time_ms"
            ),
            "arduino_dry_run": LaunchConfiguration("arduino_dry_run"),
            "arduino_trajectory_mode": LaunchConfiguration("arduino_trajectory_mode"),
            "arduino_command_interval_sec": LaunchConfiguration("arduino_command_interval_sec"),
            "arduino_goal_completion_timeout_sec": LaunchConfiguration(
                "arduino_goal_completion_timeout_sec"
            ),
            "arduino_state_feedback_required": LaunchConfiguration("arduino_state_feedback_required"),
            "arduino_ready_state_packets_required": LaunchConfiguration("arduino_ready_state_packets_required"),
            "arduino_startup_home_on_connect": LaunchConfiguration(
                "arduino_startup_home_on_connect"
            ),
            "arduino_startup_home_ready_timeout_sec": LaunchConfiguration(
                "arduino_startup_home_ready_timeout_sec"
            ),
            "arduino_use_joint_offsets": LaunchConfiguration("arduino_use_joint_offsets"),
            "arduino_open_loop_joint_state_tracking": LaunchConfiguration("arduino_open_loop_joint_state_tracking"),
            "upper_arm_length": LaunchConfiguration("upper_arm_length"),
            "forearm_to_ee_length": LaunchConfiguration("forearm_to_ee_length"),
            "base_yaw_joint_x": LaunchConfiguration("base_yaw_joint_x"),
            "base_yaw_joint_y": LaunchConfiguration("base_yaw_joint_y"),
            "base_yaw_joint_z": LaunchConfiguration("base_yaw_joint_z"),
            "wrist_pitch_joint_y_shortening": LaunchConfiguration(
                "wrist_pitch_joint_y_shortening"
            ),
            "gripper_tcp_x": LaunchConfiguration("gripper_tcp_x"),
            "gripper_tcp_y": LaunchConfiguration("gripper_tcp_y"),
            "gripper_tcp_z": LaunchConfiguration("gripper_tcp_z"),
            "realsense_base_x": LaunchConfiguration("realsense_base_x"),
            "realsense_base_y": LaunchConfiguration("realsense_base_y"),
            "realsense_base_z": LaunchConfiguration("realsense_base_z"),
            "realsense_base_roll": LaunchConfiguration("realsense_base_roll"),
            "realsense_base_pitch": LaunchConfiguration("realsense_base_pitch"),
            "realsense_base_yaw": LaunchConfiguration("realsense_base_yaw"),
            "realsense_color_profile": LaunchConfiguration("realsense_color_profile"),
            "realsense_depth_profile": LaunchConfiguration("realsense_depth_profile"),
            "realsense_ordered_pointcloud": LaunchConfiguration("realsense_ordered_pointcloud"),
            "realsense_apply_white_balance": LaunchConfiguration(
                "realsense_apply_white_balance"
            ),
            "realsense_camera_node_name": LaunchConfiguration("realsense_camera_node_name"),
            "realsense_enable_auto_white_balance": LaunchConfiguration(
                "realsense_enable_auto_white_balance"
            ),
            "realsense_white_balance": LaunchConfiguration("realsense_white_balance"),
            "realsense_option_timeout_sec": LaunchConfiguration("realsense_option_timeout_sec"),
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
            "angle_delta": LaunchConfiguration("angle_delta"),
            "front_angle_delta": LaunchConfiguration("front_angle_delta"),
            "return_approximate_ik_solutions": LaunchConfiguration(
                "return_approximate_ik_solutions"
            ),
            "approximate_ik_position_tolerance": LaunchConfiguration(
                "approximate_ik_position_tolerance"
            ),
            "approximate_ik_orientation_tolerance": LaunchConfiguration(
                "approximate_ik_orientation_tolerance"
            ),
            "upper_arm_length": LaunchConfiguration("upper_arm_length"),
            "forearm_to_ee_length": LaunchConfiguration("forearm_to_ee_length"),
            "base_yaw_joint_x": LaunchConfiguration("base_yaw_joint_x"),
            "base_yaw_joint_y": LaunchConfiguration("base_yaw_joint_y"),
            "base_yaw_joint_z": LaunchConfiguration("base_yaw_joint_z"),
            "wrist_pitch_joint_y_shortening": LaunchConfiguration(
                "wrist_pitch_joint_y_shortening"
            ),
            "gripper_tcp_x": LaunchConfiguration("gripper_tcp_x"),
            "gripper_tcp_y": LaunchConfiguration("gripper_tcp_y"),
            "gripper_tcp_z": LaunchConfiguration("gripper_tcp_z"),
            "realsense_base_x": LaunchConfiguration("realsense_base_x"),
            "realsense_base_y": LaunchConfiguration("realsense_base_y"),
            "realsense_base_z": LaunchConfiguration("realsense_base_z"),
            "realsense_base_roll": LaunchConfiguration("realsense_base_roll"),
            "realsense_base_pitch": LaunchConfiguration("realsense_base_pitch"),
            "realsense_base_yaw": LaunchConfiguration("realsense_base_yaw"),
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
            "object_size_use_depth_points": LaunchConfiguration("object_size_use_depth_points"),
            "object_size_depth_tolerance": LaunchConfiguration("object_size_depth_tolerance"),
            "object_yaw_min_aspect_ratio": LaunchConfiguration("object_yaw_min_aspect_ratio"),
            "min_object_height": LaunchConfiguration("min_object_height"),
            "grasp_mode": LaunchConfiguration("grasp_mode"),
            "use_exact_grasp_pose": LaunchConfiguration("use_exact_grasp_pose"),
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
            "angle_delta": LaunchConfiguration("angle_delta"),
            "min_detection_hits": LaunchConfiguration("min_detection_hits"),
            "detection_settle_time": LaunchConfiguration("detection_settle_time"),
            "label_grasp_preferences": LaunchConfiguration("label_grasp_preferences"),
            "grasp_dataset_log_enabled": LaunchConfiguration("grasp_dataset_log_enabled"),
            "grasp_dataset_dir": LaunchConfiguration("grasp_dataset_dir"),
            "object_memory_path": LaunchConfiguration("object_memory_path"),
            "target_frame": LaunchConfiguration("target_frame"),
            "confidence_threshold": LaunchConfiguration("confidence_threshold"),
            "publish_rate_hz": LaunchConfiguration("publish_rate_hz"),
            "yolo_detection_enabled": LaunchConfiguration("yolo_detection_enabled"),
            "manage_yolo_detection": LaunchConfiguration("manage_yolo_detection"),
            "yolo_detection_enable_service": LaunchConfiguration("yolo_detection_enable_service"),
            "manage_yolo_target_labels": LaunchConfiguration("manage_yolo_target_labels"),
            "yolo_target_parameter_service": LaunchConfiguration(
                "yolo_target_parameter_service"
            ),
            "use_image_viewer": LaunchConfiguration("use_image_viewer"),
            "use_tf_monitor": "true",
            "use_pipeline_obstacle_monitor": "false",
            "use_grpc_spring_bridge": LaunchConfiguration("use_grpc_spring_bridge"),
            "spring_grpc_host": LaunchConfiguration("spring_grpc_host"),
            "use_secure_channel": LaunchConfiguration("use_secure_channel"),
            "robot_id": LaunchConfiguration("robot_id"),
            "idle_heartbeat_interval_sec": LaunchConfiguration("idle_heartbeat_interval_sec"),
            "idle_after_terminal_delay_sec": LaunchConfiguration("idle_after_terminal_delay_sec"),
            "spring_event_log_path": LaunchConfiguration("spring_event_log_path"),
            "local_obstacle_snapshot_enabled": LaunchConfiguration(
                "use_local_obstacle_snapshot"
            ),
            "local_obstacle_snapshot_service": LaunchConfiguration(
                "local_obstacle_snapshot_service"
            ),
            "local_obstacle_exclusion_topic": LaunchConfiguration(
                "local_obstacle_exclusion_topic"
            ),
            "local_obstacle_clear_service": LaunchConfiguration("local_obstacle_clear_service"),
            "local_obstacle_snapshot_timeout_sec": LaunchConfiguration(
                "local_obstacle_snapshot_timeout_sec"
            ),
            "local_obstacle_fail_on_error": LaunchConfiguration(
                "local_obstacle_fail_on_error"
            ),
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
            "base_yaw_joint_x": LaunchConfiguration("base_yaw_joint_x"),
            "base_yaw_joint_y": LaunchConfiguration("base_yaw_joint_y"),
            "base_yaw_joint_z": LaunchConfiguration("base_yaw_joint_z"),
            "wrist_pitch_joint_y_shortening": LaunchConfiguration(
                "wrist_pitch_joint_y_shortening"
            ),
            "gripper_tcp_x": LaunchConfiguration("gripper_tcp_x"),
            "gripper_tcp_y": LaunchConfiguration("gripper_tcp_y"),
            "gripper_tcp_z": LaunchConfiguration("gripper_tcp_z"),
            "realsense_base_x": LaunchConfiguration("realsense_base_x"),
            "realsense_base_y": LaunchConfiguration("realsense_base_y"),
            "realsense_base_z": LaunchConfiguration("realsense_base_z"),
            "realsense_base_roll": LaunchConfiguration("realsense_base_roll"),
            "realsense_base_pitch": LaunchConfiguration("realsense_base_pitch"),
            "realsense_base_yaw": LaunchConfiguration("realsense_base_yaw"),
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
                "workspace_filter_enabled": ParameterValue(
                    LaunchConfiguration("workspace_filter_enabled"), value_type=bool
                ),
                "workspace_x_min": ParameterValue(
                    LaunchConfiguration("workspace_x_min"), value_type=float
                ),
                "workspace_x_max": ParameterValue(
                    LaunchConfiguration("workspace_x_max"), value_type=float
                ),
                "workspace_y_min": ParameterValue(
                    LaunchConfiguration("workspace_y_min"), value_type=float
                ),
                "workspace_y_max": ParameterValue(
                    LaunchConfiguration("workspace_y_max"), value_type=float
                ),
                "workspace_z_min": ParameterValue(
                    LaunchConfiguration("workspace_z_min"), value_type=float
                ),
                "workspace_z_max": ParameterValue(
                    LaunchConfiguration("workspace_z_max"), value_type=float
                ),
                "workspace_max_xy_radius": ParameterValue(
                    LaunchConfiguration("workspace_max_xy_radius"), value_type=float
                ),
                "workspace_max_3d_radius": ParameterValue(
                    LaunchConfiguration("workspace_max_3d_radius"), value_type=float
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
                "near_self_filter_enabled": ParameterValue(
                    LaunchConfiguration("pointcloud_filter_near_self_enabled"),
                    value_type=bool,
                ),
                "near_self_y_min": ParameterValue(
                    LaunchConfiguration("pointcloud_filter_near_self_y_min"),
                    value_type=float,
                ),
                "near_self_z_max": ParameterValue(
                    LaunchConfiguration("pointcloud_filter_near_self_z_max"),
                    value_type=float,
                ),
                "ignore_right_fraction": ParameterValue(
                    LaunchConfiguration("pointcloud_filter_ignore_right_fraction"),
                    value_type=float,
                ),
                "ignore_right_bottom_fraction": ParameterValue(
                    LaunchConfiguration("pointcloud_filter_ignore_right_bottom_fraction"),
                    value_type=float,
                ),
                "exclude_labels": LaunchConfiguration("pointcloud_filter_exclude_labels"),
                "detection_max_age_sec": ParameterValue(
                    LaunchConfiguration("pointcloud_filter_detection_max_age_sec"),
                    value_type=float,
                ),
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
            "workspace_filter_enabled": LaunchConfiguration("workspace_filter_enabled"),
            "workspace_x_min": LaunchConfiguration("workspace_x_min"),
            "workspace_x_max": LaunchConfiguration("workspace_x_max"),
            "workspace_y_min": LaunchConfiguration("workspace_y_min"),
            "workspace_y_max": LaunchConfiguration("workspace_y_max"),
            "workspace_z_min": LaunchConfiguration("workspace_z_min"),
            "workspace_z_max": LaunchConfiguration("workspace_z_max"),
            "workspace_max_xy_radius": LaunchConfiguration("workspace_max_xy_radius"),
            "workspace_max_3d_radius": LaunchConfiguration("workspace_max_3d_radius"),
        }.items(),
        condition=IfCondition(LaunchConfiguration("use_static_obstacle_snapshot")),
    )
    local_obstacle_snapshot = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(static_obstacle_snapshot_launch),
        launch_arguments={
            "node_name": "local_obstacle_snapshot",
            "point_cloud_topic": LaunchConfiguration("obstacle_point_cloud_topic"),
            "target_frame": "base_link",
            "object_id": "local_pointcloud_obstacles",
            "snapshot_service": LaunchConfiguration("local_obstacle_snapshot_service"),
            "clear_service": LaunchConfiguration("local_obstacle_clear_service"),
            "target_exclusion_topic": LaunchConfiguration(
                "local_obstacle_exclusion_topic"
            ),
            "detection_topic": "/recognized_objects",
            "grasp_candidate_topic": "/grasp_candidates",
            "roi_x_min": LaunchConfiguration("obstacle_roi_x_min"),
            "roi_x_max": LaunchConfiguration("obstacle_roi_x_max"),
            "roi_y_min": LaunchConfiguration("obstacle_roi_y_min"),
            "roi_y_max": LaunchConfiguration("obstacle_roi_y_max"),
            "roi_z_min": LaunchConfiguration("obstacle_roi_z_min"),
            "roi_z_max": LaunchConfiguration("obstacle_roi_z_max"),
            "max_xy_radius": LaunchConfiguration("obstacle_max_xy_radius"),
            "max_3d_radius": LaunchConfiguration("obstacle_max_3d_radius"),
            "voxel_size": LaunchConfiguration("local_obstacle_voxel_size"),
            "box_padding": LaunchConfiguration("local_obstacle_box_padding"),
            "max_boxes": LaunchConfiguration("local_obstacle_max_boxes"),
            "min_points": LaunchConfiguration("local_obstacle_min_points"),
            "ignore_bottom_fraction": LaunchConfiguration(
                "local_obstacle_ignore_bottom_fraction"
            ),
            "ignore_right_fraction": LaunchConfiguration(
                "local_obstacle_ignore_right_fraction"
            ),
            "ignore_right_bottom_fraction": LaunchConfiguration(
                "local_obstacle_ignore_right_bottom_fraction"
            ),
            "exclude_detected_objects": "true",
            "exclude_labels": "all",
            "exclusion_radius": LaunchConfiguration("local_obstacle_exclusion_radius"),
            "exclusion_z_below": LaunchConfiguration("local_obstacle_exclusion_z_below"),
            "exclusion_z_above": LaunchConfiguration("local_obstacle_exclusion_z_above"),
            "use_candidate_shape_exclusion": LaunchConfiguration(
                "local_obstacle_use_candidate_shape_exclusion"
            ),
            "exclusion_shape_padding_xy": LaunchConfiguration(
                "local_obstacle_exclusion_shape_padding_xy"
            ),
            "exclusion_shape_padding_z": LaunchConfiguration(
                "local_obstacle_exclusion_shape_padding_z"
            ),
            "workspace_filter_enabled": LaunchConfiguration("workspace_filter_enabled"),
            "workspace_x_min": LaunchConfiguration("workspace_x_min"),
            "workspace_x_max": LaunchConfiguration("workspace_x_max"),
            "workspace_y_min": LaunchConfiguration("workspace_y_min"),
            "workspace_y_max": LaunchConfiguration("workspace_y_max"),
            "workspace_z_min": LaunchConfiguration("workspace_z_min"),
            "workspace_z_max": LaunchConfiguration("workspace_z_max"),
            "workspace_max_xy_radius": LaunchConfiguration("workspace_max_xy_radius"),
            "workspace_max_3d_radius": LaunchConfiguration("workspace_max_3d_radius"),
        }.items(),
        condition=IfCondition(LaunchConfiguration("use_local_obstacle_snapshot")),
    )
    environment_scan_recorder = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(environment_scan_recorder_launch),
        launch_arguments={
            "point_cloud_topic": LaunchConfiguration("environment_scan_point_cloud_topic"),
            "target_frame": "base_link",
            "scan_pose_names": LaunchConfiguration("environment_scan_pose_names"),
            "map_dir": LaunchConfiguration("environment_map_dir"),
            "storage_voxel_size": LaunchConfiguration("environment_scan_storage_voxel_size"),
            "live_preview_enabled": LaunchConfiguration(
                "environment_scan_live_preview_enabled"
            ),
            "live_preview_topic": LaunchConfiguration("environment_scan_live_preview_topic"),
            "live_preview_rate_hz": LaunchConfiguration(
                "environment_scan_live_preview_rate_hz"
            ),
            "live_preview_voxel_size": LaunchConfiguration(
                "environment_scan_live_preview_voxel_size"
            ),
            "live_preview_max_points": LaunchConfiguration(
                "environment_scan_live_preview_max_points"
            ),
            "max_points_per_cloud": LaunchConfiguration(
                "environment_scan_max_points_per_cloud"
            ),
            "max_total_points": LaunchConfiguration("environment_scan_max_total_points"),
            "ignore_bottom_fraction": LaunchConfiguration(
                "environment_scan_ignore_bottom_fraction"
            ),
            "motion_only": LaunchConfiguration("environment_scan_motion_only"),
            "workspace_filter_enabled": LaunchConfiguration("workspace_filter_enabled"),
            "workspace_x_min": LaunchConfiguration("workspace_x_min"),
            "workspace_x_max": LaunchConfiguration("workspace_x_max"),
            "workspace_y_min": LaunchConfiguration("workspace_y_min"),
            "workspace_y_max": LaunchConfiguration("workspace_y_max"),
            "workspace_z_min": LaunchConfiguration("workspace_z_min"),
            "workspace_z_max": LaunchConfiguration("workspace_z_max"),
            "workspace_max_xy_radius": LaunchConfiguration("workspace_max_xy_radius"),
            "workspace_max_3d_radius": LaunchConfiguration("workspace_max_3d_radius"),
        }.items(),
        condition=IfCondition(LaunchConfiguration("use_environment_scan_recorder")),
    )
    environment_map_collision_loader = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(environment_map_collision_loader_launch),
        launch_arguments={
            "map_path": LaunchConfiguration("environment_map_path"),
            "map_dir": LaunchConfiguration("environment_map_dir"),
            "target_frame": "base_link",
            "voxel_size": LaunchConfiguration("environment_map_voxel_size"),
            "box_padding": LaunchConfiguration("environment_map_box_padding"),
            "max_boxes": LaunchConfiguration("environment_map_max_boxes"),
            "auto_apply_on_start": LaunchConfiguration("environment_map_auto_apply"),
            "workspace_filter_enabled": LaunchConfiguration("workspace_filter_enabled"),
            "workspace_x_min": LaunchConfiguration("workspace_x_min"),
            "workspace_x_max": LaunchConfiguration("workspace_x_max"),
            "workspace_y_min": LaunchConfiguration("workspace_y_min"),
            "workspace_y_max": LaunchConfiguration("workspace_y_max"),
            "workspace_z_min": LaunchConfiguration("workspace_z_min"),
            "workspace_z_max": LaunchConfiguration("workspace_z_max"),
            "workspace_max_xy_radius": LaunchConfiguration("workspace_max_xy_radius"),
            "workspace_max_3d_radius": LaunchConfiguration("workspace_max_3d_radius"),
        }.items(),
        condition=IfCondition(LaunchConfiguration("use_environment_map_collision_loader")),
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
                    "gripper_mount_link",
                ],
                "hold_topic": "/arm_controller/joint_trajectory",
                "stop_service": "/stop_motion",
                "status_topic": "/link_z_guard_status",
            }
        ],
        condition=IfCondition(LaunchConfiguration("use_link_z_guard")),
    )
    realsense_tf_tuner = Node(
        package="parametric_arm_control",
        executable="realsense_tf_tuner",
        name="realsense_tf_tuner",
        output="screen",
        parameters=[
            {
                "parent_frame": "d435if_camera_link",
                "child_frame": "camera_link",
                "x": ParameterValue(
                    LaunchConfiguration("realsense_base_x"), value_type=float
                ),
                "y": ParameterValue(
                    LaunchConfiguration("realsense_base_y"), value_type=float
                ),
                "z": ParameterValue(
                    LaunchConfiguration("realsense_base_z"), value_type=float
                ),
                "roll": ParameterValue(
                    LaunchConfiguration("realsense_base_roll"), value_type=float
                ),
                "pitch": ParameterValue(
                    LaunchConfiguration("realsense_base_pitch"), value_type=float
                ),
                "yaw": ParameterValue(
                    LaunchConfiguration("realsense_base_yaw"), value_type=float
                ),
                "publish_rate_hz": 20.0,
            }
        ],
        condition=IfCondition(LaunchConfiguration("use_realsense_tf_tuner")),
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
            use_realsense_tf_tuner_arg,
            use_environment_scan_recorder_arg,
            use_environment_map_collision_loader_arg,
            use_ros2_control_arg,
            use_arduino_bridge_arg,
            arduino_serial_port_arg,
            arduino_serial_baudrate_arg,
            arduino_serial_connect_attempts_arg,
            arduino_serial_connect_retry_delay_sec_arg,
            arduino_serial_open_settle_sec_arg,
            arduino_state_stream_interval_ms_arg,
            arduino_gripper_close_pwm_raw_arg,
            arduino_action_profile_move_time_ms_arg,
            arduino_action_profile_acc_time_ms_arg,
            arduino_dry_run_arg,
            arduino_trajectory_mode_arg,
            arduino_command_interval_sec_arg,
            arduino_goal_completion_timeout_sec_arg,
            arduino_state_feedback_required_arg,
            arduino_ready_state_packets_required_arg,
            arduino_startup_home_on_connect_arg,
            arduino_startup_home_ready_timeout_sec_arg,
            arduino_use_joint_offsets_arg,
            arduino_open_loop_joint_state_tracking_arg,
            use_obstacle_monitor_arg,
            use_static_obstacle_snapshot_arg,
            use_local_obstacle_snapshot_arg,
            use_link_z_guard_arg,
            use_grpc_spring_bridge_arg,
            spring_grpc_host_arg,
            use_secure_channel_arg,
            robot_id_arg,
            idle_heartbeat_interval_sec_arg,
            idle_after_terminal_delay_sec_arg,
            spring_event_log_path_arg,
            link_z_guard_min_z_arg,
            model_path_arg,
            target_labels_arg,
            detection_mode_arg,
            publish_grasp_candidates_arg,
            object_size_use_depth_points_arg,
            object_size_depth_tolerance_arg,
            object_yaw_min_aspect_ratio_arg,
            min_object_height_arg,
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
            min_detection_hits_arg,
            detection_settle_time_arg,
            label_grasp_preferences_arg,
            grasp_dataset_log_enabled_arg,
            grasp_dataset_dir_arg,
            object_memory_path_arg,
            target_frame_arg,
            confidence_threshold_arg,
            publish_rate_hz_arg,
            yolo_detection_enabled_arg,
            manage_yolo_detection_arg,
            yolo_detection_enable_service_arg,
            manage_yolo_target_labels_arg,
            yolo_target_parameter_service_arg,
            execute_arg,
            execute_delay_arg,
            grasp_mode_arg,
            max_solutions_arg,
            angle_delta_arg,
            front_angle_delta_arg,
            return_approximate_ik_solutions_arg,
            approximate_ik_position_tolerance_arg,
            approximate_ik_orientation_tolerance_arg,
            realsense_color_profile_arg,
            realsense_depth_profile_arg,
            realsense_ordered_pointcloud_arg,
            realsense_apply_white_balance_arg,
            realsense_camera_node_name_arg,
            realsense_enable_auto_white_balance_arg,
            realsense_white_balance_arg,
            realsense_option_timeout_sec_arg,
            realsense_base_x_arg,
            realsense_base_y_arg,
            realsense_base_z_arg,
            realsense_base_roll_arg,
            realsense_base_pitch_arg,
            realsense_base_yaw_arg,
            use_workspace_table_arg,
            workspace_floor_enabled_arg,
            workspace_floor_z_arg,
            workspace_floor_size_x_arg,
            workspace_floor_size_y_arg,
            upper_arm_length_arg,
            forearm_to_ee_length_arg,
            base_yaw_joint_x_arg,
            base_yaw_joint_y_arg,
            base_yaw_joint_z_arg,
            wrist_pitch_joint_y_shortening_arg,
            gripper_tcp_x_arg,
            gripper_tcp_y_arg,
            gripper_tcp_z_arg,
            hybrid_planner_logic_arg,
            obstacle_point_cloud_topic_arg,
            use_planning_pointcloud_filter_arg,
            planning_point_cloud_topic_arg,
            pointcloud_filter_exclusion_radius_arg,
            pointcloud_filter_exclusion_z_below_arg,
            pointcloud_filter_exclusion_z_above_arg,
            pointcloud_filter_exclude_labels_arg,
            pointcloud_filter_detection_max_age_sec_arg,
            pointcloud_filter_near_self_enabled_arg,
            pointcloud_filter_near_self_y_min_arg,
            pointcloud_filter_near_self_z_max_arg,
            pointcloud_filter_ignore_right_fraction_arg,
            pointcloud_filter_ignore_right_bottom_fraction_arg,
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
            local_obstacle_snapshot_service_arg,
            local_obstacle_exclusion_topic_arg,
            local_obstacle_clear_service_arg,
            local_obstacle_voxel_size_arg,
            local_obstacle_box_padding_arg,
            local_obstacle_max_boxes_arg,
            local_obstacle_min_points_arg,
            local_obstacle_ignore_bottom_fraction_arg,
            local_obstacle_ignore_right_fraction_arg,
            local_obstacle_ignore_right_bottom_fraction_arg,
            local_obstacle_exclusion_radius_arg,
            local_obstacle_exclusion_z_below_arg,
            local_obstacle_exclusion_z_above_arg,
            local_obstacle_use_candidate_shape_exclusion_arg,
            local_obstacle_exclusion_shape_padding_xy_arg,
            local_obstacle_exclusion_shape_padding_z_arg,
            local_obstacle_snapshot_timeout_sec_arg,
            local_obstacle_fail_on_error_arg,
            environment_map_dir_arg,
            environment_scan_pose_names_arg,
            environment_scan_point_cloud_topic_arg,
            environment_scan_storage_voxel_size_arg,
            environment_scan_live_preview_enabled_arg,
            environment_scan_live_preview_topic_arg,
            environment_scan_live_preview_rate_hz_arg,
            environment_scan_live_preview_voxel_size_arg,
            environment_scan_live_preview_max_points_arg,
            environment_scan_max_points_per_cloud_arg,
            environment_scan_max_total_points_arg,
            environment_scan_ignore_bottom_fraction_arg,
            environment_scan_motion_only_arg,
            environment_map_path_arg,
            environment_map_voxel_size_arg,
            environment_map_box_padding_arg,
            environment_map_max_boxes_arg,
            environment_map_auto_apply_arg,
            workspace_filter_enabled_arg,
            workspace_x_min_arg,
            workspace_x_max_arg,
            workspace_y_min_arg,
            workspace_y_max_arg,
            workspace_z_min_arg,
            workspace_z_max_arg,
            workspace_max_xy_radius_arg,
            workspace_max_3d_radius_arg,
            moveit,
            mtc,
            vision,
            servo,
            hybrid_planning,
            planning_pointcloud_filter,
            obstacle_monitor,
            static_obstacle_snapshot,
            local_obstacle_snapshot,
            environment_scan_recorder,
            environment_map_collision_loader,
            link_z_guard,
            realsense_tf_tuner,
        ]
    )
