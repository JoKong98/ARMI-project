#!/usr/bin/env python3
import threading
from typing import Callable, Optional

import rclpy
from rclpy.node import Node
from rclpy.callback_groups import ReentrantCallbackGroup
from parametric_arm_interfaces.srv import ControlTask
from parametric_arm_interfaces.msg import ControlTaskEvent as RosControlTaskEvent


class RosTaskCancelledError(RuntimeError):
    pass


class RosControlAdapter(Node):
    def __init__(self, on_event_callback: Callable[[RosControlTaskEvent], None]):
        super().__init__("ros_control_adapter")
        self.callback_group = ReentrantCallbackGroup()
        self._on_event_callback = on_event_callback

        self.control_task_service = self.declare_parameter(
            "control_task_service", "/control_task"
        ).value
        self.event_topic = self.declare_parameter(
            "event_topic", "/control_task_events"
        ).value
        self.wait_for_service_timeout_sec = float(
            self.declare_parameter("wait_for_service_timeout_sec", 2.0).value
        )

        self.control_task_client = self.create_client(
            ControlTask,
            self.control_task_service,
            callback_group=self.callback_group,
        )
        self.create_subscription(
            RosControlTaskEvent,
            self.event_topic,
            self._handle_ros_event,
            10,
            callback_group=self.callback_group,
        )

    def _handle_ros_event(self, event: RosControlTaskEvent):
        try:
            self._on_event_callback(event)
        except Exception as error:
            self.get_logger().error(f"ROS task event callback failed: {error}")

    def wait_for_service(self) -> bool:
        return self.control_task_client.wait_for_service(
            timeout_sec=self.wait_for_service_timeout_sec
        )

    def call_task_async(
        self,
        ros_req: ControlTask.Request,
        on_done_callback: Callable[[ControlTask.Response], None],
        on_error_callback: Optional[Callable[[Exception], None]] = None,
    ):
        future = self.control_task_client.call_async(ros_req)

        def _handle_done(done_future):
            try:
                if done_future.cancelled():
                    raise RosTaskCancelledError("ROS /control_task future was cancelled.")

                error = done_future.exception()
                if error is not None:
                    raise error

                response = done_future.result()
            except Exception as error:
                self.get_logger().error(f"ROS /control_task call failed: {error}")
                if on_error_callback is not None:
                    try:
                        on_error_callback(error)
                    except Exception as callback_error:
                        self.get_logger().error(
                            f"ROS /control_task error callback failed: {callback_error}"
                        )
                return

            try:
                on_done_callback(response)
            except Exception as callback_error:
                self.get_logger().error(
                    f"ROS /control_task done callback failed: {callback_error}"
                )

        future.add_done_callback(_handle_done)

    def service_is_ready(self) -> bool:
        return self.control_task_client.service_is_ready()
