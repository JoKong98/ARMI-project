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
    base_yaw_joint_x_arg = DeclareLaunchArgument(
        "base_yaw_joint_x",
        default_value="0.01425",
        description="Base yaw joint x origin relative to base_motor_link, in meters.",
    )
    base_yaw_joint_y_arg = DeclareLaunchArgument(
        "base_yaw_joint_y",
        default_value="-0.02",
        description="Base yaw joint y origin relative to base_motor_link, in meters.",
    )
    base_yaw_joint_z_arg = DeclareLaunchArgument(
        "base_yaw_joint_z",
        default_value="-0.006",
        description="Base yaw joint z origin relative to base_motor_link, in meters.",
    )
    wrist_pitch_joint_y_shortening_arg = DeclareLaunchArgument(
        "wrist_pitch_joint_y_shortening",
        default_value="0.0",
        description=(
            "Temporary reach-study offset that moves joint 6 toward joint 5, in meters. "
            "Set to 0.070 to preview a 7 cm shorter link before changing CAD."
        ),
    )
    include_camera_arg = DeclareLaunchArgument(
        "include_camera",
        default_value="true",
        description="Add the D435if placeholder links to the robot description.",
    )
    realsense_base_x_arg = DeclareLaunchArgument(
        "realsense_base_x",
        default_value="0.0",
        description="Fine-tune RealSense data frame x offset from camera mesh, in meters.",
    )
    realsense_base_y_arg = DeclareLaunchArgument(
        "realsense_base_y",
        default_value="-0.042",
        description="Fine-tune RealSense data frame y offset from camera mesh, in meters.",
    )
    realsense_base_z_arg = DeclareLaunchArgument(
        "realsense_base_z",
        default_value="0.0",
        description="Fine-tune RealSense data frame z offset from camera mesh, in meters.",
    )
    realsense_base_roll_arg = DeclareLaunchArgument(
        "realsense_base_roll",
        default_value="0.0",
        description="Fine-tune RealSense data frame roll, in radians.",
    )
    realsense_base_pitch_arg = DeclareLaunchArgument(
        "realsense_base_pitch",
        default_value="0.0",
        description="Fine-tune RealSense data frame pitch, in radians.",
    )
    realsense_base_yaw_arg = DeclareLaunchArgument(
        "realsense_base_yaw",
        default_value="-1.570796",
        description="Fine-tune RealSense data frame yaw, in radians.",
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
        "base_yaw_joint_x": LaunchConfiguration("base_yaw_joint_x"),
        "base_yaw_joint_y": LaunchConfiguration("base_yaw_joint_y"),
        "base_yaw_joint_z": LaunchConfiguration("base_yaw_joint_z"),
        "wrist_pitch_joint_y_shortening": LaunchConfiguration(
            "wrist_pitch_joint_y_shortening"
        ),
        "include_camera": LaunchConfiguration("include_camera"),
        "realsense_base_x": LaunchConfiguration("realsense_base_x"),
        "realsense_base_y": LaunchConfiguration("realsense_base_y"),
        "realsense_base_z": LaunchConfiguration("realsense_base_z"),
        "realsense_base_roll": LaunchConfiguration("realsense_base_roll"),
        "realsense_base_pitch": LaunchConfiguration("realsense_base_pitch"),
        "realsense_base_yaw": LaunchConfiguration("realsense_base_yaw"),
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
            base_yaw_joint_x_arg,
            base_yaw_joint_y_arg,
            base_yaw_joint_z_arg,
            wrist_pitch_joint_y_shortening_arg,
            include_camera_arg,
            realsense_base_x_arg,
            realsense_base_y_arg,
            realsense_base_z_arg,
            realsense_base_roll_arg,
            realsense_base_pitch_arg,
            realsense_base_yaw_arg,
            planner_logic_plugin_name_arg,
            local_planning_frequency_arg,
            local_solution_topic_arg,
            container_name_arg,
            container,
        ]
    )
