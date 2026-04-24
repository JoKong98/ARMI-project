# Robot Arm MoveIt 2 Context

Last updated: 2026-04-24, Asia/Seoul

Workspace: `/home/ascroid/robot_ws`

Git repo: `/home/ascroid/ssafy/S14P31A208`

Current development branch for grasp dataset work:

- `feat/grasp-dataset-logging`

## Current Goal

Build a parametric MoveIt 2 simulation and later hardware control stack for a 7DOF Dynamixel robot arm. The real link meshes and final motor layout may change later, so URDF/Xacro and MoveIt configs are structured to be replaceable.

Initial parametric lengths:

- `upper_arm_length`: `0.280`
- `forearm_to_ee_length`: `0.220`

Likely future candidates:

- `0.240 / 0.180`
- `0.200 / 0.150`

## Implemented Packages

- `parametric_arm_description`: parametric URDF/Xacro arm scaffold.
- `parametric_arm_moveit_config`: MoveIt config, RViz, workspace table/floor, Hybrid Planning, Servo config.
- `parametric_arm_control`: command services, GUI, YOLO/depth bridge, obstacle tools, Hybrid test clients.
- `parametric_arm_mtc`: MTC pick/place service and demo.
- `parametric_arm_interfaces`: service and message interfaces.

## Robot/Scene State

- Arm is currently modeled as 7 arm joints plus gripper finger joint.
- The current 7DOF layout is `base_yaw`, `shoulder_pitch`, `upper_arm_roll`, `elbow_pitch`, `forearm_roll`, `wrist_pitch`, `wrist_yaw`.
- `wrist_roll_joint` was removed from the 7DOF arm; `ee_center_link` is now connected to `wrist_yaw_link` through fixed `ee_center_joint`.
- `upper_arm_roll_joint` is intentionally placed between `shoulder_pitch_joint` and `upper_arm_link` to improve elbow posture/redundancy without adding wrist-end mass.
- The upper-arm roll is visually marked in RViz with:
  - a magenta motor block on `upper_arm_roll_link`,
  - a yellow asymmetric index marker on `upper_arm_link`.
- Current prototype motor mapping:
  - `base_yaw_joint`: `XM430-W350-T`
  - `shoulder_pitch_joint`: `XM540-W270-R`
  - `upper_arm_roll_joint`: `XH430-W350-T`
  - `elbow_pitch_joint`: `XH430-W350-T`
  - `forearm_roll_joint`: `2XC430-W250-T axis 1`
  - `wrist_pitch_joint`: `XH430-W350-T`
  - `wrist_yaw_joint`: `2XC430-W250-T axis 2`
  - `gripper_finger_joint`: `2XC430-W250-T spare axis`
- Placeholder D435if mount exists in URDF and can be moved later.
- Gripper has named poses: `open`, `closed`, `pregrasp`.
- For current bring-up, MoveIt joint 0 rad and motor 0 deg are unified as the neutral `ready`/`home` posture.
- The neutral posture is baked into the URDF joint origins, not handled by Arduino bridge offsets.
- Dummy launch defaults also start at all-zero joint values.
- Sweep poses exist for large visible Hybrid Planning tests:
  - `sweep_left`
  - `sweep_center_high`
  - `sweep_right`
- Workspace collision objects:
  - `work_surface`: tabletop.
  - `floor_guard`: wide lower guard plane.
- URDF includes `gripper_collision_guard_link`, a conservative collision-only box in the TCP chain so the placeholder gripper envelope is collision-checked more realistically.

## Design Judgment

- MoveIt 2 can handle an 8DOF arm, but the real first hardware version should stay 7DOF for now.
- Main reason: adding a wrist-side DOF increases end-effector mass, wiring/bracket complexity, compliance, and shoulder/elbow torque load.
- The safer first hardware strategy is:
  - strengthen `shoulder_pitch_joint` with `XM540-W270-R`,
  - keep redundancy in `upper_arm_roll_joint` and `forearm_roll_joint`,
  - keep the wrist lightweight with `wrist_pitch_joint` + `wrist_yaw_joint`,
  - evaluate 8DOF only as a simulation comparison branch later.
- For cup carrying, orientation feasibility is more important than raw reachability. Tests should use `--carry-upright`.

