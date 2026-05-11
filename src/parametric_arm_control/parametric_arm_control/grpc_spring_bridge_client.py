#!/usr/bin/env python3
import queue
import threading
import time
from typing import Optional

import rclpy
from rclpy.executors import MultiThreadedExecutor

from . import grpc_control_bridge_proto as bridge_proto
from .ros_control_adapter import RosControlAdapter
from .control_task_context_store import ControlTaskContextStore, TaskContext
from .control_bridge_mapper import ControlBridgeMapper

class GrpcSpringBridgeClient:
    def __init__(self):
        # We need a dummy ROS node to read parameters before the adapter is created if needed,
        # but the adapter itself is a Node.
        self.ros_node = rclpy.create_node("grpc_spring_bridge_node")
        
        self.spring_host = self.ros_node.declare_parameter(
            "spring_grpc_host",
            "k14a208.p.ssafy.io:443",
        ).value
        self.robot_id = self.ros_node.declare_parameter("robot_id", "ROBOT-01").value
        self.reconnect_max_delay_sec = float(self.ros_node.declare_parameter("reconnect_max_delay_sec", 30.0).value)
        self.use_secure_channel = bool(
            self.ros_node.declare_parameter("use_secure_channel", True).value
        )
        self.context_store = ControlTaskContextStore()
        self.adapter = RosControlAdapter(on_event_callback=self._handle_ros_event)
        
        self.outbound_queue = queue.Queue()
        self._stop_event = threading.Event()
        self._connected = False
        self._active_task_id: Optional[str] = None
        self._task_lock = threading.Lock()

    def _handle_ros_event(self, ros_event):
        context = self.context_store.find_by_ros_request_id(ros_event.request_id)
        if context:
            spring_event = ControlBridgeMapper.ros_event_to_spring(ros_event, context)
            msg = bridge_proto.ControlPcMessage(task_event=spring_event)
            self.outbound_queue.put(msg)

    def _send_connect_message(self):
        conn = bridge_proto.ConnectMessage(robot_id=self.robot_id)
        msg = bridge_proto.ControlPcMessage(connect=conn)
        self.outbound_queue.put(msg)
        self.ros_node.get_logger().info(f"Sent ConnectMessage for {self.robot_id}")

    def _outbound_iterator(self):
        while not self._stop_event.is_set():
            try:
                msg = self.outbound_queue.get(timeout=1.0)
                yield msg
            except queue.Empty:
                continue

    def run(self):
        import grpc
        
        delay = 1.0
        while not self._stop_event.is_set():
            try:
                self.ros_node.get_logger().info(f"Connecting to Spring at {self.spring_host}...")
                
                if self.use_secure_channel:
                    # In a real scenario, you'd need credentials here
                    credentials = grpc.ssl_channel_credentials()
                    channel = grpc.secure_channel(self.spring_host, credentials)
                else:
                    channel = grpc.insecure_channel(self.spring_host)
                
                stub = bridge_proto._CLASSES[f"{bridge_proto.PACKAGE}.ControlBridgeServiceStub"](channel)
                
                # Reset delay on successful connection attempt (though stream call is lazy)
                delay = 1.0
                
                responses = stub.OpenControlChannel(self._outbound_iterator())
                
                # Immediately send connect message
                self._send_connect_message()
                self._connected = True
                
                for response in responses:
                    if response.HasField("submit_task"):
                        self._handle_submit_task(response.submit_task)
                
                self.ros_node.get_logger().warn("Stream closed by server.")
            except Exception as e:
                self.ros_node.get_logger().error(f"gRPC Error: {e}")
            finally:
                self._connected = False
                if 'channel' in locals():
                    channel.close()
            
            if not self._stop_event.is_set():
                self.ros_node.get_logger().info(f"Reconnecting in {delay:.1f}s...")
                time.sleep(delay)
                delay = min(self.reconnect_max_delay_sec, delay * 1.5)

    def _handle_submit_task(self, request):
        cid = request.control_request_id
        mid = request.mission_id
        tt = request.task_type
        
        self.ros_node.get_logger().info(f"Received task: {tt} ({cid})")

        # Official supported types check
        if tt not in ["PICK_AND_DELIVER", "RETURN_HOME", "EMERGENCY_STOP"]:
            self.ros_node.get_logger().error(f"Unsupported task_type: {tt}")
            self._send_error(cid, mid, tt, "UNSUPPORTED_TASK", f"Task type {tt} is not supported by this bridge.")
            return

        with self._task_lock:
            if tt != "EMERGENCY_STOP" and self._active_task_id is not None:
                self.ros_node.get_logger().warn(f"Robot busy with {self._active_task_id}. Rejecting {cid}.")
                self._send_error(cid, mid, tt, "ROBOT_NOT_READY", "Another task is already running.")
                return
            
            if tt != "EMERGENCY_STOP":
                self._active_task_id = cid

        # Create Context
        context = TaskContext(
            control_request_id=cid,
            mission_id=mid,
            request_id=request.request_id,
            session_id=request.session_id,
            robot_id=self.robot_id,
            task_type=tt,
            ros_request_id=cid, # Mapping CID to ROS RID
            ros_session_id=str(request.session_id)
        )
        self.context_store.save(context)

        # ROS Call
        ros_req = ControlBridgeMapper.spring_to_ros_request(request)
        
        if not self.adapter.wait_for_service():
            self._send_error(cid, mid, tt, "SERVICE_UNAVAILABLE", "ROS /control_task service not available.")
            self._clear_active_task(cid)
            return

        def on_done(ros_res):
            self.ros_node.get_logger().info(f"Task finished: {cid}, status: {ros_res.task_status}")
            spring_event = ControlBridgeMapper.ros_response_to_spring_event(ros_res, context)
            self.outbound_queue.put(bridge_proto.ControlPcMessage(task_event=spring_event))
            self._clear_active_task(cid)

        self.adapter.call_task_async(ros_req, on_done)

    def _clear_active_task(self, cid):
        with self._task_lock:
            if self._active_task_id == cid:
                self._active_task_id = None

    def _send_error(self, cid, mid, tt, code, msg):
        err_event = ControlBridgeMapper.internal_error_to_spring_event(cid, mid, self.robot_id, tt, code, msg)
        self.outbound_queue.put(bridge_proto.ControlPcMessage(task_event=err_event))

    def stop(self):
        self._stop_event.set()
        self.ros_node.destroy_node()
        self.adapter.destroy_node()

def main(args=None):
    rclpy.init(args=args)
    client = GrpcSpringBridgeClient()
    
    executor = MultiThreadedExecutor()
    executor.add_node(client.adapter)
    
    bridge_thread = threading.Thread(target=client.run, daemon=True)
    bridge_thread.start()
    
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        client.stop()
        executor.shutdown()
        rclpy.shutdown()

if __name__ == "__main__":
    main()
