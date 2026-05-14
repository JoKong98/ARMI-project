# Control_PC

ROS 2 Jazzy workspace for the parametric arm control PC: MoveIt, MTC
pick/place, RealSense/YOLO perception, Arduino/Dynamixel bridge, and Spring
gRPC bridge.

Start here on a new PC:

```bash
scripts/bootstrap_control_pc.sh --yes --with-yolo --with-realsense
```

Then read:

```text
docs/SETUP_CONTROL_PC.md
```

Local secrets live in `.env.controlpc`, copied from `.env.controlpc.example`.
Do not commit the real `.env.controlpc`.
