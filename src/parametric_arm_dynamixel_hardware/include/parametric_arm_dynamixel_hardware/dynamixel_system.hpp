#pragma once

#include <limits>
#include <string>
#include <vector>

#include <hardware_interface/handle.hpp>
#include <hardware_interface/hardware_info.hpp>
#include <hardware_interface/system_interface.hpp>
#include <hardware_interface/types/hardware_interface_return_values.hpp>
#include <rclcpp/macros.hpp>
#include <rclcpp/rclcpp.hpp>
#include <rclcpp_lifecycle/state.hpp>

namespace parametric_arm_dynamixel_hardware
{
struct JointConfig
{
  std::string name;
  int motor_id = 0;
  double zero_offset_rad = 0.0;
  double direction = 1.0;
  double min_position = -std::numeric_limits<double>::infinity();
  double max_position = std::numeric_limits<double>::infinity();
};

class DynamixelSystem : public hardware_interface::SystemInterface
{
public:
  RCLCPP_SHARED_PTR_DEFINITIONS(DynamixelSystem)

  hardware_interface::CallbackReturn on_init(
    const hardware_interface::HardwareComponentInterfaceParams & params) override;

  hardware_interface::CallbackReturn on_configure(
    const rclcpp_lifecycle::State & previous_state) override;

  hardware_interface::CallbackReturn on_activate(
    const rclcpp_lifecycle::State & previous_state) override;

  hardware_interface::CallbackReturn on_deactivate(
    const rclcpp_lifecycle::State & previous_state) override;

  std::vector<hardware_interface::StateInterface> export_state_interfaces() override;

  std::vector<hardware_interface::CommandInterface> export_command_interfaces() override;

  hardware_interface::return_type read(
    const rclcpp::Time & time, const rclcpp::Duration & period) override;

  hardware_interface::return_type write(
    const rclcpp::Time & time, const rclcpp::Duration & period) override;

private:
  static bool parse_bool(const std::string & value, bool default_value);
  static double parse_double(
    const std::unordered_map<std::string, std::string> & params,
    const std::string & key,
    double default_value);
  static int parse_int(
    const std::unordered_map<std::string, std::string> & params,
    const std::string & key,
    int default_value);

  double clamp_to_limits(std::size_t index, double value) const;
  bool has_interface(
    const std::vector<hardware_interface::InterfaceInfo> & interfaces,
    const std::string & name) const;

  bool use_dummy_ = true;
  bool active_ = false;
  std::string port_name_ = "/dev/ttyUSB0";
  int baudrate_ = 57600;
  double protocol_version_ = 2.0;
  int profile_velocity_ = 100;
  int profile_acceleration_ = 30;

  std::vector<JointConfig> joint_configs_;
  std::vector<double> hw_positions_;
  std::vector<double> hw_velocities_;
  std::vector<double> hw_position_commands_;
};
}  // namespace parametric_arm_dynamixel_hardware
