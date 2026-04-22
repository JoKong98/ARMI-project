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
        default_value="true",
        description="Forward the selected grasp candidate pose to the MTC pick/place service.",
    )
    grasp_candidate_timeout_arg = DeclareLaunchArgument(
        "grasp_candidate_timeout",
        default_value="0.5",
        description="Seconds to wait for a fresh grasp candidate.",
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
                "grasp_candidate_timeout": ParameterValue(
                    LaunchConfiguration("grasp_candidate_timeout"), value_type=float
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
            grasp_candidate_timeout_arg,
            node,
        ]
    )
