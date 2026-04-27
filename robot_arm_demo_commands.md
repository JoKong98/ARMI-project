# Robot Arm Demo Commands

발표용 GIF/영상 녹화를 위해 자주 쓰는 실행 명령어 모음.

작업공간:

```bash
cd ~/robot_ws
source /opt/ros/jazzy/setup.bash
source ~/robot_ws/install/setup.bash
```

변경 후 빌드:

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

## 1. MoveIt 2 + RViz 기본 시뮬레이션

카메라/YOLO 없이 로봇팔, 테이블, floor guard, command server, RViz만 켠다.

```bash
ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  use_hybrid_planning:=false \
  use_realsense_camera:=false \
  use_perception:=false \
  use_mtc:=false \
  use_obstacle_monitor:=false \
  use_static_obstacle_snapshot:=false \
  use_rviz:=true \
  use_image_viewer:=false
```

기본 named pose 이동:

```bash
ros2 run parametric_arm_control arm_agent_client named ready --duration 5.0
ros2 run parametric_arm_control arm_agent_client named sweep_left --duration 5.0
ros2 run parametric_arm_control arm_agent_client named sweep_center_high --duration 5.0
ros2 run parametric_arm_control arm_agent_client named sweep_right --duration 5.0
```

현재 joint state 확인:

```bash
ros2 run parametric_arm_control arm_agent_client state
```

정지 요청:

```bash
ros2 run parametric_arm_control arm_agent_client stop
```

## 2. 로봇팔 Pick and Place GUI 데모

MTC pick/place service mode와 RViz를 켠다.

```bash
ros2 launch parametric_arm_mtc pick_place.launch.py \
  use_rviz:=true \
  service_mode:=true \
  execute:=true \
  publish_solution:=false \
  use_workspace_table:=false \
  workspace_floor_z:=-0.201
```

다른 터미널에서 GUI 실행:

```bash
source /opt/ros/jazzy/setup.bash
source ~/robot_ws/install/setup.bash
ros2 run parametric_arm_control pick_place_gui
```

GUI에서 물체/목표 위치를 조절하고 실행한다. 발표 녹화 시 RViz와 GUI를 같이 보이게 배치하면 좋다.

## 3. CLI Pick and Place

GUI 없이 목표 좌표로 pick/place 요청.

```bash
ros2 run parametric_arm_control arm_agent_client pick-place \
  --x 0.32 \
  --y 0.30 \
  --z -0.001
```

계획만 확인:

```bash
ros2 run parametric_arm_control arm_agent_client pick-place \
  --x 0.32 \
  --y 0.30 \
  --z -0.001 \
  --plan-only
```

## 4. RealSense + YOLO 객체 인식 확인

카메라만 켜서 TV 같은 물체 인식 확인. 카메라가 로봇팔 TF와 아직 정확히 보정되지 않았을 때는 `target_frame:=camera_color_optical_frame`을 사용한다.

```bash
ros2 launch parametric_arm_control vision_pick_pipeline.launch.py \
  use_realsense:=true \
  target_frame:=camera_color_optical_frame \
  target_labels:=tv \
  confidence_threshold:=0.25 \
  use_image_viewer:=true \
  use_tf_monitor:=true
```

컵/병 인식 확인:

```bash
ros2 launch parametric_arm_control vision_pick_pipeline.launch.py \
  use_realsense:=true \
  target_frame:=camera_color_optical_frame \
  target_labels:=bottle,cup \
  confidence_threshold:=0.30 \
  use_image_viewer:=true \
  use_tf_monitor:=true
```

YOLO/depth detector만 단독 실행:

```bash
ros2 launch parametric_arm_control yolo_depth_detector.launch.py \
  model_path:=/home/ascroid/robot_ws/models/yolo11n-seg.pt \
  detection_mode:=segment \
  target_labels:=bottle,cup \
  device:=cuda:0 \
  confidence_threshold:=0.30
```

Detect 모델로 bbox-only 비교 테스트:

```bash
ros2 launch parametric_arm_control yolo_depth_detector.launch.py \
  model_path:=/home/ascroid/robot_ws/models/yolo11n.pt \
  detection_mode:=detect \
  target_labels:=bottle,cup \
  device:=cuda:0 \
  confidence_threshold:=0.30
```

참고:

- `detection_mode:=segment`: mask 내부 depth만 사용해서 물체 3D 중심을 계산한다.
- `detection_mode:=detect`: bbox 중앙 영역 depth를 사용한다.
- `detection_mode:=auto`: segment 모델이면 mask를 쓰고, detect 모델이면 bbox로 자동 fallback한다.
- `/grasp_candidates`: segment/depth 기반 rule-based grasp 후보를 publish한다.
- `/grasp_candidate_markers`: RViz에서 grasp 후보 화살표를 볼 수 있는 marker 토픽이다.
- Task Manager와 `/pick_detected_object`는 후보를 읽어서 MTC `grasp_mode`를 자동 선택한다.
- 현재 매핑: `top_down -> top_down`, `front/side -> front`.

인식 결과 토픽 확인:

```bash
ros2 topic echo /recognized_objects
ros2 topic echo /grasp_candidates
```

검출 pose 확인:

```bash
ros2 topic echo /detected_object_pose
ros2 topic echo /detected_object_status
```

## 5. 전체 Arm + Vision 데모

MoveIt, RViz, RealSense, YOLO, detected-object pick bridge를 같이 켠다.

```bash
ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  target_frame:=base_link \
  model_path:=/home/ascroid/robot_ws/models/yolo11n-seg.pt \
  detection_mode:=segment \
  target_labels:=bottle,cup \
  confidence_threshold:=0.30 \
  use_hybrid_planning:=false \
  use_realsense_camera:=true \
  use_perception:=true \
  use_mtc:=true \
  use_planning_pointcloud_filter:=true \
  pointcloud_filter_exclusion_radius:=0.085 \
  pointcloud_filter_voxel_size:=0.015 \
  use_obstacle_monitor:=true \
  use_static_obstacle_snapshot:=true \
  use_grpc_task_server:=false \
  use_rviz:=true \
  use_image_viewer:=true
```

MoveIt Octomap은 raw camera cloud가 아니라 `/d435if/planning_points`를
사용한다. 이 planning cloud는 YOLO/segment가 인식한 컵/병 주변을 먼저
제외하므로, 집어야 할 물체 자체가 장애물 voxel로 중복 등록되는 문제를
줄인다. 장애물 voxel 표시는 기본적으로 `base_link` 기준 약 0.65m 수평 반경,
0.75m 3D 반경 안쪽만 사용한다. 팔 도달거리 밖의 점군은 RViz marker와
static obstacle snapshot에서 제외된다.

복셀이 너무 보수적으로 막으면 아래 값을 줄인다.

```bash
pointcloud_filter_exclusion_radius:=0.070 \
static_obstacle_voxel_size:=0.020 \
static_obstacle_box_padding:=0.001
```

YOLO/segment가 만든 grasp candidate는 기본적으로 Task Manager를 통해
`/pick_place_to_pose`의 exact grasp pose로 전달된다. 문제가 있으면
`use_exact_grasp_pose:=false`를 붙여 예전처럼 `front/top_down` 모드 매핑만
사용할 수 있다.

Spring/gRPC 요청까지 같이 확인하려면 위 명령에서
`use_grpc_task_server:=true grpc_port:=50051`을 추가한다. 이때
planning-only 요청은 아래처럼 보낼 수 있고, 응답에는 선택된 물체뿐 아니라
`selected_grasp_type`, `selected_grasp_quality`, `selected_grasp_source`,
`plan_mode`가 같이 포함된다.

```bash
ros2 run parametric_arm_control grpc_task_client submit-watch \
  --request-id real-vision-plan-001 \
  --session-id patient-room-demo \
  --task-type PICK_AND_DELIVER \
  --target-item bottle \
  --delivery-zone patient_hand_zone \
  --timeout-sec 45 \
  --max-retries 1 \
  --plan-only
```

주의: 실제 pick/place에 `target_frame:=base_link`를 쓰려면 카메라-로봇팔 TF가 맞아야 한다. 보정 전에는 카메라 인식 장면만 따로 녹화하는 편이 안전하다.

인식된 물체 pick 요청 예시:

```bash
ros2 run parametric_arm_control arm_agent_client pick-detected bottle \
  --x 0.32 \
  --y 0.30 \
  --z -0.001 \
  --plan-only
```

실행까지:

```bash
ros2 run parametric_arm_control arm_agent_client pick-detected bottle \
  --x 0.32 \
  --y 0.30 \
  --z -0.001
```

## 6. Hybrid Planning 기본 데모

카메라 없이 Hybrid Planning과 RViz만 켠다. 발표용으로 가장 안정적이다.

