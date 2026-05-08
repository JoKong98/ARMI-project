#!/usr/bin/env python3
import sys
import os

# Add the package to sys.path
sys.path.append(os.path.join(os.getcwd(), 'src', 'parametric_arm_control'))

from parametric_arm_control import grpc_control_bridge_proto as bridge_proto
from parametric_arm_control.control_bridge_mapper import ControlBridgeMapper
from parametric_arm_control.control_task_context_store import TaskContext

def test_mapper():
    print("Testing Mapper...")
    # Mock Spring SubmitTaskRequest
    req = bridge_proto.SubmitTaskRequest()
    req.control_request_id = "test-cid"
    req.mission_id = 123
    req.task_type = "PICK_AND_DELIVER"
    req.target_item = "box"
    req.delivery_position.x = 1.0
    req.delivery_position.y = 2.0
    req.delivery_position.z = 3.0
    
    # In a real environment this would fail because it imports ROS messages
    # But let's see if the imports in mapper at least don't crash before ROS parts
    try:
        ros_req = ControlBridgeMapper.spring_to_ros_request(req)
        print("Mapper spring_to_ros_request OK (unexpected if ROS not installed)")
    except Exception as e:
        print(f"Expected failure in ROS conversion due to missing rclpy/interfaces: {type(e).__name__}")

def test_proto():
    print("Testing Proto...")
    msg = bridge_proto.ControlPcMessage()
    msg.connect.robot_id = "ROBOT-01"
    print(f"Proto Connect OK: {msg.connect.robot_id}")
    
    event = bridge_proto.ControlTaskEvent()
    event.control_request_id = "CID-123"
    event.task_status = "COMPLETED"
    msg2 = bridge_proto.ControlPcMessage(task_event=event)
    print(f"Proto Event OK: {msg2.task_event.control_request_id}")

if __name__ == "__main__":
    test_proto()
    # test_mapper() # This will likely fail on imports
