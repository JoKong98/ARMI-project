#include <array>
#include <chrono>
#include <cmath>
#include <string>
#include <vector>

#include <geometry_msgs/msg/pose.hpp>
#include <moveit/planning_scene_interface/planning_scene_interface.hpp>
#include <moveit_msgs/msg/collision_object.hpp>
#include <moveit_msgs/msg/object_color.hpp>
#include <rclcpp/rclcpp.hpp>
#include <shape_msgs/msg/solid_primitive.hpp>

using namespace std::chrono_literals;

namespace
{
geometry_msgs::msg::Quaternion rpyToQuaternion(double roll, double pitch, double yaw)
{
  const double cr = std::cos(roll * 0.5);
  const double sr = std::sin(roll * 0.5);
  const double cp = std::cos(pitch * 0.5);
  const double sp = std::sin(pitch * 0.5);
  const double cy = std::cos(yaw * 0.5);
  const double sy = std::sin(yaw * 0.5);

  geometry_msgs::msg::Quaternion q;
  q.w = cr * cp * cy + sr * sp * sy;
  q.x = sr * cp * cy - cr * sp * sy;
  q.y = cr * sp * cy + sr * cp * sy;
  q.z = cr * cp * sy - sr * sp * cy;
  return q;
}

double declareDouble(const rclcpp::Node::SharedPtr& node, const std::string& name, double default_value)
{
  return node->declare_parameter<double>(name, default_value);
}

moveit_msgs::msg::CollisionObject makeBoxObject(
  const std::string& frame_id, const std::string& object_name, double size_x, double size_y, double size_z, double x,
  double y, double z, double roll, double pitch, double yaw)
{
  if (size_x <= 0.0 || size_y <= 0.0 || size_z <= 0.0)
  {
    throw std::runtime_error(object_name + " box dimensions must be positive");
  }

  moveit_msgs::msg::CollisionObject object;
  object.header.frame_id = frame_id;
  object.id = object_name;
  object.operation = moveit_msgs::msg::CollisionObject::ADD;
  object.primitives.resize(1);
  object.primitives[0].type = shape_msgs::msg::SolidPrimitive::BOX;
  object.primitives[0].dimensions = { size_x, size_y, size_z };

  geometry_msgs::msg::Pose pose;
  pose.position.x = x;
  pose.position.y = y;
  pose.position.z = z;
  pose.orientation = rpyToQuaternion(roll, pitch, yaw);
  object.primitive_poses.push_back(pose);
  return object;
}

moveit_msgs::msg::CollisionObject makeTableObject(const rclcpp::Node::SharedPtr& node, const std::string& frame_id)
{
  const std::string table_name = node->declare_parameter<std::string>("table_name", "work_surface");

  const double size_x = declareDouble(node, "table_size_x", 0.800);
  const double size_y = declareDouble(node, "table_size_y", 0.700);
  const double thickness = declareDouble(node, "table_thickness", 0.040);
  const double x = declareDouble(node, "table_x", 0.300);
  const double y = declareDouble(node, "table_y", 0.250);
  const double z = declareDouble(node, "table_z", -0.021);
  const double roll = declareDouble(node, "table_roll", 0.0);
  const double pitch = declareDouble(node, "table_pitch", 0.0);
  const double yaw = declareDouble(node, "table_yaw", 0.0);

  return makeBoxObject(frame_id, table_name, size_x, size_y, thickness, x, y, z, roll, pitch, yaw);
}

moveit_msgs::msg::CollisionObject makeFloorObject(const rclcpp::Node::SharedPtr& node, const std::string& frame_id)
{
  const std::string floor_name = node->declare_parameter<std::string>("floor_name", "floor_guard");

  const double size_x = declareDouble(node, "floor_size_x", 3.000);
  const double size_y = declareDouble(node, "floor_size_y", 3.000);
  const double thickness = declareDouble(node, "floor_thickness", 0.040);
  const double x = declareDouble(node, "floor_x", 0.0);
  const double y = declareDouble(node, "floor_y", 0.0);
  const double z = declareDouble(node, "floor_z", -0.021);

  return makeBoxObject(frame_id, floor_name, size_x, size_y, thickness, x, y, z, 0.0, 0.0, 0.0);
}

moveit_msgs::msg::ObjectColor makeObjectColor(
  const std::string& id, float red, float green, float blue, float alpha)
{
  moveit_msgs::msg::ObjectColor color;
  color.id = id;
  color.color.r = red;
  color.color.g = green;
  color.color.b = blue;
  color.color.a = alpha;
  return color;
}

void publishCollisionObjects(
  const rclcpp::Node::SharedPtr& node,
  const rclcpp::Publisher<moveit_msgs::msg::CollisionObject>::SharedPtr& publisher,
  const std::vector<moveit_msgs::msg::CollisionObject>& objects)
{
  for (auto object : objects)
  {
    object.header.stamp = node->now();
    publisher->publish(object);
  }
}
}  // namespace

