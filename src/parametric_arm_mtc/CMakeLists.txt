cmake_minimum_required(VERSION 3.16)
project(parametric_arm_mtc)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(ament_cmake REQUIRED)
find_package(moveit_common REQUIRED)
moveit_package()

find_package(geometry_msgs REQUIRED)
find_package(moveit_core REQUIRED)
find_package(moveit_msgs REQUIRED)
find_package(moveit_ros_planning REQUIRED)
find_package(moveit_ros_planning_interface REQUIRED)
find_package(moveit_task_constructor_core REQUIRED)
find_package(parametric_arm_interfaces REQUIRED)
find_package(rclcpp REQUIRED)
find_package(shape_msgs REQUIRED)
find_package(std_msgs REQUIRED)
find_package(visualization_msgs REQUIRED)

add_executable(parametric_pick_place_task src/parametric_pick_place_task.cpp)
ament_target_dependencies(
  parametric_pick_place_task
  geometry_msgs
  moveit_core
  moveit_msgs
  moveit_ros_planning
  moveit_ros_planning_interface
  parametric_arm_interfaces
  rclcpp
  shape_msgs
  std_msgs
  visualization_msgs
)
target_link_libraries(parametric_pick_place_task ${moveit_task_constructor_core_TARGETS})

install(
  TARGETS parametric_pick_place_task
  RUNTIME DESTINATION lib/${PROJECT_NAME}
)

install(
  DIRECTORY config launch
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
