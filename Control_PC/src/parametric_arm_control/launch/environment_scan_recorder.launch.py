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
    start_capture_service_arg = DeclareLaunchArgument(
        "start_capture_service",
        default_value="/start_environment_scan_capture",
        description="Trigger service that starts manual point-cloud map capture.",
    )
    stop_capture_service_arg = DeclareLaunchArgument(
        "stop_capture_service",
        default_value="/stop_environment_scan_capture",
        description="Trigger service that stops manual capture and saves the map.",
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
    live_preview_enabled_arg = DeclareLaunchArgument(
        "live_preview_enabled",
        default_value="true",
        description="Publish the accumulated scan map as a live RViz PointCloud2 preview.",
    )
    live_preview_topic_arg = DeclareLaunchArgument(
        "live_preview_topic",
        default_value="/environment_scan_preview_cloud",
        description="PointCloud2 topic for the live accumulated environment scan preview.",
    )
    live_preview_rate_hz_arg = DeclareLaunchArgument(
        "live_preview_rate_hz",
        default_value="2.0",
        description="Publish rate for the live accumulated environment scan preview.",
    )
    live_preview_voxel_size_arg = DeclareLaunchArgument(
        "live_preview_voxel_size",
        default_value="0.015",
        description="Downsample size for the live preview cloud, in meters.",
    )
    live_preview_max_points_arg = DeclareLaunchArgument(
        "live_preview_max_points",
        default_value="120000",
        description="Maximum points published in each live preview cloud.",
    )
    max_points_per_cloud_arg = DeclareLaunchArgument(
        "max_points_per_cloud",
        default_value="120000",
        description="Maximum points kept from each incoming PointCloud2 message.",
    )
    max_total_points_arg = DeclareLaunchArgument(
        "max_total_points",
        default_value="0",
        description="Maximum raw points retained for one scan. Use 0 for unlimited capture.",
    )
    ignore_bottom_fraction_arg = DeclareLaunchArgument(
        "ignore_bottom_fraction",
        default_value="0.10",
        description="Fraction of the bottom image band ignored from organized PointCloud2 input.",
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
    workspace_filter_enabled_arg = DeclareLaunchArgument(
        "workspace_filter_enabled",
        default_value="true",
        description="Ignore scan points outside the arm's reachable workspace.",
    )
    workspace_x_min_arg = DeclareLaunchArgument("workspace_x_min", default_value="-0.25")
    workspace_x_max_arg = DeclareLaunchArgument("workspace_x_max", default_value="0.75")
    workspace_y_min_arg = DeclareLaunchArgument("workspace_y_min", default_value="-0.55")
    workspace_y_max_arg = DeclareLaunchArgument("workspace_y_max", default_value="0.75")
    workspace_z_min_arg = DeclareLaunchArgument("workspace_z_min", default_value="0.02")
    workspace_z_max_arg = DeclareLaunchArgument("workspace_z_max", default_value="0.85")
    workspace_max_xy_radius_arg = DeclareLaunchArgument(
        "workspace_max_xy_radius", default_value="0.80"
    )
    workspace_max_3d_radius_arg = DeclareLaunchArgument(
        "workspace_max_3d_radius", default_value="1.00"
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
                "start_capture_service": LaunchConfiguration("start_capture_service"),
                "stop_capture_service": LaunchConfiguration("stop_capture_service"),
                "map_dir": LaunchConfiguration("map_dir"),
                "storage_voxel_size": ParameterValue(
                    LaunchConfiguration("storage_voxel_size"), value_type=float
                ),
                "live_preview_enabled": ParameterValue(
                    LaunchConfiguration("live_preview_enabled"), value_type=bool
                ),
                "live_preview_topic": LaunchConfiguration("live_preview_topic"),
                "live_preview_rate_hz": ParameterValue(
                    LaunchConfiguration("live_preview_rate_hz"), value_type=float
                ),
                "live_preview_voxel_size": ParameterValue(
                    LaunchConfiguration("live_preview_voxel_size"), value_type=float
                ),
                "live_preview_max_points": ParameterValue(
                    LaunchConfiguration("live_preview_max_points"), value_type=int
                ),
                "max_points_per_cloud": ParameterValue(
                    LaunchConfiguration("max_points_per_cloud"), value_type=int
                ),
                "max_total_points": ParameterValue(
                    LaunchConfiguration("max_total_points"), value_type=int
                ),
                "ignore_bottom_fraction": ParameterValue(
                    LaunchConfiguration("ignore_bottom_fraction"), value_type=float
                ),
                "capture_during_motion": ParameterValue(
                    LaunchConfiguration("capture_during_motion"), value_type=bool
                ),
                "motion_only": ParameterValue(
                    LaunchConfiguration("motion_only"), value_type=bool
                ),
                "workspace_filter_enabled": ParameterValue(
                    LaunchConfiguration("workspace_filter_enabled"), value_type=bool
                ),
                "workspace_x_min": ParameterValue(
                    LaunchConfiguration("workspace_x_min"), value_type=float
                ),
                "workspace_x_max": ParameterValue(
                    LaunchConfiguration("workspace_x_max"), value_type=float
                ),
                "workspace_y_min": ParameterValue(
                    LaunchConfiguration("workspace_y_min"), value_type=float
                ),
                "workspace_y_max": ParameterValue(
                    LaunchConfiguration("workspace_y_max"), value_type=float
                ),
                "workspace_z_min": ParameterValue(
                    LaunchConfiguration("workspace_z_min"), value_type=float
                ),
                "workspace_z_max": ParameterValue(
                    LaunchConfiguration("workspace_z_max"), value_type=float
                ),
                "workspace_max_xy_radius": ParameterValue(
                    LaunchConfiguration("workspace_max_xy_radius"), value_type=float
                ),
                "workspace_max_3d_radius": ParameterValue(
                    LaunchConfiguration("workspace_max_3d_radius"), value_type=float
                ),
            }
        ],
    )

    return LaunchDescription(
        [
            point_cloud_topic_arg,
            target_frame_arg,
            scan_pose_names_arg,
            start_capture_service_arg,
            stop_capture_service_arg,
            map_dir_arg,
            storage_voxel_size_arg,
            live_preview_enabled_arg,
            live_preview_topic_arg,
            live_preview_rate_hz_arg,
            live_preview_voxel_size_arg,
            live_preview_max_points_arg,
            max_points_per_cloud_arg,
            max_total_points_arg,
            ignore_bottom_fraction_arg,
            capture_during_motion_arg,
            motion_only_arg,
            workspace_filter_enabled_arg,
            workspace_x_min_arg,
            workspace_x_max_arg,
            workspace_y_min_arg,
            workspace_y_max_arg,
            workspace_z_min_arg,
            workspace_z_max_arg,
            workspace_max_xy_radius_arg,
            workspace_max_3d_radius_arg,
            node,
        ]
    )