int main(int argc, char** argv)
{
  rclcpp::init(argc, argv);
  auto node = rclcpp::Node::make_shared("workspace_scene_publisher");
  const auto logger = node->get_logger();

  try
  {
    const bool enabled = node->declare_parameter<bool>("enabled", true);
    if (!enabled)
    {
      RCLCPP_INFO(logger, "Workspace table collision object is disabled.");
      rclcpp::shutdown();
      return 0;
    }

    const int max_attempts = node->declare_parameter<int>("max_attempts", 30);
    const std::string frame_id = node->declare_parameter<std::string>("frame_id", "base_link");
    const std::string collision_object_topic =
      node->declare_parameter<std::string>("collision_object_topic", "/collision_object");
    const int direct_publish_repetitions = node->declare_parameter<int>("direct_publish_repetitions", 15);
    const double direct_publish_delay = node->declare_parameter<double>("direct_publish_delay", 0.200);
    const bool keep_publishing = node->declare_parameter<bool>("keep_publishing", false);
    const double keep_publish_period = node->declare_parameter<double>("keep_publish_period", 2.000);
    const auto table = makeTableObject(node, frame_id);
    const bool floor_enabled = node->declare_parameter<bool>("floor_enabled", true);

    std::vector<moveit_msgs::msg::CollisionObject> objects = { table };
    std::vector<moveit_msgs::msg::ObjectColor> colors = {
      makeObjectColor(table.id, 0.55F, 0.55F, 0.55F, 0.60F),
    };

    if (floor_enabled)
    {
      const auto floor = makeFloorObject(node, frame_id);
      objects.push_back(floor);
      colors.push_back(makeObjectColor(floor.id, 0.18F, 0.22F, 0.20F, 0.45F));
    }

    moveit::planning_interface::PlanningSceneInterface planning_scene_interface;
    const auto collision_object_publisher =
      node->create_publisher<moveit_msgs::msg::CollisionObject>(collision_object_topic, rclcpp::QoS(10));

    for (int attempt = 1; rclcpp::ok() && attempt <= max_attempts; ++attempt)
    {
      if (planning_scene_interface.applyCollisionObjects(objects, colors))
      {
        for (const auto& object : objects)
        {
          const auto& dims = object.primitives.front().dimensions;
          const auto& pose = object.primitive_poses.front();
          RCLCPP_INFO(
            logger,
            "Published workspace collision object '%s' in frame '%s' with size [%.3f, %.3f, %.3f] at [%.3f, %.3f, %.3f].",
            object.id.c_str(), object.header.frame_id.c_str(), dims[0], dims[1], dims[2], pose.position.x,
            pose.position.y, pose.position.z);
        }

        const auto delay =
          std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::duration<double>(direct_publish_delay));
        for (int publish_attempt = 1; rclcpp::ok() && publish_attempt <= direct_publish_repetitions; ++publish_attempt)
        {
          publishCollisionObjects(node, collision_object_publisher, objects);
          RCLCPP_INFO(
            logger, "Broadcast workspace collision objects on '%s' (%d/%d).", collision_object_topic.c_str(),
            publish_attempt, direct_publish_repetitions);
          rclcpp::sleep_for(delay);
        }

        if (keep_publishing)
        {
          RCLCPP_INFO(
            logger, "Keeping workspace collision objects alive on '%s' every %.3f seconds.",
            collision_object_topic.c_str(), keep_publish_period);
          const auto period = std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::duration<double>(keep_publish_period));
          while (rclcpp::ok())
          {
            publishCollisionObjects(node, collision_object_publisher, objects);
            rclcpp::sleep_for(period);
          }
        }

        rclcpp::shutdown();
        return 0;
      }

      RCLCPP_WARN(logger, "Waiting for MoveIt planning scene service (%d/%d)...", attempt, max_attempts);
      rclcpp::sleep_for(500ms);
    }
  }
  catch (const std::exception& error)
  {
    RCLCPP_ERROR(logger, "Failed to publish workspace collision objects: %s", error.what());
    rclcpp::shutdown();
    return 2;
  }

  RCLCPP_ERROR(logger, "Failed to publish workspace collision objects before retry limit.");
  rclcpp::shutdown();
  return 1;
}
