import os
import yaml

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import ComposableNodeContainer
from launch_ros.descriptions import ComposableNode
from launch_ros.parameter_descriptions import ParameterValue
from moveit_configs_utils import MoveItConfigsBuilder


def load_yaml(package_name, file_path):
    package_path = get_package_share_directory(package_name)
    absolute_file_path = os.path.join(package_path, file_path)
    with open(absolute_file_path, "r", encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def generate_launch_description():
    upper_arm_length_arg = DeclareLaunchArgument(
        "upper_arm_length",
        default_value="0.280",
        description="Distance from shoulder pitch joint to elbow pitch joint, in meters.",
    )
    forearm_to_ee_length_arg = DeclareLaunchArgument(
        "forearm_to_ee_length",
        default_value="0.220",
        description="Distance from elbow pitch joint to end-effector center, in meters.",
    )
    include_camera_arg = DeclareLaunchArgument(
        "include_camera",
        default_value="true",
        description="Add the D435if placeholder links to the robot description.",
    )
    camera_parent_link_arg = DeclareLaunchArgument(
        "camera_parent_link",
        default_value="gripper_mount_link",
        description="Parent link for the placeholder camera mount.",
    )
    camera_mount_x_arg = DeclareLaunchArgument("camera_mount_x", default_value="0.0")
    camera_mount_y_arg = DeclareLaunchArgument("camera_mount_y", default_value="0.0")
    camera_mount_z_arg = DeclareLaunchArgument("camera_mount_z", default_value="0.060")
    camera_mount_roll_arg = DeclareLaunchArgument("camera_mount_roll", default_value="0.0")
    camera_mount_pitch_arg = DeclareLaunchArgument("camera_mount_pitch", default_value="0.0")
    camera_mount_yaw_arg = DeclareLaunchArgument("camera_mount_yaw", default_value="0.0")
    realsense_base_link_arg = DeclareLaunchArgument(
        "realsense_base_link",
        default_value="camera_link",
        description="URDF link that matches the RealSense driver's root TF.",
    )
    planner_logic_plugin_name_arg = DeclareLaunchArgument(
        "planner_logic_plugin_name",
        default_value="moveit_hybrid_planning/ReplanInvalidatedTrajectory",
        description=(
            "Hybrid planning manager logic plugin. Use "
            "moveit_hybrid_planning/SinglePlanExecution for first smoke tests."
        ),
    )
    local_planning_frequency_arg = DeclareLaunchArgument(
        "local_planning_frequency",
        default_value="20.0",
        description="Local planner loop rate in Hz.",
    )
    local_solution_topic_arg = DeclareLaunchArgument(
        "local_solution_topic",
        default_value="/arm_controller/joint_trajectory",
        description="JointTrajectory topic commanded by the Hybrid local planner.",
    )
    container_name_arg = DeclareLaunchArgument(
        "container_name",
        default_value="hybrid_planning_container",
        description="Name of the Hybrid Planning component container.",
    )

    mappings = {
        "upper_arm_length": LaunchConfiguration("upper_arm_length"),
        "forearm_to_ee_length": LaunchConfiguration("forearm_to_ee_length"),
        "include_camera": LaunchConfiguration("include_camera"),
        "camera_parent_link": LaunchConfiguration("camera_parent_link"),
        "camera_mount_x": LaunchConfiguration("camera_mount_x"),
        "camera_mount_y": LaunchConfiguration("camera_mount_y"),
        "camera_mount_z": LaunchConfiguration("camera_mount_z"),
        "camera_mount_roll": LaunchConfiguration("camera_mount_roll"),
        "camera_mount_pitch": LaunchConfiguration("camera_mount_pitch"),
        "camera_mount_yaw": LaunchConfiguration("camera_mount_yaw"),
        "realsense_base_link": LaunchConfiguration("realsense_base_link"),
    }

    moveit_config = (
        MoveItConfigsBuilder(
            "parametric_arm", package_name="parametric_arm_moveit_config"
        )
        .robot_description(
            file_path="config/parametric_arm.urdf.xacro",
            mappings=mappings,
        )
        .robot_description_semantic(file_path="config/parametric_arm.srdf")
        .robot_description_kinematics(file_path="config/kinematics.yaml")
        .joint_limits(file_path="config/joint_limits.yaml")
        .planning_pipelines(pipelines=["ompl"])
        .trajectory_execution(file_path="config/moveit_controllers.yaml")
        .sensors_3d(file_path="config/sensors_3d.yaml")
        .planning_scene_monitor(
            publish_robot_description=True,
            publish_robot_description_semantic=True,
        )
        .to_moveit_configs()
    )

    global_planner_param = load_yaml(
        "parametric_arm_moveit_config", "config/hybrid_global_planner.yaml"
    )
    local_planner_param = load_yaml(
        "parametric_arm_moveit_config", "config/hybrid_local_planner.yaml"
    )
    hybrid_planning_manager_param = load_yaml(
        "parametric_arm_moveit_config", "config/hybrid_planning_manager.yaml"
    )

    container = ComposableNodeContainer(
        name=LaunchConfiguration("container_name"),
        namespace="/",
        package="rclcpp_components",
        executable="component_container_mt",
        output="screen",
        composable_node_descriptions=[
            ComposableNode(
                package="moveit_hybrid_planning",
                plugin="moveit::hybrid_planning::GlobalPlannerComponent",
                name="global_planner",
                parameters=[
                    global_planner_param,
                    moveit_config.to_dict(),
                ],
            ),
            ComposableNode(
                package="moveit_hybrid_planning",
                plugin="moveit::hybrid_planning::LocalPlannerComponent",
                name="local_planner",
                parameters=[
                    local_planner_param,
                    {
                        "local_planning_frequency": ParameterValue(
                            LaunchConfiguration("local_planning_frequency"),
                            value_type=float,
                        ),
                        "local_solution_topic": LaunchConfiguration("local_solution_topic"),
                    },
                    moveit_config.to_dict(),
                ],
            ),
            ComposableNode(
                package="moveit_hybrid_planning",
                plugin="moveit::hybrid_planning::HybridPlanningManager",
                name="hybrid_planning_manager",
                parameters=[
                    hybrid_planning_manager_param,
                    {
                        "planner_logic_plugin_name": LaunchConfiguration(
                            "planner_logic_plugin_name"
                        )
                    },
                ],
            ),
        ],
    )

    return LaunchDescription(
        [
            upper_arm_length_arg,
            forearm_to_ee_length_arg,
            include_camera_arg,
            camera_parent_link_arg,
            camera_mount_x_arg,
            camera_mount_y_arg,
            camera_mount_z_arg,
            camera_mount_roll_arg,
            camera_mount_pitch_arg,
            camera_mount_yaw_arg,
            realsense_base_link_arg,
            planner_logic_plugin_name_arg,
            local_planning_frequency_arg,
            local_solution_topic_arg,
            container_name_arg,
            container,
        ]
    )