## Perception State

- RealSense D435if SDK and Jazzy wrapper are installed.
- YOLO/Ultralytics path was set up in a separate virtual environment.
- YOLO/depth detector publishes recognized objects.
- Point cloud locator and obstacle monitor exist for non-deep-learning tests.
- Static obstacle snapshot service exists:
  - `/snapshot_static_obstacles`
  - `/clear_static_obstacles`

## Grasp Dataset Logging State

The stack now records grasp planning attempts for future learned grasp scoring.
This works without hardware because it logs perception, selected grasp candidate,
and MoveIt/MTC planner result first. Real hardware success/failure labels can be
added later by `attemptId`.

Default attempt log:

```bash
~/robot_ws/task_logs/grasp_dataset/grasp_attempts.jsonl
```

Default label log:

```bash
~/robot_ws/task_logs/grasp_dataset/grasp_labels.jsonl
```

Watch attempts:

```bash
tail -f ~/robot_ws/task_logs/grasp_dataset/grasp_attempts.jsonl
```

Add a real hardware label later:

```bash
ros2 run parametric_arm_control grasp_dataset_labeler \
  --attempt-id <attempt-id> \
  --label success \
  --notes "cup lifted without slip" \
  --operator ascroid
```

Detailed document:

```bash
less ~/robot_ws/src/parametric_arm_control/docs/grasp_dataset_logging.md
```

What is done:

- `GraspDatasetLogger` writes append-only JSONL samples.
- Task Manager `/control_task` logs each grasp attempt.
- Direct `/pick_detected_object` logs each grasp attempt.
- `grasp_dataset_labeler` appends post-hoc labels without modifying raw samples.
- Launch options:
  - `grasp_dataset_log_enabled`
  - `grasp_dataset_dir`

What remains:

- Add a dataset summary/export helper.
- Optionally save RGB/depth crops per attempt.
- After hardware exists, add motor/gripper feedback and real success/failure
  labels.
- Train a first model that scores existing grasp candidates before trying a full
  grasp generator.

## Active Perception / Multi-View Grasp Scoring State

Active perception is an opt-in path for later wrist-camera inspection. It does
not do full 3D reconstruction yet. Instead, Task Manager can visit multiple
named view poses, observe YOLO/depth detections from each view, collect matching
grasp candidates, and score the view before pick/place.

Important launch knobs:

```bash
enable_active_perception:=true
active_view_pose_names:=scan_left,scan_center,scan_right
active_view_detection_timeout:=1.5
active_view_detection_weight:=1.0
active_view_grasp_weight:=0.7
active_view_distance_weight:=0.15
active_view_segment_bonus:=0.15
```

The highest scoring view supplies both:

- the selected object pose in `base_link`,
- the grasp candidate array used for final grasp selection.

Each grasp dataset row includes an `activeView` object with selected view,
selected score, summary text, and per-view observation records. This gives us a
clean path to compare view policies once the wrist camera and hardware are
ready.

## Hybrid Planning State

Launch the visible full sim without camera/perception:

```bash
source /opt/ros/jazzy/setup.bash
source ~/robot_ws/install/setup.bash
ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  use_hybrid_planning:=true \
  use_realsense_camera:=false \
  use_perception:=false \
  use_mtc:=false \
  use_obstacle_monitor:=false \
  use_static_obstacle_snapshot:=false \
  use_rviz:=true \
  use_image_viewer:=false
```

Random obstacle stress test:

```bash
ros2 run parametric_arm_control hybrid_obstacle_demo sweep_right \
  --start-pose sweep_left \
  --via-pose sweep_center_high \
  --trials 10 \
  --random-obstacle \
  --random-seed 7 \
  --x-min 0.30 --x-max 0.50 \
  --y-min 0.08 --y-max 0.32 \
  --z-min 0.10 --z-max 0.22 \
  --max-velocity-scaling 0.03 \
  --max-acceleration-scaling 0.03
```

Cup/upright carry stress test:

```bash
ros2 run parametric_arm_control hybrid_obstacle_demo sweep_right \
  --start-pose sweep_left \
  --via-pose sweep_center_high \
  --trials 5 \
  --random-obstacle \
  --random-seed 7 \
  --carry-upright \
  --upright-link gripper_tcp_link \
  --upright-x-tolerance 0.12 \
  --upright-y-tolerance 0.12 \
  --upright-z-tolerance 3.14159 \
  --max-velocity-scaling 0.025 \
  --max-acceleration-scaling 0.025
```

