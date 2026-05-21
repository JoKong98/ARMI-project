import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    package_share = get_package_share_directory("parametric_arm_control")
    config_file = os.path.join(package_share, "config", "task_manager.yaml")

    detection_topic_arg = DeclareLaunchArgument(
        "detection_topic",
        default_value="/recognized_objects",
        description="DetectedObjectArray topic from the Vision Manager.",
    )
    grasp_candidate_topic_arg = DeclareLaunchArgument(
        "grasp_candidate_topic",
        default_value="/grasp_candidates",
        description="GraspCandidateArray topic from the Vision Manager.",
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
    service_name_arg = DeclareLaunchArgument(
        "service_name",
        default_value="/control_task",
        description="Task Manager service exposed to the upper system adapter.",
    )
    event_topic_arg = DeclareLaunchArgument(
        "event_topic",
        default_value="/control_task_events",
        description="Task status event topic.",
    )
    pick_place_timeout_sec_arg = DeclareLaunchArgument(
        "pick_place_timeout_sec",
        default_value="120.0",
        description="Seconds to wait for the internal MTC pick/place service response.",
    )
    return_home_after_failure_arg = DeclareLaunchArgument(
        "return_home_after_failure",
        default_value="true",
        description="Move to the configured home pose before reporting final PICK_AND_DELIVER failure.",
    )
    retry_on_perception_errors_arg = DeclareLaunchArgument(
        "retry_on_perception_errors",
        default_value="false",
        description="Retry the whole task loop after perception failures when the request allows retries.",
    )
    execute_delay_arg = DeclareLaunchArgument(
        "execute_delay",
        default_value="0.0",
        description="Delay before executing the selected pick/place plan.",
    )
    min_score_arg = DeclareLaunchArgument(
        "min_score",
        default_value="0.40",
        description="Minimum score for target selection.",
    )
    grasp_mode_arg = DeclareLaunchArgument(
        "grasp_mode",
        default_value="front",
        description="Preferred grasp mode for task-manager pick attempts: front, top_down, or custom.",
    )
    use_grasp_candidates_arg = DeclareLaunchArgument(
        "use_grasp_candidates",
        default_value="true",
        description="Use grasp candidates to choose the MTC grasp mode.",
    )
    use_exact_grasp_pose_arg = DeclareLaunchArgument(
        "use_exact_grasp_pose",
        default_value="false",
        description="Forward the selected grasp candidate pose to the MTC pick/place service.",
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
    detection_timeout_arg = DeclareLaunchArgument(
        "detection_timeout",
        default_value="3.0",
        description="Seconds to wait for fresh detections during the task.",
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
    grasp_candidate_timeout_arg = DeclareLaunchArgument(
        "grasp_candidate_timeout",
        default_value="0.5",
        description="Seconds to wait for a fresh grasp candidate after target detection.",
    )
    angle_delta_arg = DeclareLaunchArgument(
        "angle_delta",
        default_value="6.283185",
        description="Yaw sampling step forwarded to MTC sampled grasps, in radians.",
    )
    min_detection_hits_arg = DeclareLaunchArgument(
        "min_detection_hits",
        default_value="1",
        description="Minimum matching detection frames before selecting a target.",
    )
    detection_settle_time_arg = DeclareLaunchArgument(
        "detection_settle_time",
        default_value="0.8",
        description="Minimum seconds to observe detections before early selection.",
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
    snapshot_image_topic_arg = DeclareLaunchArgument(
        "snapshot_image_topic",
        default_value="/recognized_objects/annotated_image",
        description="Annotated image topic used for task evidence snapshots.",
    )
    snapshot_dir_arg = DeclareLaunchArgument(
        "snapshot_dir",
        default_value="/home/ascroid/robot_ws/task_logs/snapshots",
        description="Directory where task evidence snapshots are stored.",
    )
    grasp_dataset_log_enabled_arg = DeclareLaunchArgument(
        "grasp_dataset_log_enabled",
        default_value="true",
        description="Write grasp attempt samples for later hardware success/failure labeling.",
    )
    grasp_dataset_dir_arg = DeclareLaunchArgument(
        "grasp_dataset_dir",
        default_value="/home/ascroid/robot_ws/task_logs/grasp_dataset",
        description="Directory where grasp learning JSONL samples are stored.",
    )
    object_memory_path_arg = DeclareLaunchArgument(
        "object_memory_path",
        default_value="/home/ascroid/robot_ws/task_logs/object_memory.json",
        description="JSON file used to remember object origin poses for RETURN_OBJECT_TO_ORIGIN.",
    )
    local_obstacle_snapshot_enabled_arg = DeclareLaunchArgument(
        "local_obstacle_snapshot_enabled",
        default_value="false",
        description="Capture a local point-cloud collision snapshot before pick/place planning.",
    )
    local_obstacle_snapshot_service_arg = DeclareLaunchArgument(
        "local_obstacle_snapshot_service",
        default_value="/snapshot_local_obstacles",
        description="Trigger service that applies the local point-cloud obstacle snapshot.",
    )
    local_obstacle_clear_service_arg = DeclareLaunchArgument(
        "local_obstacle_clear_service",
        default_value="/clear_local_obstacles",
        description="Trigger service that removes the local point-cloud obstacle snapshot.",
    )
    local_obstacle_snapshot_timeout_sec_arg = DeclareLaunchArgument(
        "local_obstacle_snapshot_timeout_sec",
        default_value="1.5",
        description="Seconds to wait for local obstacle snapshot capture.",
    )
    local_obstacle_clear_after_task_arg = DeclareLaunchArgument(
        "local_obstacle_clear_after_task",
        default_value="true",
        description="Clear the local obstacle snapshot after each task attempt.",
    )
    local_obstacle_fail_on_error_arg = DeclareLaunchArgument(
        "local_obstacle_fail_on_error",
        default_value="false",
        description="Fail the task when the local obstacle snapshot cannot be captured.",
    )

    node = Node(
        package="parametric_arm_control",
        executable="task_manager",
        name="control_task_manager",
        output="screen",
        parameters=[
            config_file,
            {
                "service_name": LaunchConfiguration("service_name"),
                "event_topic": LaunchConfiguration("event_topic"),
                "pick_place_timeout_sec": ParameterValue(
                    LaunchConfiguration("pick_place_timeout_sec"), value_type=float
                ),
                "return_home_after_failure": ParameterValue(
                    LaunchConfiguration("return_home_after_failure"), value_type=bool
                ),
                "retry_on_perception_errors": ParameterValue(
                    LaunchConfiguration("retry_on_perception_errors"), value_type=bool
                ),
                "detection_topic": LaunchConfiguration("detection_topic"),
                "grasp_candidate_topic": LaunchConfiguration("grasp_candidate_topic"),
                "manage_yolo_detection": ParameterValue(
                    LaunchConfiguration("manage_yolo_detection"), value_type=bool
                ),
                "yolo_detection_enable_service": LaunchConfiguration(
                    "yolo_detection_enable_service"
                ),
                "manage_yolo_target_labels": ParameterValue(
                    LaunchConfiguration("manage_yolo_target_labels"), value_type=bool
                ),
                "yolo_target_parameter_service": LaunchConfiguration(
                    "yolo_target_parameter_service"
                ),
                "execute_delay": ParameterValue(
                    LaunchConfiguration("execute_delay"), value_type=float
                ),
                "min_score": ParameterValue(
                    LaunchConfiguration("min_score"), value_type=float
                ),
                "grasp_mode": LaunchConfiguration("grasp_mode"),
                "use_grasp_candidates": ParameterValue(
                    LaunchConfiguration("use_grasp_candidates"), value_type=bool
                ),
                "use_exact_grasp_pose": ParameterValue(
                    LaunchConfiguration("use_exact_grasp_pose"), value_type=bool
                ),
                "enable_active_perception": ParameterValue(
                    LaunchConfiguration("enable_active_perception"), value_type=bool
                ),
                "active_view_pose_names": LaunchConfiguration("active_view_pose_names"),
                "active_view_pose_duration": ParameterValue(
                    LaunchConfiguration("active_view_pose_duration"), value_type=float
                ),
                "active_view_detection_timeout": ParameterValue(
                    LaunchConfiguration("active_view_detection_timeout"), value_type=float
                ),
                "detection_timeout": ParameterValue(
                    LaunchConfiguration("detection_timeout"), value_type=float
                ),
                "active_view_fail_on_motion_error": ParameterValue(
                    LaunchConfiguration("active_view_fail_on_motion_error"), value_type=bool
                ),
                "active_view_rotate_on_retry": ParameterValue(
                    LaunchConfiguration("active_view_rotate_on_retry"), value_type=bool
                ),
                "return_object_view_pose_name": LaunchConfiguration("return_object_view_pose_name"),
                "enable_grasp_fallback": ParameterValue(
                    LaunchConfiguration("enable_grasp_fallback"), value_type=bool
                ),
                "fallback_grasp_modes": LaunchConfiguration("fallback_grasp_modes"),
                "fallback_to_sampled_grasps": ParameterValue(
                    LaunchConfiguration("fallback_to_sampled_grasps"), value_type=bool
                ),
                "max_grasp_attempts": ParameterValue(
                    LaunchConfiguration("max_grasp_attempts"), value_type=int
                ),
                "grasp_candidate_timeout": ParameterValue(
                    LaunchConfiguration("grasp_candidate_timeout"), value_type=float
                ),
                "angle_delta": ParameterValue(
                    LaunchConfiguration("angle_delta"), value_type=float
                ),
                "min_detection_hits": ParameterValue(
                    LaunchConfiguration("min_detection_hits"), value_type=int
                ),
                "detection_settle_time": ParameterValue(
                    LaunchConfiguration("detection_settle_time"), value_type=float
                ),
                "label_grasp_preferences": LaunchConfiguration("label_grasp_preferences"),
                "snapshot_image_topic": LaunchConfiguration("snapshot_image_topic"),
                "snapshot_dir": LaunchConfiguration("snapshot_dir"),
                "grasp_dataset_log_enabled": ParameterValue(
                    LaunchConfiguration("grasp_dataset_log_enabled"), value_type=bool
                ),
                "grasp_dataset_dir": LaunchConfiguration("grasp_dataset_dir"),
                "object_memory_path": LaunchConfiguration("object_memory_path"),
                "local_obstacle_snapshot_enabled": ParameterValue(
                    LaunchConfiguration("local_obstacle_snapshot_enabled"),
                    value_type=bool,
                ),
                "local_obstacle_snapshot_service": LaunchConfiguration(
                    "local_obstacle_snapshot_service"
                ),
                "local_obstacle_clear_service": LaunchConfiguration(
                    "local_obstacle_clear_service"
                ),
                "local_obstacle_snapshot_timeout_sec": ParameterValue(
                    LaunchConfiguration("local_obstacle_snapshot_timeout_sec"),
                    value_type=float,
                ),
                "local_obstacle_clear_after_task": ParameterValue(
                    LaunchConfiguration("local_obstacle_clear_after_task"),
                    value_type=bool,
                ),
                "local_obstacle_fail_on_error": ParameterValue(
                    LaunchConfiguration("local_obstacle_fail_on_error"),
                    value_type=bool,
                ),
            },
        ],
    )

    return LaunchDescription(
        [
            detection_topic_arg,
            grasp_candidate_topic_arg,
            manage_yolo_detection_arg,
            yolo_detection_enable_service_arg,
            manage_yolo_target_labels_arg,
            yolo_target_parameter_service_arg,
            service_name_arg,
            event_topic_arg,
            pick_place_timeout_sec_arg,
            return_home_after_failure_arg,
            retry_on_perception_errors_arg,
            execute_delay_arg,
            min_score_arg,
            grasp_mode_arg,
            use_grasp_candidates_arg,
            use_exact_grasp_pose_arg,
            enable_active_perception_arg,
            active_view_pose_names_arg,
            active_view_pose_duration_arg,
            active_view_detection_timeout_arg,
            detection_timeout_arg,
            active_view_fail_on_motion_error_arg,
            active_view_rotate_on_retry_arg,
            return_object_view_pose_name_arg,
            enable_grasp_fallback_arg,
            fallback_grasp_modes_arg,
            fallback_to_sampled_grasps_arg,
            max_grasp_attempts_arg,
            grasp_candidate_timeout_arg,
            angle_delta_arg,
            min_detection_hits_arg,
            detection_settle_time_arg,
            label_grasp_preferences_arg,
            snapshot_image_topic_arg,
            snapshot_dir_arg,
            grasp_dataset_log_enabled_arg,
            grasp_dataset_dir_arg,
            object_memory_path_arg,
            local_obstacle_snapshot_enabled_arg,
            local_obstacle_snapshot_service_arg,
            local_obstacle_clear_service_arg,
            local_obstacle_snapshot_timeout_sec_arg,
            local_obstacle_clear_after_task_arg,
            local_obstacle_fail_on_error_arg,
            node,
        ]
    )
