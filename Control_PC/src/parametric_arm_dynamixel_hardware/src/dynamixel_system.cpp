#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

#include <hardware_interface/types/hardware_interface_type_values.hpp>
#include <parametric_arm_dynamixel_hardware/dynamixel_system.hpp>
#include <pluginlib/class_list_macros.hpp>

namespace parametric_arm_dynamixel_hardware
{
namespace
{
const rclcpp::Logger kLogger = rclcpp::get_logger("parametric_arm_dynamixel_hardware");

std::string get_param(
  const std::unordered_map<std::string, std::string> & params,
  const std::string & key,
  const std::string & default_value)
{
  const auto it = params.find(key);
  return it == params.end() ? default_value : it->second;
}
}  // namespace

hardware_interface::CallbackReturn DynamixelSystem::on_init(
  const hardware_interface::HardwareComponentInterfaceParams & params)
{
  if (hardware_interface::SystemInterface::on_init(params) !=
      hardware_interface::CallbackReturn::SUCCESS)
  {
    return hardware_interface::CallbackReturn::ERROR;
  }

  use_dummy_ = parse_bool(get_param(info_.hardware_parameters, "use_dummy", "true"), true);
  port_name_ = get_param(info_.hardware_parameters, "port_name", port_name_);
  baudrate_ = parse_int(info_.hardware_parameters, "baudrate", baudrate_);
  protocol_version_ = parse_double(info_.hardware_parameters, "protocol_version", protocol_version_);
  profile_velocity_ = parse_int(info_.hardware_parameters, "profile_velocity", profile_velocity_);
  profile_acceleration_ =
    parse_int(info_.hardware_parameters, "profile_acceleration", profile_acceleration_);

  if (info_.joints.empty())
  {
    RCLCPP_ERROR(kLogger, "No joints were provided to the Dynamixel hardware interface.");
    return hardware_interface::CallbackReturn::ERROR;
  }

  joint_configs_.clear();
  hw_positions_.assign(info_.joints.size(), 0.0);
  hw_velocities_.assign(info_.joints.size(), 0.0);
  hw_position_commands_.assign(info_.joints.size(), 0.0);

  for (std::size_t i = 0; i < info_.joints.size(); ++i)
  {
    const auto & joint = info_.joints[i];
    if (!has_interface(joint.command_interfaces, hardware_interface::HW_IF_POSITION))
    {
      RCLCPP_ERROR(kLogger, "Joint '%s' must expose a position command interface.", joint.name.c_str());
      return hardware_interface::CallbackReturn::ERROR;
    }
    if (!has_interface(joint.state_interfaces, hardware_interface::HW_IF_POSITION) ||
        !has_interface(joint.state_interfaces, hardware_interface::HW_IF_VELOCITY))
    {
      RCLCPP_ERROR(
        kLogger, "Joint '%s' must expose position and velocity state interfaces.", joint.name.c_str());
      return hardware_interface::CallbackReturn::ERROR;
    }

    JointConfig config;
    config.name = joint.name;
    config.motor_id = parse_int(joint.parameters, "motor_id", static_cast<int>(i + 1));
    config.zero_offset_rad = parse_double(joint.parameters, "zero_offset_rad", 0.0);
    config.direction = parse_double(joint.parameters, "direction", 1.0);
    config.min_position = parse_double(
      joint.parameters, "min_position", -std::numeric_limits<double>::infinity());
    config.max_position = parse_double(
      joint.parameters, "max_position", std::numeric_limits<double>::infinity());
    joint_configs_.push_back(config);

    for (const auto & state_interface : joint.state_interfaces)
    {
      if (state_interface.name == hardware_interface::HW_IF_POSITION &&
          !state_interface.initial_value.empty())
      {
        hw_positions_[i] = std::stod(state_interface.initial_value);
      }
    }
    hw_position_commands_[i] = hw_positions_[i];
  }

  RCLCPP_INFO(
    kLogger,
    "Configured %zu Dynamixel joint(s) on %s at %d bps, protocol %.1f, dummy=%s.",
    joint_configs_.size(),
    port_name_.c_str(),
    baudrate_,
    protocol_version_,
    use_dummy_ ? "true" : "false");

  return hardware_interface::CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn DynamixelSystem::on_configure(
  const rclcpp_lifecycle::State & previous_state)
{
  if (hardware_interface::SystemInterface::on_configure(previous_state) !=
      hardware_interface::CallbackReturn::SUCCESS)
  {
    return hardware_interface::CallbackReturn::ERROR;
  }

  if (!use_dummy_)
  {
    RCLCPP_ERROR(
      kLogger,
      "Real Dynamixel SDK communication is not compiled in this workspace yet. "
      "Install/link dynamixel_sdk and replace the read()/write() TODOs before setting use_dummy=false.");
    return hardware_interface::CallbackReturn::ERROR;
  }

  RCLCPP_INFO(kLogger, "Dynamixel hardware configured in dummy mode.");
  return hardware_interface::CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn DynamixelSystem::on_activate(
  const rclcpp_lifecycle::State & previous_state)
{
  if (hardware_interface::SystemInterface::on_activate(previous_state) !=
      hardware_interface::CallbackReturn::SUCCESS)
  {
    return hardware_interface::CallbackReturn::ERROR;
  }

  for (std::size_t i = 0; i < hw_positions_.size(); ++i)
  {
    hw_position_commands_[i] = hw_positions_[i];
    hw_velocities_[i] = 0.0;
  }
  active_ = true;
  RCLCPP_INFO(kLogger, "Dynamixel hardware interface activated.");
  return hardware_interface::CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn DynamixelSystem::on_deactivate(
  const rclcpp_lifecycle::State & previous_state)
{
  active_ = false;
  if (hardware_interface::SystemInterface::on_deactivate(previous_state) !=
      hardware_interface::CallbackReturn::SUCCESS)
  {
    return hardware_interface::CallbackReturn::ERROR;
  }
  RCLCPP_INFO(kLogger, "Dynamixel hardware interface deactivated.");
  return hardware_interface::CallbackReturn::SUCCESS;
}

std::vector<hardware_interface::StateInterface> DynamixelSystem::export_state_interfaces()
{
  std::vector<hardware_interface::StateInterface> state_interfaces;
  state_interfaces.reserve(joint_configs_.size() * 2);
  for (std::size_t i = 0; i < joint_configs_.size(); ++i)
  {
    state_interfaces.emplace_back(
      joint_configs_[i].name, hardware_interface::HW_IF_POSITION, &hw_positions_[i]);
    state_interfaces.emplace_back(
      joint_configs_[i].name, hardware_interface::HW_IF_VELOCITY, &hw_velocities_[i]);
  }
  return state_interfaces;
}

std::vector<hardware_interface::CommandInterface> DynamixelSystem::export_command_interfaces()
{
  std::vector<hardware_interface::CommandInterface> command_interfaces;
  command_interfaces.reserve(joint_configs_.size());
  for (std::size_t i = 0; i < joint_configs_.size(); ++i)
  {
    command_interfaces.emplace_back(
      joint_configs_[i].name, hardware_interface::HW_IF_POSITION, &hw_position_commands_[i]);
  }
  return command_interfaces;
}

hardware_interface::return_type DynamixelSystem::read(
  const rclcpp::Time & /*time*/, const rclcpp::Duration & period)
{
  if (!active_)
  {
    return hardware_interface::return_type::OK;
  }

  if (use_dummy_)
  {
    const double dt = std::max(period.seconds(), 1e-6);
    for (std::size_t i = 0; i < hw_positions_.size(); ++i)
    {
      const double previous = hw_positions_[i];
      hw_positions_[i] = clamp_to_limits(i, hw_position_commands_[i]);
      hw_velocities_[i] = (hw_positions_[i] - previous) / dt;
    }
    return hardware_interface::return_type::OK;
  }

  // TODO: After dynamixel_sdk is available, read Present Position and Present Velocity here,
  // then convert motor ticks back to joint radians with direction and zero_offset_rad.
  return hardware_interface::return_type::ERROR;
}

hardware_interface::return_type DynamixelSystem::write(
  const rclcpp::Time & /*time*/, const rclcpp::Duration & /*period*/)
{
  if (!active_)
  {
    return hardware_interface::return_type::OK;
  }

  for (std::size_t i = 0; i < hw_position_commands_.size(); ++i)
  {
    hw_position_commands_[i] = clamp_to_limits(i, hw_position_commands_[i]);
  }

  if (use_dummy_)
  {
    return hardware_interface::return_type::OK;
  }

  // TODO: After dynamixel_sdk is available, convert each joint command to a Dynamixel
  // Goal Position using motor_id, direction, zero_offset_rad, and the target model's ticks/rad.
  // profile_velocity_ and profile_acceleration_ are parsed so they can be written here too.
  (void)profile_velocity_;
  (void)profile_acceleration_;
  return hardware_interface::return_type::ERROR;
}

bool DynamixelSystem::parse_bool(const std::string & value, bool default_value)
{
  if (value.empty())
  {
    return default_value;
  }
  if (value == "true" || value == "True" || value == "1")
  {
    return true;
  }
  if (value == "false" || value == "False" || value == "0")
  {
    return false;
  }
  return default_value;
}

double DynamixelSystem::parse_double(
  const std::unordered_map<std::string, std::string> & params,
  const std::string & key,
  double default_value)
{
  const auto it = params.find(key);
  return it == params.end() ? default_value : std::stod(it->second);
}

int DynamixelSystem::parse_int(
  const std::unordered_map<std::string, std::string> & params,
  const std::string & key,
  int default_value)
{
  const auto it = params.find(key);
  return it == params.end() ? default_value : std::stoi(it->second);
}

double DynamixelSystem::clamp_to_limits(std::size_t index, double value) const
{
  if (std::isnan(value))
  {
    return hw_positions_[index];
  }
  return std::clamp(value, joint_configs_[index].min_position, joint_configs_[index].max_position);
}

bool DynamixelSystem::has_interface(
  const std::vector<hardware_interface::InterfaceInfo> & interfaces,
  const std::string & name) const
{
  return std::any_of(interfaces.begin(), interfaces.end(), [&name](const auto & interface) {
    return interface.name == name;
  });
}
}  // namespace parametric_arm_dynamixel_hardware

PLUGINLIB_EXPORT_CLASS(
  parametric_arm_dynamixel_hardware::DynamixelSystem, hardware_interface::SystemInterface)
