from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    detection_topic_arg = DeclareLaunchArgument(
        "detection_topic",
        default_value="/recognized_objects",
        description="DetectedObjectArray topic published by the YOLO/depth detector.",
    )
    pick_service_name_arg = DeclareLaunchArgument(
        "pick_service_name",
        default_value="/pick_detected_object",
        description="Agent-facing service for picking a recognized object.",
    )
    grasp_candidate_topic_arg = DeclareLaunchArgument(
        "grasp_candidate_topic",
        default_value="/grasp_candidates",
        description="GraspCandidateArray topic published by the YOLO/depth detector.",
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
    active_view_fail_on_motion_error_arg = DeclareLaunchArgument(
        "active_view_fail_on_motion_error",
        default_value="false",
        description="Abort active perception if a named view pose cannot be reached.",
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
        description="Seconds to wait for a fresh grasp candidate.",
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
    local_obstacle_snapshot_enabled_arg = DeclareLaunchArgument(
        "local_obstacle_snapshot_enabled",
        default_value="false",
        description="Capture a local point-cloud collision snapshot before pick planning.",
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
        description="Clear the local obstacle snapshot after the pick request returns.",
    )
    local_obstacle_fail_on_error_arg = DeclareLaunchArgument(
        "local_obstacle_fail_on_error",
        default_value="false",
        description="Fail the pick request if the local obstacle snapshot cannot be captured.",
    )

    node = Node(
        package="parametric_arm_control",
        executable="detected_object_pick_server",
        name="detected_object_pick_server",
        output="screen",
        parameters=[
            {"detection_topic": LaunchConfiguration("detection_topic")},
            {"service_name": LaunchConfiguration("pick_service_name")},
            {"grasp_candidate_topic": LaunchConfiguration("grasp_candidate_topic")},
            {
                "use_grasp_candidates": ParameterValue(
                    LaunchConfiguration("use_grasp_candidates"), value_type=bool
                )
            },
            {
                "use_exact_grasp_pose": ParameterValue(
                    LaunchConfiguration("use_exact_grasp_pose"), value_type=bool
                )
            },
            {
                "enable_active_perception": ParameterValue(
                    LaunchConfiguration("enable_active_perception"), value_type=bool
                )
            },
            {"active_view_pose_names": LaunchConfiguration("active_view_pose_names")},
            {
                "active_view_pose_duration": ParameterValue(
                    LaunchConfiguration("active_view_pose_duration"), value_type=float
                )
            },
            {
                "active_view_detection_timeout": ParameterValue(
                    LaunchConfiguration("active_view_detection_timeout"), value_type=float
                )
            },
            {
                "active_view_fail_on_motion_error": ParameterValue(
                    LaunchConfiguration("active_view_fail_on_motion_error"), value_type=bool
                )
            },
            {
                "enable_grasp_fallback": ParameterValue(
                    LaunchConfiguration("enable_grasp_fallback"), value_type=bool
                )
            },
            {"fallback_grasp_modes": LaunchConfiguration("fallback_grasp_modes")},
            {
                "fallback_to_sampled_grasps": ParameterValue(
                    LaunchConfiguration("fallback_to_sampled_grasps"), value_type=bool
                )
            },
            {
                "max_grasp_attempts": ParameterValue(
                    LaunchConfiguration("max_grasp_attempts"), value_type=int
                )
            },
            {
                "grasp_candidate_timeout": ParameterValue(
                    LaunchConfiguration("grasp_candidate_timeout"), value_type=float
                )
            },
            {
                "min_detection_hits": ParameterValue(
                    LaunchConfiguration("min_detection_hits"), value_type=int
                )
            },
            {
                "detection_settle_time": ParameterValue(
                    LaunchConfiguration("detection_settle_time"), value_type=float
                )
            },
            {"label_grasp_preferences": LaunchConfiguration("label_grasp_preferences")},
            {
                "grasp_dataset_log_enabled": ParameterValue(
                    LaunchConfiguration("grasp_dataset_log_enabled"), value_type=bool
                )
            },
            {"grasp_dataset_dir": LaunchConfiguration("grasp_dataset_dir")},
            {
                "local_obstacle_snapshot_enabled": ParameterValue(
                    LaunchConfiguration("local_obstacle_snapshot_enabled"),
                    value_type=bool,
                )
            },
            {
                "local_obstacle_snapshot_service": LaunchConfiguration(
                    "local_obstacle_snapshot_service"
                )
            },
            {
                "local_obstacle_clear_service": LaunchConfiguration(
                    "local_obstacle_clear_service"
                )
            },
            {
                "local_obstacle_snapshot_timeout_sec": ParameterValue(
                    LaunchConfiguration("local_obstacle_snapshot_timeout_sec"),
                    value_type=float,
                )
            },
            {
                "local_obstacle_clear_after_task": ParameterValue(
                    LaunchConfiguration("local_obstacle_clear_after_task"),
                    value_type=bool,
                )
            },
            {
                "local_obstacle_fail_on_error": ParameterValue(
                    LaunchConfiguration("local_obstacle_fail_on_error"),
                    value_type=bool,
                )
            },
        ],
    )

    return LaunchDescription(
        [
            detection_topic_arg,
            pick_service_name_arg,
            grasp_candidate_topic_arg,
            use_grasp_candidates_arg,
            use_exact_grasp_pose_arg,
            enable_active_perception_arg,
            active_view_pose_names_arg,
            active_view_pose_duration_arg,
            active_view_detection_timeout_arg,
            active_view_fail_on_motion_error_arg,
            enable_grasp_fallback_arg,
            fallback_grasp_modes_arg,
            fallback_to_sampled_grasps_arg,
            max_grasp_attempts_arg,
            grasp_candidate_timeout_arg,
            min_detection_hits_arg,
            detection_settle_time_arg,
            label_grasp_preferences_arg,
            grasp_dataset_log_enabled_arg,
            grasp_dataset_dir_arg,
            local_obstacle_snapshot_enabled_arg,
            local_obstacle_snapshot_service_arg,
            local_obstacle_clear_service_arg,
            local_obstacle_snapshot_timeout_sec_arg,
            local_obstacle_clear_after_task_arg,
            local_obstacle_fail_on_error_arg,
            node,
        ]
    )
