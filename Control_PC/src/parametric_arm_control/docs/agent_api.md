# Parametric Arm Agent API

The agent-facing API is a small ROS 2 service layer over MoveIt and the arm trajectory controller.

Start the stack:

```bash
source /opt/ros/jazzy/setup.bash
source ~/robot_ws/install/setup.bash
ros2 launch parametric_arm_moveit_config demo.launch.py use_realsense_camera:=true
```

Use the CLI wrapper when a simple process call is easier than constructing ROS service messages:

```bash
ros2 run parametric_arm_control arm_agent_client state
ros2 run parametric_arm_control arm_agent_client named ready --duration 5.0
ros2 run parametric_arm_control arm_agent_client named open --duration 1.0
ros2 run parametric_arm_control arm_agent_client named pregrasp --duration 1.0
ros2 run parametric_arm_control arm_agent_client named closed --duration 1.0
ros2 run parametric_arm_control arm_agent_client joints shoulder_pitch_joint=-0.4 elbow_pitch_joint=1.0 --duration 5.0
ros2 run parametric_arm_control arm_agent_client pose --x 0.32 --y 0.0 --z 0.18 --qw 1.0 --plan-only
ros2 run parametric_arm_control arm_agent_client pick-place --x 0.32 --y 0.30 --z -0.001
ros2 run parametric_arm_control arm_agent_client pick-detected bottle --x 0.32 --y 0.30 --z -0.001 --plan-only
ros2 run parametric_arm_control arm_agent_client task PICK_AND_DELIVER --target-item bottle --delivery-zone patient_hand_zone --plan-only
ros2 run parametric_arm_control arm_agent_client task RETURN_OBJECT_TO_ORIGIN --target-item bottle
ros2 run parametric_arm_control arm_agent_client task RETURN_HOME
ros2 run parametric_arm_control arm_agent_client task EMERGENCY_STOP
ros2 run parametric_arm_control arm_agent_client stop
```

The CLI exits with code `0` when the service response has `success: True`, and `2` when the service returns `success: False`.

For manual presentation or hardware bring-up, use the keyboard teleop node after
the MoveIt stack and `arm_command_server` are running:

```bash
ros2 run parametric_arm_control keyboard_teleop --step-deg 5 --duration 1.0
```

Keys are paired per joint: `q/a`, `w/s`, `e/d`, `r/f`, `t/g`, `y/h`, `u/j`,
`i/k`, and `o/l` for the gripper. Use `0` to send all joints to zero, `x` for
`stop_motion`, `p` to print the local target, `z` to refresh from
`/get_joint_angles`, `?` for help, and `Q` to quit. This is a demo/bring-up tool;
small steps are recommended on real hardware.

For endpoint-based teleoperation, start MoveIt Servo while the main MoveIt stack
and Arduino bridge are already running:

```bash
ros2 run parametric_arm_control arm_agent_client named ready --duration 5.0
ros2 launch parametric_arm_moveit_config servo.launch.py
ros2 run parametric_arm_control servo_twist_keyboard \
  --linear-speed 0.08 \
  --angular-speed 0.45 \
  --joint-speed 0.80 \
  --pulse-sec 0.35
```

The teleop node prints a ROS graph check before accepting keys. For real
hardware, `/arm_controller/joint_trajectory` must have at least one subscriber
from `arduino_trajectory_bridge` or `ros2_control`; if the subscriber count is
zero, Servo can receive keyboard input but no hardware command will be executed.
For real hardware, upload the Arduino sketch version that supports
`profile,move_ms,acc_ms`: the bridge switches action trajectories to the smooth
profile and Servo topic trajectories to a short, responsive profile.
For keyboard bring-up, start the demo with obstacle monitor, static obstacle
snapshot, planning pointcloud filter, and link-z guard disabled. Those safety
layers can intentionally hold `/arm_controller/joint_trajectory` and make Servo
look unresponsive while the collision model is still being tuned.