```bash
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

Hybrid named pose 이동:

```bash
ros2 run parametric_arm_control hybrid_named_pose_client ready
ros2 run parametric_arm_control hybrid_named_pose_client sweep_left
ros2 run parametric_arm_control hybrid_named_pose_client sweep_center_high
ros2 run parametric_arm_control hybrid_named_pose_client sweep_right
```

## 7. Hybrid Planning 랜덤 장애물 데모

장애물 위치를 매 trial마다 랜덤으로 바꾸고, `sweep_left -> sweep_center_high -> sweep_right`로 이동한다.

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

장애물 크기도 랜덤화:

```bash
ros2 run parametric_arm_control hybrid_obstacle_demo sweep_right \
  --start-pose sweep_left \
  --via-pose sweep_center_high \
  --trials 10 \
  --random-obstacle \
  --random-size \
  --random-seed 7 \
  --max-velocity-scaling 0.03 \
  --max-acceleration-scaling 0.03
```

바닥/테이블 충돌 관련 기본 보호:

- `work_surface`, `floor_guard`가 `/collision_object`로 계속 publish된다.
- `link_z_guard`가 기본으로 켜져 있고, TCP/그리퍼 링크가 너무 낮아지면 hold/stop을 요청한다.

guard 높이를 더 보수적으로:

```bash
ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  use_hybrid_planning:=true \
  use_realsense_camera:=false \
  use_perception:=false \
  use_mtc:=false \
  use_obstacle_monitor:=false \
  use_static_obstacle_snapshot:=false \
  use_rviz:=true \
  use_image_viewer:=false \
  link_z_guard_min_z:=0.050
```

## 8. 물컵 운반 Upright Constraint 데모

컵처럼 액체가 든 물체를 운반한다고 가정하고, start pose 이후의 이동에서 현재 `gripper_tcp_link` orientation을 유지한다.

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

더 엄격한 컵 자세 유지:

```bash
ros2 run parametric_arm_control hybrid_obstacle_demo sweep_right \
  --start-pose sweep_left \
  --via-pose sweep_center_high \
  --trials 5 \
  --random-obstacle \
  --random-seed 7 \
  --carry-upright \
  --upright-x-tolerance 0.08 \
  --upright-y-tolerance 0.08 \
  --upright-z-tolerance 3.14159 \
  --max-velocity-scaling 0.02 \
  --max-acceleration-scaling 0.02
```

발표 포인트:

- `--upright-x/y-tolerance`를 줄이면 컵 자세는 더 안정적이지만 infeasible이 늘 수 있다.
- `--upright-z-tolerance`는 크게 둬서 yaw 회전은 허용한다.
- 실제 물컵 운반에서는 velocity보다 acceleration 제한이 더 중요하다.

## 9. 수동 장애물 추가/제거

RViz에 빨간 박스로 보이는 collision object를 추가한다.

```bash
ros2 run parametric_arm_control collision_box_client \
  --id manual_obstacle_box \
  --x 0.34 \
  --y 0.12 \
  --z 0.14 \
  --size-x 0.10 \
  --size-y 0.10 \
  --size-z 0.24
```

제거:

```bash
ros2 run parametric_arm_control collision_box_client \
  --id manual_obstacle_box \
  --remove
```

## 10. 고정 장애물 스냅샷

D435if로 한 번 본 고정 장애물을 planning scene에 남겨두는 테스트.

```bash
ros2 service call /snapshot_static_obstacles std_srvs/srv/Trigger {}
```

스냅샷 제거:

```bash
ros2 service call /clear_static_obstacles std_srvs/srv/Trigger {}
```

## 11. Arduino + DYNAMIXEL 실제 모터 브릿지

Arduino에는 이미 다음 명령 구조가 올라가 있다고 가정한다.

```text
home
recover
status
angles,a1,a2,a3,a4,a5,a6,a7,a8,a9
```

업로드용 스케치 파일:

```bash
~/robot_ws/arduino/dynamixel_9axis_time_profile/dynamixel_9axis_time_profile.ino
```

현재 보드 기준:

- Arduino UNO R4 WiFi
- USB 명령/디버그 포트: `Serial`
- DYNAMIXEL UART: `Serial1`
- DYNAMIXEL direction pin: `2`
- DYNAMIXEL bus baud: `1000000`
- Arduino USB serial baud: `115200`
- 일반 이동 profile: `RUN_MOVE_TIME_MS = 1000`, `RUN_ACC_TIME_MS = 300`

`arduino-cli` 설치 후 보드/라이브러리 준비:

```bash
arduino-cli core update-index
arduino-cli core install arduino:renesas_uno
arduino-cli lib install Dynamixel2Arduino
```

UNO R4 WiFi 컴파일/업로드:

```bash
arduino-cli compile \
  --fqbn arduino:renesas_uno:unor4wifi \
  ~/robot_ws/arduino/dynamixel_9axis_time_profile

