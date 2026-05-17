# Control PC 로봇팔 기술 발표 소스

## 1. 한 줄 요약

Control PC는 환자의 요청을 Spring/gRPC로 받아 ROS 2 기반 로봇 제어 태스크로 변환하고, RealSense Depth 카메라와 YOLO로 물체를 인식한 뒤, MoveIt 2와 MoveIt Task Constructor로 충돌 없는 pick/place 궤적을 계획하고, Arduino/Dynamixel 브리지로 실제 모터 각도 명령을 실행하는 로봇팔 제어 시스템이다.

## 2. 전체 구조

```text
환자/서비스 요청
  -> Spring 서버
  -> gRPC Spring Bridge
  -> ROS 2 Task Manager
  -> YOLO + Depth perception
  -> grasp candidate selection
  -> MoveIt Task Constructor pick/place planning
  -> /arm_controller trajectory
  -> Arduino trajectory bridge
  -> Dynamixel motor angles
  -> 로봇팔 동작 및 상태 스트리밍
```

핵심은 고수준 요청과 저수준 모터 제어를 분리한 것이다. Spring은 사용자, 세션, 요청 생성을 담당하고 Control PC는 인식, grasp 선택, 경로 계획, 실행, 안전 감시, 결과 보고를 담당한다.

## 3. 로봇팔 모델링

현재 로봇팔은 Fusion 360에서 내보낸 실제 하드웨어 CAD/STL을 기본 visual/collision 모델로 사용한다. 단순한 추상 링크가 아니라 실제 조립 형상에 가까운 충돌 모델을 사용하기 때문에 MoveIt 계획 단계에서 자기 충돌, 테이블 충돌, 주변 장애물 회피를 더 현실적으로 검증할 수 있다.

자유도 구성은 arm 8DOF와 별도 gripper 1DOF다.

- `base_yaw_joint`: 베이스 좌우 회전
- `shoulder_pitch_joint`: 어깨 상하 pitch
- `upper_arm_roll_joint`: 상완 roll
- `elbow_pitch_joint`: 팔꿈치 pitch
- `forearm_roll_joint`: 전완 roll
- `wrist_pitch_joint`: 손목 pitch
- `wrist_yaw_joint`: 손목 yaw
- `tool_roll_joint`: 도구/말단 roll
- `gripper_finger_joint`: 그리퍼 개폐

모델링에서 고려한 점은 세 가지다.

- MoveIt planning group은 `arm`, tool frame은 `gripper_tcp_link`로 고정해 상위 제어 API가 모델 변경에 덜 흔들리게 했다.
- RealSense D435 계열 카메라 프레임을 URDF에 포함해 카메라 좌표계에서 얻은 물체 위치를 `base_link` 기준 로봇 좌표로 변환할 수 있게 했다.
- `work_surface`, `floor_guard`, link z guard, workspace bounds를 두어 실제 침대/테이블 환경에서 바닥이나 테이블을 관통하는 경로를 방지하도록 했다.

## 4. 디지털 트윈과 시뮬레이션 관점

이 프로젝트에서 말할 수 있는 디지털 트윈은 별도 3D 게임 엔진이 아니라 ROS/MoveIt 기반의 계획 장면이다.

- URDF/SRDF: 로봇의 관절, 링크, 말단 도구, 그리퍼, 카메라 장착 위치를 정의한다.
- MoveIt Planning Scene: 로봇 상태, 자기 충돌, 테이블/floor guard, 동적 장애물을 함께 관리한다.
- RealSense PointCloud: 실제 작업 공간의 depth point cloud를 MoveIt Octomap/filtered cloud로 반영한다.
- YOLO 인식 결과: 잡을 대상은 obstacle에서 제외하고, 주변 물체는 장애물로 유지한다.
- RViz: 실제 로봇과 동일한 joint state, 계획 궤적, 인식 결과, grasp 후보, 장애물 marker를 시각화한다.

즉 실제 세계의 카메라/모터 상태를 ROS 가상 환경에 계속 반영하고, 이 가상 환경에서 먼저 충돌 없는 경로를 계산한 뒤 실제 모터로 실행하는 구조다.

## 5. 인식: Depth + YOLO

YOLO 노드는 RGB 이미지와 aligned depth 이미지를 함께 사용한다. `detection_mode`는 `auto`, `segment`, `detect`를 지원한다.

