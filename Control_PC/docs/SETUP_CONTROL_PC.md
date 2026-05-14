# Control_PC Reproduction Guide

This guide is for rebuilding the Control PC workspace on another machine from
the git-tracked files.

The current target environment is:

- Ubuntu 24.04
- ROS 2 Jazzy
- RealSense D435/D435i when perception is enabled
- Arduino running `Arduino/main_code/main_code.ino`
- Dynamixel IDs expected by the Arduino sketch and MoveIt config

## 1. Clone

```bash
mkdir -p ~/robot_ws
cd ~/robot_ws
git clone <repo-url> Control_PC
cd Control_PC
```

If the repository is already cloned:

```bash
cd ~/robot_ws/Control_PC
git pull
```

## 2. Bootstrap System Dependencies

Run the bootstrap script from the repository root:

```bash
scripts/bootstrap_control_pc.sh --yes --with-yolo --with-realsense
```

For a machine that already has ROS 2 Jazzy and system dependencies:

```bash
scripts/bootstrap_control_pc.sh --skip-apt --yes
```

The script does these things:

- installs ROS 2 Jazzy if `/opt/ros/jazzy` is missing
- installs common build/runtime packages
- runs `rosdep install --from-paths src --ignore-src`
- optionally installs `ultralytics` for YOLO
- copies `.env.controlpc.example` to `.env.controlpc` when missing
- builds the workspace with `colcon build --symlink-install`

After the script finishes, open a fresh shell or source the setup files:

```bash
cd ~/robot_ws/Control_PC
source /opt/ros/jazzy/setup.bash
source install/setup.bash
```

## 3. Local Environment File

`.env.controlpc` is ignored by git. Create it from the example and edit the
token on each PC:

```bash
cp .env.controlpc.example .env.controlpc
nano .env.controlpc
```

Use it before launching the Spring bridge:

```bash
source .env.controlpc
```

Do not commit `.env.controlpc`.

## 4. Arduino Firmware

The firmware source is tracked in:

```text
Arduino/main_code/main_code.ino
```

The required Arduino libraries are also tracked:

```text
Arduino/libraries/Dynamixel2Arduino
Arduino/libraries/DynamixelShield
```

Arduino IDE workflow:

1. Open Arduino IDE.
2. Set the sketchbook/libraries path so the IDE can see `Arduino/libraries`, or
   copy those two library folders into your Arduino sketchbook `libraries`
   directory.
3. Open `Arduino/main_code/main_code.ino`.
4. Select the board/port used by the controller.
5. Upload.

Arduino CLI workflow, after setting the correct FQBN:

```bash
cd ~/robot_ws/Control_PC
arduino-cli compile --libraries Arduino/libraries --fqbn <board-fqbn> Arduino/main_code
arduino-cli upload -p /dev/ttyACM0 --fqbn <board-fqbn> Arduino/main_code
```

Serial permission:

```bash
sudo usermod -aG dialout,plugdev "$USER"
```

Log out and back in after changing groups.

## 5. Models

YOLO model files live under:

```text
models/
```

The common launch command expects:

```text
models/yolo11n-seg.pt
```

Check before running perception:

```bash
ls -lh models/yolo11n-seg.pt
```

If a model file is missing on the new PC, copy the same `.pt` file into
`models/` or update the `model_path:=...` launch argument.

## 6. Build Manually

If you need to rebuild without the bootstrap script:

```bash
cd ~/robot_ws/Control_PC
source /opt/ros/jazzy/setup.bash
rosdep install --from-paths src --ignore-src --rosdistro jazzy -r -y
colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=RelWithDebInfo
source install/setup.bash
```

## 7. Smoke Tests

Model/MoveIt only:

```bash
ros2 launch parametric_arm_moveit_config demo.launch.py \
  use_rviz:=true \
  use_ros2_control:=true \
  use_arduino_bridge:=false \
  use_realsense_camera:=false
```

Task stack without hardware/perception:

```bash
ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  use_hybrid_planning:=false \
  use_realsense_camera:=false \
  use_perception:=false \
  use_mtc:=false \
  use_obstacle_monitor:=false \
  use_static_obstacle_snapshot:=false \
  use_rviz:=true \
  use_image_viewer:=false \
  use_ros2_control:=true \
  use_arduino_bridge:=false
```

Hardware health checks:

```bash
ros2 topic echo /robot_health
ros2 topic echo /dynamixel_diagnostics
ros2 topic echo /dynamixel_state_raw
```

