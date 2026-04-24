# Parametric Arm MTC

MoveIt Task Constructor prototype for the parametric arm.

Run plan-only with the dummy hardware stack:

```bash
ros2 launch parametric_arm_mtc pick_place.launch.py use_rviz:=false execute:=false max_solutions:=1
```

Useful launch arguments:

- `execute:=false` keeps the task plan-only.
- `execute_delay:=3.0` waits three seconds after planning before execution
  starts, which is useful for recording.
- `publish_solution:=false` keeps the MTC solution preview animation out of
  RViz. Set it to `true` when you want to inspect the planned solution.
- `service_mode:=true` keeps the MTC node alive for repeated
  `/pick_place_to_pose` requests instead of running one pick/place and exiting.
- `max_solutions:=1` is best for quick smoke tests.
- `grasp_mode:=top_down` is the default tabletop grasp. Use
  `grasp_mode:=front` to try a simple horizontal grasp, or `grasp_mode:=custom`
  to use `grasp_frame_transform` from `config/pick_place.yaml` directly.
- `angle_delta:=6.283185` keeps one grasp yaw candidate. Use `angle_delta:=1.5708`
  for four candidates, or `angle_delta:=0.785398` for eight candidates.
- `use_realsense_camera:=true` forwards RealSense startup to the MoveIt demo launch.
- `use_workspace_table:=true` forwards the temporary tabletop collision object
  to the MoveIt demo launch. This is off by default for quick MTC smoke tests,
  and the MTC launch uses `workspace_table_z:=-0.300` as a low demo guard plane.
  The default XY table center is `workspace_table_x:=0.300
  workspace_table_y:=0.250`, which puts the base near a table corner but not
  exactly on the edge. For the current table-top estimate, use
  `workspace_table_z:=-0.021`.
- `upper_arm_length` and `forearm_to_ee_length` are forwarded to the parametric URDF.
- `initial_*` arguments are forwarded to the parametric URDF so the dummy
  hardware can start in a safer `ready` posture instead of the straight zero pose.

Tune placeholder grasp settings in `config/pick_place.yaml`. The default
`grasp_mode` uses a top-down grasp; a simple front grasp candidate is also
configured there for later tuning. Perception can now override the sampled MTC
grasp with `PickPlaceToPose.override_grasp_pose=true` and a candidate
`grasp_pose`; MTC then computes the gripper/object transform from that pose and
uses the same relationship for place planning.

Current limitations:

- The task uses a simple cylinder and sampled top-down grasps, not object detection.
- The workspace table is disabled by default for this MTC task so quick smoke
  tests stay lightweight; enable it with `use_workspace_table:=true` when
  checking tabletop planning.
- The gripper and camera collision settings are prototype values and should be regenerated/reviewed after real CAD import.

Repeated pick/place service:

```bash
ros2 launch parametric_arm_mtc pick_place.launch.py \
  use_rviz:=true execute:=false service_mode:=true \
  use_workspace_table:=true workspace_table_z:=-0.021
```

Then request a place target. `--z` is interpreted as the support surface height
by default; add `--place-z-is-center` if you want to send the object center
height directly.

```bash
ros2 run parametric_arm_control arm_agent_client pick-place \
  --x 0.32 --y 0.30 --z -0.001
```

To use a detected object position from perception, provide all object
coordinates too:

```bash
ros2 run parametric_arm_control arm_agent_client pick-place \
  --object-x 0.30 --object-y 0.16 --object-z -0.001 \
  --x 0.32 --y 0.30 --z -0.001
```

For the normal vision flow, `Task Manager` and `/pick_detected_object` fill the
exact grasp pose automatically from `/grasp_candidates` when
`use_exact_grasp_pose:=true`.
