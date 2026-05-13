cmake_minimum_required(VERSION 3.8)
project(parametric_arm_dynamixel_hardware LANGUAGES CXX)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(hardware_interface REQUIRED)
find_package(pluginlib REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)

add_library(
  parametric_arm_dynamixel_hardware
  SHARED
  src/dynamixel_system.cpp
)

target_include_directories(
  parametric_arm_dynamixel_hardware
  PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:include>
)

target_compile_features(parametric_arm_dynamixel_hardware PUBLIC cxx_std_17)

ament_target_dependencies(
  parametric_arm_dynamixel_hardware
  hardware_interface
  pluginlib
  rclcpp
  rclcpp_lifecycle
)

pluginlib_export_plugin_description_file(
  hardware_interface
  hardware_interface_plugin.xml
)

install(
  DIRECTORY include/
  DESTINATION include
)

install(
  TARGETS parametric_arm_dynamixel_hardware
  EXPORT export_parametric_arm_dynamixel_hardware
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin
)

ament_export_targets(export_parametric_arm_dynamixel_hardware HAS_LIBRARY_TARGET)
ament_export_dependencies(
  hardware_interface
  pluginlib
  rclcpp
  rclcpp_lifecycle
)

ament_package()