## Latest Issue

The robot sometimes dips through the table/floor during randomized Hybrid tests. It was roughly 1/10 after earlier collision changes, then became about 4/10. Reasonable planning failures are acceptable, but visible table penetration is not.

Latest mitigations added:

- `ompl_planning.yaml` changed `arm.longest_valid_segment_fraction` from `0.005` to `0.001` for denser collision checking.
- The RViz MotionPlanning `MoveIt_Workspace` box is now set to a table-side above-table region:
  - x: `[-0.25, 0.75]`
  - y: `[-0.55, 0.75]`
  - z: `[0.02, 0.85]`
- `MoveGroup` pose requests from `arm_command_server`, `hybrid_named_pose_client`, and `hybrid_obstacle_demo` now fill `workspace_parameters` with the same default bounds. The Hybrid clients also accept `--workspace-*-min/max` CLI overrides.
- `workspace_scene_publisher` now does two things:
  - applies `work_surface` and `floor_guard` through MoveIt's planning scene interface,
  - broadcasts those same collision objects on `/collision_object`.
- `demo.launch.py` sets `keep_publishing:=true` for `workspace_scene_publisher`, so the tabletop/floor objects continue to be visible to late-starting Hybrid Planning components.
- New node `parametric_arm_control/link_z_guard.py`:
  - Watches `gripper_collision_guard_link`, `gripper_tcp_link`, and `ee_center_link` TF z in `base_link`.
  - Default `min_z`: `0.030`.
  - Publishes a hold trajectory to `/arm_controller/joint_trajectory` if a watched link dips too low.
  - Calls `/stop_motion` if the command server service is available.
- `hybrid_obstacle_demo` has a cup-carry test option:
  - `--carry-upright`
  - captures current `gripper_tcp_link` orientation after the start pose,
  - keeps roll/pitch tight with default `--upright-x-tolerance 0.12`, `--upright-y-tolerance 0.12`,
  - leaves yaw loose with default `--upright-z-tolerance 3.14159`.
- `vision_arm_demo.launch.py` starts this guard by default:
  - `use_link_z_guard:=true`
  - `link_z_guard_min_z:=0.030`

If this still triggers often, next best step is not just more constraints. Add a trajectory/state validity auditor that calls MoveIt `/check_state_validity` or inspects the planned trajectory before execution to identify whether:

- the planning scene is missing `work_surface` or `floor_guard`,
- collision checking is ignoring a specific link,
- the Hybrid local planner/controller interpolation is cutting below the validated OMPL waypoints,
- the visual mesh and collision mesh are mismatched.

## Useful Commands

Presentation/demo command file:

```bash
less ~/robot_arm_demo_commands.md
```

This file collects commands for MoveIt/RViz, GUI pick-place, YOLO object detection, Hybrid Planning, random obstacles, and cup-upright demos.

## Hardware Bridge State

Arduino + DYNAMIXEL 9-axis sketch is expected to be uploaded already. It reads commands on the Arduino USB debug serial at `115200`:

- `home`
- `recover`
- `status`
- `stream_on`
- `stream_off`
- `angles,a1,a2,a3,a4,a5,a6,a7,a8,a9`

Arduino now also streams motor state lines:

- `state,t_ms,pos1_deg,vel1_deg_s,err1,...,pos9_deg,vel9_deg_s,err9`

The sketch itself opens the DYNAMIXEL bus on `Serial1` at `1000000`. Home and run moves are time-based profiles on the Arduino side.

Current board target:

- Arduino UNO R4 WiFi.
- Sketch path: `/home/ascroid/robot_ws/arduino/dynamixel_9axis_time_profile/dynamixel_9axis_time_profile.ino`
- USB command/debug port: `Serial`.
- DYNAMIXEL UART: `Serial1` on D0/D1 through a suitable DYNAMIXEL TTL shield/interface.
- DYNAMIXEL direction pin: `2`.
- Current run profile in the sketch:
  - `RUN_MOVE_TIME_MS = 1000`
  - `RUN_ACC_TIME_MS = 300`
