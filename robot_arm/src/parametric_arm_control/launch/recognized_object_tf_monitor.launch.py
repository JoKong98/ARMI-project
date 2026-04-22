from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    input_topic_arg = DeclareLaunchArgument(
        "input_topic",
        default_value="/recognized_objects",
        description="DetectedObjectArray topic to monitor.",
    )
    target_frame_arg = DeclareLaunchArgument(
        "target_frame",
        default_value="base_link",
        description="Frame to print recognized object positions in.",
    )

    node = Node(
        package="parametric_arm_control",
        executable="recognized_object_tf_monitor",
        name="recognized_object_tf_monitor",
        output="screen",
        parameters=[
            {"input_topic": LaunchConfiguration("input_topic")},
            {"target_frame": LaunchConfiguration("target_frame")},
        ],
    )

    return LaunchDescription([input_topic_arg, target_frame_arg, node])
