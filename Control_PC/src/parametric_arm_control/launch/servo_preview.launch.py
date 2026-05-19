import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource


def generate_launch_description():
    moveit_demo_launch = os.path.join(
        get_package_share_directory("parametric_arm_moveit_config"),
        "launch",
        "demo.launch.py",
    )
    servo_launch = os.path.join(
        get_package_share_directory("parametric_arm_moveit_config"),
        "launch",
        "servo.launch.py",
    )

    return LaunchDescription(
        [
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(moveit_demo_launch),
                launch_arguments={
                    "use_dummy_hardware": "true",
                    "use_ros2_control": "true",
                    "use_arduino_bridge": "false",
                    "use_realsense_camera": "false",
                    "use_command_server": "true",
                    "use_rviz": "true",
                }.items(),
            ),
            IncludeLaunchDescription(PythonLaunchDescriptionSource(servo_launch)),
        ]
    )
