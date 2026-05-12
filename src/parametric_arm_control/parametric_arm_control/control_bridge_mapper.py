#!/usr/bin/env python3
import time
from parametric_arm_interfaces.srv import ControlTask
from parametric_arm_interfaces.msg import ControlTaskEvent as RosControlTaskEvent

from parametric_arm.control.v1 import control_task_pb2 as bridge_proto
from .control_task_context_store import TaskContext

class ControlBridgeMapper:
    @staticmethod
    def _has_selection_payload(label, score, grasp_type="", grasp_quality=0.0) -> bool:
        return (
            bool(label)
            or float(score or 0.0) > 0.0
            or bool(grasp_type)
            or float(grasp_quality or 0.0) > 0.0
        )

    @staticmethod
    def _copy_selected_position_if_payload_exists(
        spring_event,
        label,
        score,
        position,
        grasp_type="",
        grasp_quality=0.0,
    ) -> None:
        if ControlBridgeMapper._has_selection_payload(label, score, grasp_type, grasp_quality):
            spring_event.selected_position.x = position.x
            spring_event.selected_position.y = position.y
            spring_event.selected_position.z = position.z

    @staticmethod
    def spring_to_ros_request(spring_req) -> ControlTask.Request:
        ros_req = ControlTask.Request()
        # We use control_request_id as the ROS request_id to facilitate tracking
        ros_req.request_id = spring_req.control_request_id
        ros_req.session_id = str(spring_req.session_id)
        ros_req.task_type = spring_req.task_type
        ros_req.target_item = spring_req.target_item
        ros_req.delivery_zone = spring_req.delivery_zone
        
        if spring_req.HasField("delivery_position"):
            ros_req.delivery_position.x = spring_req.delivery_position.x
            ros_req.delivery_position.y = spring_req.delivery_position.y
            ros_req.delivery_position.z = spring_req.delivery_position.z
            
        ros_req.delivery_z_is_surface = spring_req.delivery_z_is_surface
        ros_req.timeout_sec = float(spring_req.timeout_sec)
        ros_req.max_retries = spring_req.max_retries
        ros_req.execute = not spring_req.plan_only
        return ros_req

    @staticmethod
    def ros_event_to_spring(ros_event: RosControlTaskEvent, context: TaskContext):
        spring_event = bridge_proto.ControlTaskEvent()
        
        timestamp_ms = int(ros_event.header.stamp.sec * 1000 + ros_event.header.stamp.nanosec / 1e6)
        spring_event.timestamp_unix_ms = timestamp_ms if timestamp_ms > 0 else int(time.time() * 1000)
        
        spring_event.control_request_id = context.control_request_id
        spring_event.mission_id = context.mission_id
        spring_event.robot_id = context.robot_id
        spring_event.task_type = ros_event.task_type or context.task_type
        spring_event.task_status = ros_event.task_status
        spring_event.current_step = ros_event.current_step
        spring_event.progress_percent = float(ros_event.progress_percent)
        spring_event.message = ros_event.message
        spring_event.error_code = ros_event.error_code
        spring_event.selected_label = ros_event.selected_label
        spring_event.selected_score = float(ros_event.selected_score)
        
        ControlBridgeMapper._copy_selected_position_if_payload_exists(
            spring_event,
            ros_event.selected_label,
            ros_event.selected_score,
            ros_event.selected_position,
            ros_event.selected_grasp_type,
            ros_event.selected_grasp_quality,
        )
        
        spring_event.selected_grasp_type = ros_event.selected_grasp_type
        spring_event.selected_grasp_quality = float(ros_event.selected_grasp_quality)
        spring_event.selected_grasp_source = ros_event.selected_grasp_source
        spring_event.plan_mode = ros_event.plan_mode
        spring_event.snapshot_path = ros_event.snapshot_path
        spring_event.retry_count = int(ros_event.retry_count)
        
        return spring_event

    @staticmethod
    def ros_response_to_spring_event(ros_res: ControlTask.Response, context: TaskContext):
        spring_event = bridge_proto.ControlTaskEvent()
        spring_event.timestamp_unix_ms = int(time.time() * 1000)
        spring_event.control_request_id = context.control_request_id
        spring_event.mission_id = context.mission_id
        spring_event.robot_id = context.robot_id
        spring_event.task_type = context.task_type
        
        spring_event.task_status = ros_res.task_status
        spring_event.result = ros_res.result
        spring_event.message = ros_res.message
        spring_event.error_code = ros_res.error_code
        spring_event.selected_label = ros_res.selected_label
        spring_event.selected_score = float(ros_res.selected_score)
        
        ControlBridgeMapper._copy_selected_position_if_payload_exists(
            spring_event,
            ros_res.selected_label,
            ros_res.selected_score,
            ros_res.selected_position,
            ros_res.selected_grasp_type,
            ros_res.selected_grasp_quality,
        )
        
        spring_event.selected_grasp_type = ros_res.selected_grasp_type
        spring_event.selected_grasp_quality = float(ros_res.selected_grasp_quality)
        spring_event.selected_grasp_source = ros_res.selected_grasp_source
        spring_event.plan_mode = ros_res.plan_mode
        spring_event.snapshot_path = ros_res.snapshot_path
        spring_event.retry_count = int(ros_res.retry_count)
        spring_event.execution_time_ms = int(ros_res.execution_time_ms)
        
        return spring_event

    @staticmethod
    def internal_error_to_spring_event(
        control_request_id: str,
        mission_id: int,
        robot_id: str,
        task_type: str,
        error_code: str,
        message: str,
        task_status: str = "FAILED",
    ):
        spring_event = bridge_proto.ControlTaskEvent()
        spring_event.timestamp_unix_ms = int(time.time() * 1000)
        spring_event.control_request_id = control_request_id
        spring_event.mission_id = mission_id
        spring_event.robot_id = robot_id
        spring_event.task_type = task_type
        spring_event.task_status = task_status
        spring_event.error_code = error_code
        spring_event.message = message
        spring_event.result = "FAIL"
        return spring_event