This publishes `geometry_msgs/msg/TwistStamped` to
`/servo_node/delta_twist_cmds`. Servo converts the endpoint jog into
`/arm_controller/joint_trajectory`, so the same Arduino bridge can execute it.
Use `w/s` for Y translation, `a/d` for X translation, `r/f` for Z translation,
`u/j`, `i/k`, `o/l` for endpoint
rotation, `c` to toggle the command frame between `base_link` and
`gripper_tcp_link`, space for zero command, and `Q` to quit. The same tool also
publishes `control_msgs/msg/JointJog` to `/servo_node/delta_joint_cmds`: press
`1` through `8` to jog individual arm joints, and `R` to reverse the joint jog
direction. Use this joint jog escape mode when Cartesian endpoint jogs are
blocked by singularity warnings.
Very small Servo jogs can be visible in RViz but too small for the Dynamixel
tick resolution. If hardware does not visibly move, increase `--joint-speed` or
`--pulse-sec` first.
Avoid starting Servo from the all-zero `home` pose; it is close to a straight-arm
singularity and Servo will decelerate heavily or refuse motion.

For manual demos before the perception agent exists, start the MTC service mode
and open the small GUI:

```bash
ros2 launch parametric_arm_mtc pick_place.launch.py \
  use_rviz:=true service_mode:=true execute:=false \
  publish_solution:=false \
  use_workspace_table:=false workspace_floor_z:=-0.201

ros2 run parametric_arm_control pick_place_gui
```

The GUI keeps a local current object position. After a successful executed move,
it updates that current position to the requested target so the same object can
be moved again. Later, perception can replace that current object position with
the detected D435if object coordinate transformed into `base_link`. The top-view
canvas supports dragging the blue object marker and red target marker for XY
updates; edit the z fields directly for height.

To feed the GUI from the D435 point cloud, start the locator too:

```bash
ros2 launch parametric_arm_control object_locator.launch.py table_surface_z:=-0.001
```

It publishes the current simple object estimate on `/detected_object_pose` and
human-readable detector state on `/detected_object_status`. This is a
non-deep-learning tabletop ROI detector for one visible object; it chooses the
densest cluster inside the tabletop ROI and applies light XY smoothing. It is
meant as the bridge that a later learned detector can replace.

For real-camera tuning, narrow the tabletop ROI instead of changing code:

```bash
ros2 launch parametric_arm_control object_locator.launch.py \
  table_surface_z:=-0.001 \
  roi_x_min:=0.12 roi_x_max:=0.58 \
  roi_y_min:=-0.12 roi_y_max:=0.42 \
  min_height_above_surface:=0.015 max_height_above_surface:=0.120
```

For the YOLO/depth flow, run a detector that publishes
`parametric_arm_interfaces/msg/DetectedObjectArray` on `/recognized_objects`,
then start the bridge service:

```bash
ros2 launch parametric_arm_control yolo_depth_detector.launch.py \
  model_path:=/home/ascroid/robot_ws/models/yolo11n-seg.pt \
  detection_mode:=segment \
  target_labels:=bottle,cup device:=cuda:0

ros2 launch parametric_arm_control detected_object_pick_server.launch.py
```

`detection_mode:=segment` uses the segmentation mask to sample depth only from
the object pixels and publishes the resulting 3D center through the same
`/recognized_objects` message. It also publishes rule-based grasp candidates on
`/grasp_candidates` and RViz markers on `/grasp_candidate_markers`. To compare
against bbox-only detection with the same pipeline:

```bash
ros2 launch parametric_arm_control yolo_depth_detector.launch.py \
  model_path:=/home/ascroid/robot_ws/models/yolo11n.pt \
  detection_mode:=detect \
  target_labels:=bottle,cup device:=cuda:0
```

`detection_mode:=auto` uses masks when the model provides them and falls back to
bbox depth for detect-only models.

Inspect the grasp candidates:

```bash
ros2 topic echo /grasp_candidates
ros2 topic echo /grasp_candidate_markers
```

Each candidate contains `grasp_type`, `grasp_pose`, `pre_grasp_pose`,
`approach_vector`, `object_size`, `quality`, and `source`. For now this is a
rule-based provider; a learned grasp detector can later publish the same message
shape.

Task Manager and `/pick_detected_object` can use these candidates to choose the
MTC grasp mode automatically and, by default, forward the selected
`grasp_pose`/`pre_grasp_pose` into `/pick_place_to_pose`:

```bash
ros2 launch parametric_arm_control vision_pick_pipeline.launch.py \
  use_realsense:=true \
  model_path:=yolo11l-seg.pt \
  detection_mode:=segment \
  publish_grasp_candidates:=true \
  use_task_manager:=true
```

