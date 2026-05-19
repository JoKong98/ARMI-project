#!/usr/bin/env python3
import argparse
import queue
import shlex
import sys
import threading
import time
from concurrent import futures
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import grpc

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from parametric_arm.control.v1 import control_task_pb2 as bridge_pb2
from parametric_arm.control.v1 import control_task_pb2_grpc as bridge_pb2_grpc


@dataclass
class ClientConnection:
    name: str
    outbound: queue.Queue = field(default_factory=queue.Queue)
    robot_id: str = ""
    connected_at: float = field(default_factory=time.time)


class FakeSpringServer(bridge_pb2_grpc.ControlBridgeServiceServicer):
    def __init__(self):
        self._lock = threading.Lock()
        self._clients: dict[str, ClientConnection] = {}
        self._latest_client_name = ""
        self._next_client_index = 1
        self._next_mission_id = 1
        self._next_session_id = 1

    def OpenControlChannel(self, request_iterator, context):
        client = self._register_client()
        print(f"\n[server] Control PC connected: {client.name}")

        reader = threading.Thread(
            target=self._read_control_pc_messages,
            args=(client, request_iterator),
            daemon=True,
        )
        reader.start()

        try:
            while context.is_active():
                try:
                    yield client.outbound.get(timeout=0.5)
                except queue.Empty:
                    continue
        finally:
            self._unregister_client(client.name)
            print(f"\n[server] Control PC disconnected: {client.name}")

    def _register_client(self) -> ClientConnection:
        with self._lock:
            name = f"client-{self._next_client_index}"
            self._next_client_index += 1
            client = ClientConnection(name=name)
            self._clients[name] = client
            self._latest_client_name = name
            return client

    def _unregister_client(self, name: str) -> None:
        with self._lock:
            self._clients.pop(name, None)
            if self._latest_client_name == name:
                self._latest_client_name = next(reversed(self._clients), "")

    def _read_control_pc_messages(self, client: ClientConnection, request_iterator) -> None:
        try:
            for msg in request_iterator:
                if msg.HasField("connect"):
                    client.robot_id = msg.connect.robot_id.strip()
                    print(
                        f"\n[connect] {client.name} robot_id={client.robot_id or '<empty>'}"
                    )
                elif msg.HasField("task_event"):
                    self._print_task_event(msg.task_event)
                else:
                    print(f"\n[event] {client.name} sent empty/unknown message.")
        except grpc.RpcError as error:
            print(f"\n[server] Read stream error from {client.name}: {error}")
        except Exception as error:
            print(f"\n[server] Unexpected read error from {client.name}: {error}")

    def _print_task_event(self, event) -> None:
        cid = event.control_request_id or "<none>"
        status = event.task_status or "<none>"
        step = event.current_step or "<none>"
        result = event.result or "<none>"
        error_code = event.error_code or "<none>"
        # print(
        #     "\n[event] "
        #     f"cid={cid} mission={event.mission_id} robot={event.robot_id or '<none>'} "
        #     f"status={status} step={step} progress={event.progress_percent:.1f} "
        #     f"result={result} error={error_code} msg={event.message}"
        # )

    def list_clients(self) -> list[ClientConnection]:
        with self._lock:
            return list(self._clients.values())

    def selected_client(self, selected_robot_id: str = "") -> Optional[ClientConnection]:
        with self._lock:
            if selected_robot_id:
                for client in self._clients.values():
                    if client.robot_id == selected_robot_id:
                        return client
                return None
            if self._latest_client_name:
                return self._clients.get(self._latest_client_name)
            return next(iter(self._clients.values()), None)

    def send_task(
        self,
        task_type: str,
        target_item: str = "",
        delivery_zone: str = "",
        timeout_sec: int = 120,
        max_retries: int = 0,
        plan_only: bool = False,
        selected_robot_id: str = "",
    ) -> Optional[str]:
        client = self.selected_client(selected_robot_id)
        if client is None:
            print("[send] No connected Control PC client.")
            return None

        robot_id = client.robot_id or selected_robot_id or "ROB-001"
        with self._lock:
            mission_id = self._next_mission_id
            self._next_mission_id += 1
            session_id = self._next_session_id

        control_request_id = f"fake-{mission_id:04d}-{int(time.time())}"
        request = bridge_pb2.SubmitTaskRequest(
            control_request_id=control_request_id,
            mission_id=mission_id,
            session_id=session_id,
            robot_id=robot_id,
            task_type=task_type.strip().upper(),
            target_item=target_item.strip(),
            delivery_zone=delivery_zone.strip(),
            delivery_z_is_surface=True,
            timeout_sec=int(timeout_sec),
            max_retries=int(max_retries),
            plan_only=bool(plan_only),
            plan_mode="plan_only" if plan_only else "execute",
        )

        client.outbound.put(bridge_pb2.SpringMessage(submit_task=request))
        print(
            "[send] "
            f"{request.task_type} cid={control_request_id} mission={mission_id} "
            f"robot={robot_id} target={request.target_item or '<none>'} "
            f"zone={request.delivery_zone or '<none>'} "
            f"mode={request.plan_mode} retries={request.max_retries}"
        )
        return control_request_id


