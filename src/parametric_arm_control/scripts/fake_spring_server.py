#!/usr/bin/env python3
import time
from concurrent import futures
import grpc
from parametric_arm_control import grpc_control_bridge_proto as bridge_proto

class FakeSpringServer:
    def OpenControlChannel(self, request_iterator, context):
        print("Control PC connected.")
        
        # Start a thread to read messages from Control PC
        def read_loop():
            for msg in request_iterator:
                if msg.HasField("connect"):
                    print(f"Received ConnectMessage: {msg.connect.robot_id}")
                elif msg.HasField("task_event"):
                    e = msg.task_event
                    print(f"Received Event: {e.control_request_id} | {e.task_status} | {e.message}")
        
        import threading
        t = threading.Thread(target=read_loop)
        t.start()
        
        # Send some test tasks
        time.sleep(2)
        print("Sending PICK_AND_DELIVER task...")
        yield bridge_proto.SpringMessage(submit_task=bridge_proto.SubmitTaskRequest(
            control_request_id="REQ-001",
            mission_id=101,
            task_type="PICK_AND_DELIVER",
            target_item="apple"
        ))
        
        time.sleep(5)
        print("Sending EMERGENCY_STOP task...")
        yield bridge_proto.SpringMessage(submit_task=bridge_proto.SubmitTaskRequest(
            control_request_id="REQ-002",
            mission_id=102,
            task_type="EMERGENCY_STOP"
        ))
        
        while True:
            time.sleep(1)

def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    # We use add_generic_rpc_handlers since we used dynamic proto
    handler = grpc.method_handlers_generic_handler(
        bridge_proto.SERVICE_NAME,
        {
            "OpenControlChannel": grpc.stream_stream_rpc_method_handler(
                FakeSpringServer().OpenControlChannel,
                request_deserializer=bridge_proto.ControlPcMessage.FromString,
                response_serializer=lambda x: x.SerializeToString(),
            )
        }
    )
    server.add_generic_rpc_handlers((handler,))
    server.add_insecure_port('[::]:50051')
    server.start()
    print("Fake Spring Server listening on 50051")
    server.wait_for_termination()

if __name__ == '__main__':
    serve()
