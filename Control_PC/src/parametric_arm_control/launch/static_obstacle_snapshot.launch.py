from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    node_name_arg = DeclareLaunchArgument(
        "node_name",
        default_value="static_obstacle_snapshot",
        description="ROS node name for this snapshot service instance.",
    )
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
    detection_topic_arg = DeclareLaunchArgument(
        "detection_topic",
        default_value="/recognized_objects",
        description="DetectedObjectArray topic used to exclude target-object neighborhoods.",
    )
    target_exclusion_topic_arg = DeclareLaunchArgument(
        "target_exclusion_topic",
        default_value="/local_obstacle_exclusion_targets",
        description="Task-selected DetectedObjectArray topic used for immediate target exclusion.",
    )
    grasp_candidate_topic_arg = DeclareLaunchArgument(
        "grasp_candidate_topic",
        default_value="/grasp_candidates",
        description="GraspCandidateArray topic used for object-size/yaw shaped exclusions.",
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
        default_value="0.015",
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
    max_input_points_arg = DeclareLaunchArgument(
        "max_input_points",
        default_value="60000",
        description="Maximum input point count sampled before voxelizing. <=0 keeps all points.",
    )
    publish_repetitions_arg = DeclareLaunchArgument(
        "publish_repetitions",
        default_value="3",
        description="Number of times to publish ADD/REMOVE collision objects.",
    )
    ignore_bottom_fraction_arg = DeclareLaunchArgument(
        "ignore_bottom_fraction",
        default_value="0.10",
        description="Fraction of bottom image rows ignored for organized point clouds.",
    )
    ignore_right_fraction_arg = DeclareLaunchArgument(
        "ignore_right_fraction",
        default_value="0.40",
        description="Right-side image-column fraction ignored in the bottom-right crop.",
    )
    ignore_right_bottom_fraction_arg = DeclareLaunchArgument(
        "ignore_right_bottom_fraction",
        default_value="0.18",
        description="Bottom image-row fraction used with ignore_right_fraction for corner gripper crop.",
    )
    exclude_detected_objects_arg = DeclareLaunchArgument(
        "exclude_detected_objects",
        default_value="true",
        description="Remove detected target neighborhoods from the obstacle snapshot.",
    )
    exclude_labels_arg = DeclareLaunchArgument(
        "exclude_labels",
        default_value="all",
        description="Comma-separated labels to exclude from obstacle points, or all.",
    )
    exclusion_radius_arg = DeclareLaunchArgument(
        "exclusion_radius",
        default_value="0.085",
        description="XY radius around detected objects to remove from obstacle points.",
    )
    exclusion_z_below_arg = DeclareLaunchArgument(
        "exclusion_z_below",
        default_value="0.040",
        description="Meters below detected object center removed from obstacle points.",
    )
    exclusion_z_above_arg = DeclareLaunchArgument(
        "exclusion_z_above",
        default_value="0.120",
        description="Meters above detected object center removed from obstacle points.",
    )
    use_candidate_shape_exclusion_arg = DeclareLaunchArgument(
        "use_candidate_shape_exclusion",
        default_value="true",
        description="Use grasp candidate object_size/object_yaw to exclude object-shaped point clouds.",
    )
    exclusion_shape_padding_xy_arg = DeclareLaunchArgument(
        "exclusion_shape_padding_xy",
        default_value="0.040",
        description="XY padding around candidate object size for shaped point-cloud exclusion.",
    )
    exclusion_shape_padding_z_arg = DeclareLaunchArgument(
        "exclusion_shape_padding_z",
        default_value="0.040",
        description="Z padding around candidate object size for shaped point-cloud exclusion.",
    )
    detection_max_age_sec_arg = DeclareLaunchArgument(
        "detection_max_age_sec",
        default_value="10.0",
        description="Maximum age of detections used for target-neighborhood exclusion.",
    )
    workspace_filter_enabled_arg = DeclareLaunchArgument(
        "workspace_filter_enabled",
        default_value="true",
        description="Ignore obstacle points outside the robot arm's reachable workspace.",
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
        executable="static_obstacle_snapshot",
        name=LaunchConfiguration("node_name"),
        output="screen",
        parameters=[
            {
                "point_cloud_topic": LaunchConfiguration("point_cloud_topic"),
                "target_frame": LaunchConfiguration("target_frame"),
                "object_id": LaunchConfiguration("object_id"),
                "snapshot_service": LaunchConfiguration("snapshot_service"),
                "clear_service": LaunchConfiguration("clear_service"),
                "detection_topic": LaunchConfiguration("detection_topic"),
                "target_exclusion_topic": LaunchConfiguration("target_exclusion_topic"),
                "grasp_candidate_topic": LaunchConfiguration("grasp_candidate_topic"),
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
                "max_input_points": ParameterValue(
                    LaunchConfiguration("max_input_points"), value_type=int
                ),
                "publish_repetitions": ParameterValue(
                    LaunchConfiguration("publish_repetitions"), value_type=int
                ),
                "ignore_bottom_fraction": ParameterValue(
                    LaunchConfiguration("ignore_bottom_fraction"), value_type=float
                ),
                "ignore_right_fraction": ParameterValue(
                    LaunchConfiguration("ignore_right_fraction"), value_type=float
                ),
                "ignore_right_bottom_fraction": ParameterValue(
                    LaunchConfiguration("ignore_right_bottom_fraction"), value_type=float
                ),
                "exclude_detected_objects": ParameterValue(
                    LaunchConfiguration("exclude_detected_objects"), value_type=bool
                ),
                "exclude_labels": LaunchConfiguration("exclude_labels"),
                "exclusion_radius": ParameterValue(
                    LaunchConfiguration("exclusion_radius"), value_type=float
                ),
                "exclusion_z_below": ParameterValue(
                    LaunchConfiguration("exclusion_z_below"), value_type=float
                ),
                "exclusion_z_above": ParameterValue(
                    LaunchConfiguration("exclusion_z_above"), value_type=float
                ),
                "use_candidate_shape_exclusion": ParameterValue(
                    LaunchConfiguration("use_candidate_shape_exclusion"), value_type=bool
                ),
                "exclusion_shape_padding_xy": ParameterValue(
                    LaunchConfiguration("exclusion_shape_padding_xy"), value_type=float
                ),
                "exclusion_shape_padding_z": ParameterValue(
                    LaunchConfiguration("exclusion_shape_padding_z"), value_type=float
                ),
                "detection_max_age_sec": ParameterValue(
                    LaunchConfiguration("detection_max_age_sec"), value_type=float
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
            node_name_arg,
            point_cloud_topic_arg,
            target_frame_arg,
            object_id_arg,
            snapshot_service_arg,
            clear_service_arg,
            detection_topic_arg,
            target_exclusion_topic_arg,
            grasp_candidate_topic_arg,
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
            max_input_points_arg,
            publish_repetitions_arg,
            ignore_bottom_fraction_arg,
            ignore_right_fraction_arg,
            ignore_right_bottom_fraction_arg,
            exclude_detected_objects_arg,
            exclude_labels_arg,
            exclusion_radius_arg,
            exclusion_z_below_arg,
            exclusion_z_above_arg,
            use_candidate_shape_exclusion_arg,
            exclusion_shape_padding_xy_arg,
            exclusion_shape_padding_z_arg,
            detection_max_age_sec_arg,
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
