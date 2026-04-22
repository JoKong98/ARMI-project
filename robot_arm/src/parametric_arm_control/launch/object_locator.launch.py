from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    point_cloud_topic_arg = DeclareLaunchArgument(
        "point_cloud_topic",
        default_value="/camera/camera/depth/color/points",
        description="Input D435 point cloud topic.",
    )
    target_frame_arg = DeclareLaunchArgument(
        "target_frame",
        default_value="base_link",
        description="Frame used for detected object pose output.",
    )
    table_surface_z_arg = DeclareLaunchArgument(
        "table_surface_z",
        default_value="-0.001",
        description="Estimated tabletop surface height in target_frame.",
    )
    min_height_above_surface_arg = DeclareLaunchArgument(
        "min_height_above_surface",
        default_value="0.015",
        description="Minimum object point height above the tabletop surface.",
    )
    max_height_above_surface_arg = DeclareLaunchArgument(
        "max_height_above_surface",
        default_value="0.160",
        description="Maximum object point height above the tabletop surface.",
    )
    roi_x_min_arg = DeclareLaunchArgument(
        "roi_x_min",
        default_value="0.08",
        description="Minimum X coordinate of the tabletop object search ROI.",
    )
    roi_x_max_arg = DeclareLaunchArgument(
        "roi_x_max",
        default_value="0.65",
        description="Maximum X coordinate of the tabletop object search ROI.",
    )
    roi_y_min_arg = DeclareLaunchArgument(
        "roi_y_min",
        default_value="-0.18",
        description="Minimum Y coordinate of the tabletop object search ROI.",
    )
    roi_y_max_arg = DeclareLaunchArgument(
        "roi_y_max",
        default_value="0.48",
        description="Maximum Y coordinate of the tabletop object search ROI.",
    )
    min_candidate_points_arg = DeclareLaunchArgument(
        "min_candidate_points",
        default_value="40",
        description="Minimum number of candidate points required before publishing a detection.",
    )
    publish_rate_hz_arg = DeclareLaunchArgument(
        "publish_rate_hz",
        default_value="5.0",
        description="Maximum detected pose publish rate.",
    )
    cluster_bin_size_arg = DeclareLaunchArgument(
        "cluster_bin_size",
        default_value="0.035",
        description="XY grid bin size used to find the densest point-cloud region.",
    )
    cluster_radius_arg = DeclareLaunchArgument(
        "cluster_radius",
        default_value="0.075",
        description="XY radius around the densest point-cloud bin used as the object cluster.",
    )
    smoothing_alpha_arg = DeclareLaunchArgument(
        "smoothing_alpha",
        default_value="0.35",
        description="Low-pass filter coefficient for detected XY position.",
    )

    node = Node(
        package="parametric_arm_control",
        executable="pointcloud_object_locator",
        name="pointcloud_object_locator",
        output="screen",
        parameters=[
            {"point_cloud_topic": LaunchConfiguration("point_cloud_topic")},
            {"target_frame": LaunchConfiguration("target_frame")},
            {"table_surface_z": ParameterValue(LaunchConfiguration("table_surface_z"), value_type=float)},
            {
                "min_height_above_surface": ParameterValue(
                    LaunchConfiguration("min_height_above_surface"), value_type=float
                )
            },
            {
                "max_height_above_surface": ParameterValue(
                    LaunchConfiguration("max_height_above_surface"), value_type=float
                )
            },
            {"roi_x_min": ParameterValue(LaunchConfiguration("roi_x_min"), value_type=float)},
            {"roi_x_max": ParameterValue(LaunchConfiguration("roi_x_max"), value_type=float)},
            {"roi_y_min": ParameterValue(LaunchConfiguration("roi_y_min"), value_type=float)},
            {"roi_y_max": ParameterValue(LaunchConfiguration("roi_y_max"), value_type=float)},
            {
                "min_candidate_points": ParameterValue(
                    LaunchConfiguration("min_candidate_points"), value_type=int
                )
            },
            {"publish_rate_hz": ParameterValue(LaunchConfiguration("publish_rate_hz"), value_type=float)},
            {"cluster_bin_size": ParameterValue(LaunchConfiguration("cluster_bin_size"), value_type=float)},
            {"cluster_radius": ParameterValue(LaunchConfiguration("cluster_radius"), value_type=float)},
            {"smoothing_alpha": ParameterValue(LaunchConfiguration("smoothing_alpha"), value_type=float)},
        ],
    )

    return LaunchDescription(
        [
            point_cloud_topic_arg,
            target_frame_arg,
            table_surface_z_arg,
            min_height_above_surface_arg,
            max_height_above_surface_arg,
            roi_x_min_arg,
            roi_x_max_arg,
            roi_y_min_arg,
            roi_y_max_arg,
            min_candidate_points_arg,
            publish_rate_hz_arg,
            cluster_bin_size_arg,
            cluster_radius_arg,
            smoothing_alpha_arg,
            node,
        ]
    )