Candidate `top_down` maps to MTC `grasp_mode=top_down`; `front` and `side` map
to MTC `grasp_mode=front`. When `use_exact_grasp_pose:=true`, the MTC service
uses the selected candidate pose as the desired gripper/object relationship
instead of relying only on sampled grasp yaw.

`/pick_detected_object` and `/control_task` now also support grasp fallback.
By default the bridge tries the requested exact grasp first, then alternate
grasp modes and finally sampled MTC grasps:

```bash
ros2 launch parametric_arm_control vision_pick_pipeline.launch.py \
  use_realsense:=true \
  model_path:=/home/ascroid/robot_ws/models/yolo11n-seg.pt \
  detection_mode:=segment \
  publish_grasp_candidates:=true \
  enable_grasp_fallback:=true \
  fallback_grasp_modes:=front,top_down \
  fallback_to_sampled_grasps:=true \
  max_grasp_attempts:=3
```

Every grasp attempt can also be logged as a training sample for a future learned
grasp scorer. The log is append-only JSONL and is enabled by default in the
vision demo and Task Manager launches:

```bash
tail -f ~/robot_ws/task_logs/grasp_dataset/grasp_attempts.jsonl
```

Each row has an `attemptId`, detected object pose/bbox, selected grasp candidate
pose, approach vector, object size estimate, planner result, and empty hardware
label fields. After the real arm tries a grasp, add a human label without
rewriting the raw attempt log:

```bash
ros2 run parametric_arm_control grasp_dataset_labeler \
  --attempt-id <attempt-id-from-jsonl> \
  --label success \
  --notes "cup lifted without slip" \
  --operator ascroid
```

Labels are stored in
`~/robot_ws/task_logs/grasp_dataset/grasp_labels.jsonl`. A later training script
can join `grasp_attempts.jsonl` and `grasp_labels.jsonl` by `attemptId`.

For later wrist-camera work, active perception is available as an opt-in path.
It is disabled by default and only becomes useful after named scan poses and
camera placement are finalized:

```bash
ros2 launch parametric_arm_control vision_pick_pipeline.launch.py \
  use_realsense:=true \
  model_path:=/home/ascroid/robot_ws/models/yolo11n-seg.pt \
  detection_mode:=segment \
  enable_active_perception:=true \
  active_view_pose_names:=scan_left,scan_center,scan_right \
  active_view_pose_duration:=5.0 \
  active_view_detection_timeout:=1.5
```

Or start both in one terminal:

```bash
ros2 launch parametric_arm_control vision_pick_pipeline.launch.py \
  use_realsense:=true \
  model_path:=/home/ascroid/robot_ws/models/yolo11n-seg.pt \
  detection_mode:=segment \
  target_labels:=bottle,cup device:=cuda:0 \
  use_image_viewer:=true use_tf_monitor:=true
```

The same launch starts the high-level Task Manager by default. It exposes
`/control_task` and publishes status events on `/control_task_events`:

```bash
ros2 run parametric_arm_control arm_agent_client task PICK_AND_DELIVER \
  --request-id demo-001 \
  --session-id patient-room-demo \
  --target-item bottle \
  --delivery-zone patient_hand_zone \
  --timeout-sec 45 \
  --max-retries 1 \
  --plan-only

ros2 topic echo /control_task_events
```

Task Manager uses the same detection stabilization and grasp fallback knobs as
`/pick_detected_object`: `min_detection_hits`, `detection_settle_time`,
`enable_grasp_fallback`, `fallback_grasp_modes`,
`fallback_to_sampled_grasps`, `max_grasp_attempts`, and the active perception
options above.

Task Manager currently wraps the existing perception and motion services:
Vision Manager publishes `/recognized_objects`, Target Selector chooses the
best matching detection, Motion Planner calls `/pick_place_to_pose`, Robot
Controller remains behind MoveIt/Arduino services, and Safety Monitor listens
to diagnostics for hardware errors.

To verify that the high-level control PC path works without the camera, MoveIt,
or motors, run the mock end-to-end smoke test:

```bash
ros2 launch parametric_arm_control control_task_e2e_smoke.launch.py
```

