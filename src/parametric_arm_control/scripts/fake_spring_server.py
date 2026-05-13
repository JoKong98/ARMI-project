#!/usr/bin/env python3
import sys
import time
from concurrent import futures
from pathlib import Path

import grpc

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from parametric_arm.control.v1 import control_task_pb2 as bridge_pb2
from parametric_arm.control.v1 import control_task_pb2_grpc as bridge_pb2_grpc

class FakeSpringServer(bridge_pb2_grpc.ControlBridgeServiceServicer):
    def OpenControlChannel(self, request_iterator, context):
        print("Control PC connected.")
        
        # Start a thread to read messages from Control PC
        def read_loop():
            try:
                for msg in request_iterator:
                    if msg.HasField("connect"):
                        print(f"Received ConnectMessage: {msg.connect.robot_id}")
                    elif msg.HasField("task_event"):
                        e = msg.task_event
                        print(f"Received Event: {e.control_request_id} | {e.task_status} | {e.message}")
                print("Control PC stream closed.")
            except grpc.RpcError:
                print("Control PC disconnected.")
            except Exception as error:
                print(f"Unexpected fake Spring read error: {error}")
        
        import threading
        t = threading.Thread(target=read_loop)
        t.start()
        
        # Send some test tasks
        time.sleep(2)
        print("Sending PICK_AND_DELIVER task...")
        yield bridge_pb2.SpringMessage(submit_task=bridge_pb2.SubmitTaskRequest(
            control_request_id="REQ-001",
            mission_id=101,
            task_type="PICK_AND_DELIVER",
            target_item="bottle",
            delivery_zone="patient_hand_zone",
            timeout_sec=120,
            max_retries=0,
            plan_only=False,
            plan_mode="execute",
        ))
        
        time.sleep(120)
        print("Sending EMERGENCY_STOP task...")
        yield bridge_pb2.SpringMessage(submit_task=bridge_pb2.SubmitTaskRequest(
            control_request_id="REQ-002",
            mission_id=102,
            task_type="EMERGENCY_STOP"
        ))
        
        while True:
            time.sleep(1)

def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    bridge_pb2_grpc.add_ControlBridgeServiceServicer_to_server(FakeSpringServer(), server)
    server.add_insecure_port('[::]:50051')
    server.start()
    print("Fake Spring Server listening on 50051")
    server.wait_for_termination()

if __name__ == '__main__':
    serve()
