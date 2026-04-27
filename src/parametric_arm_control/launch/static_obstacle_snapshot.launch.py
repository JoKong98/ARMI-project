from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    point_cloud_topic_arg = DeclareLaunchArgument(
        "point_cloud_topic",
        default_value="/camera/camera/depth/color/points",
        description="PointCloud2 topic to capture as a persistent static obstacle snapshot.",
    )
    target_frame_arg = DeclareLaunchArgument(
        "target_frame",
        default_value="base_link",
        description="Frame used for ROI filtering and collision object publication.",
    )
    object_id_arg = DeclareLaunchArgument(
        "object_id",
        default_value="static_obstacle_snapshot",
        description="MoveIt collision object id used for the static obstacle snapshot.",
    )
    snapshot_service_arg = DeclareLaunchArgument(
        "snapshot_service",
        default_value="/snapshot_static_obstacles",
        description="Trigger service that captures the latest point cloud into MoveIt.",
    )
    clear_service_arg = DeclareLaunchArgument(
        "clear_service",
        default_value="/clear_static_obstacles",
        description="Trigger service that removes the snapshot collision object.",
    )
    roi_x_min_arg = DeclareLaunchArgument("roi_x_min", default_value="-0.10")
    roi_x_max_arg = DeclareLaunchArgument("roi_x_max", default_value="0.65")
    roi_y_min_arg = DeclareLaunchArgument("roi_y_min", default_value="-0.55")
    roi_y_max_arg = DeclareLaunchArgument("roi_y_max", default_value="0.55")
    roi_z_min_arg = DeclareLaunchArgument(
        "roi_z_min",
        default_value="0.015",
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
        description="Collision box voxel size in meters.",
    )
    box_padding_arg = DeclareLaunchArgument(
        "box_padding",
        default_value="0.002",
        description="Extra padding added to each collision voxel box.",
    )
    max_boxes_arg = DeclareLaunchArgument(
        "max_boxes",
        default_value="320",
        description="Maximum number of collision boxes in the snapshot.",
    )
    min_points_arg = DeclareLaunchArgument(
        "min_points",
        default_value="50",
        description="Minimum ROI point count required before publishing the snapshot.",
    )

    node = Node(
        package="parametric_arm_control",
        executable="static_obstacle_snapshot",
        name="static_obstacle_snapshot",
        output="screen",
        parameters=[
            {
                "point_cloud_topic": LaunchConfiguration("point_cloud_topic"),
                "target_frame": LaunchConfiguration("target_frame"),
                "object_id": LaunchConfiguration("object_id"),
                "snapshot_service": LaunchConfiguration("snapshot_service"),
                "clear_service": LaunchConfiguration("clear_service"),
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
                "box_padding": ParameterValue(LaunchConfiguration("box_padding"), value_type=float),
                "max_boxes": ParameterValue(LaunchConfiguration("max_boxes"), value_type=int),
                "min_points": ParameterValue(LaunchConfiguration("min_points"), value_type=int),
            }
        ],
    )

    return LaunchDescription(
        [
            point_cloud_topic_arg,
            target_frame_arg,
            object_id_arg,
            snapshot_service_arg,
            clear_service_arg,
            roi_x_min_arg,
            roi_x_max_arg,
            roi_y_min_arg,
            roi_y_max_arg,
            roi_z_min_arg,
            roi_z_max_arg,
            max_xy_radius_arg,
            max_3d_radius_arg,
            voxel_size_arg,
            box_padding_arg,
            max_boxes_arg,
            min_points_arg,
            node,
        ]
    )
