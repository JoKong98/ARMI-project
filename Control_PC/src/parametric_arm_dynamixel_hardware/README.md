# Parametric Arm Dynamixel Hardware

This package provides the `parametric_arm_dynamixel_hardware/DynamixelSystem`
`ros2_control` hardware plugin.

Current status:

- `use_dummy:=true` is implemented and mirrors position commands into joint states.
- `use_dummy:=false` is intentionally blocked until `dynamixel_sdk` is installed and the SDK read/write code is filled in.

The motor mapping is read from the `<ros2_control>` joint parameters in the URDF/Xacro:

- `motor_id`
- `motor_model` (documentation only for now)
- `direction`
- `zero_offset_rad`
- `min_position`
- `max_position`

The bus settings are read from hardware parameters:

- `port_name`
- `baudrate`
- `protocol_version`
- `profile_velocity`
- `profile_acceleration`

The future real-hardware write path should convert:

```text
joint radians -> direction * (rad + zero_offset_rad) -> Dynamixel goal ticks
```

The read path should convert:

```text
Dynamixel present ticks -> joint radians
```

Keep this plugin behind `joint_trajectory_controller`; do not send high-level AI or user commands directly to the SDK layer.
