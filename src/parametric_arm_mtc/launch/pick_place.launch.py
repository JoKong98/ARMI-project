import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, TimerAction
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from moveit_configs_utils import MoveItConfigsBuilder


def generate_launch_description():
    start_demo_arg = DeclareLaunchArgument(
        "start_demo",
        default_value="true",
        description="Start the parametric arm MoveIt demo stack before running the MTC task.",
    )
    use_rviz_arg = DeclareLaunchArgument(
        "use_rviz",
        default_value="false",
        description="Forwarded to the demo launch when start_demo is true.",
    )
    use_realsense_camera_arg = DeclareLaunchArgument(
        "use_realsense_camera",
        default_value="false",
        description="Forwarded to the demo launch when start_demo is true.",
    )
    execute_arg = DeclareLaunchArgument(
        "execute",
        default_value="false",
        description="Execute the first MTC solution instead of planning only.",
    )
    execute_delay_arg = DeclareLaunchArgument(
        "execute_delay",
        default_value="3.0",
        description="Seconds to wait after planning before executing the solution.",
    )
    publish_solution_arg = DeclareLaunchArgument(
        "publish_solution",
        default_value="false",
        description="Publish the MTC solution preview to RViz before execution.",
    )
    service_mode_arg = DeclareLaunchArgument(
        "service_mode",
        default_value="false",
        description="Keep the MTC node alive and serve repeated /pick_place_to_pose requests.",
    )
    max_solutions_arg = DeclareLaunchArgument(
        "max_solutions",
        default_value="8",
        description="Maximum number of MTC solutions to search for.",
    )
    grasp_mode_arg = DeclareLaunchArgument(
        "grasp_mode",
        default_value="top_down",
        description="MTC grasp mode: top_down, front, or custom.",
    )
    angle_delta_arg = DeclareLaunchArgument(
        "angle_delta",
        default_value="6.283185",
        description="Grasp yaw sampling step in radians. 6.283185 keeps one candidate.",
    )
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
    gripper_opening_arg = DeclareLaunchArgument(
        "gripper_opening",
        default_value="0.70",
        description="Maximum commanded travel of the actuated gripper finger joint, in radians.",
    )
    gripper_pregrasp_arg = DeclareLaunchArgument(
        "gripper_pregrasp",
        default_value="0.35",
        description="Default pregrasp opening for the placeholder gripper, in radians.",
    )
    initial_base_yaw_arg = DeclareLaunchArgument(
        "initial_base_yaw",
        default_value="0.0",
        description="Initial dummy-hardware base yaw position, in radians.",
    )
    initial_shoulder_pitch_arg = DeclareLaunchArgument(
        "initial_shoulder_pitch",
        default_value="-0.65",
        description="Initial dummy-hardware shoulder pitch position, in radians.",
    )
    initial_upper_arm_roll_arg = DeclareLaunchArgument(
        "initial_upper_arm_roll",
        default_value="0.0",
        description="Initial dummy-hardware upper-arm roll position, in radians.",
    )
    initial_elbow_pitch_arg = DeclareLaunchArgument(
        "initial_elbow_pitch",
        default_value="1.25",
        description="Initial dummy-hardware elbow pitch position, in radians.",
    )
    initial_forearm_roll_arg = DeclareLaunchArgument(
        "initial_forearm_roll",
        default_value="0.0",
        description="Initial dummy-hardware forearm roll position, in radians.",
    )
    initial_wrist_pitch_arg = DeclareLaunchArgument(
        "initial_wrist_pitch",
        default_value="-0.60",
        description="Initial dummy-hardware wrist pitch position, in radians.",
    )
    initial_wrist_yaw_arg = DeclareLaunchArgument(
        "initial_wrist_yaw",
        default_value="0.0",
        description="Initial dummy-hardware wrist yaw position, in radians.",
    )
    initial_tool_roll_arg = DeclareLaunchArgument(
        "initial_tool_roll",
        default_value="0.0",
        description="Initial dummy-hardware tool roll position, in radians.",
    )
    initial_gripper_finger_arg = DeclareLaunchArgument(
        "initial_gripper_finger",
        default_value="0.0",
        description="Initial dummy-hardware gripper finger position, in radians.",
    )
    use_workspace_table_arg = DeclareLaunchArgument(
        "use_workspace_table",
        default_value="false",
        description=(
            "Forwarded to the demo launch to add the tabletop collision object. "
            "Disabled here by default until the real gripper collision geometry is available."
        ),
    )
    workspace_table_x_arg = DeclareLaunchArgument(
        "workspace_table_x",
        default_value="0.300",
        description="Tabletop collision box center x relative to base_link.",
    )
    workspace_table_y_arg = DeclareLaunchArgument(
        "workspace_table_y",
        default_value="0.250",
        description="Tabletop collision box center y relative to base_link.",
    )
    workspace_table_z_arg = DeclareLaunchArgument(
        "workspace_table_z",
        default_value="-0.300",
        description=(
            "Tabletop collision box center z relative to base_link. "
            "MTC defaults to a low demo guard plane until the real collision geometry is modeled."
        ),
    )
    workspace_table_size_x_arg = DeclareLaunchArgument(
        "workspace_table_size_x",
        default_value="0.800",
        description="Tabletop collision box size in x, in meters.",
    )
    workspace_table_size_y_arg = DeclareLaunchArgument(
        "workspace_table_size_y",
        default_value="0.700",
        description="Tabletop collision box size in y, in meters.",
    )
    workspace_table_thickness_arg = DeclareLaunchArgument(
        "workspace_table_thickness",
        default_value="0.040",
        description="Tabletop collision box thickness, in meters.",
    )

    mappings = {
        "upper_arm_length": LaunchConfiguration("upper_arm_length"),
        "forearm_to_ee_length": LaunchConfiguration("forearm_to_ee_length"),
        "gripper_opening": LaunchConfiguration("gripper_opening"),
        "gripper_pregrasp": LaunchConfiguration("gripper_pregrasp"),
        "initial_base_yaw": LaunchConfiguration("initial_base_yaw"),
        "initial_shoulder_pitch": LaunchConfiguration("initial_shoulder_pitch"),
        "initial_upper_arm_roll": LaunchConfiguration("initial_upper_arm_roll"),
        "initial_elbow_pitch": LaunchConfiguration("initial_elbow_pitch"),
        "initial_forearm_roll": LaunchConfiguration("initial_forearm_roll"),
        "initial_wrist_pitch": LaunchConfiguration("initial_wrist_pitch"),
        "initial_wrist_yaw": LaunchConfiguration("initial_wrist_yaw"),
        "initial_tool_roll": LaunchConfiguration("initial_tool_roll"),
        "initial_gripper_finger": LaunchConfiguration("initial_gripper_finger"),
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
        .trajectory_execution(file_path="config/moveit_controllers.yaml")
        .planning_pipelines(pipelines=["ompl"])
        .to_moveit_configs()
    )

    demo_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory("parametric_arm_moveit_config"),
                "launch",
                "demo.launch.py",
            )
        ),
        launch_arguments={
            "use_rviz": LaunchConfiguration("use_rviz"),
            "use_command_server": "false",
            "use_realsense_camera": LaunchConfiguration("use_realsense_camera"),
            "upper_arm_length": LaunchConfiguration("upper_arm_length"),
            "forearm_to_ee_length": LaunchConfiguration("forearm_to_ee_length"),
            "gripper_opening": LaunchConfiguration("gripper_opening"),
            "gripper_pregrasp": LaunchConfiguration("gripper_pregrasp"),
            "initial_base_yaw": LaunchConfiguration("initial_base_yaw"),
            "initial_shoulder_pitch": LaunchConfiguration("initial_shoulder_pitch"),
            "initial_upper_arm_roll": LaunchConfiguration("initial_upper_arm_roll"),
            "initial_elbow_pitch": LaunchConfiguration("initial_elbow_pitch"),
            "initial_forearm_roll": LaunchConfiguration("initial_forearm_roll"),
            "initial_wrist_pitch": LaunchConfiguration("initial_wrist_pitch"),
            "initial_wrist_yaw": LaunchConfiguration("initial_wrist_yaw"),
            "initial_tool_roll": LaunchConfiguration("initial_tool_roll"),
            "initial_gripper_finger": LaunchConfiguration("initial_gripper_finger"),
            "use_workspace_table": LaunchConfiguration("use_workspace_table"),
            "workspace_table_x": LaunchConfiguration("workspace_table_x"),
            "workspace_table_y": LaunchConfiguration("workspace_table_y"),
            "workspace_table_z": LaunchConfiguration("workspace_table_z"),
            "workspace_table_size_x": LaunchConfiguration("workspace_table_size_x"),
            "workspace_table_size_y": LaunchConfiguration("workspace_table_size_y"),
            "workspace_table_thickness": LaunchConfiguration("workspace_table_thickness"),
        }.items(),
        condition=IfCondition(LaunchConfiguration("start_demo")),
    )

    pick_place_config = os.path.join(
        get_package_share_directory("parametric_arm_mtc"),
        "config",
        "pick_place.yaml",
    )
    mtc_node = Node(
        package="parametric_arm_mtc",
        executable="parametric_pick_place_task",
        name="parametric_pick_place_task",
        output="screen",
        parameters=[
            pick_place_config,
            {"execute": ParameterValue(LaunchConfiguration("execute"), value_type=bool)},
            {"execute_delay": ParameterValue(LaunchConfiguration("execute_delay"), value_type=float)},
            {"publish_solution": ParameterValue(LaunchConfiguration("publish_solution"), value_type=bool)},
            {"service_mode": ParameterValue(LaunchConfiguration("service_mode"), value_type=bool)},
            {
                "max_solutions": ParameterValue(
                    LaunchConfiguration("max_solutions"), value_type=int
                )
            },
            {"grasp_mode": LaunchConfiguration("grasp_mode")},
            {"angle_delta": ParameterValue(LaunchConfiguration("angle_delta"), value_type=float)},
            moveit_config.to_dict(),
        ],
    )

    delayed_mtc_node = TimerAction(period=4.0, actions=[mtc_node])

    return LaunchDescription(
        [
            start_demo_arg,
            use_rviz_arg,
            use_realsense_camera_arg,
            execute_arg,
            execute_delay_arg,
            publish_solution_arg,
            service_mode_arg,
            max_solutions_arg,
            grasp_mode_arg,
            angle_delta_arg,
            upper_arm_length_arg,
            forearm_to_ee_length_arg,
            gripper_opening_arg,
            gripper_pregrasp_arg,
            initial_base_yaw_arg,
            initial_shoulder_pitch_arg,
            initial_upper_arm_roll_arg,
            initial_elbow_pitch_arg,
            initial_forearm_roll_arg,
            initial_wrist_pitch_arg,
            initial_wrist_yaw_arg,
            initial_tool_roll_arg,
            initial_gripper_finger_arg,
            use_workspace_table_arg,
            workspace_table_x_arg,
            workspace_table_y_arg,
            workspace_table_z_arg,
            workspace_table_size_x_arg,
            workspace_table_size_y_arg,
            workspace_table_thickness_arg,
            demo_launch,
            delayed_mtc_node,
        ]
    )