arduino-cli upload \
  -p /dev/ttyACM0 \
  --fqbn arduino:renesas_uno:unor4wifi \
  ~/robot_ws/arduino/dynamixel_9axis_time_profile
```

참고: UNO R4 Minima를 쓰는 경우 FQBN만 바꾼다.

```bash
arduino-cli compile \
  --fqbn arduino:renesas_uno:unor4minima \
  ~/robot_ws/arduino/dynamixel_9axis_time_profile

arduino-cli upload \
  -p /dev/ttyACM0 \
  --fqbn arduino:renesas_uno:unor4minima \
  ~/robot_ws/arduino/dynamixel_9axis_time_profile
```

MoveIt/RViz는 켜되, 기존 `ros2_control` 시뮬레이션 컨트롤러 대신 Arduino serial bridge가 `/arm_controller/follow_joint_trajectory`를 받도록 실행한다.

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

연결 전에 명령 문자열만 확인하는 dry run:

```bash
ros2 launch parametric_arm_control vision_arm_demo.launch.py \
  use_ros2_control:=false \
  use_arduino_bridge:=true \
  arduino_dry_run:=true \
  use_hybrid_planning:=false \
  use_realsense_camera:=false \
  use_perception:=false \
  use_mtc:=false \
  use_obstacle_monitor:=false \
  use_static_obstacle_snapshot:=false \
  use_rviz:=true \
  use_image_viewer:=false