It starts Task Manager plus mock Vision Manager, Motion Planner, Robot
Controller, and Safety Monitor endpoints. A successful run proves that
`/control_task` can receive a task, select a detected object, call the
pick/place service, save a snapshot, publish events, and return a final result.

Safety abort behavior can be checked the same way:

```bash
ros2 launch parametric_arm_control control_task_e2e_smoke.launch.py \
  test_mode:=safety_abort
```

For Spring/AI Agent integration over gRPC, share this proto file with the server
project:

```bash
~/robot_ws/src/parametric_arm_control/proto/control_task.proto
```

Start the ROS task stack, then start the gRPC adapter:

```bash
ros2 launch parametric_arm_control task_manager.launch.py
ros2 launch parametric_arm_control grpc_task_server.launch.py port:=50051
```

You can test the gRPC adapter from the control PC before Spring is connected:

```bash
ros2 run parametric_arm_control grpc_task_client health

ros2 run parametric_arm_control grpc_task_client submit \
  --request-id grpc-demo-001 \
  --session-id patient-room-demo \
  --task-type PICK_AND_DELIVER \
  --target-item bottle \
  --delivery-zone patient_hand_zone \
  --timeout-sec 45 \
  --max-retries 1 \
  --plan-only

ros2 run parametric_arm_control grpc_task_client stream \
  --session-id patient-room-demo \
  --duration 20
```

For the normal Spring-style flow, use `submit-watch` during development. It
opens `StreamTaskEvents`, submits one task, prints each event, then prints the
final response:

```bash
ros2 run parametric_arm_control grpc_task_client submit-watch \
  --request-id grpc-demo-001 \
  --session-id patient-room-demo \
  --task-type PICK_AND_DELIVER \
  --target-item cup \
  --delivery-zone patient_hand_zone \
  --timeout-sec 45 \
  --max-retries 1 \
  --plan-only
```

The hardware-free gRPC E2E smoke test starts Task Manager, the gRPC adapter,
mock vision inputs, mock motion services, and verifies both `SubmitTask` and
`StreamTaskEvents`:

```bash
ros2 launch parametric_arm_control grpc_control_task_e2e_smoke.launch.py \
  test_mode:=success

ros2 launch parametric_arm_control grpc_control_task_e2e_smoke.launch.py \
  test_mode:=target_not_found

ros2 launch parametric_arm_control grpc_control_task_e2e_smoke.launch.py \
  test_mode:=detection_timeout

ros2 launch parametric_arm_control grpc_control_task_e2e_smoke.launch.py \
  test_mode:=motion_failed

ros2 launch parametric_arm_control grpc_control_task_e2e_smoke.launch.py \
  test_mode:=safety_abort
```

Failure smoke modes verify both `SubmitTask` and `StreamTaskEvents`:
`TARGET_NOT_FOUND`, `DETECTION_TIMEOUT`, `MOTION_FAILED`, and `SAFETY_ABORT`.

The gRPC service is `parametric_arm.control.v1.ControlTaskService`:

- `SubmitTask(ControlTaskRequest) -> ControlTaskResponse`
- `StreamTaskEvents(TaskEventFilter) -> stream ControlTaskEvent`
- `Health(HealthRequest) -> HealthResponse`

The Spring/Control PC contract is documented in:

```bash
~/robot_ws/src/parametric_arm_control/docs/spring_control_pc_grpc.md
```

The gRPC adapter requires `grpcio` on the control PC:

```bash
sudo apt install python3-grpcio
```

The Task Manager also writes JSONL logs for demos and debugging:

```bash
tail -f ~/robot_ws/task_logs/control_task_events.jsonl
tail -f ~/robot_ws/task_logs/control_task_results.jsonl
ls ~/robot_ws/task_logs/snapshots
```

When `/recognized_objects/annotated_image` is available, Task Manager saves the
latest annotated YOLO frame at task completion or failure and returns its path as
`snapshot_path` in `/control_task`. The same path is written to
`control_task_results.jsonl`.

Planning-only gRPC responses and events also include grasp/debug metadata:
`selected_grasp_type`, `selected_grasp_quality`, `selected_grasp_source`, and
`plan_mode`. This lets Spring or the AI Agent explain which candidate was used
without parsing ROS logs.