- arduino-cli board FQBN:
  - UNO R4 WiFi: `arduino:renesas_uno:unor4wifi`

ROS 2 integration added:

- `parametric_arm_control/arduino_trajectory_bridge.py`
  - Provides `/arm_controller/follow_joint_trajectory` as a `FollowJointTrajectory` action server.
  - Subscribes to `/arm_controller/joint_trajectory` for Hybrid/direct trajectory output.
  - Sends `stream_on` after the Arduino home/startup delay.
  - Parses `state,...` lines from Arduino and publishes `/joint_states`.
  - Converts Arduino position feedback from degrees to radians.
  - Converts Arduino velocity feedback from degree/s to rad/s.
  - Publishes raw serial state/debug lines on `/dynamixel_state_raw`.
  - Publishes motor error flags on `/dynamixel_diagnostics`.
  - Samples MoveIt trajectories and converts them into periodic `angles,...` serial commands.
  - Uses state-stream readiness gating before accepting MoveIt trajectory goals.
  - Launch now exposes `arduino_state_feedback_required` so pre-assembly open-loop motor tests can bypass readiness gating if the Arduino state stream is not implemented or not yet debugged.
  - `ignored_hardware_error_codes` currently defaults to `[-1]` so an intentionally disconnected motor can be treated as non-fatal during bring-up diagnostics.
  - `simulated_feedback_joint_names` currently includes `shoulder_pitch_joint` because motor ID 2 is not installed yet. Remove it after connecting ID 2 so missing/failed feedback becomes real hardware state again.
  - USB serial handling was hardened for Arduino console use: separate write timeout, safer disconnect/reconnect handling, and reader-thread recovery after serial exceptions.
  - When state feedback is disabled, the bridge can now update `/joint_states` in open-loop from the commanded trajectory samples so RViz/MoveIt follows the commanded estimate instead of staying frozen at the initial posture.
  - Launch exposes `arduino_use_joint_offsets`; keep offsets at zero for now and use this later only for real calibration error correction.
  - Launch also exposes `arduino_open_loop_joint_state_tracking`; disable it when you want RViz/current-state to stay honest during open-loop tests instead of tracking commanded samples.
  - Provides services:
    - `/arduino_home`
    - `/arduino_recover`
    - `/arduino_status`
    - `/arduino_stream_on`
    - `/arduino_stream_off`
- `parametric_arm_control/config/arduino_bridge.yaml`
  - Default port: `/dev/ttyACM0`
  - Default baudrate: `115200`
  - Default post-connect delay: `10.0` sec, because opening USB serial may reset Arduino and rerun its slow home sequence.
  - Default execution mode: `sampled`
  - Default command interval: `0.10` sec
  - Default readiness requirement: `3` valid `state,...` packets
  - Default completion rule: final joint error must fall within `0.10 rad`
  - Revolute joints are converted from radians to degrees.
  - The placeholder gripper joint is currently scaled to `0.0` deg/m until the real gripper transmission ratio is known.

Hardware startup convention:

- Use all-zero joint angles as the real hardware test starting posture.
- The Arduino sketch homes all motor IDs to `0 deg` after USB serial opens.
- The ROS Arduino bridge publishes initial `/joint_states` as all zeros until real `state,...` packets arrive.
- After `/arduino_home`, the bridge also resets its cached Arduino output degrees to zero.
- `ready`, `home`, and `stow` are all-zero MoveIt joint targets; the URDF itself makes that posture neutral.
- `demo.launch.py` now accepts:
  - `use_ros2_control`
  - `use_arduino_bridge`
  - `arduino_serial_port`
  - `arduino_serial_baudrate`
  - `arduino_dry_run`
  - `arduino_trajectory_mode`
  - `arduino_command_interval_sec`

Real Arduino launch pattern:

```bash
ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  use_ros2_control:=false \
  use_arduino_bridge:=true \
  arduino_serial_port:=/dev/ttyACM0 \
  arduino_serial_baudrate:=115200 \
  use_hybrid_planning:=false \
  use_realsense_camera:=false \
  use_perception:=false \
  use_mtc:=false \
  use_obstacle_monitor:=false \
  use_static_obstacle_snapshot:=false \
  use_rviz:=true \
  use_image_viewer:=false
```

