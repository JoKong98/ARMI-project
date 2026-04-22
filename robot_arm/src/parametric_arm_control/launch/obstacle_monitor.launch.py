from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    point_cloud_topic_arg = DeclareLaunchArgument(
        "point_cloud_topic",
        default_value="/camera/camera/depth/color/points",
        description="PointCloud2 topic to monitor for workspace obstacle candidates.",
    )
    target_frame_arg = DeclareLaunchArgument(
        "target_frame",
        default_value="base_link",
        description="Frame used for obstacle ROI filtering and RViz markers.",
    )
    status_topic_arg = DeclareLaunchArgument(
        "status_topic",
        default_value="/obstacle_status",
        description="Human-readable obstacle status topic.",
    )
    marker_topic_arg = DeclareLaunchArgument(
        "marker_topic",
        default_value="/obstacle_markers",
        description="MarkerArray topic for obstacle voxel visualization.",
    )
    nearest_pose_topic_arg = DeclareLaunchArgument(
        "nearest_pose_topic",
        default_value="/nearest_obstacle_pose",
        description="PoseStamped topic for the nearest obstacle point in target_frame.",
    )
    publish_rate_hz_arg = DeclareLaunchArgument(
        "publish_rate_hz",
        default_value="2.0",
        description="Maximum obstacle monitor update rate.",
    )
    roi_x_min_arg = DeclareLaunchArgument("roi_x_min", default_value="-0.10")
    roi_x_max_arg = DeclareLaunchArgument("roi_x_max", default_value="0.65")
    roi_y_min_arg = DeclareLaunchArgument("roi_y_min", default_value="-0.55")
    roi_y_max_arg = DeclareLaunchArgument("roi_y_max", default_value="0.55")
    roi_z_min_arg = DeclareLaunchArgument(
        "roi_z_min",
        default_value="0.02",
        description="Minimum z in target_frame; keep this above the tabletop surface.",
    )
    roi_z_max_arg = DeclareLaunchArgument("roi_z_max", default_value="0.65")
    max_xy_radius_arg = DeclareLaunchArgument(
        "max_xy_radius",
        default_value="0.65",
        description="Maximum horizontal obstacle distance from target_frame origin. <=0 disables.",
    )
    max_3d_radius_arg = DeclareLaunchArgument(
        "max_3d_radius",
        default_value="0.75",
        description="Maximum 3D obstacle distance from target_frame origin. <=0 disables.",
    )
    voxel_size_arg = DeclareLaunchArgument(
        "voxel_size",
        default_value="0.025",
        description="Voxel marker size in meters.",
    )
    min_points_arg = DeclareLaunchArgument(
        "min_points",
        default_value="20",
        description="Minimum ROI point count before publishing obstacle markers.",
    )
    max_markers_arg = DeclareLaunchArgument(
        "max_markers",
        default_value="180",
        description="Maximum number of voxel markers to publish.",
    )
    max_points_arg = DeclareLaunchArgument(
        "max_points",
        default_value="20000",
        description="Maximum number of input cloud points processed per update.",
    )
    log_interval_sec_arg = DeclareLaunchArgument(
        "log_interval_sec",
        default_value="2.0",
        description="Seconds between info logs.",
    )
    marker_lifetime_sec_arg = DeclareLaunchArgument(
        "marker_lifetime_sec",
        default_value="0.50",
        description="Marker lifetime in RViz.",
    )

    monitor_node = Node(
        package="parametric_arm_control",
        executable="pointcloud_obstacle_monitor",
        name="pointcloud_obstacle_monitor",
        output="screen",
        parameters=[
            {
                "point_cloud_topic": LaunchConfiguration("point_cloud_topic"),
                "target_frame": LaunchConfiguration("target_frame"),
                "status_topic": LaunchConfiguration("status_topic"),
                "marker_topic": LaunchConfiguration("marker_topic"),
                "nearest_pose_topic": LaunchConfiguration("nearest_pose_topic"),
                "publish_rate_hz": ParameterValue(
                    LaunchConfiguration("publish_rate_hz"), value_type=float
                ),
                "roi_x_min": ParameterValue(LaunchConfiguration("roi_x_min"), value_type=float),
                "roi_x_max": ParameterValue(LaunchConfiguration("roi_x_max"), value_type=float),
                "roi_y_min": ParameterValue(LaunchConfiguration("roi_y_min"), value_type=float),
                "roi_y_max": ParameterValue(LaunchConfiguration("roi_y_max"), value_type=float),
                "roi_z_min": ParameterValue(LaunchConfiguration("roi_z_min"), value_type=float),
                "roi_z_max": ParameterValue(LaunchConfiguration("roi_z_max"), value_type=float),
                "max_xy_radius": ParameterValue(
                    LaunchConfiguration("max_xy_radius"), value_type=float
                ),
                "max_3d_radius": ParameterValue(
                    LaunchConfiguration("max_3d_radius"), value_type=float
                ),
                "voxel_size": ParameterValue(LaunchConfiguration("voxel_size"), value_type=float),
                "min_points": ParameterValue(LaunchConfiguration("min_points"), value_type=int),
                "max_markers": ParameterValue(LaunchConfiguration("max_markers"), value_type=int),
                "max_points": ParameterValue(LaunchConfiguration("max_points"), value_type=int),
                "log_interval_sec": ParameterValue(
                    LaunchConfiguration("log_interval_sec"), value_type=float
                ),
                "marker_lifetime_sec": ParameterValue(
                    LaunchConfiguration("marker_lifetime_sec"), value_type=float
                ),
            }
        ],
    )

    return LaunchDescription(
        [
            point_cloud_topic_arg,
            target_frame_arg,
            status_topic_arg,
            marker_topic_arg,
            nearest_pose_topic_arg,
            publish_rate_hz_arg,
            roi_x_min_arg,
            roi_x_max_arg,
            roi_y_min_arg,
            roi_y_max_arg,
            roi_z_min_arg,
            roi_z_max_arg,
            max_xy_radius_arg,
            max_3d_radius_arg,
            voxel_size_arg,
            min_points_arg,
            max_markers_arg,
            max_points_arg,
            log_interval_sec_arg,
            marker_lifetime_sec_arg,
            monitor_node,
        ]
    )