Safety aborts are latched from `/dynamixel_diagnostics` and status strings such
as `/link_z_guard_status`. When a status contains an abort keyword like
`violation`, `collision`, `emergency`, or `limit`, Task Manager publishes a
`SAFETY_STOP` event and requests `/stop_motion`.

For camera-only tests before the camera-to-arm TF is calibrated, keep the YOLO
output in the camera optical frame:

```bash
ros2 launch parametric_arm_control vision_pick_pipeline.launch.py \
  use_realsense:=true \
  target_frame:=camera_color_optical_frame \
  detection_mode:=detect \
  target_labels:=tv confidence_threshold:=0.25 \
  use_image_viewer:=true use_tf_monitor:=true
```

For the full arm stack, including MoveIt, RealSense, YOLO, the MTC service, and
the annotated image viewer, use:

```bash
ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  target_frame:=base_link \
  model_path:=/home/ascroid/robot_ws/models/yolo11n-seg.pt \
  detection_mode:=segment \
  target_labels:=bottle,cup \
  use_image_viewer:=true
```

For a camera-only TV sanity check with the same full launch:

```bash
ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  target_frame:=camera_color_optical_frame \
  target_labels:=tv \
  confidence_threshold:=0.25 \
  use_rviz:=false use_image_viewer:=true
```

The bridge moves to the requested view pose, waits for a fresh detection, picks
the highest-scoring matching label, then calls `/pick_place_to_pose`. If the
label is not present, it returns `object_found: false` so the agent can report
that the requested object is not visible.

`yolo_depth_detector.launch.py` uses the YOLO virtual environment by default at
`~/robot_ws/.venv_yolo/bin/python`, so it can import `torch` and `ultralytics`
without installing those into the system ROS Python.

For arm pick/place, switch `target_frame` back to `base_link` only after the TF
chain from `base_link` to `camera_color_optical_frame` is correct. Use the
monitor directly if you want to check only that transform:

```bash
ros2 launch parametric_arm_control recognized_object_tf_monitor.launch.py \
  target_frame:=base_link
```

Obstacle handling path:

- MoveIt planning reads the D435 point cloud through `sensors_3d.yaml` at
  `/d435if/planning_points`.
- `vision_arm_demo.launch.py` starts `planning_scene_pointcloud_filter`, which
  republishes `/d435if/planning_points` from the raw camera cloud and removes
  recognized target-object neighborhoods. This prevents the cup/bottle being
  picked from also appearing as a separate Octomap obstacle.
- That enables planning-time obstacle avoidance once the point cloud can
  transform into `base_link`, while keeping grasp entry space around the target
  object clear.
- The MoveIt demo also publishes two fixed collision objects by default:
  `work_surface` for the tabletop and `floor_guard` as a wide lower guard plane.
  The guard plane prevents large test motions from planning through the floor
  outside the tabletop footprint.
- The Fusion hardware URDF uses real STL visual/collision geometry for the arm
  and gripper. `gripper_tcp_link` remains the tool frame, with
  `gripper_mount_link` used as the fixed wrist-side gripper reference.
- `vision_arm_demo.launch.py` also starts a lightweight obstacle monitor by
  default. It monitors the same filtered planning cloud and publishes
  `/obstacle_status`, `/nearest_obstacle_pose`, and `/obstacle_markers` so you
  can verify the point cloud ROI in logs and RViz.
  The default obstacle ROI is intentionally cropped for this prototype arm:
  roughly 0.65 m horizontal radius and 0.75 m 3D radius from `base_link`.
  Points outside the reachable workspace are ignored before voxel markers are
  published. Because the cropped region is small, live RViz obstacle markers use
  0.025 m voxels by default.
- It also starts static obstacle snapshot services by default. Use this when
  the workspace is visible once and you want fixed obstacles to remain in the
  MoveIt planning scene even if they later leave the camera view.
- Servo can be launched with `use_servo:=true`, but keep it as an experimental
  layer until the point cloud TF and camera mount are calibrated.
- Hybrid Planning can be launched with `use_hybrid_planning:=true`. Start with
  plan-only or dummy hardware tests; keep conservative collision margins until
  the real camera mount and link meshes are modeled.

To inspect only the obstacle monitor with the camera running:

```bash
ros2 launch parametric_arm_control obstacle_monitor.launch.py \
  target_frame:=base_link \
  point_cloud_topic:=/camera/camera/depth/color/points
```

For camera-only tests without the arm TF chain:

```bash
ros2 launch parametric_arm_control vision_pick_pipeline.launch.py \
  use_realsense:=true \
  target_frame:=camera_color_optical_frame \
  use_pipeline_obstacle_monitor:=true \
  obstacle_target_frame:=camera_color_optical_frame \
  obstacle_roi_x_min:=-1.0 obstacle_roi_x_max:=1.0 \
  obstacle_roi_y_min:=-1.0 obstacle_roi_y_max:=1.0 \
  obstacle_roi_z_min:=0.05 obstacle_roi_z_max:=3.0 \
  obstacle_max_xy_radius:=0.65 obstacle_max_3d_radius:=0.75
```

If you want to inspect MoveIt's filtered cloud instead of the raw RealSense
cloud, run the full arm stack and switch:

```bash
ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  obstacle_point_cloud_topic:=/d435if/filtered_points
```

To capture fixed obstacles into the planning scene, first aim the camera so the
workspace and fixed obstacles are visible, then call:

```bash
ros2 service call /snapshot_static_obstacles std_srvs/srv/Trigger {}
```

To remove that snapshot:

```bash
ros2 service call /clear_static_obstacles std_srvs/srv/Trigger {}
```

The snapshot is a runtime MoveIt collision object, not a permanent map file. It
stays in the active planning scene until removed or until the MoveIt stack is
restarted. Later, this can be extended to save/load a YAML map if you want a
repeatable room/table setup.

Hybrid Planning smoke test:

```bash
ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  target_labels:=bottle,cup \
  use_hybrid_planning:=true \
  use_obstacle_monitor:=true \
  use_static_obstacle_snapshot:=true
```

If a demo path appears to dip too low, keep the guard plane enabled and tune its
height instead of removing it:

```bash
ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  workspace_floor_enabled:=true \
  workspace_floor_z:=-0.201
```

With the default `workspace_floor_thickness:=0.040` from the MoveIt demo launch,
that puts the top of the guard plane at `z=-0.181` in `base_link`, below the
imported Fusion CAD at neutral poses. Re-enable `use_workspace_table` only after
the real table height is measured.

For the first Hybrid bringup, use the simpler planner logic:

```bash
ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  use_hybrid_planning:=true \
  use_realsense_camera:=false \
  use_perception:=false \
  use_mtc:=false \
  use_obstacle_monitor:=false \
  use_static_obstacle_snapshot:=false \
  use_rviz:=false \
  hybrid_planner_logic:=moveit_hybrid_planning/SinglePlanExecution
```

After that works, switch back to the default
`moveit_hybrid_planning/ReplanInvalidatedTrajectory`. The Hybrid local planner
publishes `trajectory_msgs/JointTrajectory` commands to
`/arm_controller/joint_trajectory` and uses the MoveIt planning scene plus
`/collision_object` updates for collision checks.

Send a simple named-pose Hybrid request:

```bash
ros2 run parametric_arm_control hybrid_named_pose_client ready
ros2 run parametric_arm_control hybrid_named_pose_client folded
ros2 run parametric_arm_control hybrid_named_pose_client sweep_left
ros2 run parametric_arm_control hybrid_named_pose_client sweep_right
```

These requests use only the 7 arm joints and intentionally ignore the gripper
joint from `named_poses.yaml`.

For camera-free collision tests, add or remove a manual box:

```bash
ros2 run parametric_arm_control collision_box_client \
  --id manual_obstacle_box \
  --x 0.32 --y 0.12 --z 0.12 \
  --size-x 0.08 --size-y 0.08 --size-z 0.24

ros2 run parametric_arm_control collision_box_client \
  --id manual_obstacle_box --remove
```

The collision box client also publishes a red RViz marker on
`/collision_object_marker`, so the obstacle is visible even when MoveIt's scene
color makes collision objects hard to distinguish.

For a dynamic Hybrid Planning test, launch the visible Hybrid demo and run:

```bash
ros2 run parametric_arm_control hybrid_obstacle_demo sweep_right \
  --start-pose sweep_left \
  --max-velocity-scaling 0.04 \
  --max-acceleration-scaling 0.04
```

