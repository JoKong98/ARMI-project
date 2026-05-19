from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    point_cloud_topic_arg = DeclareLaunchArgument(
        "point_cloud_topic",
        default_value="/camera/camera/depth/color/points",
        description="Depth PointCloud2 topic recorded into the environment map.",
    )
    target_frame_arg = DeclareLaunchArgument(
        "target_frame",
        default_value="base_link",
        description="Frame used for the saved environment map.",
    )
    scan_pose_names_arg = DeclareLaunchArgument(
        "scan_pose_names",
        default_value="sweep_left,sweep_center_high,sweep_right",
        description="Comma-separated named poses visited while recording the environment.",
    )
    map_dir_arg = DeclareLaunchArgument(
        "map_dir",
        default_value="/home/ascroid/robot_ws/task_logs/environment_maps",
        description="Directory where environment scan files are written.",
    )
    storage_voxel_size_arg = DeclareLaunchArgument(
        "storage_voxel_size",
        default_value="0.005",
        description="Saved PLY downsample size in meters. Raw filtered points remain in NPZ.",
    )
    capture_during_motion_arg = DeclareLaunchArgument(
        "capture_during_motion",
        default_value="true",
        description="Keep recording while moving between scan poses.",
    )
    motion_only_arg = DeclareLaunchArgument(
        "motion_only",
        default_value="false",
        description="Move through scan poses without requiring or saving point clouds.",
    )

    node = Node(
        package="parametric_arm_control",
        executable="environment_scan_recorder",
        name="environment_scan_recorder",
        output="screen",
        parameters=[
            {
                "point_cloud_topic": LaunchConfiguration("point_cloud_topic"),
                "target_frame": LaunchConfiguration("target_frame"),
                "scan_pose_names": LaunchConfiguration("scan_pose_names"),
                "map_dir": LaunchConfiguration("map_dir"),
                "storage_voxel_size": ParameterValue(
                    LaunchConfiguration("storage_voxel_size"), value_type=float
                ),
                "capture_during_motion": ParameterValue(
                    LaunchConfiguration("capture_during_motion"), value_type=bool
                ),
                "motion_only": ParameterValue(
                    LaunchConfiguration("motion_only"), value_type=bool
                ),
            }
        ],
    )

    return LaunchDescription(
        [
            point_cloud_topic_arg,
            target_frame_arg,
            scan_pose_names_arg,
            map_dir_arg,
            storage_voxel_size_arg,
            capture_during_motion_arg,
            motion_only_arg,
            node,
        ]
    )
