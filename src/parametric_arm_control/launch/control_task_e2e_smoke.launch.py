import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, RegisterEventHandler, Shutdown
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    package_share = get_package_share_directory("parametric_arm_control")
    config_file = os.path.join(package_share, "config", "task_manager.yaml")

    test_mode_arg = DeclareLaunchArgument(
        "test_mode",
        default_value="success",
        description=(
            "Smoke test mode: success, target_not_found, detection_timeout, "
            "motion_failed, collision_risk, unreachable_target, "
            "delivery_pose_invalid, grasp_failed, or safety_abort."
        ),
    )
    target_item_arg = DeclareLaunchArgument(
        "target_item",
        default_value="bottle",
        description="Requested item name sent to /control_task.",
    )
    detected_label_arg = DeclareLaunchArgument(
        "detected_label",
        default_value="bottle",
        description="Mock detected object label published on /recognized_objects.",
    )
    timeout_sec_arg = DeclareLaunchArgument(
        "timeout_sec",
        default_value="8.0",
        description="Control task timeout used by the smoke request.",
    )
    log_dir_arg = DeclareLaunchArgument(
        "log_dir",
        default_value="/tmp/parametric_arm_control_e2e_smoke/logs",
        description="Temporary JSONL log directory for the smoke run.",
    )
    snapshot_dir_arg = DeclareLaunchArgument(
        "snapshot_dir",
        default_value="/tmp/parametric_arm_control_e2e_smoke/snapshots",
        description="Temporary snapshot directory for the smoke run.",
    )

    task_manager = Node(
        package="parametric_arm_control",
        executable="task_manager",
        name="control_task_manager",
        output="screen",
        parameters=[
            config_file,
            {
                "event_log_dir": LaunchConfiguration("log_dir"),
                "snapshot_dir": LaunchConfiguration("snapshot_dir"),
                "view_pose_duration": 0.2,
                "home_pose_duration": 0.2,
                "detection_timeout": 2.0,
                "execute_delay": 0.0,
                "auto_stop_on_safety_abort": True,
            },
        ],
    )

    smoke = Node(
        package="parametric_arm_control",
        executable="control_task_e2e_smoke",
        name="control_task_e2e_smoke",
        output="screen",
        emulate_tty=True,
        parameters=[
            {
                "test_mode": LaunchConfiguration("test_mode"),
                "target_item": LaunchConfiguration("target_item"),
                "detected_label": LaunchConfiguration("detected_label"),
                "timeout_sec": ParameterValue(
                    LaunchConfiguration("timeout_sec"), value_type=float
                ),
                "expect_snapshot": True,
            }
        ],
    )

    shutdown_when_done = RegisterEventHandler(
        OnProcessExit(
            target_action=smoke,
            on_exit=[Shutdown(reason="control_task_e2e_smoke finished")],
        )
    )

    return LaunchDescription(
        [
            test_mode_arg,
            target_item_arg,
            detected_label_arg,
            timeout_sec_arg,
            log_dir_arg,
            snapshot_dir_arg,
            task_manager,
            smoke,
            shutdown_when_done,
        ]
    )
