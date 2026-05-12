import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    mtc_share = get_package_share_directory("parametric_arm_mtc")
    pick_place_launch = os.path.join(mtc_share, "launch", "pick_place.launch.py")
    sim_config = os.path.join(mtc_share, "config", "pick_place_sim_tune.yaml")

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "execute",
                default_value="false",
                description="Execute the planned pick motion. Keep false for RViz-only tuning.",
            ),
            DeclareLaunchArgument(
                "execute_delay",
                default_value="3.0",
                description="Seconds to wait after planning before executing the solution.",
            ),
            DeclareLaunchArgument(
                "publish_solution",
                default_value="true",
                description="Publish the planned MTC solution to RViz.",
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(pick_place_launch),
                launch_arguments={
                    "start_demo": "true",
                    "use_rviz": "true",
                    "use_realsense_camera": "false",
                    "execute": LaunchConfiguration("execute"),
                    "execute_delay": LaunchConfiguration("execute_delay"),
                    "publish_solution": LaunchConfiguration("publish_solution"),
                    "service_mode": "false",
                    "pick_place_config": sim_config,
                    "max_solutions": "1",
                    "grasp_mode": "front",
                    "angle_delta": "6.283185",
                    "front_angle_delta": "0.523599",
                    "initial_base_yaw": "0.0",
                    "initial_shoulder_pitch": "0.523599",
                    "initial_upper_arm_roll": "0.0",
                    "initial_elbow_pitch": "1.047198",
                    "initial_forearm_roll": "0.0",
                    "initial_wrist_pitch": "0.0",
                    "initial_wrist_yaw": "-0.785398",
                    "initial_tool_roll": "0.0",
                    "initial_gripper_finger": "-0.785398",
                    "gripper_tcp_x": "0.0",
                    "gripper_tcp_y": "-0.070",
                    "gripper_tcp_z": "0.0",
                    "use_workspace_table": "false",
                }.items(),
            )
        ]
    )
