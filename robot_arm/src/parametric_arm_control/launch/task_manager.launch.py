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
        description="Seconds to wait for a fresh grasp candidate after target detection.",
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
                "detection_topic": LaunchConfiguration("detection_topic"),
                "grasp_candidate_topic": LaunchConfiguration("grasp_candidate_topic"),
                "execute_delay": ParameterValue(
                    LaunchConfiguration("execute_delay"), value_type=float
                ),
                "min_score": ParameterValue(
                    LaunchConfiguration("min_score"), value_type=float
                ),
                "use_grasp_candidates": ParameterValue(
                    LaunchConfiguration("use_grasp_candidates"), value_type=bool
                ),
                "use_exact_grasp_pose": ParameterValue(
                    LaunchConfiguration("use_exact_grasp_pose"), value_type=bool
                ),
                "grasp_candidate_timeout": ParameterValue(
                    LaunchConfiguration("grasp_candidate_timeout"), value_type=float
                ),
                "snapshot_image_topic": LaunchConfiguration("snapshot_image_topic"),
                "snapshot_dir": LaunchConfiguration("snapshot_dir"),
            },
        ],
    )

    return LaunchDescription(
        [
            detection_topic_arg,
            grasp_candidate_topic_arg,
            service_name_arg,
            event_topic_arg,
            execute_delay_arg,
            min_score_arg,
            use_grasp_candidates_arg,
            use_exact_grasp_pose_arg,
            grasp_candidate_timeout_arg,
            snapshot_image_topic_arg,
            snapshot_dir_arg,
            node,
        ]
    )