Use `arduino_dry_run:=true` first to verify emitted `angles,...` strings without moving hardware.

Rebuild after model/config changes:

```bash
cd ~/robot_ws
colcon build --packages-select \
  parametric_arm_description \
  parametric_arm_moveit_config \
  parametric_arm_control \
  parametric_arm_mtc \
  --symlink-install
source ~/robot_ws/install/setup.bash
```

Restart the launch after URDF/SRDF/controller changes; already-running RViz/MoveIt nodes keep the old `robot_description`.

Manual obstacle:

```bash
ros2 run parametric_arm_control collision_box_client \
  --id manual_obstacle_box \
  --x 0.32 --y 0.12 --z 0.12 \
  --size-x 0.08 --size-y 0.08 --size-z 0.24
```

Remove manual obstacle:

```bash
ros2 run parametric_arm_control collision_box_client \
  --id manual_obstacle_box --remove
```

Run only the new link guard:

```bash
ros2 run parametric_arm_control link_z_guard --ros-args \
  -p min_z:=0.030
```

If false positives happen near valid tabletop pick motions, lower `link_z_guard_min_z` to `0.015`. If penetration still appears, raise it to `0.050`.

## Files Recently Touched

- `/home/ascroid/robot_arm_demo_commands.md`
- `/home/ascroid/context.md`
- `/home/ascroid/robot_ws/src/parametric_arm_control/parametric_arm_control/link_z_guard.py`
- `/home/ascroid/robot_ws/src/parametric_arm_control/parametric_arm_control/arduino_trajectory_bridge.py`
- `/home/ascroid/robot_ws/src/parametric_arm_control/config/arduino_bridge.yaml`
- `/home/ascroid/robot_ws/src/parametric_arm_control/setup.py`
- `/home/ascroid/robot_ws/src/parametric_arm_control/package.xml`
- `/home/ascroid/robot_ws/src/parametric_arm_control/config/named_poses.yaml`
- `/home/ascroid/robot_ws/src/parametric_arm_control/config/command_server.yaml`
- `/home/ascroid/robot_ws/src/parametric_arm_control/launch/vision_arm_demo.launch.py`
- `/home/ascroid/robot_ws/src/parametric_arm_control/docs/agent_api.md`
- `/home/ascroid/robot_ws/src/parametric_arm_moveit_config/config/ompl_planning.yaml`
- `/home/ascroid/robot_ws/src/parametric_arm_moveit_config/config/joint_limits.yaml`
- `/home/ascroid/robot_ws/src/parametric_arm_moveit_config/config/ros2_controllers.yaml`
- `/home/ascroid/robot_ws/src/parametric_arm_moveit_config/config/moveit_controllers.yaml`
- `/home/ascroid/robot_ws/src/parametric_arm_moveit_config/launch/demo.launch.py`
- `/home/ascroid/robot_ws/src/parametric_arm_control/parametric_arm_control/hybrid_obstacle_demo.py`
- `/home/ascroid/robot_ws/src/parametric_arm_description/urdf/parametric_arm_macro.xacro`
- `/home/ascroid/robot_ws/src/parametric_arm_description/urdf/parametric_arm.urdf.xacro`
- `/home/ascroid/robot_ws/src/parametric_arm_moveit_config/config/parametric_arm.urdf.xacro`
- `/home/ascroid/robot_ws/src/parametric_arm_moveit_config/config/parametric_arm.srdf`
- `/home/ascroid/robot_ws/src/parametric_arm_moveit_config/src/workspace_scene_publisher.cpp`
- `/home/ascroid/robot_ws/src/parametric_arm_mtc/launch/pick_place.launch.py`

## Development Direction

1. Stabilize URDF/Xacro, MoveIt planning, and Dynamixel-control-shaped interfaces.
2. Keep the GUI for manual object target testing.
3. Use D435if plus YOLO to detect target objects.
4. Convert object detection/depth into `base_link` coordinates.
5. Feed detected objects into MTC pick/place.
6. Use static obstacle snapshot for fixed obstacles outside current camera view.
7. Move toward Hybrid Planning / Servo for reactive obstacle avoidance after the collision and table-penetration behavior is stable.