```

Arduino에 직접 home/recover/status 명령 보내기:

```bash
ros2 service call /arduino_home std_srvs/srv/Trigger {}
ros2 service call /arduino_recover std_srvs/srv/Trigger {}
ros2 service call /arduino_status std_srvs/srv/Trigger {}
ros2 service call /arduino_stream_on std_srvs/srv/Trigger {}
ros2 service call /arduino_stream_off std_srvs/srv/Trigger {}
```

브리지 상태/디버그 확인:

```bash
ros2 topic echo /joint_states
ros2 topic echo /dynamixel_state_raw
ros2 topic echo /dynamixel_diagnostics
```

현재 ROS2 Arduino 브리지 요약:

- Arduino가 `stream_on` 이후 `state,t_ms,pos1_deg,vel1_deg_s,err1,...` 를 보낸다.
- ROS2 브리지는 `state,...` 를 받아 `/joint_states` 로 publish한다.
- position: degree -> radian
- velocity: degree/s -> rad/s
- error: `/dynamixel_diagnostics` 로 publish한다.
- MoveIt trajectory는 브리지가 샘플링해서 `angles,a1,...,a9` 로 전송한다.

## 11-1. 모터 단독 테스트

아직 링크/프레임이 조립되지 않은 상태에서는 MoveIt보다 Arduino serial monitor로 모터 자체를 먼저 확인하는 편이 안전하다.

중요:

- `ros2 launch ... use_arduino_bridge:=true` 를 켜 둔 상태에서는 `/dev/ttyACM0`를 브릿지가 점유하므로 serial monitor를 동시에 열 수 없다.
- 모터 단독 테스트 때는 ROS 브릿지, RViz, Arduino IDE Serial Monitor 중 하나만 포트를 잡도록 한다.

UNO R4 WiFi serial monitor 열기:

```bash
/home/ascroid/.local/bin/arduino-cli monitor -p /dev/ttyACM0 -c baudrate=115200
```

또는:

```bash
python3 -m serial.tools.miniterm /dev/ttyACM0 115200
```

권장 테스트 순서:

1. 보드 reset 또는 USB 재연결
2. 홈 이동이 실제로 되는지 확인
3. `status`
4. 작은 각도 명령부터 확인
5. 다시 `status`

예시 명령:

```text
status
angles,10,0,10,10,10,10,10,0,0
status
angles,-10,0,-10,-10,-10,-10,-10,0,0
status
angles,0,0,0,0,0,0,0,0,0
status
```

주의:

- 현재 `ID 2` 모터가 아직 없으면 `ID 2: not found` 는 정상이다.
- 링크가 아직 연결되지 않았으면 MoveIt 자세와 실제 모터 회전이 일치하지 않아도 정상이다.
- 이 단계의 목표는 “각 ID가 명령을 받고 실제로 회전하는지, 방향이 맞는지, 0도 기준이 대충 맞는지” 확인하는 것이다.

하드웨어 테스트 시작 기준:

```text
처음 자세는 모든 축 0도 기준으로 맞춘다.
Arduino sketch는 USB serial open 후 모든 ID를 0도로 홈 이동한다.
ROS Arduino bridge도 초기 /joint_states를 0으로 publish한다.
```

처음 구동 후에는 `ready` 같은 큰 자세로 바로 가지 말고, 0도 기준에서 작은 각도 명령부터 확인한다.

MoveIt 명령으로 실제 모터 이동 테스트:

```bash
ros2 run parametric_arm_control arm_agent_client named ready --duration 5.0
ros2 run parametric_arm_control arm_agent_client named sweep_center_high --duration 5.0
```

주의:

- Arduino sketch는 USB debug serial을 `115200`으로 읽고, DYNAMIXEL bus는 sketch 내부에서 `1000000`으로 연다.
- USB serial open 시 Arduino가 리셋되며 `setup()` 홈 이동이 다시 돌 수 있어서, 브릿지는 기본 10초 대기 후 명령을 보낸다.
- `use_ros2_control:=true`와 `use_arduino_bridge:=true`를 동시에 켜면 같은 controller action 이름이 겹칠 수 있다.
- 현재 gripper는 MoveIt에서 prismatic placeholder라서 Arduino 출력 8번은 기본 0도로 둔다. 실제 그리퍼 감속비가 정해지면 `arduino_bridge.yaml`의 `joint_position_scales_to_degrees` 8번째 값을 조정한다.

## 12. 제어 PC Task Manager / gRPC 데모

카메라, MoveIt, 모터 없이 상위 제어 흐름만 검증한다. 발표 자료에서는 “요청 수신 -> 객체 선택 -> 계획 호출 -> 결과 반환 -> snapshot 저장” 흐름을 보여주는 용도로 쓸 수 있다.

Mock 기반 end-to-end 성공 테스트:

```bash
ros2 launch parametric_arm_control control_task_e2e_smoke.launch.py
```

Safety Monitor 중단 테스트:

```bash
ros2 launch parametric_arm_control control_task_e2e_smoke.launch.py \
  test_mode:=safety_abort
```

실제 vision/pick stack을 켠 상태에서 Task Manager에 직접 요청:

```bash
ros2 run parametric_arm_control arm_agent_client task PICK_AND_DELIVER \
  --request-id demo-001 \
  --session-id patient-room-demo \
  --target-item bottle \
  --delivery-zone patient_hand_zone \
  --timeout-sec 45 \
  --max-retries 1 \
  --plan-only
```

Spring 서버 연동용 gRPC adapter 실행:

```bash
ros2 launch parametric_arm_control task_manager.launch.py
ros2 launch parametric_arm_control grpc_task_server.launch.py port:=50051
```

gRPC adapter 상태 확인:

```bash
ros2 run parametric_arm_control grpc_task_client health
```

gRPC로 작업 요청 보내기:

```bash
ros2 run parametric_arm_control grpc_task_client submit \
  --request-id grpc-demo-001 \
  --session-id patient-room-demo \
  --task-type PICK_AND_DELIVER \
  --target-item bottle \
  --delivery-zone patient_hand_zone \
  --timeout-sec 45 \
  --max-retries 1 \
  --plan-only
```

Spring 서버 호출 방식처럼 이벤트 스트림을 먼저 열고 요청까지 한 번에 확인:

```bash
ros2 run parametric_arm_control grpc_task_client submit-watch \
  --request-id grpc-demo-001 \
  --session-id patient-room-demo \
  --task-type PICK_AND_DELIVER \
  --target-item bottle \
  --delivery-zone patient_hand_zone \
  --timeout-sec 45 \
  --max-retries 1 \
  --plan-only
```

gRPC 이벤트 스트림 확인:

```bash
ros2 run parametric_arm_control grpc_task_client stream \
  --session-id patient-room-demo \
  --duration 20
