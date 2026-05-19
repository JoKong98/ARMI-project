#!/usr/bin/env python3
import time

import rclpy
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
from rcl_interfaces.srv import SetParameters
from rclpy.node import Node


class RealSenseOptionSetter(Node):
    def __init__(self):
        super().__init__("realsense_option_setter")

        self.camera_node_name = str(
            self.declare_parameter("camera_node_name", "/camera/camera").value
        ).rstrip("/")
        self.apply_white_balance = bool(
            self.declare_parameter("apply_white_balance", True).value
        )
        self.enable_auto_white_balance = bool(
            self.declare_parameter("enable_auto_white_balance", False).value
        )
        self.white_balance = int(self.declare_parameter("white_balance", 4600).value)
        self.retry_interval_sec = max(
            0.1, float(self.declare_parameter("retry_interval_sec", 0.5).value)
        )
        self.timeout_sec = max(0.1, float(self.declare_parameter("timeout_sec", 20.0).value))

        self.set_parameters_client = self.create_client(
            SetParameters, f"{self.camera_node_name}/set_parameters"
        )

    def run(self) -> bool:
        if not self.apply_white_balance:
            self.get_logger().info("RealSense white balance setter disabled.")
            return True

        deadline = time.monotonic() + self.timeout_sec
        while rclpy.ok() and time.monotonic() < deadline:
            if self.set_parameters_client.wait_for_service(timeout_sec=self.retry_interval_sec):
                return self._apply_white_balance()
            self.get_logger().info(
                f"Waiting for RealSense parameter service: "
                f"{self.camera_node_name}/set_parameters"
            )

        self.get_logger().warning(
            f"Timed out waiting for {self.camera_node_name}/set_parameters; "
            "white balance was not applied."
        )
        return False

    def _apply_white_balance(self) -> bool:
        request = SetParameters.Request()
        request.parameters = [
            Parameter(
                name="rgb_camera.enable_auto_white_balance",
                value=ParameterValue(
                    type=ParameterType.PARAMETER_BOOL,
                    bool_value=self.enable_auto_white_balance,
                ),
            ),
            Parameter(
                name="rgb_camera.white_balance",
                value=ParameterValue(
                    type=ParameterType.PARAMETER_INTEGER,
                    integer_value=self.white_balance,
                ),
            ),
        ]

        future = self.set_parameters_client.call_async(request)
        rclpy.spin_until_future_complete(self, future, timeout_sec=self.timeout_sec)
        if not future.done() or future.result() is None:
            self.get_logger().warning("RealSense white balance parameter request timed out.")
            return False

        results = future.result().results
        failed = [result.reason for result in results if not result.successful]
        if failed:
            self.get_logger().warning(
                "RealSense white balance parameter request failed: " + "; ".join(failed)
            )
            return False

        self.get_logger().info(
            "Applied RealSense white balance: "
            f"auto={self.enable_auto_white_balance}, white_balance={self.white_balance}"
        )
        return True


def main(args=None):
    rclpy.init(args=args)
    node = RealSenseOptionSetter()
    try:
        node.run()
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