- segmentation 모델이면 mask 내부의 depth median을 사용해 물체 중심을 계산한다.
- detect-only 모델이면 bbox 중심 ROI의 depth median을 사용한다.
- depth 값은 카메라 intrinsics로 3D 위치로 변환된다.
- TF를 통해 카메라 좌표계의 물체 pose를 `base_link` 같은 로봇 계획 좌표계로 변환한다.
- 인식 결과는 `/recognized_objects`, grasp 후보는 `/grasp_candidates`, 디버깅 이미지는 `/recognized_objects/annotated_image`로 발행된다.

이 구조 덕분에 환자가 "컵 가져다줘"라고 요청하면 Spring 요청의 `target_item`이 YOLO `target_labels`로 반영되고, Task Manager는 해당 label의 물체만 선택한다.

## 6. Grasp 후보 생성

YOLO/depth 결과는 단순히 물체 중심만 만드는 데서 끝나지 않는다. 객체 크기, bbox, mask/bbox 기반 depth source를 이용해 rule-based grasp candidate를 만든다.

현재 후보는 크게 다음 방향이다.

- `top_down`: 위에서 내려잡는 방식
- `front`: 정면에서 접근해 잡는 방식
- `side`: 측면 접근 방식

특히 `front` 후보는 이 프로젝트의 물체 집기 방식에 맞춰 별도로 튜닝되어 있다. 일반적인 top-down grasp는 집게가 위에서 아래로 내려오지만, `front` grasp는 집게가 물체를 향해 들어가는 접근 방향을 지면과 평행하게 둔다. 코드상으로는 side/front 후보의 `approach_vector.z`를 0으로 두고, XY 평면에서 물체 중심을 향해 접근하도록 만든다. 즉 컵이나 병처럼 테이블 위에 서 있는 물체를 위에서 누르는 대신, 사람 손이 옆에서 잡듯이 정면/측면에서 밀고 들어가 잡는 방식이다.

이때 한 방향만 고정해서 시도하지 않는다. 로봇이 물체를 바라보는 방향을 기준으로 좌우 방향 후보를 함께 고려하고, MTC의 `front_angle_delta`로 yaw 후보를 여러 각도로 샘플링한다. 현재 실기 preset은 `front_angle_delta:=0.523599`를 사용하므로 약 30도 간격으로 후보를 둘러보며, 계획 가능한 후보 중 가장 적합한 grasp를 선택한다. 발표에서는 "집게가 지면과 평행하게 들어가도록 front grasp를 만들고, 좌우 여러 방향을 시도한 뒤 MoveIt이 충돌 없이 잡을 수 있는 방향을 선택했다"라고 설명하면 된다.

또한 active perception은 `front,top,left-to-right,right-to-left` view pose를 사용한다. 물체를 한 시점에서만 보는 것이 아니라 로봇 기준 정면, 상단, 좌우 방향을 바꿔 보면서 인식 실패나 가림을 줄이려는 구조다. 따라서 grasp 후보 생성은 단순히 "물체 중심 하나를 잡는다"가 아니라, 여러 관찰 방향과 여러 접근 방향 중 계획 가능한 조합을 찾는 과정이다.

각 candidate에는 grasp pose, pre-grasp pose, approach vector, object size, quality, source가 포함된다. Task Manager는 score와 거리 조건을 보고 후보를 선택하고, 선택한 grasp pose를 MTC `/pick_place_to_pose` 서비스로 넘긴다.

계획 실패에 대비해 fallback도 있다. exact grasp pose가 실패하면 alternate grasp mode, sampled MTC grasp 순서로 재시도한다. 발표에서는 "인식이 한 번 성공했다고 바로 실행하지 않고, 잡는 방향 후보를 만들고 MoveIt이 가능한 후보만 실행한다"라고 설명하면 된다.

## 7. MoveIt 2와 MTC 제어 로직

MoveIt 2는 로봇의 관절 제한, IK, 충돌 모델, planning scene을 기반으로 경로를 계산한다. MTC는 pick/place 작업을 단계 단위로 구성한다.

MTC pick/place의 주요 단계는 다음과 같다.

1. 현재 상태 확인
2. 그리퍼 open
3. pick 위치로 접근
4. grasp pose 생성 또는 exact grasp pose 사용
5. approach object
6. gripper close
7. object attach
8. lift object
9. place 위치로 이동
10. lower object
11. gripper open
12. detach/retreat/home

이 방식은 단일 목표 pose로 바로 움직이는 것보다 안전하다. "잡기 전 접근", "잡기", "들기", "이동", "놓기"가 각각 계획 단계로 나뉘어 있어 실패 지점을 구분하고 fallback을 적용하기 쉽다.