```

하드웨어/카메라 없이 gRPC까지 포함해서 전체 요청 흐름 검증:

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

각 smoke test는 gRPC `SubmitTask` 응답뿐 아니라 `StreamTaskEvents` 이벤트까지
검증한다. 기대 오류 코드는 각각 `TARGET_NOT_FOUND`, `DETECTION_TIMEOUT`,
`MOTION_FAILED`, `SAFETY_ABORT`이다.

참고:

- gRPC adapter는 `python3-grpcio`가 필요하다.
- 설치 명령: `sudo apt install python3-grpcio`
- Spring 서버에는 `~/robot_ws/src/parametric_arm_control/proto/control_task.proto`를 공유하면 된다.
- Spring/제어 PC 상세 계약 문서: `~/robot_ws/src/parametric_arm_control/docs/spring_control_pc_grpc.md`
- Task Manager 결과 로그는 `~/robot_ws/task_logs` 또는 launch에서 지정한 log directory에 저장된다.

## 13. 유용한 확인 명령어

현재 planning scene object 확인:

```bash
ros2 service call /get_planning_scene moveit_msgs/srv/GetPlanningScene \
  "{components: {components: 152}}"
```

`floor_guard`, `work_surface`가 `/collision_object`로 나오는지 확인:

```bash
ros2 topic echo /collision_object
```

TF 확인:

```bash
ros2 run tf2_ros tf2_echo base_link gripper_tcp_link
ros2 run tf2_ros tf2_echo base_link camera_color_optical_frame
```

토픽 목록:

```bash
ros2 topic list
```

서비스 목록:

```bash
ros2 service list
```

노드 목록:

```bash
ros2 node list
```

## 14. Grasp 학습 데이터 로그

실물 로봇팔이 나오면 pick/place 시도마다 grasp 학습용 JSONL이 쌓인다.

```bash
tail -f ~/robot_ws/task_logs/grasp_dataset/grasp_attempts.jsonl
```

각 row의 `attemptId`를 확인한 뒤 실제 파지 결과를 라벨링한다.

```bash
ros2 run parametric_arm_control grasp_dataset_labeler \
  --attempt-id <attempt-id> \
  --label success \
  --notes "cup lifted without slip" \
  --operator ascroid
```

라벨은 별도 파일에 누적된다.

```bash
tail -f ~/robot_ws/task_logs/grasp_dataset/grasp_labels.jsonl
```

로그를 끄고 싶으면 launch에 아래 옵션을 추가한다.

```bash
grasp_dataset_log_enabled:=false
```

## 15. GIF/영상 녹화 팁

화면 녹화는 OBS Studio를 쓰는 것이 가장 안정적이다. 녹화 파일을 `mp4`로 만든 뒤 GIF로 변환한다.

예시:

```bash
ffmpeg -i demo.mp4 \
  -vf "fps=12,scale=960:-1:flags=lanczos" \
  -loop 0 \
  demo.gif
```

파일 크기를 줄이고 싶으면 폭을 줄인다.

```bash
ffmpeg -i demo.mp4 \
  -vf "fps=10,scale=720:-1:flags=lanczos" \
  -loop 0 \
  demo_small.gif
```

발표용 추천 녹화 순서:

1. RViz에서 Fusion 기반 8DOF + 그리퍼 구조 보여주기.
2. GUI pick/place로 물체 이동 보여주기.
3. YOLO image viewer에서 객체 인식 박스 보여주기.
4. Hybrid Planning 랜덤 장애물 회피 보여주기.
5. `--carry-upright`로 컵 자세 유지 constraint 설명하기.
6. Mock E2E 또는 gRPC task request로 제어 PC 요청 처리 흐름 보여주기.

## 16. 발표용 한 줄 설명

Fusion 기반 8DOF 구조:

```text
base_yaw -> shoulder_pitch -> upper_arm_roll -> elbow_pitch -> forearm_roll -> wrist_pitch -> wrist_yaw -> tool_roll
```

실기 구조 판단:

```text
Fusion CAD 기준 8DOF + gripper 구조를 MoveIt에서 먼저 검증하고, 더미/부착 축은 실기 조립 후 토크와 간섭을 확인한다.
```

물컵 운반 판단:

```text
MoveIt path orientation constraint로 gripper_tcp_link의 roll/pitch를 제한하고 yaw는 허용한다.
```

Hybrid Planning 판단:

```text
동적 장애물 대응에는 유용하지만, 불가능한 상황에서는 실패하는 것이 안전한 동작이다.
```
