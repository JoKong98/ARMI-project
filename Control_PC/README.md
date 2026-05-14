# Control_PC

Parametric Arm 제어 PC용 ROS 2 Jazzy 워크스페이스입니다. MoveIt, MTC pick/place, RealSense/YOLO perception, Arduino/Dynamixel bridge, Spring gRPC bridge를 포함합니다.

새 PC에서 시작할 때:

```bash
scripts/bootstrap_control_pc.sh --yes --with-yolo --with-realsense
```

자세한 절차:

```text
docs/SETUP_CONTROL_PC.md
```

로컬 비밀값은 `.env.controlpc.example`을 복사한 `.env.controlpc`에 넣습니다. 실제 `.env.controlpc`는 커밋하지 마세요.
