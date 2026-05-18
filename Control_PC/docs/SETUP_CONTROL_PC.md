# Control_PC 재현 가이드

이 문서는 git에 올라간 파일만 기준으로 다른 PC에서 Control PC 워크스페이스를 다시 구성하기 위한 절차입니다.

현재 기준 환경:

- Ubuntu 24.04
- ROS 2 Jazzy
- perception 사용 시 RealSense D435/D435i
- `Arduino/main_code/main_code.ino`가 업로드된 Arduino
- Arduino 스케치와 MoveIt 설정이 기대하는 Dynamixel ID 구성

## 1. 저장소 클론

```bash
mkdir -p ~/robot_ws
cd ~/robot_ws
git clone <repo-url> Control_PC
cd Control_PC
```

이미 클론되어 있다면:

```bash
cd ~/robot_ws/Control_PC
git pull
```

## 2. 시스템 의존성 설치

저장소 루트에서 bootstrap 스크립트를 실행합니다.

```bash
scripts/bootstrap_control_pc.sh --yes --with-yolo --with-realsense
```

이미 ROS 2 Jazzy와 기본 시스템 패키지가 설치된 PC라면:

```bash
scripts/bootstrap_control_pc.sh --skip-apt --yes
```

스크립트가 하는 일:

- `/opt/ros/jazzy`가 없으면 ROS 2 Jazzy 설치
- 빌드와 실행에 필요한 공통 패키지 설치
- `rosdep install --from-paths src --ignore-src` 실행
- 옵션에 따라 YOLO용 `ultralytics` 설치
- `.env.controlpc`가 없으면 `.env.controlpc.example`에서 복사
- `colcon build --symlink-install`로 워크스페이스 빌드

스크립트가 끝난 뒤 새 터미널을 열거나 setup 파일을 source 합니다.

```bash
cd ~/robot_ws/Control_PC
source /opt/ros/jazzy/setup.bash
source install/setup.bash
```

## 3. 로컬 환경 파일

`.env.controlpc`는 git에서 무시됩니다. PC마다 예시 파일을 복사해서 토큰과 환경값을 채웁니다.

```bash
cp .env.controlpc.example .env.controlpc
nano .env.controlpc
```

Spring bridge를 실행하기 전에 source 합니다.

```bash
source .env.controlpc
```

실제 `.env.controlpc`는 커밋하지 마세요.

## 4. Arduino 펌웨어

펌웨어 소스는 여기에 있습니다.

```text
Arduino/main_code/main_code.ino
```

필요한 Arduino 라이브러리도 저장소에 포함되어 있습니다.

```text
Arduino/libraries/Dynamixel2Arduino
Arduino/libraries/DynamixelShield
```

Arduino IDE 사용 절차:

1. Arduino IDE를 엽니다.
2. IDE가 `Arduino/libraries`를 볼 수 있도록 sketchbook/libraries 경로를 맞추거나, 두 라이브러리 폴더를 Arduino sketchbook의 `libraries` 디렉터리로 복사합니다.
3. `Arduino/main_code/main_code.ino`를 엽니다.
4. 컨트롤러에 맞는 board와 port를 선택합니다.
5. 업로드합니다.

Arduino CLI를 쓰는 경우, 올바른 FQBN을 넣어서 실행합니다.

```bash
cd ~/robot_ws/Control_PC
arduino-cli compile --libraries Arduino/libraries --fqbn <board-fqbn> Arduino/main_code
arduino-cli upload -p /dev/ttyACM0 --fqbn <board-fqbn> Arduino/main_code
```

시리얼 권한:

```bash
sudo usermod -aG dialout,plugdev "$USER"
```

그룹 변경 후에는 로그아웃했다가 다시 로그인합니다.

## 5. 모델 파일

YOLO 모델 파일은 아래 폴더에 둡니다.

```text
models/
```

일반적인 런치 명령은 아래 파일을 기대합니다.

```text
models/yolo11n-seg.pt
```

perception 실행 전에 확인합니다.

```bash
ls -lh models/yolo11n-seg.pt
```

새 PC에 모델 파일이 없다면 같은 `.pt` 파일을 `models/`에 복사하거나 `model_path:=...` 런치 인자를 바꿉니다.

## 6. 수동 빌드

bootstrap 스크립트 없이 직접 빌드해야 할 때:

```bash
cd ~/robot_ws/Control_PC
source /opt/ros/jazzy/setup.bash
rosdep install --from-paths src --ignore-src --rosdistro jazzy -r -y
colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=RelWithDebInfo
source install/setup.bash
```

## 7. 기본 동작 확인

모델과 MoveIt만 확인:

```bash
ros2 launch parametric_arm_moveit_config demo.launch.py \
  use_rviz:=true \
  use_ros2_control:=true \
  use_arduino_bridge:=false \
  use_realsense_camera:=false
```

하드웨어와 perception 없이 task stack 확인:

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

하드웨어 health 확인:

```bash
ros2 topic echo /robot_health
ros2 topic echo /dynamixel_diagnostics
ros2 topic echo /dynamixel_state_raw
```

Arduino recovery 명령:

```bash
ros2 service call /arduino_recover std_srvs/srv/Trigger {}
```

## 8. 실제 하드웨어 전체 실행

평소에는 preset launch를 사용합니다. 아래 명령 하나가 현재 실기 데모용 긴 옵션 묶음을 포함합니다.

```bash
cd ~/robot_ws/Control_PC
source /opt/ros/jazzy/setup.bash
source install/setup.bash
source .env.controlpc

ros2 launch parametric_arm_control real_vision_arm_demo.launch.py
```

자주 바꾸는 값만 덮어쓸 수 있습니다.

```bash
ros2 launch parametric_arm_control real_vision_arm_demo.launch.py \
  execute:=false \
  arduino_serial_port:=/dev/ttyACM0
```

이 preset은 기본적으로 계획을 실행합니다. 잡을 물건 이름은 Spring/gRPC 요청의 `target_item`에서 받아 YOLO label로 반영합니다.

현재 전체 데모에서 쓰는 실행 방식입니다. PC마다 시리얼 포트, target label, 카메라 보정값, 모델 경로는 조정하세요.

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

## 9. 로컬에서 task 제출

이 명령은 로컬 디버깅용입니다. Spring에서 들어오는 요청은 `grpc_spring_bridge`가 처리합니다.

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

## 10. Spring Bridge 메모

Spring bridge가 사용하는 것:

- `.env.controlpc`의 `CONTROL_PC_GRPC_TOKEN`
- `spring_grpc_host` 런치 파라미터
- IDLE 전송 가능 여부를 판단하기 위한 `/robot_health`
- 작업 진행 상태를 전달하기 위한 `/control_task_events`

현재 동작:

- 최신 task 상태 또는 IDLE 상태를 `0.1`초마다 반복 전송합니다.
- 성공/실패 같은 종료 상태는 `5.0`초 동안 반복 전송한 뒤 IDLE로 돌아갈 수 있습니다.
- 의미 있는 Spring `task_event`는 모두 로그로 남깁니다. heartbeat 로그는 내부에서 제한합니다.

Spring bridge만 따로 실행:

```bash
source .env.controlpc
ros2 launch parametric_arm_control grpc_spring_bridge.launch.py
```

## 11. 문제 해결

시리얼 포트가 보이지 않을 때:

```bash
ls -l /dev/ttyACM* /dev/ttyUSB*
dmesg -w
```

Arduino state stream이 stale일 때:

```bash
ros2 topic echo /dynamixel_state_raw
ros2 topic echo /dynamixel_diagnostics
ros2 service call /arduino_stream_on std_srvs/srv/Trigger {}
```

RealSense 토픽 확인:

```bash
ros2 topic list | grep camera
ros2 topic hz /camera/camera/color/image_raw
ros2 topic hz /camera/camera/aligned_depth_to_color/image_raw
```

MoveIt start-state collision이 날 때:

```bash
ros2 launch parametric_arm_moveit_config demo.launch.py use_rviz:=true
```

RViz에서 Planning Scene과 RobotModel collision display를 켜고 충돌 링크를 확인합니다.

Spring 상태가 보이지 않을 때:

```bash
ros2 topic echo /robot_health
ros2 topic echo /control_task_events
```

`grpc_spring_bridge` 로그에서 아래 메시지를 확인합니다.

```text
Queued Spring task_event
Dropping ROS task event without Spring context
Stream closed by server
```

`Dropping ROS task event without Spring context`는 Spring bridge를 거치지 않고 로컬에서 task를 제출했을 때 나올 수 있는 정상적인 로그입니다.


## 12. 간단화한 명령어

ros2 launch parametric_arm_control real_vision_arm_demo.launch.py 

이거 쓰면 됩니다.