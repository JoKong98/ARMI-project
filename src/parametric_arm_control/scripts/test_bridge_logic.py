#!/usr/bin/env python3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from parametric_arm.control.v1 import control_task_pb2 as bridge_pb2
from parametric_arm.control.v1 import control_task_pb2_grpc as bridge_pb2_grpc

def test_mapper():
    print("Testing Mapper...")
    # Mapper execution requires ROS2-generated parametric_arm_interfaces.
    from parametric_arm_control.control_bridge_mapper import ControlBridgeMapper

    # Mock Spring SubmitTaskRequest
    req = bridge_pb2.SubmitTaskRequest()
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
    msg = bridge_pb2.ControlPcMessage()
    msg.connect.robot_id = "ROBOT-01"
    print(f"Proto Connect OK: {msg.connect.robot_id}")
    
    event = bridge_pb2.ControlTaskEvent()
    event.control_request_id = "CID-123"
    event.task_status = "COMPLETED"
    msg2 = bridge_pb2.ControlPcMessage(task_event=event)
    print(f"Proto Event OK: {msg2.task_event.control_request_id}")
    print(f"Bridge Stub OK: {bridge_pb2_grpc.ControlBridgeServiceStub}")

if __name__ == "__main__":
    test_proto()
    # test_mapper() # This will likely fail on imports
