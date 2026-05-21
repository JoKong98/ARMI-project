from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    map_path_arg = DeclareLaunchArgument(
        "map_path",
        default_value="",
        description="Specific environment map metadata YAML. Empty means latest map in map_dir.",
    )
    map_dir_arg = DeclareLaunchArgument(
        "map_dir",
        default_value="/home/ascroid/robot_ws/task_logs/environment_maps",
        description="Directory searched for the latest saved environment map.",
    )
    target_frame_arg = DeclareLaunchArgument(
        "target_frame",
        default_value="",
        description="Override map frame. Empty uses the frame stored in map metadata.",
    )
    object_id_arg = DeclareLaunchArgument(
        "object_id",
        default_value="environment_static_map",
        description="MoveIt collision object id for the loaded environment map.",
    )
    apply_map_service_arg = DeclareLaunchArgument(
        "apply_map_service",
        default_value="/apply_environment_map",
        description="Trigger service that loads the saved map into MoveIt.",
    )
    clear_map_service_arg = DeclareLaunchArgument(
        "clear_map_service",
        default_value="/clear_environment_map",
        description="Trigger service that removes the loaded map collision object.",
    )
    voxel_size_arg = DeclareLaunchArgument(
        "voxel_size",
        default_value="0.025",
        description="Collision box voxel size in meters for planning scene use.",
    )
    box_padding_arg = DeclareLaunchArgument(
        "box_padding",
        default_value="0.002",
        description="Extra padding added to each environment collision voxel.",
    )
    max_boxes_arg = DeclareLaunchArgument(
        "max_boxes",
        default_value="500",
        description="Maximum number of collision boxes loaded into MoveIt.",
    )
    min_points_arg = DeclareLaunchArgument(
        "min_points",
        default_value="100",
        description="Minimum saved map points required before applying the map.",
    )
    auto_apply_on_start_arg = DeclareLaunchArgument(
        "auto_apply_on_start",
        default_value="false",
        description="Load the latest environment map automatically after launch.",
    )
    workspace_filter_enabled_arg = DeclareLaunchArgument(
        "workspace_filter_enabled",
        default_value="true",
        description="Ignore saved map points outside the arm's reachable workspace.",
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
        executable="environment_map_collision_loader",
        name="environment_map_collision_loader",
        output="screen",
        parameters=[
            {
                "map_path": LaunchConfiguration("map_path"),
                "map_dir": LaunchConfiguration("map_dir"),
                "target_frame": LaunchConfiguration("target_frame"),
                "object_id": LaunchConfiguration("object_id"),
                "apply_map_service": LaunchConfiguration("apply_map_service"),
                "clear_map_service": LaunchConfiguration("clear_map_service"),
                "voxel_size": ParameterValue(LaunchConfiguration("voxel_size"), value_type=float),
                "box_padding": ParameterValue(LaunchConfiguration("box_padding"), value_type=float),
                "max_boxes": ParameterValue(LaunchConfiguration("max_boxes"), value_type=int),
                "min_points": ParameterValue(LaunchConfiguration("min_points"), value_type=int),
                "auto_apply_on_start": ParameterValue(
                    LaunchConfiguration("auto_apply_on_start"), value_type=bool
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
            map_path_arg,
            map_dir_arg,
            target_frame_arg,
            object_id_arg,
            apply_map_service_arg,
            clear_map_service_arg,
            voxel_size_arg,
            box_padding_arg,
            max_boxes_arg,
            min_points_arg,
            auto_apply_on_start_arg,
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
