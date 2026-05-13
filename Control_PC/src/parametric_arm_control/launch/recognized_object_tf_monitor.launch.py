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
    marker_topic_arg = DeclareLaunchArgument(
        "marker_topic",
        default_value="/recognized_object_center_markers",
        description="MarkerArray topic for transformed YOLO object centers.",
    )
    publish_markers_arg = DeclareLaunchArgument(
        "publish_markers",
        default_value="true",
        description="Publish transformed object center markers for RViz.",
    )

    node = Node(
        package="parametric_arm_control",
        executable="recognized_object_tf_monitor",
        name="recognized_object_tf_monitor",
        output="screen",
        parameters=[
            {"input_topic": LaunchConfiguration("input_topic")},
            {"target_frame": LaunchConfiguration("target_frame")},
            {"marker_topic": LaunchConfiguration("marker_topic")},
            {"publish_markers": LaunchConfiguration("publish_markers")},
        ],
    )

    return LaunchDescription(
        [input_topic_arg, target_frame_arg, marker_topic_arg, publish_markers_arg, node]
    )
