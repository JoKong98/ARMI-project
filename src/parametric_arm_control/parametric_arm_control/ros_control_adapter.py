#!/usr/bin/env python3
import threading
from typing import Callable, Optional

import rclpy
from rclpy.node import Node
from rclpy.callback_groups import ReentrantCallbackGroup
from parametric_arm_interfaces.srv import ControlTask
from parametric_arm_interfaces.msg import ControlTaskEvent as RosControlTaskEvent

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
        self._on_event_callback(event)

    def wait_for_service(self) -> bool:
        return self.control_task_client.wait_for_service(
            timeout_sec=self.wait_for_service_timeout_sec
        )

    def call_task_async(self, ros_req: ControlTask.Request, on_done_callback: Callable[[ControlTask.Response], None]):
        future = self.control_task_client.call_async(ros_req)
        future.add_done_callback(lambda f: on_done_callback(f.result()))

    def service_is_ready(self) -> bool:
        return self.control_task_client.service_is_ready()