## 8. 모터 제어: 궤적에서 Dynamixel 각도로

MoveIt/MTC가 만든 결과는 `trajectory_msgs/JointTrajectory` 또는 `FollowJointTrajectory` action 형태다. 실기에서는 `ros2_control` 대신 `arduino_trajectory_bridge`가 `/arm_controller/follow_joint_trajectory` action server 역할을 한다.

브리지의 변환 흐름은 다음과 같다.

```text
MoveIt joint trajectory
  -> 각 joint의 radian position 추출
  -> joint별 direction/offset/scale 적용
  -> degree 단위 Arduino 명령 생성
  -> "profile,move_ms,acc_ms" 로 속도/가속 프로파일 설정
  -> "angles,a1,...,a9" 로 9개 모터 목표각 전송
  -> Arduino가 DynamixelShield/Dynamixel2Arduino로 각 모터 제어
```

Arduino는 반대로 `state,t_ms,pos,vel,err,...` 형태의 상태 스트림을 보낸다. 브리지는 이를 파싱해 `/joint_states`, `/dynamixel_state_raw`, `/dynamixel_diagnostics`로 발행한다. 그래서 RViz의 로봇 상태와 실제 모터 feedback이 연결된다.

중요한 설계 포인트는 고수준 제어와 저수준 제어의 분리다. AI, Spring, Task Manager는 직접 Dynamixel SDK를 만지지 않고, 항상 MoveIt trajectory와 Arduino bridge를 거친다.

## 9. gRPC 비동기 통신과 상태 스트리밍

Spring 연동은 운영용 bridge와 로컬 테스트용 gRPC adapter가 나뉜다.

운영용 `grpc_spring_bridge`는 Spring과 bidirectional stream을 열고 Control PC가 Spring에 연결 메시지, task event, robot health를 보낸다. Spring에서 task가 내려오면 ROS `/control_task` 요청으로 변환한다.

상태 이벤트에는 다음 정보가 포함된다.

- 요청 ID, 세션/미션 ID
- task status: `RECEIVED`, `DETECTING`, `TARGET_SELECTED`, `PLANNING`, `EXECUTING`, `COMPLETED`, `FAILED`, `SAFETY_STOP`, `HW_ERROR`
- current step: `detect_target`, `plan_pick_place`, `execute_pick_place` 등
- progress percent
- selected object label/score/position
- selected grasp type/quality/source
- snapshot path
- retry count, error code

이 덕분에 프론트/서버는 로봇이 지금 "물체를 찾는 중인지", "경로를 계산 중인지", "실제로 움직이는 중인지", "왜 실패했는지"를 실시간으로 알 수 있다.

## 10. 환자 요청 처리 예시

예를 들어 환자가 "컵을 가져다줘"라고 요청하면 다음 흐름이 된다.

1. Spring이 `PICK_AND_DELIVER`, `target_item=cup`, `delivery_zone=patient_hand_zone` 요청을 생성한다.
2. `grpc_spring_bridge`가 요청을 ROS `/control_task`로 변환한다.
3. Task Manager가 요청을 검증하고 active perception view pose로 이동한다.
4. YOLO target label을 `cup`으로 바꾸고 detection을 켠다.
5. RealSense + YOLO가 컵의 3D 위치와 grasp candidate를 발행한다.
6. Task Manager가 가장 적합한 대상과 grasp 후보를 선택한다.
7. MTC가 pick/place 단계별 경로를 생성한다.
8. MoveIt planning scene에서 충돌 여부를 검증한다.
9. Arduino bridge가 planned trajectory를 motor angle command로 변환한다.
10. Arduino가 Dynamixel 모터를 이동시킨다.
11. 상태, 결과, snapshot, 선택한 grasp metadata가 Spring으로 스트리밍된다.

## 11. 안전 제어

안전은 여러 층으로 들어가 있다.

- MoveIt collision checking: 자기 충돌, 테이블/floor guard, 장애물 collision object 확인
- workspace bounds: 계획 가능한 작업 공간 제한
- pointcloud obstacle monitor: reachable workspace 안의 장애물 상태 추적
- planning scene pointcloud filter: 잡을 대상은 obstacle cloud에서 제거하고 주변 장애물은 유지
- static obstacle snapshot: 한 번 본 고정 장애물을 planning scene에 유지
- link z guard: gripper/TCP 링크가 특정 z 이하로 내려가면 hold trajectory와 stop service 호출
- Arduino ESTOP/recover/clear_estop 서비스
- diagnostics 기반 `HW_ERROR`, `SAFETY_STOP` 이벤트 발행

