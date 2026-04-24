# Grasp Dataset Logging

Last updated: 2026-04-24

## Purpose

This feature prepares the robot arm stack for future learned grasp scoring.
The real arm is not required yet. For now, every pick/place planning attempt can
be recorded as a structured JSONL sample. After the hardware is assembled, the
operator can label each attempt as `success`, `failure`, or `unknown`.

The intended training flow is:

1. Generate grasp candidates from YOLO segment/depth results.
2. Try one or more candidates through MoveIt/MTC.
3. Save each attempt with object pose, bbox, grasp pose, approach vector, and
   planner result.
4. After real hardware execution, append a human label using the attempt ID.
5. Train a later model that scores grasp candidates before execution.

## Implemented

- Added `GraspDatasetLogger`.
- Task Manager records `/control_task` grasp attempts.
- `/pick_detected_object` records direct pick attempts.
- Launch options were added to enable/disable logging and choose the dataset
  directory.
- Added `grasp_dataset_labeler` CLI for post-hoc hardware labels.
- Added documentation and demo command snippets.

## Files

- `parametric_arm_control/grasp_dataset_logger.py`
- `parametric_arm_control/task_manager.py`
- `parametric_arm_control/detected_object_pick_server.py`
- `parametric_arm_control/config/task_manager.yaml`
- `parametric_arm_control/launch/task_manager.launch.py`
- `parametric_arm_control/launch/detected_object_pick_server.launch.py`
- `parametric_arm_control/launch/vision_pick_pipeline.launch.py`
- `parametric_arm_control/launch/vision_arm_demo.launch.py`
- `parametric_arm_control/docs/agent_api.md`

## Default Output

Attempts:

```bash
~/robot_ws/task_logs/grasp_dataset/grasp_attempts.jsonl
```

Human labels:

```bash
~/robot_ws/task_logs/grasp_dataset/grasp_labels.jsonl
```

The logger is enabled by default:

```bash
grasp_dataset_log_enabled:=true
grasp_dataset_dir:=/home/ascroid/robot_ws/task_logs/grasp_dataset
```

Disable it when the demo should avoid writing runtime data:

```bash
grasp_dataset_log_enabled:=false
```

## Attempt Row

Each row in `grasp_attempts.jsonl` contains:

- `attemptId`
- `requestId`
- `sourceNode`
- `taskType`
- `targetItem`
- `deliveryPosition`
- `execute`
- `attemptIndex`
- `totalAttempts`
- `attemptDescription`
- `detectedObject`
  - label
  - score
  - pose
  - bbox
- `graspCandidate`
  - grasp type
  - quality
  - source
  - grasp pose
  - pre-grasp pose
  - approach vector
  - object size
- `plannerSuccess`
- `plannerMessage`
- `errorCode`
- `extra.activeView`
  - enabled
  - selectedView
  - selectedScore
  - per-view observations
- empty hardware label fields:
  - `labelStatus: unlabeled`
  - `humanLabel`
  - `hardwareSuccess`
  - `hardwareNotes`

Example inspection command:

```bash
tail -f ~/robot_ws/task_logs/grasp_dataset/grasp_attempts.jsonl
```

## Labeling

After real hardware trials, label an attempt by ID:

```bash
ros2 run parametric_arm_control grasp_dataset_labeler \
  --attempt-id <attempt-id> \
  --label success \
  --notes "cup lifted without slip" \
  --operator ascroid
```

Failure example:

```bash
ros2 run parametric_arm_control grasp_dataset_labeler \
  --attempt-id <attempt-id> \
  --label failure \
  --notes "cup slipped during lift" \
  --operator ascroid
```

Labels are appended to `grasp_labels.jsonl`; raw attempts are not modified.
Training code should join both files by `attemptId`.

## Hardware-Free Test

Run the normal vision demo with planning-only or simulated execution. The logger
records planner attempts even without a real arm:

```bash
cd ~/robot_ws
source install/setup.bash

ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  target_frame:=base_link \
  model_path:=/home/ascroid/robot_ws/models/yolo11n-seg.pt \
  detection_mode:=segment \
  target_labels:=cup,bottle \
  use_realsense_camera:=true \
  use_perception:=true \
  use_mtc:=true \
  use_obstacle_monitor:=false \
  use_static_obstacle_snapshot:=false \
  use_rviz:=true \
  use_image_viewer:=true
```

In another terminal:

```bash
source ~/robot_ws/install/setup.bash

ros2 run parametric_arm_control arm_agent_client pick-detected cup \
  --x 0.32 --y 0.30 --z -0.001 \
  --grasp-mode front \
  --min-score 0.30 \
  --detection-timeout 5.0 \
  --publish-solution
```

Then check:

```bash
tail -n 5 ~/robot_ws/task_logs/grasp_dataset/grasp_attempts.jsonl
```

## Verified Example

A hardware-free test produced one valid attempt row:

- object: `cup`
- grasp type: `front`
- grasp source: `segment_mask`
- planner result: success
- label state: `unlabeled`

This confirms that object metadata, grasp candidate metadata, and planner result
are being captured before hardware labeling exists.

## Next Work

Before hardware:

- Add a small dataset inspection script that summarizes counts by object label,
  grasp type, source, and planner result.
- Add optional RGB/depth crop saving if storage volume is acceptable.
- Add a train/validation export script that joins attempts and labels by
  `attemptId`.

After hardware:

- Label real attempts as `success` or `failure`.
- Add gripper state and motor diagnostics to the attempt row.
- Add final lift/transport outcome, not only planner result.
- Train a simple grasp scoring model before trying a full 6D grasp generator.
- Compare learned scoring against the current heuristic candidate ranking.

## Design Note

The first learned model should score existing grasp candidates rather than
generate grasps from scratch. This keeps the system conservative: YOLO/depth and
MoveIt still provide the candidate and feasibility structure, while the model
learns which candidate is more likely to work on the real gripper.
