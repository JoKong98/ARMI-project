import math
from dataclasses import dataclass

import rclpy
from geometry_msgs.msg import TransformStamped
from rcl_interfaces.msg import SetParametersResult
from rclpy.node import Node
from tf2_ros import TransformBroadcaster


@dataclass
class TransformTuning:
    x: float
    y: float
    z: float
    roll: float
    pitch: float
    yaw: float


def _quaternion_from_rpy(roll: float, pitch: float, yaw: float):
    cr = math.cos(roll * 0.5)
    sr = math.sin(roll * 0.5)
    cp = math.cos(pitch * 0.5)
    sp = math.sin(pitch * 0.5)
    cy = math.cos(yaw * 0.5)
    sy = math.sin(yaw * 0.5)

    return (
        sr * cp * cy - cr * sp * sy,
        cr * sp * cy + sr * cp * sy,
        cr * cp * sy - sr * sp * cy,
        cr * cp * cy + sr * sp * sy,
    )


class RealSenseTfTuner(Node):
    def __init__(self):
        super().__init__("realsense_tf_tuner")
        self.parent_frame = self.declare_parameter(
            "parent_frame", "d435if_camera_link"
        ).value
        self.child_frame = self.declare_parameter("child_frame", "camera_link").value
        self.enabled = bool(self.declare_parameter("enabled", True).value)
        self.publish_rate_hz = float(
            self.declare_parameter("publish_rate_hz", 20.0).value
        )

        self.tuning = TransformTuning(
            x=float(self.declare_parameter("x", 0.0).value),
            y=float(self.declare_parameter("y", 0.0).value),
            z=float(self.declare_parameter("z", 0.0).value),
            roll=float(self.declare_parameter("roll", 0.0).value),
            pitch=float(self.declare_parameter("pitch", 0.0).value),
            yaw=float(self.declare_parameter("yaw", -math.pi / 2.0).value),
        )
        self.declare_parameter("roll_deg", math.degrees(self.tuning.roll))
        self.declare_parameter("pitch_deg", math.degrees(self.tuning.pitch))
        self.declare_parameter("yaw_deg", math.degrees(self.tuning.yaw))

        self.broadcaster = TransformBroadcaster(self)
        self.timer = self.create_timer(self._timer_period(), self._publish_transform)
        self.add_on_set_parameters_callback(self._on_parameters)
        self._log_tuning("started")

    def _timer_period(self) -> float:
        return 1.0 / max(0.1, self.publish_rate_hz)

    def _on_parameters(self, parameters) -> SetParametersResult:
        try:
            for parameter in parameters:
                name = parameter.name
                value = parameter.value
                if name in ("x", "y", "z", "roll", "pitch", "yaw"):
                    setattr(self.tuning, name, float(value))
                elif name == "roll_deg":
                    self.tuning.roll = math.radians(float(value))
                elif name == "pitch_deg":
                    self.tuning.pitch = math.radians(float(value))
                elif name == "yaw_deg":
                    self.tuning.yaw = math.radians(float(value))
                elif name == "parent_frame":
                    self.parent_frame = str(value)
                elif name == "child_frame":
                    self.child_frame = str(value)
                elif name == "enabled":
                    self.enabled = bool(value)
                elif name == "publish_rate_hz":
                    rate = float(value)
                    if rate <= 0.0:
                        return SetParametersResult(
                            successful=False,
                            reason="publish_rate_hz must be positive",
                        )
                    self.publish_rate_hz = rate
                    self.timer.cancel()
                    self.timer = self.create_timer(
                        self._timer_period(), self._publish_transform
                    )
            self._log_tuning("updated")
            return SetParametersResult(successful=True)
        except (TypeError, ValueError) as exc:
            return SetParametersResult(successful=False, reason=str(exc))

    def _publish_transform(self) -> None:
        if not self.enabled:
            return

        msg = TransformStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.parent_frame
        msg.child_frame_id = self.child_frame
        msg.transform.translation.x = self.tuning.x
        msg.transform.translation.y = self.tuning.y
        msg.transform.translation.z = self.tuning.z
        qx, qy, qz, qw = _quaternion_from_rpy(
            self.tuning.roll, self.tuning.pitch, self.tuning.yaw
        )
        msg.transform.rotation.x = qx
        msg.transform.rotation.y = qy
        msg.transform.rotation.z = qz
        msg.transform.rotation.w = qw
        self.broadcaster.sendTransform(msg)

    def _log_tuning(self, reason: str) -> None:
        self.get_logger().info(
            (
                "RealSense TF tuner %s: %s -> %s, "
                "xyz=(%.4f, %.4f, %.4f), "
                "rpy_rad=(%.6f, %.6f, %.6f), "
                "rpy_deg=(%.3f, %.3f, %.3f), enabled=%s"
            )
            % (
                reason,
                self.parent_frame,
                self.child_frame,
                self.tuning.x,
                self.tuning.y,
                self.tuning.z,
                self.tuning.roll,
                self.tuning.pitch,
                self.tuning.yaw,
                math.degrees(self.tuning.roll),
                math.degrees(self.tuning.pitch),
                math.degrees(self.tuning.yaw),
                self.enabled,
            )
        )


def main(args=None):
    rclpy.init(args=args)
    node = RealSenseTfTuner()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
