#include <chrono>
#include <algorithm>
#include <cctype>
#include <cmath>
#include <memory>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

#include <Eigen/Geometry>
#include <geometry_msgs/msg/point.hpp>
#include <geometry_msgs/msg/pose.hpp>
#include <geometry_msgs/msg/pose_stamped.hpp>
#include <geometry_msgs/msg/vector3_stamped.hpp>
#include <moveit/planning_scene/planning_scene.hpp>
#include <moveit/planning_scene_interface/planning_scene_interface.hpp>
#include <moveit/robot_trajectory/robot_trajectory.hpp>
#include <moveit/task_constructor/container.h>
#include <moveit/task_constructor/solvers/cartesian_path.h>
#include <moveit/task_constructor/solvers/joint_interpolation.h>
#include <moveit/task_constructor/solvers/pipeline_planner.h>
#include <moveit/task_constructor/stages/compute_ik.h>
#include <moveit/task_constructor/stages/connect.h>
#include <moveit/task_constructor/stages/current_state.h>
#include <moveit/task_constructor/stages/generate_grasp_pose.h>
#include <moveit/task_constructor/stages/generate_pose.h>
#include <moveit/task_constructor/stages/generate_place_pose.h>
#include <moveit/task_constructor/stages/modify_planning_scene.h>
#include <moveit/task_constructor/stages/move_relative.h>
#include <moveit/task_constructor/stages/move_to.h>
#include <moveit/task_constructor/stages/predicate_filter.h>
#include <moveit/task_constructor/task.h>
#include <moveit_msgs/msg/collision_object.hpp>
#include <moveit_msgs/msg/move_it_error_codes.hpp>
#include <moveit_msgs/msg/object_color.hpp>
#include <parametric_arm_interfaces/srv/pick_place_to_pose.hpp>
#include <rclcpp/rclcpp.hpp>
#include <shape_msgs/msg/solid_primitive.hpp>
#include <std_msgs/msg/color_rgba.hpp>
#include <visualization_msgs/msg/marker_array.hpp>

namespace mtc = moveit::task_constructor;
using namespace std::chrono_literals;

namespace
{
const rclcpp::Logger kLogger = rclcpp::get_logger("parametric_arm_mtc");

void logTaskFailure(const mtc::Task& task)
{
  std::ostringstream state_stream;
  task.printState(state_stream);
  RCLCPP_ERROR(kLogger, "MTC task state at failure:\n%s", state_stream.str().c_str());

  std::ostringstream failure_stream;
  if (task.explainFailure(failure_stream))
  {
    RCLCPP_ERROR(kLogger, "MTC failure explanation:\n%s", failure_stream.str().c_str());
  }
}

std::string summarizeTaskFailure(const mtc::Task& task)
{
  std::ostringstream failure_stream;
  if (!task.explainFailure(failure_stream))
  {
    return "";
  }

  std::string explanation = failure_stream.str();
  const auto first = explanation.find_first_not_of(" \n\r\t");
  if (first == std::string::npos)
  {
    return "";
  }
  const auto last = explanation.find_last_not_of(" \n\r\t");
  explanation = explanation.substr(first, last - first + 1);
  return explanation;
}

class WaitAtCurrentState : public mtc::PropagatingEitherWay
{
public:
  explicit WaitAtCurrentState(const std::string& name, double duration_sec)
  : mtc::PropagatingEitherWay(name)
  {
    properties().declare<std::string>("group", "name of the planning group to hold");
    properties().declare<double>("duration", std::max(0.0, duration_sec), "hold duration in seconds");
    restrictDirection(FORWARD);
  }

private:
  bool compute(const mtc::InterfaceState& state,
               planning_scene::PlanningScenePtr& scene,
               mtc::SubTrajectory& trajectory,
               mtc::Interface::Direction /*dir*/) override
  {
    scene = state.scene()->diff();
    const double duration = properties().get<double>("duration");
    if (duration <= 0.0)
    {
      return true;
    }

    const std::string& group = properties().get<std::string>("group");
    auto hold_trajectory =
      std::make_shared<robot_trajectory::RobotTrajectory>(scene->getRobotModel(), group);
    const auto& current_state = scene->getCurrentState();
    hold_trajectory->addSuffixWayPoint(current_state, 0.0);
    hold_trajectory->addSuffixWayPoint(current_state, duration);
    trajectory.setTrajectory(hold_trajectory);
    trajectory.setCost(duration);
    return true;
  }
};

struct TaskParams
{
  bool execute = false;
  double execute_delay = 3.0;
  bool publish_solution = false;
  bool service_mode = false;
  bool pick_only = false;
  std::string pick_only_return_pose;
  std::vector<std::string> pick_only_return_poses;
  double pick_only_release_wait_sec = 0.0;
  bool pick_only_open_gripper = false;
  bool pick_only_detach_object = false;
  bool publish_debug_markers = true;
  std::string debug_marker_topic = "/mtc_debug_markers";
  int debug_grasp_sample_limit = 36;
  int max_solutions = 1;
  double planning_timeout = 1.2;
  double connect_timeout = 1.0;
  double ik_timeout = 0.3;

  std::string arm_group_name = "arm";
  std::string eef_name = "gripper";
  std::string hand_group_name = "gripper";
  std::string hand_frame = "gripper_tcp_link";
  std::string attach_object_link = "gripper_tcp_link";
  std::string hand_open_pose = "open";
  std::string hand_pregrasp_pose = "pregrasp";
  std::string hand_close_pose = "closed";
  bool plan_gripper_motion = false;
  std::string arm_home_pose = "ready";
  bool close_gripper_after_home = false;
  std::vector<std::string> hand_collision_links = {
    "left_finger_link",
    "left_finger_tip_link",
    "right_finger_link",
    "right_finger_tip_link",
    "gripper_tcp_link"
  };
  bool allow_local_pointcloud_gripper_collisions = true;
  bool restore_local_pointcloud_gripper_collisions_after_lift = false;
  std::string local_pointcloud_obstacle_name = "local_pointcloud_obstacles";
  std::vector<std::string> local_pointcloud_gripper_collision_links = {
    "gripper_mount_link",
    "left_finger_link",
    "left_finger_tip_link",
    "right_finger_link",
    "right_finger_tip_link",
    "gripper_tcp_link",
    "d435if_mount_link",
    "d435if_camera_link",
    "camera_link"
  };
  bool forbid_gripper_object_collision_after_place = false;
  bool allow_placeholder_support_surface_collisions = false;
  bool allow_top_down_support_surface_scrape = true;
  std::string support_surface_name = "work_surface";
  std::vector<std::string> support_surface_collision_links = {
    "gripper_palm_link", "left_finger_link", "right_finger_link", "gripper_tcp_link",
    "d435if_mount_link", "d435if_camera_link", "camera_link"
  };
  std::vector<std::string> top_down_support_surface_collision_links = {
    "left_finger_link",
    "left_finger_tip_link",
    "right_finger_link",
    "right_finger_tip_link",
    "gripper_tcp_link"
  };

  std::string world_frame = "base_link";
  std::string object_name = "sample_object";
  std::string object_shape = "cylinder";
  double object_height = 0.070;
  double object_radius = 0.018;
  std::vector<double> object_dimensions = { 0.036, 0.036, 0.070 };
  std::vector<double> object_pose = { 0.300, 0.160, 0.035, 0.0, 0.0, 0.0 };

  bool spawn_table = true;
  std::string table_name = "sample_table";
  std::vector<double> table_dimensions = { 0.360, 0.280, 0.030 };
  std::vector<double> table_pose = { 0.360, 0.000, 0.015, 0.0, 0.0, 0.0 };

  std::vector<double> place_pose = { 0.320, 0.300, 0.035, 0.0, 0.0, 0.0 };
  double place_surface_offset = 0.0;
  std::string grasp_mode = "top_down";
  std::vector<double> top_down_grasp_frame_transform = { 0.0, 0.0, 0.0, 0.0, -1.5708, 1.5708 };
  std::vector<double> front_grasp_frame_transform = { 0.0, 0.0, 0.0, 0.0, 0.0, 3.14159 };
  std::vector<double> grasp_frame_transform = top_down_grasp_frame_transform;
  bool accept_external_grasp_pose_override = false;
  bool override_grasp_pose = false;
  geometry_msgs::msg::PoseStamped grasp_pose;
  geometry_msgs::msg::PoseStamped pre_grasp_pose;
  bool use_pre_grasp_approach = false;