Arduino recovery command:

```bash
ros2 service call /arduino_recover std_srvs/srv/Trigger {}
```

## 8. Current Real Hardware Launch

This is the known working style for the full demo. Adjust serial port, labels,
camera calibration, and model path per PC.

```bash
cd ~/robot_ws/Control_PC
source /opt/ros/jazzy/setup.bash
source install/setup.bash
source .env.controlpc

ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  target_frame:=base_link \
  model_path:=$PWD/models/yolo11n-seg.pt \
  detection_mode:=segment \
  target_labels:=cup \
  confidence_threshold:=0.30 \
  use_hybrid_planning:=false \
  use_realsense_camera:=true \
  use_perception:=true \
  use_mtc:=true \
  use_planning_pointcloud_filter:=true \
  pointcloud_filter_exclusion_radius:=0.085 \
  pointcloud_filter_voxel_size:=0.015 \
  use_obstacle_monitor:=false \
  use_static_obstacle_snapshot:=false \
  use_rviz:=true \
  use_image_viewer:=true \
  use_grpc_task_server:=true \
  grpc_port:=50051 \
  use_ros2_control:=false \
  use_arduino_bridge:=true \
  arduino_serial_port:=/dev/ttyACM0 \
  arduino_serial_baudrate:=115200 \
  arduino_state_feedback_required:=true \
  arduino_goal_completion_timeout_sec:=10.0 \
  arduino_serial_connect_attempts:=8 \
  arduino_serial_connect_retry_delay_sec:=1.5 \
  arduino_serial_open_settle_sec:=0.5 \
  grasp_mode:=front \
  fallback_grasp_modes:=front,top_down \
  max_grasp_attempts:=4 \
  use_exact_grasp_pose:=false \
  fallback_to_sampled_grasps:=true \
  angle_delta:=0.523599 \
  front_angle_delta:=0.523599 \
  realsense_base_x:=-0.01 \
  realsense_base_y:=0.0 \
  realsense_base_z:=-0.005 \
  realsense_base_roll:=0.0 \
  realsense_base_pitch:=0.1222 \
  realsense_base_yaw:=-1.570796
```

## 9. Submit a Task Locally

Use this only for local debugging. Spring-originated requests are handled by
`grpc_spring_bridge`.

```bash
ros2 run parametric_arm_control grpc_task_client submit-watch \
  --request-id real-vision-plan-001 \
  --session-id patient-room-demo \
  --task-type PICK_AND_DELIVER \
  --target-item cup \
  --delivery-zone patient_hand_zone \
  --timeout-sec 45 \
  --max-retries 1 \
  --execute
```

## 10. Spring Bridge Notes

The Spring bridge uses:

- `CONTROL_PC_GRPC_TOKEN` from `.env.controlpc`
- `spring_grpc_host` launch parameter
- `/robot_health` to decide when IDLE may be sent
- `/control_task_events` to stream live task progress

Recent behavior:

- latest task/IDLE status is repeated every `0.1` seconds
- terminal status is repeated for `5.0` seconds before IDLE is allowed
- the bridge logs every meaningful Spring `task_event`; heartbeat logs are
  throttled internally

Standalone bridge launch:

```bash
source .env.controlpc
ros2 launch parametric_arm_control grpc_spring_bridge.launch.py
```

## 11. Troubleshooting

Serial port not found:

```bash
ls -l /dev/ttyACM* /dev/ttyUSB*
dmesg -w
```

Arduino state stream stale:

```bash
ros2 topic echo /dynamixel_state_raw
ros2 topic echo /dynamixel_diagnostics
ros2 service call /arduino_stream_on std_srvs/srv/Trigger {}
```

RealSense topics:

```bash
ros2 topic list | grep camera
ros2 topic hz /camera/camera/color/image_raw
ros2 topic hz /camera/camera/aligned_depth_to_color/image_raw
```

MoveIt start-state collision:

```bash
ros2 launch parametric_arm_moveit_config demo.launch.py use_rviz:=true
```

Then inspect the Planning Scene and RobotModel collision displays in RViz.

Spring status not visible:

```bash
ros2 topic echo /robot_health
ros2 topic echo /control_task_events
```

Check `grpc_spring_bridge` logs for:

```text
Queued Spring task_event
Dropping ROS task event without Spring context
Stream closed by server
```

`Dropping ROS task event without Spring context` is expected when the task was
submitted locally instead of through the Spring bridge.
