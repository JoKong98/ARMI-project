import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    package_share = get_package_share_directory("parametric_arm_control")
    config_file = os.path.join(package_share, "config", "grpc_task_server.yaml")

    host_arg = DeclareLaunchArgument(
        "host",
        default_value="0.0.0.0",
        description="gRPC bind host.",
    )
    port_arg = DeclareLaunchArgument(
        "port",
        default_value="50051",
        description="gRPC bind port.",
    )
    control_task_service_arg = DeclareLaunchArgument(
        "control_task_service",
        default_value="/control_task",
        description="ROS 2 ControlTask service called by the gRPC adapter.",
    )
    event_topic_arg = DeclareLaunchArgument(
        "event_topic",
        default_value="/control_task_events",
        description="ROS 2 task event topic streamed by the gRPC adapter.",
    )

    node = Node(
        package="parametric_arm_control",
        executable="grpc_task_server",
        name="grpc_control_task_server",
        output="screen",
        parameters=[
            config_file,
            {
                "host": LaunchConfiguration("host"),
                "port": ParameterValue(LaunchConfiguration("port"), value_type=int),
                "control_task_service": LaunchConfiguration("control_task_service"),
                "event_topic": LaunchConfiguration("event_topic"),
            },
        ],
    )

    return LaunchDescription(
        [
            host_arg,
            port_arg,
            control_task_service_arg,
            event_topic_arg,
            node,
        ]
    )