  double angle_delta = 6.283185;
  double front_angle_delta = 0.0;
  int max_ik_solutions = 2;
  bool return_approximate_ik_solutions = true;
  double approximate_ik_position_tolerance = 0.010;
  double approximate_ik_orientation_tolerance = 0.0872665;
  bool ignore_grasp_ik_collisions = true;
  bool ignore_place_ik_collisions = true;
  double approach_object_min_dist = 0.025;
  double approach_object_max_dist = 0.080;
  double grasp_overtravel_min_dist = 0.0;
  double grasp_overtravel_dist = 0.0;
  double lift_object_min_dist = 0.030;
  double lift_object_max_dist = 0.100;
  double lower_object_min_dist = 0.030;
  double lower_object_max_dist = 0.100;
  double retreat_min_dist = 0.030;
  double retreat_max_dist = 0.120;
};

struct TaskRunResult
{
  bool success = false;
  int exit_code = 0;
  std::string message;
  std::size_t solution_count = 0;
};

Eigen::Isometry3d vectorToEigen(const std::vector<double>& values)
{
  if (values.size() != 6)
  {
    throw std::runtime_error("Expected pose vector [x, y, z, roll, pitch, yaw]");
  }

  return Eigen::Translation3d(values[0], values[1], values[2]) *
         Eigen::AngleAxisd(values[3], Eigen::Vector3d::UnitX()) *
         Eigen::AngleAxisd(values[4], Eigen::Vector3d::UnitY()) *
         Eigen::AngleAxisd(values[5], Eigen::Vector3d::UnitZ());
}

Eigen::Isometry3d poseToEigen(const geometry_msgs::msg::Pose& pose)
{
  Eigen::Quaterniond quaternion(pose.orientation.w, pose.orientation.x, pose.orientation.y, pose.orientation.z);
  if (quaternion.squaredNorm() < 1e-9)
  {
    quaternion = Eigen::Quaterniond::Identity();
  }
  else
  {
    quaternion.normalize();
  }
  return Eigen::Translation3d(pose.position.x, pose.position.y, pose.position.z) * quaternion;
}

Eigen::Vector3d poseDelta(const geometry_msgs::msg::PoseStamped& from, const geometry_msgs::msg::PoseStamped& to)
{
  return Eigen::Vector3d(
    to.pose.position.x - from.pose.position.x,
    to.pose.position.y - from.pose.position.y,
    to.pose.position.z - from.pose.position.z);
}

std::string stringVectorToLogString(const std::vector<std::string>& values)
{
  std::ostringstream stream;
  for (std::size_t index = 0; index < values.size(); ++index)
  {
    if (index > 0)
    {
      stream << ", ";
    }
    stream << values[index];
  }
  return stream.str();
}

geometry_msgs::msg::Pose vectorToPose(const std::vector<double>& values)
{
  const Eigen::Isometry3d transform = vectorToEigen(values);
  geometry_msgs::msg::Pose pose;
  pose.position.x = transform.translation().x();
  pose.position.y = transform.translation().y();
  pose.position.z = transform.translation().z();
  const Eigen::Quaterniond quat(transform.rotation());
  pose.orientation.x = quat.x();
  pose.orientation.y = quat.y();
  pose.orientation.z = quat.z();
  pose.orientation.w = quat.w();
  return pose;
}

geometry_msgs::msg::Point eigenPoint(const Eigen::Vector3d& vector)
{
  geometry_msgs::msg::Point point;
  point.x = vector.x();
  point.y = vector.y();
  point.z = vector.z();
  return point;
}

std_msgs::msg::ColorRGBA color(float red, float green, float blue, float alpha)
{
  std_msgs::msg::ColorRGBA value;
  value.r = red;
  value.g = green;
  value.b = blue;
  value.a = alpha;
  return value;
}

visualization_msgs::msg::Marker makeMarker(const TaskParams& params, const std::string& ns, int id, int type)
{
  visualization_msgs::msg::Marker marker;
  marker.header.frame_id = params.world_frame;
  marker.header.stamp = rclcpp::Clock().now();
  marker.ns = ns;
  marker.id = id;
  marker.type = type;
  marker.action = visualization_msgs::msg::Marker::ADD;
  marker.pose.orientation.w = 1.0;
  return marker;
}

void appendSphere(visualization_msgs::msg::MarkerArray& markers, const TaskParams& params,
                  const std::string& ns, int id, const Eigen::Vector3d& position,
                  double radius, const std_msgs::msg::ColorRGBA& marker_color)
{
  auto marker = makeMarker(params, ns, id, visualization_msgs::msg::Marker::SPHERE);
  marker.pose.position = eigenPoint(position);
  marker.scale.x = radius;
  marker.scale.y = radius;
  marker.scale.z = radius;
  marker.color = marker_color;
  markers.markers.push_back(marker);
}

void appendArrow(visualization_msgs::msg::MarkerArray& markers, const TaskParams& params,
                 const std::string& ns, int id, const Eigen::Vector3d& start,
                 const Eigen::Vector3d& end, double shaft_diameter,
                 const std_msgs::msg::ColorRGBA& marker_color)
{
  auto marker = makeMarker(params, ns, id, visualization_msgs::msg::Marker::ARROW);
  marker.points.push_back(eigenPoint(start));
  marker.points.push_back(eigenPoint(end));
  marker.scale.x = shaft_diameter;
  marker.scale.y = shaft_diameter * 2.5;
  marker.scale.z = shaft_diameter * 2.5;
  marker.color = marker_color;
  markers.markers.push_back(marker);
}

void appendText(visualization_msgs::msg::MarkerArray& markers, const TaskParams& params,
                const std::string& ns, int id, const std::string& text,
                const Eigen::Vector3d& position, const std_msgs::msg::ColorRGBA& marker_color)
{
  auto marker = makeMarker(params, ns, id, visualization_msgs::msg::Marker::TEXT_VIEW_FACING);
  marker.pose.position = eigenPoint(position);
  marker.scale.z = 0.025;
  marker.color = marker_color;
  marker.text = text;
  markers.markers.push_back(marker);
}

void appendPoseAxes(visualization_msgs::msg::MarkerArray& markers, const TaskParams& params,
                    const std::string& ns, int id_base, const Eigen::Isometry3d& pose,
                    double axis_length, double shaft_diameter)
{
  const Eigen::Vector3d origin = pose.translation();
  appendArrow(markers, params, ns, id_base + 0, origin,
              origin + pose.rotation() * Eigen::Vector3d::UnitX() * axis_length,
              shaft_diameter, color(1.0F, 0.08F, 0.05F, 0.95F));
  appendArrow(markers, params, ns, id_base + 1, origin,
              origin + pose.rotation() * Eigen::Vector3d::UnitY() * axis_length,
              shaft_diameter, color(0.1F, 0.9F, 0.1F, 0.95F));
  appendArrow(markers, params, ns, id_base + 2, origin,
              origin + pose.rotation() * Eigen::Vector3d::UnitZ() * axis_length,
              shaft_diameter, color(0.08F, 0.25F, 1.0F, 0.95F));
}

bool validQuaternion(const geometry_msgs::msg::Quaternion& quaternion)
{
  const double norm = quaternion.x * quaternion.x + quaternion.y * quaternion.y +
                      quaternion.z * quaternion.z + quaternion.w * quaternion.w;
  return std::isfinite(norm) && norm > 1e-9;
}

geometry_msgs::msg::PoseStamped normalizePoseStamped(geometry_msgs::msg::PoseStamped pose,
                                                     const std::string& fallback_frame)
{
  if (pose.header.frame_id.empty())
  {
    pose.header.frame_id = fallback_frame;
  }
  if (!validQuaternion(pose.pose.orientation))
  {
    pose.pose.orientation.w = 1.0;
  }
  return pose;
}

template <typename T>
T declareAndGet(const rclcpp::Node::SharedPtr& node, const std::string& name, const T& default_value)
{
  if (node->has_parameter(name))
  {
    return node->get_parameter(name).get_value<T>();
  }
  return node->declare_parameter<T>(name, default_value);
}

TaskParams loadParams(const rclcpp::Node::SharedPtr& node)
{
  TaskParams params;
  params.execute = declareAndGet(node, "execute", params.execute);
  params.execute_delay = declareAndGet(node, "execute_delay", params.execute_delay);
  params.publish_solution = declareAndGet(node, "publish_solution", params.publish_solution);
  params.service_mode = declareAndGet(node, "service_mode", params.service_mode);
  params.pick_only = declareAndGet(node, "pick_only", params.pick_only);
  params.pick_only_return_pose =
    declareAndGet(node, "pick_only_return_pose", params.pick_only_return_pose);
  params.pick_only_return_poses =
    declareAndGet(node, "pick_only_return_poses", params.pick_only_return_poses);
  params.pick_only_release_wait_sec =
    declareAndGet(node, "pick_only_release_wait_sec", params.pick_only_release_wait_sec);
  params.pick_only_open_gripper =
    declareAndGet(node, "pick_only_open_gripper", params.pick_only_open_gripper);
  params.pick_only_detach_object =
    declareAndGet(node, "pick_only_detach_object", params.pick_only_detach_object);
  params.publish_debug_markers = declareAndGet(node, "publish_debug_markers", params.publish_debug_markers);
  params.debug_marker_topic = declareAndGet(node, "debug_marker_topic", params.debug_marker_topic);
  params.debug_grasp_sample_limit =
    declareAndGet(node, "debug_grasp_sample_limit", params.debug_grasp_sample_limit);
  params.max_solutions = declareAndGet(node, "max_solutions", params.max_solutions);
  params.planning_timeout = declareAndGet(node, "planning_timeout", params.planning_timeout);
  params.connect_timeout = declareAndGet(node, "connect_timeout", params.connect_timeout);
  params.ik_timeout = declareAndGet(node, "ik_timeout", params.ik_timeout);
  params.arm_group_name = declareAndGet(node, "arm_group_name", params.arm_group_name);
  params.eef_name = declareAndGet(node, "eef_name", params.eef_name);
  params.hand_group_name = declareAndGet(node, "hand_group_name", params.hand_group_name);
  params.hand_frame = declareAndGet(node, "hand_frame", params.hand_frame);
  params.attach_object_link = declareAndGet(node, "attach_object_link", params.attach_object_link);
  params.hand_open_pose = declareAndGet(node, "hand_open_pose", params.hand_open_pose);
  params.hand_pregrasp_pose = declareAndGet(node, "hand_pregrasp_pose", params.hand_pregrasp_pose);
  params.hand_close_pose = declareAndGet(node, "hand_close_pose", params.hand_close_pose);
  params.plan_gripper_motion = declareAndGet(node, "plan_gripper_motion", params.plan_gripper_motion);
  params.arm_home_pose = declareAndGet(node, "arm_home_pose", params.arm_home_pose);
  params.close_gripper_after_home =
    declareAndGet(node, "close_gripper_after_home", params.close_gripper_after_home);
  params.hand_collision_links = declareAndGet(node, "hand_collision_links", params.hand_collision_links);
  params.allow_local_pointcloud_gripper_collisions =
    declareAndGet(node, "allow_local_pointcloud_gripper_collisions",
                  params.allow_local_pointcloud_gripper_collisions);
  params.restore_local_pointcloud_gripper_collisions_after_lift =
    declareAndGet(node, "restore_local_pointcloud_gripper_collisions_after_lift",
                  params.restore_local_pointcloud_gripper_collisions_after_lift);
  params.local_pointcloud_obstacle_name =
    declareAndGet(node, "local_pointcloud_obstacle_name", params.local_pointcloud_obstacle_name);
  params.local_pointcloud_gripper_collision_links =
    declareAndGet(node, "local_pointcloud_gripper_collision_links",
                  params.local_pointcloud_gripper_collision_links);
  params.forbid_gripper_object_collision_after_place =
    declareAndGet(node, "forbid_gripper_object_collision_after_place",
                  params.forbid_gripper_object_collision_after_place);
  params.allow_placeholder_support_surface_collisions =
    declareAndGet(node, "allow_placeholder_support_surface_collisions",
                  params.allow_placeholder_support_surface_collisions);
  params.allow_top_down_support_surface_scrape =
    declareAndGet(node, "allow_top_down_support_surface_scrape",
                  params.allow_top_down_support_surface_scrape);
  params.support_surface_name = declareAndGet(node, "support_surface_name", params.support_surface_name);
  params.support_surface_collision_links =
    declareAndGet(node, "support_surface_collision_links", params.support_surface_collision_links);
  params.top_down_support_surface_collision_links =
    declareAndGet(node, "top_down_support_surface_collision_links",
                  params.top_down_support_surface_collision_links);
  params.world_frame = declareAndGet(node, "world_frame", params.world_frame);
  params.object_name = declareAndGet(node, "object_name", params.object_name);
  params.object_shape = declareAndGet(node, "object_shape", params.object_shape);
  params.object_height = declareAndGet(node, "object_height", params.object_height);
  params.object_radius = declareAndGet(node, "object_radius", params.object_radius);
  params.object_dimensions = declareAndGet(node, "object_dimensions", params.object_dimensions);
  params.object_pose = declareAndGet(node, "object_pose", params.object_pose);
  params.spawn_table = declareAndGet(node, "spawn_table", params.spawn_table);
  params.table_name = declareAndGet(node, "table_name", params.table_name);
  params.table_dimensions = declareAndGet(node, "table_dimensions", params.table_dimensions);
  params.table_pose = declareAndGet(node, "table_pose", params.table_pose);
  params.place_pose = declareAndGet(node, "place_pose", params.place_pose);
  params.place_surface_offset = declareAndGet(node, "place_surface_offset", params.place_surface_offset);
  params.grasp_mode = declareAndGet(node, "grasp_mode", params.grasp_mode);
  params.top_down_grasp_frame_transform =
    declareAndGet(node, "top_down_grasp_frame_transform", params.top_down_grasp_frame_transform);
  params.front_grasp_frame_transform =
    declareAndGet(node, "front_grasp_frame_transform", params.front_grasp_frame_transform);
  params.grasp_frame_transform = declareAndGet(node, "grasp_frame_transform", params.grasp_frame_transform);
  params.accept_external_grasp_pose_override =
    declareAndGet(node, "accept_external_grasp_pose_override",
                  params.accept_external_grasp_pose_override);
  params.use_pre_grasp_approach = declareAndGet(node, "use_pre_grasp_approach", params.use_pre_grasp_approach);
  params.angle_delta = declareAndGet(node, "angle_delta", params.angle_delta);
  params.front_angle_delta = declareAndGet(node, "front_angle_delta", params.front_angle_delta);
  params.max_ik_solutions = declareAndGet(node, "max_ik_solutions", params.max_ik_solutions);
  params.return_approximate_ik_solutions =
    declareAndGet(node, "return_approximate_ik_solutions", params.return_approximate_ik_solutions);
  params.approximate_ik_position_tolerance =
    declareAndGet(node, "approximate_ik_position_tolerance", params.approximate_ik_position_tolerance);
  params.approximate_ik_orientation_tolerance =
    declareAndGet(node, "approximate_ik_orientation_tolerance", params.approximate_ik_orientation_tolerance);
  params.ignore_grasp_ik_collisions =
    declareAndGet(node, "ignore_grasp_ik_collisions", params.ignore_grasp_ik_collisions);
  params.ignore_place_ik_collisions =
    declareAndGet(node, "ignore_place_ik_collisions", params.ignore_place_ik_collisions);
  params.approach_object_min_dist =
    declareAndGet(node, "approach_object_min_dist", params.approach_object_min_dist);
  params.approach_object_max_dist =
    declareAndGet(node, "approach_object_max_dist", params.approach_object_max_dist);
  params.grasp_overtravel_min_dist =
    declareAndGet(node, "grasp_overtravel_min_dist", params.grasp_overtravel_min_dist);
  params.grasp_overtravel_dist =
    declareAndGet(node, "grasp_overtravel_dist", params.grasp_overtravel_dist);
  params.lift_object_min_dist = declareAndGet(node, "lift_object_min_dist", params.lift_object_min_dist);
  params.lift_object_max_dist = declareAndGet(node, "lift_object_max_dist", params.lift_object_max_dist);
  params.lower_object_min_dist = declareAndGet(node, "lower_object_min_dist", params.lower_object_min_dist);
  params.lower_object_max_dist = declareAndGet(node, "lower_object_max_dist", params.lower_object_max_dist);
  params.retreat_min_dist = declareAndGet(node, "retreat_min_dist", params.retreat_min_dist);
  params.retreat_max_dist = declareAndGet(node, "retreat_max_dist", params.retreat_max_dist);
  return params;
}

std::vector<double> resolveGraspFrameTransform(const TaskParams& params)
{
  if (params.grasp_mode == "top_down")
  {
    return params.top_down_grasp_frame_transform;
  }
  if (params.grasp_mode == "front")
  {
    return params.front_grasp_frame_transform;
  }
  if (params.grasp_mode == "custom")
  {
    return params.grasp_frame_transform;
  }
  throw std::runtime_error("grasp_mode must be one of: top_down, front, custom");
}

void applyApproximateIKSettings(mtc::stages::ComputeIK& wrapper, const TaskParams& params)
{
  wrapper.setReturnApproximateSolutions(params.return_approximate_ik_solutions);
  wrapper.setApproximateSolutionPositionTolerance(params.approximate_ik_position_tolerance);
  wrapper.setApproximateSolutionOrientationTolerance(params.approximate_ik_orientation_tolerance);
}

std::string normalizeObjectShape(const std::string& shape)
{
  std::string normalized = shape;
  std::transform(normalized.begin(), normalized.end(), normalized.begin(), [](unsigned char c) {
    return static_cast<char>(std::tolower(c));
  });
  if (normalized == "box" || normalized == "cube")
  {
    return "box";
  }
  if (normalized == "cylinder" || normalized == "cyl")
  {
    return "cylinder";
  }
  return "cylinder";
}

double resolveGraspAngleDelta(const TaskParams& params)
{
  if (params.grasp_mode == "front" && params.front_angle_delta > 0.0)
  {
    return params.front_angle_delta;
  }
  return params.angle_delta;
}

std::vector<double> sampledGraspAngles(const TaskParams& params)
{
  const double two_pi = 2.0 * M_PI;
  const double angle_delta = resolveGraspAngleDelta(params);
  if (!std::isfinite(angle_delta) || angle_delta <= 0.0 || angle_delta >= two_pi - 1e-6)
  {
    return { 0.0 };
  }

  const int limit = std::max(1, params.debug_grasp_sample_limit);
  std::vector<double> angles;
  for (double angle = 0.0; angle < two_pi - 1e-6 && static_cast<int>(angles.size()) < limit;
       angle += angle_delta)
  {
    angles.push_back(angle);
  }
  return angles.empty() ? std::vector<double>{ 0.0 } : angles;
}

double objectCenterZ(double z, bool z_is_surface, const TaskParams& params)
{
  if (!z_is_surface)
  {
    return z;
  }
  return z + 0.5 * params.object_height + params.place_surface_offset;
}

void setPosePosition(std::vector<double>& pose, const geometry_msgs::msg::Point& position, bool z_is_surface,
                     const TaskParams& params)
{
  if (pose.size() != 6)
  {
    throw std::runtime_error("Expected pose vector [x, y, z, roll, pitch, yaw]");
  }
  pose[0] = position.x;
  pose[1] = position.y;
  pose[2] = objectCenterZ(position.z, z_is_surface, params);
}

moveit_msgs::msg::CollisionObject makeObject(const TaskParams& params)
{
  moveit_msgs::msg::CollisionObject object;
  object.id = params.object_name;
  object.header.frame_id = params.world_frame;
  object.operation = moveit_msgs::msg::CollisionObject::ADD;
  object.primitives.resize(1);
  const std::string object_shape = normalizeObjectShape(params.object_shape);
  if (object_shape == "box")
  {
    if (params.object_dimensions.size() != 3)
    {
      throw std::runtime_error("object_dimensions must contain [x, y, z]");
    }
    object.primitives[0].type = shape_msgs::msg::SolidPrimitive::BOX;
    object.primitives[0].dimensions = {
      std::max(params.object_dimensions[0], 0.005),
      std::max(params.object_dimensions[1], 0.005),
      std::max(params.object_dimensions[2], 0.005)
    };
  }
  else
  {
    object.primitives[0].type = shape_msgs::msg::SolidPrimitive::CYLINDER;
    object.primitives[0].dimensions = { params.object_height, params.object_radius };
  }
  object.primitive_poses.push_back(vectorToPose(params.object_pose));
  return object;
}

moveit_msgs::msg::CollisionObject makeTable(const TaskParams& params)
{
  moveit_msgs::msg::CollisionObject table;
  table.id = params.table_name;
  table.header.frame_id = params.world_frame;
  table.operation = moveit_msgs::msg::CollisionObject::ADD;
  table.primitives.resize(1);
  table.primitives[0].type = shape_msgs::msg::SolidPrimitive::BOX;
  if (params.table_dimensions.size() != 3)
  {
    throw std::runtime_error("table_dimensions must contain [x, y, z]");
  }
  table.primitives[0].dimensions = {
    params.table_dimensions[0], params.table_dimensions[1], params.table_dimensions[2]
  };
  table.primitive_poses.push_back(vectorToPose(params.table_pose));
  return table;
}

moveit_msgs::msg::ObjectColor makeObjectColor(const std::string& id, float red, float green, float blue, float alpha)
{
  moveit_msgs::msg::ObjectColor color;
  color.id = id;
  color.color.r = red;
  color.color.g = green;
  color.color.b = blue;
  color.color.a = alpha;
  return color;
}

void setupPlanningScene(const TaskParams& params)
{
  moveit::planning_interface::PlanningSceneInterface psi;
  psi.removeCollisionObjects({ params.object_name, params.table_name });
  rclcpp::sleep_for(300ms);

  std::vector<moveit_msgs::msg::CollisionObject> objects;
  std::vector<moveit_msgs::msg::ObjectColor> colors;
  if (params.spawn_table)
  {
    objects.push_back(makeTable(params));
    colors.push_back(makeObjectColor(params.table_name, 0.55F, 0.55F, 0.55F, 0.60F));
  }
  objects.push_back(makeObject(params));
  colors.push_back(makeObjectColor(params.object_name, 0.08F, 0.34F, 0.92F, 1.00F));
  psi.applyCollisionObjects(objects, colors);
  rclcpp::sleep_for(300ms);
}

void publishDebugMarkers(const rclcpp::Node::SharedPtr& node, const TaskParams& params)
{
  if (!params.publish_debug_markers)
  {
    return;
  }

  auto publisher = node->create_publisher<visualization_msgs::msg::MarkerArray>(
    params.debug_marker_topic, rclcpp::QoS(1).transient_local().reliable());

  visualization_msgs::msg::MarkerArray markers;
  {
    visualization_msgs::msg::Marker clear;
    clear.action = visualization_msgs::msg::Marker::DELETEALL;
    markers.markers.push_back(clear);
  }

  const Eigen::Isometry3d object_pose = vectorToEigen(params.object_pose);
  const Eigen::Isometry3d place_pose = vectorToEigen(params.place_pose);

  int id = 1;
  appendPoseAxes(markers, params, "object_pose", id, object_pose, 0.050, 0.006);
  id += 10;
  appendSphere(markers, params, "object_pose", id++, object_pose.translation(), 0.022,
               color(0.05F, 0.35F, 1.0F, 0.75F));
  appendText(markers, params, "object_pose", id++, "object", object_pose.translation() + Eigen::Vector3d(0, 0, 0.055),
             color(0.85F, 0.92F, 1.0F, 1.0F));

  appendPoseAxes(markers, params, "place_pose", id, place_pose, 0.045, 0.005);
  id += 10;
  appendText(markers, params, "place_pose", id++, "place", place_pose.translation() + Eigen::Vector3d(0, 0, 0.050),
             color(0.85F, 1.0F, 0.85F, 1.0F));

  if (params.override_grasp_pose)
  {
    const geometry_msgs::msg::PoseStamped grasp_pose = normalizePoseStamped(params.grasp_pose, params.world_frame);
    const Eigen::Isometry3d grasp_tcp_pose = poseToEigen(grasp_pose.pose);
    appendPoseAxes(markers, params, "grasp_tcp_goal", id, grasp_tcp_pose, 0.060, 0.006);
    id += 10;
    appendSphere(markers, params, "grasp_tcp_goal", id++, grasp_tcp_pose.translation(), 0.018,
                 color(0.1F, 1.0F, 0.2F, 0.85F));

    if (params.use_pre_grasp_approach)
    {
      const geometry_msgs::msg::PoseStamped pre_grasp_pose =
        normalizePoseStamped(params.pre_grasp_pose, params.world_frame);
      const Eigen::Isometry3d pre_grasp_tcp_pose = poseToEigen(pre_grasp_pose.pose);
      appendPoseAxes(markers, params, "pre_grasp_tcp_goal", id, pre_grasp_tcp_pose, 0.045, 0.005);
      id += 10;
      appendArrow(markers, params, "approach_vector", id++, pre_grasp_tcp_pose.translation(),
                  grasp_tcp_pose.translation(), 0.006, color(1.0F, 0.82F, 0.05F, 0.90F));
    }
  }
  else
  {
    const Eigen::Isometry3d grasp_frame_transform = vectorToEigen(resolveGraspFrameTransform(params));
    const Eigen::Isometry3d grasp_frame_inverse = grasp_frame_transform.inverse();
    const double approach_distance = std::max(params.approach_object_min_dist, params.approach_object_max_dist);
    const std::vector<double> angles = sampledGraspAngles(params);
    RCLCPP_INFO(kLogger,
                "Publishing %zu debug grasp TCP candidate(s) to %s. Object xyz=(%.3f, %.3f, %.3f), hand_frame=%s",
                angles.size(), params.debug_marker_topic.c_str(),
                object_pose.translation().x(), object_pose.translation().y(), object_pose.translation().z(),
                params.hand_frame.c_str());

    for (const double angle : angles)
    {
      const Eigen::Isometry3d sampled_object_pose =
        object_pose * Eigen::AngleAxisd(angle, Eigen::Vector3d::UnitZ());
      const Eigen::Isometry3d tcp_goal_pose = sampled_object_pose * grasp_frame_inverse;
      const Eigen::Vector3d tcp_goal = tcp_goal_pose.translation();
      appendPoseAxes(markers, params, "grasp_tcp_goal", id, tcp_goal_pose, 0.050, 0.0045);
      id += 10;
      appendSphere(markers, params, "grasp_tcp_goal", id++, tcp_goal, 0.014,
                   color(0.05F, 0.95F, 0.25F, 0.75F));

      if (params.use_pre_grasp_approach && approach_distance > 0.0)
      {
        // In the current gripper convention, MoveRelative approaches along
        // hand-frame -Y, so the estimated approach start is +Y from the final TCP.
        const Eigen::Vector3d pre_grasp =
          tcp_goal + tcp_goal_pose.rotation() * Eigen::Vector3d::UnitY() * approach_distance;
        appendSphere(markers, params, "pre_grasp_tcp_goal", id++, pre_grasp, 0.010,
                     color(1.0F, 0.78F, 0.05F, 0.65F));
        appendArrow(markers, params, "approach_vector", id++, pre_grasp, tcp_goal, 0.004,
                    color(1.0F, 0.78F, 0.05F, 0.75F));
      }
    }
  }

  publisher->publish(markers);
  rclcpp::sleep_for(100ms);
}

mtc::Task createPickPlaceTask(const rclcpp::Node::SharedPtr& node, const TaskParams& params)
{
  mtc::Task task;
  task.stages()->setName("parametric arm pick/place");
  task.loadRobotModel(node);
  std::vector<std::string> hand_collision_links = params.hand_collision_links;
  if (const auto* hand_jmg = task.getRobotModel()->getJointModelGroup(params.hand_group_name))
  {
    for (const auto& link : hand_jmg->getLinkModelNamesWithCollisionGeometry())
    {
      if (std::find(hand_collision_links.begin(), hand_collision_links.end(), link) ==
          hand_collision_links.end())
      {
        hand_collision_links.push_back(link);
      }
    }
  }
  std::vector<std::string> local_pointcloud_collision_links =
    params.local_pointcloud_gripper_collision_links;
  for (const auto& link : hand_collision_links)
  {
    if (std::find(local_pointcloud_collision_links.begin(), local_pointcloud_collision_links.end(), link) ==
        local_pointcloud_collision_links.end())
    {
      local_pointcloud_collision_links.push_back(link);
    }
  }
  const bool allow_local_pointcloud_gripper_collisions =
    params.allow_local_pointcloud_gripper_collisions &&
    !params.local_pointcloud_obstacle_name.empty() &&
    !local_pointcloud_collision_links.empty();
  RCLCPP_INFO(kLogger,
              "Pick local pointcloud collision allowance: enabled=%s, object=%s, links=[%s]",
              allow_local_pointcloud_gripper_collisions ? "true" : "false",
              params.local_pointcloud_obstacle_name.c_str(),
              stringVectorToLogString(local_pointcloud_collision_links).c_str());
  Eigen::Isometry3d grasp_frame_transform = Eigen::Isometry3d::Identity();
  if (params.override_grasp_pose)
  {
    const geometry_msgs::msg::PoseStamped grasp_pose = normalizePoseStamped(params.grasp_pose, params.world_frame);
    grasp_frame_transform = poseToEigen(grasp_pose.pose).inverse() * vectorToEigen(params.object_pose);
  }
  else
  {
    grasp_frame_transform = vectorToEigen(resolveGraspFrameTransform(params));
  }

  auto sampling_planner = std::make_shared<mtc::solvers::PipelinePlanner>(node);
  sampling_planner->setProperty("goal_joint_tolerance", 1e-4);
  sampling_planner->setTimeout(params.planning_timeout);
  auto joint_interpolation_planner = std::make_shared<mtc::solvers::JointInterpolationPlanner>();

  auto cartesian_planner = std::make_shared<mtc::solvers::CartesianPath>();
  cartesian_planner->setMaxVelocityScalingFactor(0.25);
  cartesian_planner->setMaxAccelerationScalingFactor(0.25);
  cartesian_planner->setStepSize(0.005);

  task.setProperty("group", params.arm_group_name);
  task.setProperty("eef", params.eef_name);
  task.setProperty("hand", params.hand_group_name);
  task.setProperty("hand_grasping_frame", params.hand_frame);
  task.setProperty("ik_frame", params.hand_frame);

  mtc::Stage* current_state_ptr = nullptr;
  {
    auto current_state = std::make_unique<mtc::stages::CurrentState>("current state");
    auto applicability_filter =
      std::make_unique<mtc::stages::PredicateFilter>("object is not attached", std::move(current_state));
    applicability_filter->setPredicate(
      [object_name = params.object_name](const mtc::SolutionBase& solution, std::string& comment) {
        if (solution.start()->scene()->getCurrentState().hasAttachedBody(object_name))
        {
          comment = "object is already attached";
          return false;
        }
        return true;
      });
    current_state_ptr = applicability_filter.get();
    task.add(std::move(applicability_filter));
  }

  if (params.plan_gripper_motion)
  {
    auto stage = std::make_unique<mtc::stages::MoveTo>("open gripper", joint_interpolation_planner);
    stage->setGroup(params.hand_group_name);
    stage->setGoal(params.hand_open_pose);
    task.add(std::move(stage));
  }

  {
    auto stage = std::make_unique<mtc::stages::ModifyPlanningScene>("allow gripper/object collision");
    stage->allowCollisions(params.object_name, hand_collision_links, true);
    task.add(std::move(stage));
  }

  if (allow_local_pointcloud_gripper_collisions)
  {
    auto stage = std::make_unique<mtc::stages::ModifyPlanningScene>(
      "allow gripper/local pointcloud contact before pick");
    stage->allowCollisions(
      params.local_pointcloud_obstacle_name,
      local_pointcloud_collision_links,
      true);
    task.add(std::move(stage));
  }

  {
    mtc::stages::Connect::GroupPlannerVector planners = {
      { params.arm_group_name, sampling_planner },
      { params.hand_group_name, joint_interpolation_planner },
    };
    auto stage = std::make_unique<mtc::stages::Connect>("move to pick", planners);
    stage->setTimeout(params.connect_timeout);
    stage->properties().configureInitFrom(mtc::Stage::PARENT);
    task.add(std::move(stage));
  }

  mtc::Stage* pick_stage_ptr = nullptr;
  {
    auto pick = std::make_unique<mtc::SerialContainer>("pick object");
    task.properties().exposeTo(pick->properties(), { "eef", "hand", "group", "ik_frame" });
    pick->properties().configureInitFrom(mtc::Stage::PARENT, { "eef", "hand", "group", "ik_frame" });

    const bool allow_top_down_scrape =
      params.allow_top_down_support_surface_scrape && params.grasp_mode == "top_down";
    const bool allow_support_surface_collisions =
      (params.allow_placeholder_support_surface_collisions || allow_top_down_scrape) &&
      !params.support_surface_name.empty();
    const auto& support_surface_collision_links =
      params.allow_placeholder_support_surface_collisions
        ? params.support_surface_collision_links
        : params.top_down_support_surface_collision_links;

    if (allow_support_surface_collisions)
    {
      auto stage = std::make_unique<mtc::stages::ModifyPlanningScene>(
        allow_top_down_scrape ? "allow top-down gripper/floor scrape" :
                                "allow placeholder/support surface collision");
      stage->allowCollisions(params.support_surface_name, support_surface_collision_links, true);
      pick->insert(std::move(stage));
    }

    if (allow_local_pointcloud_gripper_collisions)
    {
      auto stage = std::make_unique<mtc::stages::ModifyPlanningScene>(
        "allow gripper/local pointcloud contact during pick");
      stage->allowCollisions(
        params.local_pointcloud_obstacle_name,
        local_pointcloud_collision_links,
        true);
      pick->insert(std::move(stage));
    }

    if (params.override_grasp_pose)
    {
      auto generator = std::make_unique<mtc::stages::GeneratePose>(
        params.use_pre_grasp_approach ? "candidate pre-grasp pose" : "candidate grasp pose");
      generator->properties().configureInitFrom(mtc::Stage::PARENT);
      generator->properties().set(
        "marker_ns", params.use_pre_grasp_approach ? "candidate_pre_grasp_pose" : "candidate_grasp_pose");
      generator->setPose(normalizePoseStamped(
        params.use_pre_grasp_approach ? params.pre_grasp_pose : params.grasp_pose, params.world_frame));
      generator->setMonitoredStage(current_state_ptr);

      auto wrapper = std::make_unique<mtc::stages::ComputeIK>(
        params.use_pre_grasp_approach ? "candidate pre-grasp pose IK" : "candidate grasp pose IK",
        std::move(generator));
      wrapper->setMaxIKSolutions(static_cast<uint32_t>(params.max_ik_solutions));
      wrapper->setTimeout(params.ik_timeout);
      wrapper->setIgnoreCollisions(params.ignore_grasp_ik_collisions);
      wrapper->setMinSolutionDistance(0.10);
      applyApproximateIKSettings(*wrapper, params);
      wrapper->setIKFrame(Eigen::Isometry3d::Identity(), params.hand_frame);
      wrapper->properties().configureInitFrom(mtc::Stage::PARENT, { "eef", "group" });
      wrapper->properties().configureInitFrom(mtc::Stage::INTERFACE, { "target_pose" });
      pick->insert(std::move(wrapper));
    }
    else
    {
      auto generator = std::make_unique<mtc::stages::GenerateGraspPose>("sample grasp poses");
      generator->properties().configureInitFrom(mtc::Stage::PARENT);
      generator->properties().set("marker_ns", "grasp_pose");
      generator->setPreGraspPose(params.hand_pregrasp_pose);
      generator->setGraspPose(params.hand_close_pose);
      generator->setObject(params.object_name);
      generator->setAngleDelta(resolveGraspAngleDelta(params));
      generator->setMonitoredStage(current_state_ptr);

      auto wrapper = std::make_unique<mtc::stages::ComputeIK>("grasp pose IK", std::move(generator));
      wrapper->setMaxIKSolutions(static_cast<uint32_t>(params.max_ik_solutions));
      wrapper->setTimeout(params.ik_timeout);
      wrapper->setIgnoreCollisions(params.ignore_grasp_ik_collisions);
      wrapper->setMinSolutionDistance(0.10);
      applyApproximateIKSettings(*wrapper, params);
      wrapper->setIKFrame(grasp_frame_transform, params.hand_frame);
      wrapper->properties().configureInitFrom(mtc::Stage::PARENT, { "eef", "group" });
      wrapper->properties().configureInitFrom(mtc::Stage::INTERFACE, { "target_pose" });
      pick->insert(std::move(wrapper));
    }

    const auto make_approach_direction = [&params]() {
      geometry_msgs::msg::Vector3Stamped direction;
      if (params.override_grasp_pose)
      {
        const geometry_msgs::msg::PoseStamped grasp_pose = normalizePoseStamped(params.grasp_pose, params.world_frame);
        const geometry_msgs::msg::PoseStamped pre_grasp_pose =
          normalizePoseStamped(params.pre_grasp_pose, params.world_frame);
        const Eigen::Vector3d approach = poseDelta(pre_grasp_pose, grasp_pose);
        if (approach.norm() > 1e-6)
        {
          const Eigen::Vector3d unit_approach = approach.normalized();
          direction.header.frame_id = params.world_frame;
          direction.vector.x = unit_approach.x();
          direction.vector.y = unit_approach.y();
          direction.vector.z = unit_approach.z();
          return direction;
        }
      }

      direction.header.frame_id = params.hand_frame;
      direction.vector.y = -1.0;
      return direction;
    };
    const geometry_msgs::msg::Vector3Stamped approach_direction = make_approach_direction();

    if ((!params.override_grasp_pose || params.use_pre_grasp_approach) && params.approach_object_max_dist > 0.0)
    {
      auto stage = std::make_unique<mtc::stages::MoveRelative>("approach object", cartesian_planner);
      stage->properties().set("marker_ns", "approach_object");
      stage->properties().set("link", params.hand_frame);
      stage->properties().configureInitFrom(mtc::Stage::PARENT, { "group" });
      stage->setMinMaxDistance(params.approach_object_min_dist, params.approach_object_max_dist);
      stage->setDirection(approach_direction);
      pick->insert(std::move(stage));
    }

    {
      auto stage = std::make_unique<mtc::stages::ModifyPlanningScene>("allow grasp contact collision");
      stage->allowCollisions(params.object_name, hand_collision_links, true);
      pick->insert(std::move(stage));
    }

    if (params.grasp_overtravel_dist > 0.0)
    {
      auto stage = std::make_unique<mtc::stages::MoveRelative>("grasp overtravel", cartesian_planner);
      stage->properties().set("marker_ns", "grasp_overtravel");
      stage->properties().set("link", params.hand_frame);
      stage->properties().configureInitFrom(mtc::Stage::PARENT, { "group" });
      const double overtravel_min_dist =
        std::clamp(params.grasp_overtravel_min_dist, 0.0, params.grasp_overtravel_dist);
      stage->setMinMaxDistance(overtravel_min_dist, params.grasp_overtravel_dist);
      stage->setDirection(approach_direction);
      pick->insert(std::move(stage));
    }

    if (params.plan_gripper_motion)
    {
      auto stage = std::make_unique<mtc::stages::MoveTo>("close gripper", joint_interpolation_planner);
      stage->setGroup(params.hand_group_name);
      stage->setGoal(params.hand_close_pose);
      pick->insert(std::move(stage));
    }

    {
      auto stage = std::make_unique<mtc::stages::ModifyPlanningScene>("attach object");
      stage->attachObject(params.object_name, params.attach_object_link);
      pick->insert(std::move(stage));
    }

    if (params.lift_object_max_dist > 0.0)
    {
      auto stage = std::make_unique<mtc::stages::MoveRelative>("lift object", cartesian_planner);
      stage->properties().configureInitFrom(mtc::Stage::PARENT, { "group" });
      stage->properties().set("marker_ns", "lift_object");
      stage->setIKFrame(params.hand_frame);
      stage->setMinMaxDistance(params.lift_object_min_dist, params.lift_object_max_dist);
      geometry_msgs::msg::Vector3Stamped direction;
      direction.header.frame_id = params.world_frame;
      direction.vector.z = 1.0;
      stage->setDirection(direction);
      pick->insert(std::move(stage));
    }

    if (allow_local_pointcloud_gripper_collisions &&
        params.restore_local_pointcloud_gripper_collisions_after_lift)
    {
      auto stage = std::make_unique<mtc::stages::ModifyPlanningScene>(
        "forbid gripper/local pointcloud contact after lift");
      stage->allowCollisions(
        params.local_pointcloud_obstacle_name,
        local_pointcloud_collision_links,
        false);
      pick->insert(std::move(stage));
    }

    if (allow_support_surface_collisions && !params.allow_placeholder_support_surface_collisions &&
        params.lift_object_max_dist > 0.0)
    {
      auto stage = std::make_unique<mtc::stages::ModifyPlanningScene>(
        "forbid top-down gripper/floor scrape after lift");
      stage->allowCollisions(params.support_surface_name, support_surface_collision_links, false);
      pick->insert(std::move(stage));
    }

    pick_stage_ptr = pick.get();
    task.add(std::move(pick));
  }

  if (params.pick_only)
  {
    std::vector<std::string> pick_only_return_poses = params.pick_only_return_poses;
    if (pick_only_return_poses.empty() && !params.pick_only_return_pose.empty())
    {
      pick_only_return_poses.push_back(params.pick_only_return_pose);
    }
    for (const auto& pose_name : pick_only_return_poses)
    {
      if (pose_name.empty())
      {
        continue;
      }
      auto stage =
        std::make_unique<mtc::stages::MoveTo>("move " + pose_name, sampling_planner);
      stage->properties().configureInitFrom(mtc::Stage::PARENT, { "group" });
      stage->setTimeout(params.planning_timeout);
      stage->setGoal(pose_name);
      stage->restrictDirection(mtc::stages::MoveTo::FORWARD);
      task.add(std::move(stage));
    }
    if (params.pick_only_release_wait_sec > 0.0)
    {
      auto wait_stage =
        std::make_unique<WaitAtCurrentState>("wait before pick-only open gripper", params.pick_only_release_wait_sec);
      wait_stage->properties().set("group", params.arm_group_name);
      task.add(std::move(wait_stage));
    }
    if (params.pick_only_open_gripper || params.pick_only_detach_object)
    {
      auto stage = std::make_unique<mtc::stages::ModifyPlanningScene>(
        "allow gripper release/detach contact");
      stage->allowCollisions(hand_collision_links, hand_collision_links, true);
      stage->allowCollisions(params.object_name, hand_collision_links, true);
      if (allow_local_pointcloud_gripper_collisions)
      {
        stage->allowCollisions(
          params.local_pointcloud_obstacle_name,
          local_pointcloud_collision_links,
          true);
      }
      task.add(std::move(stage));
    }
    if (params.pick_only_open_gripper && params.plan_gripper_motion)
    {
      auto stage = std::make_unique<mtc::stages::MoveTo>("open gripper", joint_interpolation_planner);
      stage->setGroup(params.hand_group_name);
      stage->setGoal(params.hand_open_pose);
      task.add(std::move(stage));
    }
    if (params.pick_only_detach_object)
    {
      auto stage = std::make_unique<mtc::stages::ModifyPlanningScene>("detach object");
      stage->detachObject(params.object_name, params.hand_frame);
      task.add(std::move(stage));
    }
    if (!params.arm_home_pose.empty())
    {
      auto stage = std::make_unique<mtc::stages::MoveTo>("move " + params.arm_home_pose, sampling_planner);
      stage->properties().configureInitFrom(mtc::Stage::PARENT, { "group" });
      stage->setTimeout(params.planning_timeout);
      stage->setGoal(params.arm_home_pose);
      stage->restrictDirection(mtc::stages::MoveTo::FORWARD);
      task.add(std::move(stage));
    }
    if (params.plan_gripper_motion && params.close_gripper_after_home)
    {
      auto stage = std::make_unique<mtc::stages::MoveTo>("close gripper after home", joint_interpolation_planner);
      stage->setGroup(params.hand_group_name);
      stage->setGoal(params.hand_close_pose);
      task.add(std::move(stage));
    }
    task.init();
    return task;
  }

  {
    auto stage = std::make_unique<mtc::stages::Connect>(
      "move to place", mtc::stages::Connect::GroupPlannerVector{ { params.arm_group_name, sampling_planner } });
    stage->setTimeout(params.connect_timeout);
    stage->properties().configureInitFrom(mtc::Stage::PARENT);
    task.add(std::move(stage));
  }

  {
    auto place = std::make_unique<mtc::SerialContainer>("place object");
    task.properties().exposeTo(place->properties(), { "eef", "hand", "group", "ik_frame" });
    place->properties().configureInitFrom(mtc::Stage::PARENT, { "eef", "hand", "group", "ik_frame" });

    if (params.lower_object_max_dist > 0.0)
    {
      auto stage = std::make_unique<mtc::stages::MoveRelative>("lower object", cartesian_planner);
      stage->properties().configureInitFrom(mtc::Stage::PARENT, { "group" });
      stage->properties().set("marker_ns", "lower_object");
      stage->properties().set("link", params.hand_frame);
      stage->setIKFrame(params.hand_frame);
      stage->setMinMaxDistance(params.lower_object_min_dist, params.lower_object_max_dist);
      geometry_msgs::msg::Vector3Stamped direction;
      direction.header.frame_id = params.world_frame;
      direction.vector.z = -1.0;
      stage->setDirection(direction);
      place->insert(std::move(stage));
    }

    {
      auto generator = std::make_unique<mtc::stages::GeneratePlacePose>("generate place pose");
      generator->properties().configureInitFrom(mtc::Stage::PARENT, { "ik_frame" });
      generator->properties().set("marker_ns", "place_pose");
      generator->setObject(params.object_name);
      geometry_msgs::msg::PoseStamped pose;
      pose.header.frame_id = params.world_frame;
      pose.pose = vectorToPose(params.place_pose);
      pose.pose.position.z += params.place_surface_offset;
      generator->setPose(pose);
      generator->setMonitoredStage(pick_stage_ptr);

      auto wrapper = std::make_unique<mtc::stages::ComputeIK>("place pose IK", std::move(generator));
      wrapper->setMaxIKSolutions(4);
      wrapper->setTimeout(params.ik_timeout);
      wrapper->setIgnoreCollisions(params.ignore_place_ik_collisions);
      applyApproximateIKSettings(*wrapper, params);
      wrapper->setIKFrame(grasp_frame_transform, params.hand_frame);
      wrapper->properties().configureInitFrom(mtc::Stage::PARENT, { "eef", "group" });
      wrapper->properties().configureInitFrom(mtc::Stage::INTERFACE, { "target_pose" });
      place->insert(std::move(wrapper));
    }

    if (params.plan_gripper_motion)
    {
      auto stage = std::make_unique<mtc::stages::MoveTo>("open gripper", joint_interpolation_planner);
      stage->setGroup(params.hand_group_name);
      stage->setGoal(params.hand_open_pose);
      place->insert(std::move(stage));
    }

    {
      auto stage = std::make_unique<mtc::stages::ModifyPlanningScene>("detach object");
      stage->detachObject(params.object_name, params.hand_frame);
      place->insert(std::move(stage));
    }

    if (params.retreat_max_dist > 0.0)
    {
      auto stage = std::make_unique<mtc::stages::MoveRelative>("retreat", cartesian_planner);
      stage->properties().configureInitFrom(mtc::Stage::PARENT, { "group" });
      stage->properties().set("marker_ns", "retreat");
      stage->setIKFrame(params.hand_frame);
      stage->setMinMaxDistance(params.retreat_min_dist, params.retreat_max_dist);
      geometry_msgs::msg::Vector3Stamped direction;
      direction.header.frame_id = params.hand_frame;
      direction.vector.y = 1.0;
      stage->setDirection(direction);
      place->insert(std::move(stage));
    }

    if (params.forbid_gripper_object_collision_after_place)
    {
      auto stage = std::make_unique<mtc::stages::ModifyPlanningScene>("forbid gripper/object collision");
      stage->allowCollisions(params.object_name, hand_collision_links, false);
      place->insert(std::move(stage));
    }

    task.add(std::move(place));
  }

  {
    auto stage = std::make_unique<mtc::stages::MoveTo>("move " + params.arm_home_pose, sampling_planner);
    stage->properties().configureInitFrom(mtc::Stage::PARENT, { "group" });
    stage->setGoal(params.arm_home_pose);
    stage->restrictDirection(mtc::stages::MoveTo::FORWARD);
    task.add(std::move(stage));
  }

  if (params.plan_gripper_motion && params.close_gripper_after_home)
  {
    auto stage = std::make_unique<mtc::stages::MoveTo>("close gripper after home", joint_interpolation_planner);
    stage->setGroup(params.hand_group_name);
    stage->setGoal(params.hand_close_pose);
    task.add(std::move(stage));
  }

  task.init();
  return task;
}

TaskRunResult runPickPlaceTask(const rclcpp::Node::SharedPtr& node, const TaskParams& params)
{
  setupPlanningScene(params);
  publishDebugMarkers(node, params);

  mtc::Task task = createPickPlaceTask(node, params);
  RCLCPP_INFO(kLogger, "Searching for up to %d MTC solution(s)", params.max_solutions);
  RCLCPP_INFO(kLogger, "Approximate IK: enabled=%s, position_tolerance=%.3f m, orientation_tolerance=%.3f rad",
              params.return_approximate_ik_solutions ? "true" : "false",
              params.approximate_ik_position_tolerance,
              params.approximate_ik_orientation_tolerance);
  if (!task.plan(static_cast<std::size_t>(params.max_solutions)))
  {
    RCLCPP_ERROR(kLogger, "MTC pick/place planning failed");
    logTaskFailure(task);

    const std::string explanation = summarizeTaskFailure(task);
    const std::string message =
      explanation.empty() ? "MTC pick/place planning failed"
                          : "MTC pick/place planning failed. " + explanation;
    return { false, 2, message, 0 };
  }

  const std::size_t solution_count = task.solutions().size();
  RCLCPP_INFO(kLogger, "MTC pick/place planning succeeded with %zu solution(s)", solution_count);
  if (params.publish_solution)
  {
    task.introspection().publishSolution(*task.solutions().front());
  }
  if (params.execute)
  {
    if (params.execute_delay > 0.0)
    {
      RCLCPP_INFO(kLogger, "Waiting %.2f second(s) before executing the MTC solution", params.execute_delay);
      std::this_thread::sleep_for(std::chrono::duration<double>(params.execute_delay));
    }
    const auto result = task.execute(*task.solutions().front());
    if (result.val != moveit_msgs::msg::MoveItErrorCodes::SUCCESS)
    {
      RCLCPP_ERROR(kLogger, "MTC execution failed with MoveIt error code %d", result.val);
      return { false, 3, "MTC execution failed with MoveIt error code " + std::to_string(result.val), solution_count };
    }
  }

  return { true, 0, "MTC pick/place succeeded with " + std::to_string(solution_count) + " solution(s)",
           solution_count };
}

TaskParams paramsFromRequest(const TaskParams& defaults,
                             const parametric_arm_interfaces::srv::PickPlaceToPose::Request& request)
{
  TaskParams params = defaults;

  RCLCPP_WARN(
    kLogger,
    "PickPlace request place=(%.3f, %.3f, %.3f), place_z_is_surface=%s",
    request.place_position.x,
    request.place_position.y,
    request.place_position.z,
    request.place_z_is_surface ? "true" : "false"
  );

  setPosePosition(params.place_pose, request.place_position, request.place_z_is_surface, params);

  RCLCPP_WARN(
    kLogger,
    "Resolved params.place_pose=(%.3f, %.3f, %.3f, %.3f, %.3f, %.3f)",
    params.place_pose[0],
    params.place_pose[1],
    params.place_pose[2],
    params.place_pose[3],
    params.place_pose[4],
    params.place_pose[5]
  );

  if (!request.object_shape.empty())
  {
    params.object_shape = normalizeObjectShape(request.object_shape);
  }
  if (
    request.object_size.x > 0.0 &&
    request.object_size.y > 0.0 &&
    request.object_size.z > 0.0)
  {
    params.object_dimensions = {
      request.object_size.x,
      request.object_size.y,
      request.object_size.z
    };
    params.object_height = request.object_size.z;
    params.object_radius = 0.5 * std::max(request.object_size.x, request.object_size.y);
  }

  if (request.override_object_position)
  {
    setPosePosition(params.object_pose, request.object_position, request.object_z_is_surface, params);
  }
  if (request.override_object_yaw)
  {
    if (params.object_pose.size() != 6)
    {
      throw std::runtime_error("Expected object_pose vector [x, y, z, roll, pitch, yaw]");
    }
    params.object_pose[5] = request.object_yaw;
  }
  params.execute = request.execute;
  params.execute_delay = request.execute_delay >= 0.0 ? request.execute_delay : defaults.execute_delay;
  params.publish_solution = request.publish_solution;
  if (!request.grasp_mode.empty())
  {
    params.grasp_mode = request.grasp_mode;
  }
  if (request.override_grasp_pose && params.accept_external_grasp_pose_override)
  {
    params.override_grasp_pose = true;
    params.grasp_pose = normalizePoseStamped(request.grasp_pose, params.world_frame);
    params.pre_grasp_pose = normalizePoseStamped(request.pre_grasp_pose, params.world_frame);
  }
  else if (request.override_grasp_pose)
  {
    RCLCPP_WARN(
      kLogger,
      "Ignoring external grasp/pre-grasp override because accept_external_grasp_pose_override=false; "
      "MTC will sample grasps from generated object pose in %s.",
      params.world_frame.c_str());
  }
  if (request.angle_delta > 0.0)
  {
    params.angle_delta = request.angle_delta;
  }
  if (request.max_solutions > 0)
  {
    params.max_solutions = request.max_solutions;
  }
  return params;
}
}  // namespace

