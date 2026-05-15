import os

from ament_index_python.packages import get_package_share_directory, PackageNotFoundError
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, LogInfo, OpaqueFunction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from moveit_configs_utils import MoveItConfigsBuilder


def optional_realsense_launch(context, *args, **kwargs):
    use_realsense = LaunchConfiguration("use_realsense_camera").perform(context)
    if use_realsense.lower() not in ("1", "true", "yes", "on"):
        return []

    try:
        realsense_share = get_package_share_directory("realsense2_camera")
    except PackageNotFoundError:
        return [
            LogInfo(
                msg=(
                    "use_realsense_camera:=true was requested, but package "
                    "'realsense2_camera' is not installed. Install the RealSense ROS 2 "
                    "driver or keep use_realsense_camera:=false."
                )
            )
        ]

    return [
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(realsense_share, "launch", "rs_launch.py")
            ),
            launch_arguments={
                "camera_name": "camera",
                "camera_namespace": "camera",
                "base_frame_id": "link",
                "serial_no": LaunchConfiguration("realsense_serial_no"),
                "enable_depth": "true",
                "enable_color": "true",
                "depth_module.depth_profile": LaunchConfiguration(
                    "realsense_depth_profile"
                ),
                "rgb_camera.color_profile": LaunchConfiguration(
                    "realsense_color_profile"
                ),
                "pointcloud.enable": "true",
                "pointcloud.ordered_pc": LaunchConfiguration(
                    "realsense_ordered_pointcloud"
                ),
                "pointcloud.allow_no_texture_points": LaunchConfiguration(
                    "realsense_allow_no_texture_points"
                ),
                "align_depth.enable": "true",
                "enable_sync": "true",
                "publish_tf": "false",
                "log_level": LaunchConfiguration("realsense_log_level"),
            }.items(),
        )
    ]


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
    use_command_server_arg = DeclareLaunchArgument(
        "use_command_server",
        default_value="true",
        description="Start the ROS 2 command service bridge for agent/external inputs.",
    )
    use_rviz_arg = DeclareLaunchArgument(
        "use_rviz",
        default_value="true",
        description="Start RViz with the MoveIt motion planning display.",
    )
    use_dummy_hardware_arg = DeclareLaunchArgument(
        "use_dummy_hardware",
        default_value="true",
        description="Use the dummy Dynamixel hardware loop instead of real serial communication.",
    )
    gripper_opening_arg = DeclareLaunchArgument(
        "gripper_opening",
        default_value="-0.785398",
        description="Default open command for the actuated gripper finger joint, in radians.",
    )
    gripper_pregrasp_arg = DeclareLaunchArgument(
        "gripper_pregrasp",
        default_value="-0.523599",
        description="Default pregrasp opening for the gripper, in radians.",
    )
    gripper_tcp_x_arg = DeclareLaunchArgument(
        "gripper_tcp_x",
        default_value="0.0",
        description="Gripper TCP x offset from the gripper motor/mount frame, in meters.",
    )
    gripper_tcp_y_arg = DeclareLaunchArgument(
        "gripper_tcp_y",
        default_value="-0.070",
        description="Gripper TCP y offset from the gripper motor/mount frame, in meters.",
    )
    gripper_tcp_z_arg = DeclareLaunchArgument(
        "gripper_tcp_z",
        default_value="0.020",
        description="Gripper TCP z offset from the gripper motor/mount frame, in meters.",
    )
    port_name_arg = DeclareLaunchArgument(
        "port_name",
        default_value="/dev/ttyUSB0",
        description="Dynamixel serial device path used when real hardware is enabled.",
    )
    baudrate_arg = DeclareLaunchArgument(
        "baudrate",
        default_value="57600",
        description="Dynamixel bus baudrate used when real hardware is enabled.",
    )
    use_ros2_control_arg = DeclareLaunchArgument(
        "use_ros2_control",
        default_value="true",
        description=(
            "Start ros2_control controllers. Set false when using the Arduino "
            "serial bridge as the arm_controller backend."
        ),
    )
    use_arduino_bridge_arg = DeclareLaunchArgument(
        "use_arduino_bridge",
        default_value="false",
        description=(
            "Start the Arduino serial trajectory bridge on /arm_controller. "
            "Use together with use_ros2_control:=false to avoid duplicate controllers."
        ),
    )
    arduino_serial_port_arg = DeclareLaunchArgument(
        "arduino_serial_port",
        default_value="/dev/ttyACM0",
        description="USB serial device for the Arduino command console.",
    )
    arduino_serial_baudrate_arg = DeclareLaunchArgument(
        "arduino_serial_baudrate",
        default_value="115200",
        description="USB serial baudrate for the Arduino command console.",
    )
    arduino_serial_connect_attempts_arg = DeclareLaunchArgument(
        "arduino_serial_connect_attempts",
        default_value="8",
        description="How many times to retry opening the Arduino serial port.",
    )
    arduino_serial_connect_retry_delay_sec_arg = DeclareLaunchArgument(
        "arduino_serial_connect_retry_delay_sec",
        default_value="1.5",
        description="Seconds to wait between Arduino serial open attempts.",
    )
    arduino_serial_open_settle_sec_arg = DeclareLaunchArgument(
        "arduino_serial_open_settle_sec",
        default_value="0.5",
        description="Seconds to wait after serial open before sending commands.",
    )
    arduino_state_stream_interval_ms_arg = DeclareLaunchArgument(
        "arduino_state_stream_interval_ms",
        default_value="200",
        description="Arduino state stream interval in milliseconds.",
    )
    arduino_gripper_close_pwm_raw_arg = DeclareLaunchArgument(
        "arduino_gripper_close_pwm_raw",
        default_value="400",
        description="Raw PWM used while closing the Arduino-controlled gripper.",
    )
    arduino_action_profile_move_time_ms_arg = DeclareLaunchArgument(
        "arduino_action_profile_move_time_ms",
        default_value="3000",
        description=(
            "Dynamixel time-based profile velocity for MoveIt action trajectories. "
            "Higher values make arm motion slower."
        ),
    )
    arduino_action_profile_acc_time_ms_arg = DeclareLaunchArgument(
        "arduino_action_profile_acc_time_ms",
        default_value="1500",
        description=(
            "Dynamixel time-based profile acceleration for MoveIt action trajectories. "
            "Higher values make acceleration gentler."
        ),
    )
    arduino_dry_run_arg = DeclareLaunchArgument(
        "arduino_dry_run",
        default_value="false",
        description="Print Arduino commands without opening a serial port.",
    )
    arduino_trajectory_mode_arg = DeclareLaunchArgument(
        "arduino_trajectory_mode",
        default_value="timed_points",
        description="Arduino bridge mode: timed_points or final_point.",
    )
    arduino_command_interval_sec_arg = DeclareLaunchArgument(
        "arduino_command_interval_sec",
        default_value="0.05",
        description=(
            "Minimum interval between Arduino angles commands in timed_points mode. "
            "Lower values reduce stop-and-go waypoint motion."
        ),
    )
    arduino_goal_completion_timeout_sec_arg = DeclareLaunchArgument(
        "arduino_goal_completion_timeout_sec",
        default_value="6.0",
        description=(
            "Seconds to wait for Arduino state feedback after the final sampled "
            "command. Keep this longer than the Arduino time-based move profile."
        ),
    )
    arduino_state_feedback_required_arg = DeclareLaunchArgument(
        "arduino_state_feedback_required",
        default_value="false",
        description=(
            "Require Arduino state stream packets and final-position feedback before "
            "accepting trajectory goals. Default false for hardware bring-up demos."
        ),
    )
    arduino_ready_state_packets_required_arg = DeclareLaunchArgument(
        "arduino_ready_state_packets_required",
        default_value="3",
        description="How many valid Arduino state packets are required before the bridge reports ready.",
    )
    arduino_startup_home_on_connect_arg = DeclareLaunchArgument(
        "arduino_startup_home_on_connect",
        default_value="false",
        description=(
            "Send Arduino home once after serial connect and wait for state packets. "
            "This moves real hardware, so keep false unless the arm is clear."
        ),
    )
    arduino_startup_home_ready_timeout_sec_arg = DeclareLaunchArgument(
        "arduino_startup_home_ready_timeout_sec",
        default_value="8.0",
        description="Seconds to wait for state packets after startup home.",
    )
    arduino_use_joint_offsets_arg = DeclareLaunchArgument(
        "arduino_use_joint_offsets",
        default_value="true",
        description=(
            "Apply joint offset mapping so motor 0 deg matches the assembled neutral pose. "
            "Set false for direct 1:1 motor-degree bench calibration."
        ),
    )
    arduino_open_loop_joint_state_tracking_arg = DeclareLaunchArgument(
        "arduino_open_loop_joint_state_tracking",
        default_value="true",
        description=(
            "When state feedback is disabled, update /joint_states from commanded samples. "
            "Set false if you want RViz to stop pretending the arm reached the target."
        ),
    )
    initial_base_yaw_arg = DeclareLaunchArgument(
        "initial_base_yaw",
        default_value="0.261799",
        description="Initial dummy-hardware base yaw position, in radians.",
    )
    initial_shoulder_pitch_arg = DeclareLaunchArgument(
        "initial_shoulder_pitch",
        default_value="0.0",
        description="Initial dummy-hardware shoulder pitch position, in radians.",
    )
    initial_upper_arm_roll_arg = DeclareLaunchArgument(
        "initial_upper_arm_roll",
        default_value="0.0",
        description="Initial dummy-hardware upper-arm roll position, in radians.",
    )
    initial_elbow_pitch_arg = DeclareLaunchArgument(
        "initial_elbow_pitch",
        default_value="0.0",
        description="Initial dummy-hardware elbow pitch position, in radians.",
    )
    initial_forearm_roll_arg = DeclareLaunchArgument(
        "initial_forearm_roll",
        default_value="0.0",
        description="Initial dummy-hardware forearm roll position, in radians.",
    )
    initial_wrist_pitch_arg = DeclareLaunchArgument(
        "initial_wrist_pitch",
        default_value="0.0",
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
    use_realsense_camera_arg = DeclareLaunchArgument(
        "use_realsense_camera",
        default_value="false",
        description="Try to start the RealSense ROS 2 driver if realsense2_camera is installed.",
    )
    realsense_serial_no_arg = DeclareLaunchArgument(
        "realsense_serial_no",
        default_value="''",
        description=(
            "Optional RealSense serial number. Leave as two single quotes to use "
            "the first detected camera."
        ),
    )
    realsense_depth_profile_arg = DeclareLaunchArgument(
        "realsense_depth_profile",
        default_value="640,480,15",
        description="Depth stream profile for lightweight obstacle point clouds.",
    )
    realsense_color_profile_arg = DeclareLaunchArgument(
        "realsense_color_profile",
        default_value="640,480,15",
        description="Color stream profile used for aligned depth and point cloud texture.",
    )
    realsense_ordered_pointcloud_arg = DeclareLaunchArgument(
        "realsense_ordered_pointcloud",
        default_value="false",
        description="Publish an ordered point cloud from the RealSense driver.",
    )
    realsense_allow_no_texture_points_arg = DeclareLaunchArgument(
        "realsense_allow_no_texture_points",
        default_value="false",
        description="Allow point cloud points without matching texture data.",
    )
    realsense_log_level_arg = DeclareLaunchArgument(
        "realsense_log_level",
        default_value="info",
        description="Log level passed to the RealSense ROS 2 driver.",
    )
    use_workspace_table_arg = DeclareLaunchArgument(
        "use_workspace_table",
        default_value="false",
        description=(
            "Publish a fixed tabletop collision object. Disabled by default for "
            "Fusion CAD bring-up until the real base/table height is measured."
        ),
    )
    use_octomap_arg = DeclareLaunchArgument(
        "use_octomap",
        default_value="false",
        description="Enable MoveIt octomap point cloud updater.",
    )
    workspace_floor_enabled_arg = DeclareLaunchArgument(
        "workspace_floor_enabled",
        default_value="true",
        description="Add a wide lower guard plane to the planning scene.",
    )
    workspace_floor_z_arg = DeclareLaunchArgument(
        "workspace_floor_z",
        default_value="-0.201",
        description="Floor guard collision box center z in base_link.",
    )
    workspace_floor_size_x_arg = DeclareLaunchArgument(
        "workspace_floor_size_x",
        default_value="3.000",
        description="Floor guard collision box size in x, in meters.",
    )
    workspace_floor_size_y_arg = DeclareLaunchArgument(
        "workspace_floor_size_y",
        default_value="3.000",
        description="Floor guard collision box size in y, in meters.",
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
        "use_dummy_hardware": LaunchConfiguration("use_dummy_hardware"),
        "gripper_opening": LaunchConfiguration("gripper_opening"),
        "gripper_pregrasp": LaunchConfiguration("gripper_pregrasp"),
        "gripper_tcp_x": LaunchConfiguration("gripper_tcp_x"),
        "gripper_tcp_y": LaunchConfiguration("gripper_tcp_y"),
        "gripper_tcp_z": LaunchConfiguration("gripper_tcp_z"),
        "port_name": LaunchConfiguration("port_name"),
        "baudrate": LaunchConfiguration("baudrate"),
        "initial_base_yaw": LaunchConfiguration("initial_base_yaw"),
        "initial_shoulder_pitch": LaunchConfiguration("initial_shoulder_pitch"),
        "initial_upper_arm_roll": LaunchConfiguration("initial_upper_arm_roll"),
        "initial_elbow_pitch": LaunchConfiguration("initial_elbow_pitch"),
        "initial_forearm_roll": LaunchConfiguration("initial_forearm_roll"),
        "initial_wrist_pitch": LaunchConfiguration("initial_wrist_pitch"),
        "initial_wrist_yaw": LaunchConfiguration("initial_wrist_yaw"),
        "initial_tool_roll": LaunchConfiguration("initial_tool_roll"),
        "initial_gripper_finger": LaunchConfiguration("initial_gripper_finger"),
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
        .trajectory_execution(file_path="config/moveit_controllers.yaml")
        .planning_pipelines(pipelines=["ompl"])
        .sensors_3d(file_path="config/sensors_3d_disabled.yaml")
        .planning_scene_monitor(
            publish_robot_description=True,
            publish_robot_description_semantic=True,
        )
        .to_moveit_configs()
    )

    move_group_node = Node(
        package="moveit_ros_move_group",
        executable="move_group",
        output="screen",
        parameters=[
            moveit_config.to_dict(),
            {"capabilities": "move_group/ExecuteTaskSolutionCapability"},
        ],
    )

    rviz_config = os.path.join(
        get_package_share_directory("parametric_arm_moveit_config"),
        "launch",
        "moveit.rviz",
    )
    rviz_node = Node(
        package="rviz2",
        executable="rviz2",
        name="rviz2",
        output="log",
        prefix=(
            "env -u SNAP -u SNAP_NAME -u SNAP_VERSION -u SNAP_REVISION "
            "-u SNAP_ARCH -u SNAP_LIBRARY_PATH -u GTK_PATH"
        ),
        arguments=["-d", rviz_config],
        parameters=[
            moveit_config.robot_description,
            moveit_config.robot_description_semantic,
            moveit_config.planning_pipelines,
            moveit_config.robot_description_kinematics,
            moveit_config.joint_limits,
        ],
        condition=IfCondition(LaunchConfiguration("use_rviz")),
    )

    static_tf_node = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        name="static_transform_publisher",
        output="log",
        arguments=["--frame-id", "world", "--child-frame-id", "base_link"],
    )

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        output="both",
        parameters=[moveit_config.robot_description],
    )

    ros2_controllers_path = os.path.join(
        get_package_share_directory("parametric_arm_moveit_config"),
        "config",
        "ros2_controllers.yaml",
    )
    ros2_control_node = Node(
        package="controller_manager",
        executable="ros2_control_node",
        parameters=[ros2_controllers_path],
        remappings=[
            ("/controller_manager/robot_description", "/robot_description"),
        ],
        output="both",
        condition=IfCondition(LaunchConfiguration("use_ros2_control")),
    )

    joint_state_broadcaster_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            "joint_state_broadcaster",
            "--controller-manager",
            "/controller_manager",
        ],
        condition=IfCondition(LaunchConfiguration("use_ros2_control")),
    )

    arm_controller_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            "arm_controller",
            "--controller-manager",
            "/controller_manager",
        ],
        condition=IfCondition(LaunchConfiguration("use_ros2_control")),
    )

    gripper_controller_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            "gripper_controller",
            "--controller-manager",
            "/controller_manager",
        ],
        condition=IfCondition(LaunchConfiguration("use_ros2_control")),
    )

    arduino_bridge_node = Node(
        package="parametric_arm_control",
        executable="arduino_trajectory_bridge",
        name="arduino_trajectory_bridge",
        output="screen",
        parameters=[
            os.path.join(
                get_package_share_directory("parametric_arm_control"),
                "config",
                "arduino_bridge.yaml",
            ),
            {
                "serial_port": LaunchConfiguration("arduino_serial_port"),
                "serial_baudrate": ParameterValue(
                    LaunchConfiguration("arduino_serial_baudrate"), value_type=int
                ),
                "serial_connect_attempts": ParameterValue(
                    LaunchConfiguration("arduino_serial_connect_attempts"),
                    value_type=int,
                ),
                "serial_connect_retry_delay_sec": ParameterValue(
                    LaunchConfiguration("arduino_serial_connect_retry_delay_sec"),
                    value_type=float,
                ),
                "serial_open_settle_sec": ParameterValue(
                    LaunchConfiguration("arduino_serial_open_settle_sec"),
                    value_type=float,
                ),
                "state_stream_interval_ms": ParameterValue(
                    LaunchConfiguration("arduino_state_stream_interval_ms"),
                    value_type=int,
                ),
                "gripper_close_pwm_raw": ParameterValue(
                    LaunchConfiguration("arduino_gripper_close_pwm_raw"),
                    value_type=int,
                ),
                "action_profile_move_time_ms": ParameterValue(
                    LaunchConfiguration("arduino_action_profile_move_time_ms"),
                    value_type=int,
                ),
                "action_profile_acc_time_ms": ParameterValue(
                    LaunchConfiguration("arduino_action_profile_acc_time_ms"),
                    value_type=int,
                ),
                "dry_run": ParameterValue(
                    LaunchConfiguration("arduino_dry_run"), value_type=bool
                ),
                "trajectory_mode": LaunchConfiguration("arduino_trajectory_mode"),
                "command_interval_sec": ParameterValue(
                    LaunchConfiguration("arduino_command_interval_sec"),
                    value_type=float,
                ),
                "goal_completion_timeout_sec": ParameterValue(
                    LaunchConfiguration("arduino_goal_completion_timeout_sec"),
                    value_type=float,
                ),
                "state_feedback_required": ParameterValue(
                    LaunchConfiguration("arduino_state_feedback_required"),
                    value_type=bool,
                ),
                "ready_state_packets_required": ParameterValue(
                    LaunchConfiguration("arduino_ready_state_packets_required"),
                    value_type=int,
                ),
                "startup_home_on_connect": ParameterValue(
                    LaunchConfiguration("arduino_startup_home_on_connect"),
                    value_type=bool,
                ),
                "startup_home_ready_timeout_sec": ParameterValue(
                    LaunchConfiguration("arduino_startup_home_ready_timeout_sec"),
                    value_type=float,
                ),
                "use_joint_offsets": ParameterValue(
                    LaunchConfiguration("arduino_use_joint_offsets"),
                    value_type=bool,
                ),
                "open_loop_joint_state_tracking": ParameterValue(
                    LaunchConfiguration("arduino_open_loop_joint_state_tracking"),
                    value_type=bool,
                ),
            },
        ],
        condition=IfCondition(LaunchConfiguration("use_arduino_bridge")),
    )

    command_server_config = os.path.join(
        get_package_share_directory("parametric_arm_control"),
        "config",
        "command_server.yaml",
    )
    command_server_node = Node(
        package="parametric_arm_control",
        executable="arm_command_server",
        name="parametric_arm_command_server",
        output="screen",
        parameters=[command_server_config],
        condition=IfCondition(LaunchConfiguration("use_command_server")),
    )
    workspace_scene_node = Node(
        package="parametric_arm_moveit_config",
        executable="workspace_scene_publisher",
        name="workspace_scene_publisher",
        output="screen",
        parameters=[
            {
                "floor_enabled": ParameterValue(
                    LaunchConfiguration("workspace_floor_enabled"),
                    value_type=bool,
                ),
                "floor_z": ParameterValue(
                    LaunchConfiguration("workspace_floor_z"),
                    value_type=float,
                ),
                "floor_size_x": ParameterValue(
                    LaunchConfiguration("workspace_floor_size_x"),
                    value_type=float,
                ),
                "floor_size_y": ParameterValue(
                    LaunchConfiguration("workspace_floor_size_y"),
                    value_type=float,
                ),
                "collision_object_topic": "/collision_object",
                "direct_publish_repetitions": 20,
                "direct_publish_delay": 0.200,
                "keep_publishing": True,
                "keep_publish_period": 2.000,
            }
        ],
        condition=IfCondition(LaunchConfiguration("use_workspace_table")),
    )

    return LaunchDescription(
        [
            upper_arm_length_arg,
            forearm_to_ee_length_arg,
            base_yaw_joint_x_arg,
            base_yaw_joint_y_arg,
            base_yaw_joint_z_arg,
            wrist_pitch_joint_y_shortening_arg,
            use_command_server_arg,
            use_rviz_arg,
            use_dummy_hardware_arg,
            gripper_opening_arg,
            gripper_pregrasp_arg,
            gripper_tcp_x_arg,
            gripper_tcp_y_arg,
            gripper_tcp_z_arg,
            port_name_arg,
            baudrate_arg,
            use_ros2_control_arg,
            use_arduino_bridge_arg,
            arduino_serial_port_arg,
            arduino_serial_baudrate_arg,
            arduino_serial_connect_attempts_arg,
            arduino_serial_connect_retry_delay_sec_arg,
            arduino_serial_open_settle_sec_arg,
            arduino_state_stream_interval_ms_arg,
            arduino_gripper_close_pwm_raw_arg,
            arduino_action_profile_move_time_ms_arg,
            arduino_action_profile_acc_time_ms_arg,
            arduino_dry_run_arg,
            arduino_trajectory_mode_arg,
            arduino_command_interval_sec_arg,
            arduino_goal_completion_timeout_sec_arg,
            arduino_state_feedback_required_arg,
            arduino_ready_state_packets_required_arg,
            arduino_startup_home_on_connect_arg,
            arduino_startup_home_ready_timeout_sec_arg,
            arduino_use_joint_offsets_arg,
            arduino_open_loop_joint_state_tracking_arg,
            initial_base_yaw_arg,
            initial_shoulder_pitch_arg,
            initial_upper_arm_roll_arg,
            initial_elbow_pitch_arg,
            initial_forearm_roll_arg,
            initial_wrist_pitch_arg,
            initial_wrist_yaw_arg,
            initial_tool_roll_arg,
            initial_gripper_finger_arg,
            include_camera_arg,
            realsense_base_x_arg,
            realsense_base_y_arg,
            realsense_base_z_arg,
            realsense_base_roll_arg,
            realsense_base_pitch_arg,
            realsense_base_yaw_arg,
            use_realsense_camera_arg,
            realsense_serial_no_arg,
            realsense_depth_profile_arg,
            realsense_color_profile_arg,
            realsense_ordered_pointcloud_arg,
            realsense_allow_no_texture_points_arg,
            realsense_log_level_arg,
            use_workspace_table_arg,
            workspace_floor_enabled_arg,
            workspace_floor_z_arg,
            workspace_floor_size_x_arg,
            workspace_floor_size_y_arg,
            rviz_node,
            static_tf_node,
            robot_state_publisher,
            move_group_node,
            ros2_control_node,
            joint_state_broadcaster_spawner,
            arm_controller_spawner,
            gripper_controller_spawner,
            arduino_bridge_node,
            command_server_node,
            workspace_scene_node,
            OpaqueFunction(function=optional_realsense_launch),
        ]
    )
