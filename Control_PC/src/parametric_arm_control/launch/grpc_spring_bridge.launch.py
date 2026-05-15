from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("spring_grpc_host", default_value="k14a208.p.ssafy.io:443"),
        DeclareLaunchArgument("robot_id", default_value="ROB-001"),
        DeclareLaunchArgument("use_secure_channel", default_value="true"),
        DeclareLaunchArgument("idle_heartbeat_interval_sec", default_value="0.1"),
        DeclareLaunchArgument("idle_after_terminal_delay_sec", default_value="5.0"),
        DeclareLaunchArgument("drop_heartbeat_when_backlogged", default_value="true"),
        DeclareLaunchArgument("outbound_backlog_warn_size", default_value="20"),
        DeclareLaunchArgument(
            "spring_event_log_path",
            default_value="/home/ascroid/robot_ws/task_logs/spring_bridge_events.jsonl",
        ),

        Node(
            package="parametric_arm_control",
            executable="grpc_spring_bridge",
            name="grpc_spring_bridge",
            output="screen",
            parameters=[{
                "spring_grpc_host": LaunchConfiguration("spring_grpc_host"),
                "robot_id": LaunchConfiguration("robot_id"),
                "use_secure_channel": LaunchConfiguration("use_secure_channel"),
                "health_topic": "/robot_health",
                "startup_health_timeout_sec": 20.0,
                "dedupe_cache_size": 200,
                "idle_heartbeat_interval_sec": LaunchConfiguration("idle_heartbeat_interval_sec"),
                "idle_after_terminal_delay_sec": LaunchConfiguration("idle_after_terminal_delay_sec"),
                "drop_heartbeat_when_backlogged": LaunchConfiguration(
                    "drop_heartbeat_when_backlogged"
                ),
                "outbound_backlog_warn_size": LaunchConfiguration("outbound_backlog_warn_size"),
                "spring_event_log_path": LaunchConfiguration("spring_event_log_path"),
            }]
        )
    ])
