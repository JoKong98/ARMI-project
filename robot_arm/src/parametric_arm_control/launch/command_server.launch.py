import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    config_file = os.path.join(
        get_package_share_directory("parametric_arm_control"),
        "config",
        "command_server.yaml",
    )

    return LaunchDescription(
        [
            Node(
                package="parametric_arm_control",
                executable="arm_command_server",
                name="parametric_arm_command_server",
                output="screen",
                parameters=[config_file],
            )
        ]
    )
