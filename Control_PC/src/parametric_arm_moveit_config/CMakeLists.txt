cmake_minimum_required(VERSION 3.8)
project(parametric_arm_moveit_config)

find_package(ament_cmake REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(moveit_msgs REQUIRED)
find_package(moveit_ros_planning_interface REQUIRED)
find_package(rclcpp REQUIRED)
find_package(shape_msgs REQUIRED)

add_executable(workspace_scene_publisher src/workspace_scene_publisher.cpp)
ament_target_dependencies(
  workspace_scene_publisher
  geometry_msgs
  moveit_msgs
  moveit_ros_planning_interface
  rclcpp
  shape_msgs
)

install(
  DIRECTORY config launch
  DESTINATION share/${PROJECT_NAME}
)

install(
  TARGETS workspace_scene_publisher
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
