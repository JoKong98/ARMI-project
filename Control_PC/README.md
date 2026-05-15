# Control_PC

Parametric Arm 제어 PC용 ROS 2 Jazzy 워크스페이스입니다. MoveIt, MTC pick/place, RealSense/YOLO perception, Arduino/Dynamixel bridge, Spring gRPC bridge를 포함합니다.

새 PC에서 시작할 때:

```bash
scripts/bootstrap_control_pc.sh --yes --with-yolo --with-realsense
```

실제 로봇 데모는 긴 옵션 대신 preset launch를 사용합니다.

```bash
ros2 launch parametric_arm_control real_vision_arm_demo.launch.py
```

필요한 값만 덮어쓸 수 있습니다.

```bash
ros2 launch parametric_arm_control real_vision_arm_demo.launch.py execute:=false
```

잡을 물건 이름은 기본적으로 Spring/gRPC 요청의 `target_item`에서 받아 YOLO label로 반영합니다.

자세한 절차:

```text
docs/SETUP_CONTROL_PC.md
```

로컬 비밀값은 `.env.controlpc.example`을 복사한 `.env.controlpc`에 넣습니다. 실제 `.env.controlpc`는 커밋하지 마세요.
