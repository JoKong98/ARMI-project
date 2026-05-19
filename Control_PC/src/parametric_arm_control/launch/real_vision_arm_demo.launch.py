import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def _arg(name: str, default_value: str, description: str):
    return DeclareLaunchArgument(
        name,
        default_value=default_value,
        description=description,
    )


def generate_launch_description():
    vision_arm_demo_launch = os.path.join(
        get_package_share_directory("parametric_arm_control"),
        "launch",
        "vision_arm_demo.launch.py",
    )

    passthrough_args = [
        _arg("model_path", "/home/ascroid/robot_ws/Control_PC/models/yolo_aug_10_best.pt", "YOLO model path."),
        _arg(
            "target_labels",
            "all",
            "Initial YOLO label filter. Task Manager normally overwrites this from the gRPC target_item.",
        ),
        _arg("confidence_threshold", "0.30", "YOLO confidence threshold."),
        _arg("use_rviz", "true", "Start RViz."),
        _arg("use_image_viewer", "true", "Start annotated image viewer."),
        _arg("execute", "true", "Execute planned MTC solutions by default."),
        _arg("execute_delay", "1.0", "Delay before executing a selected MTC solution."),
        _arg("arduino_serial_port", "/dev/ttyACM0", "Arduino serial device."),
        _arg("arduino_serial_baudrate", "115200", "Arduino serial baudrate."),
        _arg("arduino_serial_connect_attempts", "8", "How many times to retry opening Arduino serial."),
        _arg("arduino_serial_connect_retry_delay_sec", "1.5", "Seconds between Arduino serial open retries."),
        _arg("arduino_serial_open_settle_sec", "0.5", "Seconds to wait after opening Arduino serial."),
        _arg("arduino_state_stream_interval_ms", "200", "Arduino state stream interval in milliseconds."),
        _arg("arduino_gripper_close_pwm_raw", "400", "Raw PWM used while closing the gripper."),
        _arg(
            "arduino_action_profile_move_time_ms",
            "3000",
            "Higher values make MoveIt action trajectories slower.",
        ),
        _arg(
            "arduino_action_profile_acc_time_ms",
            "1500",
            "Higher values make MoveIt action acceleration gentler.",
        ),
        _arg("spring_grpc_host", "k14a208.p.ssafy.io:443", "Spring gRPC host:port."),
        _arg("use_secure_channel", "true", "Use TLS for Spring gRPC."),
        _arg("robot_id", "ROB-001", "Robot id registered with Spring."),
        _arg(
            "spring_event_log_path",
            "/home/ascroid/robot_ws/task_logs/spring_bridge_events.jsonl",
            "JSONL log path for Spring bridge queued/dequeued task events.",
        ),
        _arg(
            "object_memory_path",
            "/home/ascroid/robot_ws/task_logs/object_memory.json",
            "JSON file used to remember object origin poses for return-to-origin tasks.",
        ),
        _arg("yolo_detection_enabled", "false", "Start YOLO enabled before a task arrives."),
        _arg("enable_active_perception", "true", "Observe from front plus extra named view poses before declaring target missing."),
        _arg("active_view_pose_names", "front,top,left-to-right,right-to-left", "Comma-separated active perception poses in scan order."),
        _arg("return_object_view_pose_name", "return_object_view", "First named view pose for return-to-origin object detection."),
        _arg("active_view_detection_timeout", "3.0", "Seconds to observe detections at each active perception view."),
        _arg("retry_on_perception_errors", "false", "Do not repeat the whole task after all active perception views miss the target."),
        _arg("manage_yolo_detection", "true", "Enable YOLO only during task detection."),
        _arg("manage_yolo_target_labels", "true", "Update YOLO target_labels from each gRPC target_item."),
        _arg("object_size_use_depth_points", "true", "Estimate object collision size from YOLO mask/depth points."),
        _arg("object_size_depth_tolerance", "0.12", "Depth window around median object depth for object size estimation."),
        _arg("object_yaw_min_aspect_ratio", "1.20", "Minimum xy PCA aspect ratio before using object yaw."),
        _arg("min_object_height", "0.010", "Minimum reported object height for collision geometry."),
        _arg("return_approximate_ik_solutions", "true", "Allow bounded approximate IK solutions."),
        _arg("approximate_ik_position_tolerance", "0.010", "Approximate IK position tolerance in meters."),
        _arg("approximate_ik_orientation_tolerance", "0.0872665", "Approximate IK orientation tolerance in radians."),
        _arg("realsense_base_x", "-0.01", "RealSense mount x calibration."),
        _arg("realsense_base_y", "-0.010", "RealSense mount y calibration."),
        _arg("realsense_base_z", "-0.013", "RealSense mount z calibration."),
        _arg("realsense_base_roll", "0.0", "RealSense mount roll calibration."),
        _arg("realsense_base_pitch", "0.1522", "RealSense mount pitch calibration."),
        _arg("realsense_base_yaw", "-1.570796", "RealSense mount yaw calibration."),
        _arg("realsense_apply_white_balance", "true", "Apply fixed RealSense RGB white balance."),
        _arg("realsense_enable_auto_white_balance", "false", "Enable RealSense RGB auto white balance."),
        _arg("realsense_white_balance", "4600", "Fixed RealSense RGB white balance value."),
        _arg("realsense_option_timeout_sec", "20.0", "Seconds to wait for RealSense option service."),
    ]

    preset_values = {
        "target_frame": "base_link",
        "model_path": LaunchConfiguration("model_path"),
        "detection_mode": "segment",
        "target_labels": LaunchConfiguration("target_labels"),
        "confidence_threshold": LaunchConfiguration("confidence_threshold"),
        "use_hybrid_planning": "false",
        "use_realsense_camera": "true",
        "use_perception": "true",
        "use_mtc": "true",
        "use_planning_pointcloud_filter": "true",
        "pointcloud_filter_exclusion_radius": "0.085",
        "pointcloud_filter_exclusion_z_below": "0.040",
        "pointcloud_filter_exclusion_z_above": "0.120",
        "pointcloud_filter_voxel_size": "0.015",
        "use_obstacle_monitor": "false",
        "use_static_obstacle_snapshot": "false",
        "use_link_z_guard": "true",
        "link_z_guard_min_z": "0.025",
        "use_rviz": LaunchConfiguration("use_rviz"),
        "use_image_viewer": LaunchConfiguration("use_image_viewer"),
        "use_grpc_spring_bridge": "true",
        "spring_grpc_host": LaunchConfiguration("spring_grpc_host"),
        "use_secure_channel": LaunchConfiguration("use_secure_channel"),
        "robot_id": LaunchConfiguration("robot_id"),
        "spring_event_log_path": LaunchConfiguration("spring_event_log_path"),
        "object_memory_path": LaunchConfiguration("object_memory_path"),
        "use_ros2_control": "false",
        "use_arduino_bridge": "true",
        "arduino_serial_port": LaunchConfiguration("arduino_serial_port"),
        "arduino_serial_baudrate": LaunchConfiguration("arduino_serial_baudrate"),
        "arduino_serial_connect_attempts": LaunchConfiguration("arduino_serial_connect_attempts"),
        "arduino_serial_connect_retry_delay_sec": LaunchConfiguration(
            "arduino_serial_connect_retry_delay_sec"
        ),
        "arduino_serial_open_settle_sec": LaunchConfiguration("arduino_serial_open_settle_sec"),
        "arduino_state_stream_interval_ms": LaunchConfiguration("arduino_state_stream_interval_ms"),
        "arduino_gripper_close_pwm_raw": LaunchConfiguration("arduino_gripper_close_pwm_raw"),
        "arduino_action_profile_move_time_ms": LaunchConfiguration(
            "arduino_action_profile_move_time_ms"
        ),
        "arduino_action_profile_acc_time_ms": LaunchConfiguration(
            "arduino_action_profile_acc_time_ms"
        ),
        "arduino_dry_run": "false",
        "arduino_trajectory_mode": "timed_points",
        "arduino_command_interval_sec": "1.0",
        "arduino_state_feedback_required": "true",
        "arduino_ready_state_packets_required": "3",
        "arduino_use_joint_offsets": "true",
        "arduino_open_loop_joint_state_tracking": "false",
        "execute": LaunchConfiguration("execute"),
        "execute_delay": LaunchConfiguration("execute_delay"),
        "grasp_mode": "front",
        "fallback_grasp_modes": "front,top_down",
        "max_grasp_attempts": "4",
        "use_exact_grasp_pose": "false",
        "fallback_to_sampled_grasps": "true",
        "angle_delta": "0.523599",
        "front_angle_delta": "0.523599",
        "return_approximate_ik_solutions": LaunchConfiguration(
            "return_approximate_ik_solutions"
        ),
        "approximate_ik_position_tolerance": LaunchConfiguration(
            "approximate_ik_position_tolerance"
        ),
        "approximate_ik_orientation_tolerance": LaunchConfiguration(
            "approximate_ik_orientation_tolerance"
        ),
        "yolo_detection_enabled": LaunchConfiguration("yolo_detection_enabled"),
        "enable_active_perception": LaunchConfiguration("enable_active_perception"),
        "active_view_pose_names": LaunchConfiguration("active_view_pose_names"),
        "return_object_view_pose_name": LaunchConfiguration("return_object_view_pose_name"),
        "active_view_detection_timeout": LaunchConfiguration("active_view_detection_timeout"),
        "active_view_rotate_on_retry": "false",
        "retry_on_perception_errors": LaunchConfiguration("retry_on_perception_errors"),
        "manage_yolo_detection": LaunchConfiguration("manage_yolo_detection"),
        "manage_yolo_target_labels": LaunchConfiguration("manage_yolo_target_labels"),
        "object_size_use_depth_points": LaunchConfiguration("object_size_use_depth_points"),
        "object_size_depth_tolerance": LaunchConfiguration("object_size_depth_tolerance"),
        "object_yaw_min_aspect_ratio": LaunchConfiguration("object_yaw_min_aspect_ratio"),
        "min_object_height": LaunchConfiguration("min_object_height"),
        "realsense_base_x": LaunchConfiguration("realsense_base_x"),
        "realsense_base_y": LaunchConfiguration("realsense_base_y"),
        "realsense_base_z": LaunchConfiguration("realsense_base_z"),
        "realsense_base_roll": LaunchConfiguration("realsense_base_roll"),
        "realsense_base_pitch": LaunchConfiguration("realsense_base_pitch"),
        "realsense_base_yaw": LaunchConfiguration("realsense_base_yaw"),
        "realsense_apply_white_balance": LaunchConfiguration("realsense_apply_white_balance"),
        "realsense_enable_auto_white_balance": LaunchConfiguration(
            "realsense_enable_auto_white_balance"
        ),
        "realsense_white_balance": LaunchConfiguration("realsense_white_balance"),
        "realsense_option_timeout_sec": LaunchConfiguration("realsense_option_timeout_sec"),
    }

    include_demo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(vision_arm_demo_launch),
        launch_arguments=preset_values.items(),
    )

    return LaunchDescription([*passthrough_args, include_demo])
