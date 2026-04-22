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
    service_name_arg = DeclareLaunchArgument(
        "service_name",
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
            {"service_name": LaunchConfiguration("service_name")},
            {"grasp_candidate_topic": LaunchConfiguration("grasp_candidate_topic")},
            {
                "use_grasp_candidates": ParameterValue(
                    LaunchConfiguration("use_grasp_candidates"), value_type=bool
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
            service_name_arg,
            grasp_candidate_topic_arg,
            use_grasp_candidates_arg,
            grasp_candidate_timeout_arg,
            node,
        ]
    )