int main(int argc, char** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::NodeOptions options;
  options.automatically_declare_parameters_from_overrides(true);
  auto node = rclcpp::Node::make_shared("parametric_pick_place_task", options);

  rclcpp::executors::MultiThreadedExecutor executor;
  executor.add_node(node);
  std::thread spinner([&executor]() { executor.spin(); });

  int exit_code = 0;
  try
  {
    const TaskParams params = loadParams(node);
    if (params.service_mode)
    {
      using PickPlaceToPose = parametric_arm_interfaces::srv::PickPlaceToPose;
      auto task_mutex = std::make_shared<std::mutex>();
      auto service = node->create_service<PickPlaceToPose>(
        "pick_place_to_pose",
        [node, params, task_mutex](const std::shared_ptr<PickPlaceToPose::Request> request,
                                  std::shared_ptr<PickPlaceToPose::Response> response) {
          std::lock_guard<std::mutex> lock(*task_mutex);
          try
          {
            const TaskParams request_params = paramsFromRequest(params, *request);
            const TaskRunResult result = runPickPlaceTask(node, request_params);
            response->success = result.success;
            response->message = result.message;
          }
          catch (const std::exception& error)
          {
            response->success = false;
            response->message = error.what();
            RCLCPP_ERROR(kLogger, "MTC service request failed: %s", error.what());
          }
        });
      (void)service;
      RCLCPP_INFO(kLogger, "MTC pick/place service is ready on /pick_place_to_pose");
      while (rclcpp::ok())
      {
        rclcpp::sleep_for(200ms);
      }
    }
    else
    {
      const TaskRunResult result = runPickPlaceTask(node, params);
      exit_code = result.exit_code;
    }
  }
  catch (const mtc::InitStageException& error)
  {
    RCLCPP_ERROR_STREAM(kLogger, "MTC initialization failed:\n" << error);
    exit_code = 4;
  }
  catch (const std::exception& error)
  {
    RCLCPP_ERROR(kLogger, "MTC task failed: %s", error.what());
    exit_code = 5;
  }

  executor.cancel();
  if (spinner.joinable())
  {
    spinner.join();
  }
  executor.remove_node(node);
  rclcpp::shutdown();
  return exit_code;
}