This first moves to `sweep_left`, adds the obstacle to the planning scene, waits
briefly for the scene update, then moves through `sweep_center_high` before the
large `sweep_right` request. The demo also applies conservative path
constraints by default: joint ranges plus Cartesian keep-out constraints that
keep `gripper_tcp_link` and `gripper_mount_link` inside an above-table
workspace box. Adding the obstacle before the target
request is the stable default: the robot should plan around it, or fail before
executing if no valid path exists.

The older real-time injection behavior is still available, but it is
experimental:

```bash
ros2 run parametric_arm_control hybrid_obstacle_demo sweep_right \
  --start-pose sweep_left \
  --inject-mode during_motion \
  --inject-delay 0.35 \
  --max-velocity-scaling 0.02 \
  --max-acceleration-scaling 0.02
```

With `during_motion`, if the box intersects the robot's current state or appears
too late for the local planner to stop, Hybrid Planning can abort with a generic
MoveIt failure code after the robot has already followed part of the old
trajectory.

The default injected box is conservative after the stricter `floor_guard` and
prototype joint collision geometry were enabled. For a more aggressive
intersection test, move the obstacle closer to the sweep path, for example by
overriding `--x`, `--y`, and `--size-*`. If the box intersects the current robot
state at injection time, Hybrid Planning can abort before it has a valid replan
start state.

To stress-test Hybrid Planning with a different obstacle position on every
attempt, run multiple randomized trials:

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

Each trial moves back to `sweep_left`, samples a new obstacle pose, adds the
obstacle before planning, then sends `sweep_center_high` followed by the
`sweep_right` request. The CLI prints the sampled obstacle pose and result for
every trial, followed by a success/failure summary. Add `--random-size` to
sample obstacle dimensions from the `--size-*-min/max` ranges too.

The table-safety joint path constraints are enabled by default. Disable them
only when deliberately testing low or under-table motions:

```bash
ros2 run parametric_arm_control hybrid_obstacle_demo sweep_right \
  --no-use-safety-constraints
```

If you still see the gripper dip too close to the table, raise the Cartesian
minimum height. This is stricter and may increase legitimate planning failures:

```bash
ros2 run parametric_arm_control hybrid_obstacle_demo sweep_right \
  --safe-cartesian-z-min 0.080
```

The full `vision_arm_demo.launch.py` also starts a runtime link-height guard by
default. It watches the gripper/TCP link frames in `base_link`; if any watched
frame drops below `link_z_guard_min_z`, it publishes a hold trajectory and calls
`/stop_motion` when available. Use this while table-penetration debugging is
still active:

```bash
ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  use_hybrid_planning:=true \
  use_link_z_guard:=true \
  link_z_guard_min_z:=0.030
```

If the guard is too sensitive for a valid tabletop pick, lower it to `0.015`.
If the simulated gripper still visibly crosses the table, raise it to `0.050`
and inspect which link is reported by the `link_z_guard` warning.

For cup-like transport tests, add an upright orientation path constraint after
the arm reaches the start pose:

```bash
ros2 run parametric_arm_control hybrid_obstacle_demo sweep_right \
  --start-pose sweep_left \
  --via-pose sweep_center_high \
  --carry-upright \
  --upright-link gripper_tcp_link \
  --upright-x-tolerance 0.12 \
  --upright-y-tolerance 0.12 \
  --upright-z-tolerance 3.14159
```

This captures the current `gripper_tcp_link` orientation in `base_link` after
the start move and keeps it during the via/target moves. The loose z tolerance
allows yaw changes while keeping roll/pitch small enough for upright carry
tests.

Before the YOLO node exists, publish a fake detection for integration testing:

```bash
ros2 run parametric_arm_control mock_detected_object_publisher --ros-args \
  -p label:=bottle -p x:=0.30 -p y:=0.16 -p z:=-0.001
```

## Services

`/go_to_named_pose`

```yaml
type: parametric_arm_interfaces/srv/GoToNamedPose
request:
  name: ready
  duration: 5.0
  wait: true
response:
  success: bool
  message: string
  joint_names: string[]
  positions: float64[]
```

`/go_to_joint_target`

