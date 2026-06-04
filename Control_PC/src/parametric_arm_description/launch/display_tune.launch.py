from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import Command, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    declared_arguments = [
        DeclareLaunchArgument(
            "base_yaw_joint_x",
            default_value="0.01425",
            description="Base yaw joint x origin relative to base_motor_link, in meters.",
        ),
        DeclareLaunchArgument(
            "base_yaw_joint_y",
            default_value="-0.02",
            description="Base yaw joint y origin relative to base_motor_link, in meters.",
        ),
        DeclareLaunchArgument(
            "base_yaw_joint_z",
            default_value="-0.006",
            description="Base yaw joint z origin relative to base_motor_link, in meters.",
        ),
        DeclareLaunchArgument(
            "wrist_pitch_joint_y_shortening",
            default_value="0.0",
            description="Temporary joint 5 to 6 shortening preview, in meters.",
        ),
        DeclareLaunchArgument(
            "gripper_tcp_x",
            default_value="0.0",
            description="Gripper TCP x offset from the gripper motor/mount frame, in meters.",
        ),
        DeclareLaunchArgument(
            "gripper_tcp_y",
            default_value="-0.070",
            description="Gripper TCP y offset from the gripper motor/mount frame, in meters.",
        ),
        DeclareLaunchArgument(
            "gripper_tcp_z",
            default_value="0.020",
            description="Gripper TCP z offset from the gripper motor/mount frame, in meters.",
        ),
        DeclareLaunchArgument(
            "include_camera",
            default_value="true",
            description="Include the wrist RealSense visual and camera TF links.",
        ),
        DeclareLaunchArgument(
            "include_gripper",
            default_value="true",
            description="Include gripper links and joints.",
        ),
        DeclareLaunchArgument(
            "rviz_config",
            default_value=PathJoinSubstitution(
                [
                    FindPackageShare("parametric_arm_description"),
                    "rviz",
                    "display_tune.rviz",
                ]
            ),
            description="RViz config for lightweight URDF tuning.",
        ),
    ]

    description_xacro = PathJoinSubstitution(
        [
            FindPackageShare("parametric_arm_description"),
            "urdf",
            "parametric_arm.urdf.xacro",
        ]
    )

    robot_description = ParameterValue(
        Command(
            [
                "xacro ",
                description_xacro,
                " use_dummy_hardware:=true",
                " include_camera:=",
                LaunchConfiguration("include_camera"),
                " include_gripper:=",
                LaunchConfiguration("include_gripper"),
                " base_yaw_joint_x:=",
                LaunchConfiguration("base_yaw_joint_x"),
                " base_yaw_joint_y:=",
                LaunchConfiguration("base_yaw_joint_y"),
                " base_yaw_joint_z:=",
                LaunchConfiguration("base_yaw_joint_z"),
                " wrist_pitch_joint_y_shortening:=",
                LaunchConfiguration("wrist_pitch_joint_y_shortening"),
                " gripper_tcp_x:=",
                LaunchConfiguration("gripper_tcp_x"),
                " gripper_tcp_y:=",
                LaunchConfiguration("gripper_tcp_y"),
                " gripper_tcp_z:=",
                LaunchConfiguration("gripper_tcp_z"),
            ]
        ),
        value_type=str,
    )

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        parameters=[{"robot_description": robot_description}],
        output="screen",
    )

    joint_state_publisher_gui = Node(
        package="joint_state_publisher_gui",
        executable="joint_state_publisher_gui",
        parameters=[{"use_gui": True}],
        output="screen",
    )

    rviz = Node(
        package="rviz2",
        executable="rviz2",
        arguments=["-d", LaunchConfiguration("rviz_config")],
        output="screen",
    )

    return LaunchDescription(
        declared_arguments
        + [
            robot_state_publisher,
            joint_state_publisher_gui,
            rviz,
        ]
    )