발표에서는 "로봇팔이 움직이기 전에 가상 환경에서 충돌을 확인하고, 움직이는 중에도 link height와 motor diagnostics를 감시한다"라고 정리할 수 있다.

## 12. 데이터 증강과 학습 데이터

Control_PC 안에는 학습 데이터 증강 스크립트 자체가 있는 것은 아니다. 다만 실기 preset이 증강 학습된 것으로 보이는 YOLO 모델 파일(`yolo_aug_10_best.pt`)을 기본 모델로 사용하고, YOLO segmentation 모델(`yolo11n-seg.pt`)도 지원한다.

코드상 확실히 구현된 학습 관련 기능은 grasp dataset logging이다.

- 각 pick/place 시도마다 object pose, bbox, grasp pose, approach vector, object size, planner result를 JSONL로 저장한다.
- 실제 하드웨어 실행 후 사람이 `success`, `failure`, `unknown` label을 붙일 수 있다.
- 이후 학습 모델은 grasp를 새로 생성하기보다 기존 grasp 후보의 성공 가능성을 scoring하는 방향으로 설계되어 있다.

따라서 발표에서는 데이터 증강을 "인식 모델 학습 단계에서 다양한 각도/환경 데이터를 보강했고, Control PC는 그 모델을 사용한다"로 말하고, Control_PC 구현 자체는 "실제 수행 데이터를 축적해 이후 grasp scoring 모델을 개선할 수 있는 구조"라고 구분하는 것이 정확하다.

## 13. 발표용 핵심 문장

- "환자의 자연스러운 요청은 Spring에서 task로 구조화되고, Control PC는 이를 ROS 2 서비스로 받아 인식, 계획, 실행, 상태 보고까지 담당합니다."
- "로봇팔은 8DOF arm과 1DOF gripper로 모델링했고, 실제 CAD 기반 collision geometry를 MoveIt에 반영해 계획 단계에서 안전성을 검증했습니다."
- "Depth 카메라와 YOLO segmentation을 결합해 2D label을 3D 로봇 좌표계의 물체 pose로 변환했습니다."
- "MoveIt Task Constructor는 pick/place를 접근, 잡기, 들어올리기, 이동, 내려놓기 단계로 분해해 각 단계의 실패와 fallback을 처리할 수 있게 합니다."
- "실제 모터 제어는 MoveIt trajectory를 Arduino bridge가 9개 Dynamixel 각도 명령으로 변환하는 방식으로 구현했습니다."
- "gRPC bridge는 단순 요청/응답이 아니라 task event와 robot health를 반복 스트리밍해 프론트에서 로봇의 진행 상태를 실시간으로 보여줄 수 있습니다."
- "디지털 트윈은 URDF/CAD 모델, MoveIt planning scene, RealSense point cloud, YOLO 인식 결과를 하나의 가상 작업공간에 합쳐 실제 실행 전 경로를 검증하는 구조입니다."

## 14. 근거 파일

- `Control_PC/src/parametric_arm_moveit_config/README.md`: 로봇팔 자유도, CAD 기반 MoveIt 모델, motor assignment, RealSense/Octomap, model swap contract
- `Control_PC/src/parametric_arm_description/urdf/parametric_arm_macro.xacro`: joint, link, gripper, camera, ros2_control motor id 정의
- `Control_PC/src/parametric_arm_control/parametric_arm_control/yolo_depth_detector.py`: YOLO/depth 인식, segmentation mask depth, grasp candidate 생성
- `Control_PC/src/parametric_arm_control/parametric_arm_control/task_manager.py`: 환자 요청 task 처리, retry/fallback, safety, result event
- `Control_PC/src/parametric_arm_mtc/src/parametric_pick_place_task.cpp`: MTC pick/place 단계 구성
- `Control_PC/src/parametric_arm_control/parametric_arm_control/arduino_trajectory_bridge.py`: MoveIt trajectory를 Arduino/Dynamixel 각도 명령으로 변환
- `Control_PC/Arduino/main_code/main_code.ino`: `profile`, `angles`, `state`, `estop`, `recover` 명령 처리
- `Control_PC/src/parametric_arm_control/parametric_arm_control/grpc_spring_bridge_client.py`: Spring gRPC bridge, heartbeat, task event streaming
- `Control_PC/src/parametric_arm_control/docs/grasp_dataset_logging.md`: grasp attempt logging과 후속 학습 데이터 구조