```yaml
type: parametric_arm_interfaces/srv/GoToJointTarget
request:
  joint_names: [shoulder_pitch_joint, elbow_pitch_joint]
  positions: [-0.4, 1.0]
  duration: 5.0
  wait: true
response:
  success: bool
  message: string
  joint_names: string[]
  positions: float64[]
```

If only a subset of joints is sent, the command server fills the other joints from the latest `/joint_states`.

`/go_to_pose`

```yaml
type: parametric_arm_interfaces/srv/GoToPose
request:
  target:
    header:
      frame_id: base_link
    pose:
      position: {x: 0.32, y: 0.0, z: 0.18}
      orientation: {x: 0.0, y: 0.0, z: 0.0, w: 1.0}
  pose_link: ""
  position_tolerance: 0.01
  orientation_tolerance: 0.10
  plan_only: true
  wait: true
response:
  success: bool
  message: string
  joint_names: string[]
  positions: float64[]
```

When `pose_link` is empty, the command server uses `gripper_tcp_link`.

`/pick_place_to_pose`

```yaml
type: parametric_arm_interfaces/srv/PickPlaceToPose
request:
  place_position: {x: 0.32, y: 0.30, z: -0.001}
  place_z_is_surface: true
  override_object_position: true
  object_position: {x: 0.30, y: 0.16, z: -0.001}
  object_z_is_surface: true
  execute: true
  execute_delay: 0.0
  publish_solution: false
  grasp_mode: top_down
  override_grasp_pose: false
  grasp_pose:
    header: {frame_id: base_link}
    pose:
      position: {x: 0.30, y: 0.16, z: 0.09}
      orientation: {w: 1.0}
  pre_grasp_pose:
    header: {frame_id: base_link}
    pose:
      position: {x: 0.20, y: 0.16, z: 0.09}
      orientation: {w: 1.0}
  angle_delta: 6.283185
  max_solutions: 1
response:
  success: bool
  message: string
```

Start the MTC node with `service_mode:=true` before calling this service. The
`object_position` fields are intended to be filled by perception later; omit
them in the CLI to use the configured sample object position.

`/pick_detected_object`

```yaml
type: parametric_arm_interfaces/srv/PickDetectedObject
request:
  label: bottle
  place_position: {x: 0.32, y: 0.30, z: -0.001}
  place_z_is_surface: true
  object_z_is_surface: true
  execute: true
  execute_delay: 0.0
  publish_solution: false
  view_pose_name: ready
  view_pose_duration: 5.0
  detection_timeout: 3.0
  min_score: 0.40
  grasp_mode: top_down
  angle_delta: 6.283185
  max_solutions: 1
response:
  success: bool
  object_found: bool
  message: string
  detected_label: string
  score: float32
  object_position: geometry_msgs/Point
```

This service expects `/recognized_objects` to contain object poses in the same
planning frame used by MTC, normally `base_link`.

`/get_joint_angles`

```yaml
type: parametric_arm_interfaces/srv/GetJointAngles
request:
  joint_names: []
response:
  success: bool
  message: string
  joint_names: string[]
  positions: float64[]
```

An empty `joint_names` request returns all configured arm joints.

`/stop_motion`

```yaml
type: std_srvs/srv/Trigger
request: {}
response:
  success: bool
  message: string
```

## Stable Names

Joints:

```text
base_yaw_joint
shoulder_pitch_joint
upper_arm_roll_joint
elbow_pitch_joint
forearm_roll_joint
wrist_pitch_joint
wrist_yaw_joint
tool_roll_joint
gripper_finger_joint
```

Named poses:

```text
ready
straight_reach
folded
sweep_left
sweep_center_high
sweep_right
open
pregrasp
closed
```

Planning frame:

```text
base_link
```

Tool center link:

```text
gripper_tcp_link
```

## Perception Topics

RealSense point cloud:

```text
/camera/camera/depth/color/points
```

Simple tabletop object estimate:

```text
/detected_object_pose
/detected_object_status
/detected_object_marker
```

YOLO/depth object estimate:

```text
/recognized_objects
/recognized_object_markers
/recognized_objects/annotated_image
```

MoveIt-filtered cloud:

```text
/d435if/filtered_points
```

Camera TF chain:

```text
base_link -> ... -> d435if_camera_link -> camera_link -> camera_depth_optical_frame
```