def print_help() -> None:
    print(
        """
Commands:
  clients
      Show connected Control PC clients.
  robot <robot_id>
      Select a robot id for later commands. Empty selection sends to latest client.
  plan on|off
      Toggle plan-only mode. Default is off, so commands execute.
  retry <n>
      Set max_retries for later tasks.
  timeout <sec>
      Set task timeout_sec for later tasks.
  pick <target_item> [delivery_zone]
      Send PICK_AND_DELIVER. Example: pick cup patient_hand_zone
  return <target_item>
      Send RETURN_OBJECT_TO_ORIGIN. Example: return bottles
  home
      Send RETURN_HOME.
  estop
      Send EMERGENCY_STOP.
  task <task_type> [target_item] [delivery_zone]
      Send an arbitrary supported task type.
  help
      Show this help.
  quit
      Stop the fake server.
""".strip()
    )


def command_loop(server: FakeSpringServer) -> None:
    selected_robot_id = ""
    plan_only = False
    timeout_sec = 120
    max_retries = 0

    print_help()
    while True:
        try:
            line = input("\nfake-spring> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return

        if not line:
            continue

        try:
            parts = shlex.split(line)
        except ValueError as error:
            print(f"[cmd] Parse error: {error}")
            continue

        command = parts[0].casefold()
        args = parts[1:]

        if command in {"quit", "exit"}:
            return
        if command == "help":
            print_help()
            continue
        if command == "clients":
            clients = server.list_clients()
            if not clients:
                print("[clients] none")
                continue
            for client in clients:
                age = time.time() - client.connected_at
                marker = "*" if client.robot_id == selected_robot_id else " "
                print(
                    f"[clients]{marker} {client.name} "
                    f"robot_id={client.robot_id or '<pending-connect>'} age={age:.1f}s"
                )
            continue
        if command == "robot":
            selected_robot_id = args[0] if args else ""
            print(f"[config] selected robot={selected_robot_id or '<latest-client>'}")
            continue
        if command == "plan":
            if not args or args[0].casefold() not in {"on", "off", "true", "false", "1", "0"}:
                print("[cmd] Usage: plan on|off")
                continue
            plan_only = args[0].casefold() in {"on", "true", "1"}
            print(f"[config] plan_only={plan_only}")
            continue
        if command == "retry":
            try:
                max_retries = max(0, int(args[0]))
            except (IndexError, ValueError):
                print("[cmd] Usage: retry <n>")
                continue
            print(f"[config] max_retries={max_retries}")
            continue
        if command == "timeout":
            try:
                timeout_sec = max(1, int(float(args[0])))
            except (IndexError, ValueError):
                print("[cmd] Usage: timeout <sec>")
                continue
            print(f"[config] timeout_sec={timeout_sec}")
            continue

        if command == "pick":
            target_item = args[0] if args else "cup"
            delivery_zone = args[1] if len(args) > 1 else "patient_hand_zone"
            server.send_task(
                "PICK_AND_DELIVER",
                target_item=target_item,
                delivery_zone=delivery_zone,
                timeout_sec=timeout_sec,
                max_retries=max_retries,
                plan_only=plan_only,
                selected_robot_id=selected_robot_id,
            )
            continue

        if command in {"return", "return-origin", "return_object"}:
            target_item = args[0] if args else "cup"
            server.send_task(
                "RETURN_OBJECT_TO_ORIGIN",
                target_item=target_item,
                timeout_sec=timeout_sec,
                max_retries=max_retries,
                plan_only=plan_only,
                selected_robot_id=selected_robot_id,
            )
            continue

        if command == "home":
            server.send_task(
                "RETURN_HOME",
                timeout_sec=timeout_sec,
                plan_only=plan_only,
                selected_robot_id=selected_robot_id,
            )
            continue

        if command == "estop":
            server.send_task(
                "EMERGENCY_STOP",
                timeout_sec=timeout_sec,
                selected_robot_id=selected_robot_id,
            )
            continue

        if command == "task":
            if not args:
                print("[cmd] Usage: task <task_type> [target_item] [delivery_zone]")
                continue
            server.send_task(
                args[0],
                target_item=args[1] if len(args) > 1 else "",
                delivery_zone=args[2] if len(args) > 2 else "",
                timeout_sec=timeout_sec,
                max_retries=max_retries,
                plan_only=plan_only,
                selected_robot_id=selected_robot_id,
            )
            continue

        print(f"[cmd] Unknown command: {command}. Type 'help'.")


def serve(port: int) -> None:
    fake_server = FakeSpringServer()
    grpc_server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    bridge_pb2_grpc.add_ControlBridgeServiceServicer_to_server(fake_server, grpc_server)
    grpc_server.add_insecure_port(f"[::]:{port}")
    grpc_server.start()
    print(f"Fake Spring Server listening on {port}")

    try:
        command_loop(fake_server)
    finally:
        print("Stopping fake Spring Server...")
        grpc_server.stop(grace=1.0).wait()


def main() -> int:
    parser = argparse.ArgumentParser(description="Interactive fake Spring gRPC server.")
    parser.add_argument("--port", type=int, default=50051)
    args = parser.parse_args()
    serve(args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
