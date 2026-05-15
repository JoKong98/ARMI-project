#!/usr/bin/env python3
import argparse
import sys
import threading
import time
from typing import Optional

from google.protobuf.json_format import MessageToJson

from parametric_arm_control import grpc_control_task_proto as proto


def _import_grpc():
    try:
        import grpc
    except ImportError:
        print(
            "grpcio is not installed. Install it on the control PC with:\n"
            "  sudo apt install python3-grpcio\n"
            "Then rebuild/source the workspace if needed.",
            file=sys.stderr,
        )
        return None
    return grpc


def _make_channel(grpc, address: str):
    return grpc.insecure_channel(address)


def _rpc_path(method_name: str) -> str:
    return f"/{proto.SERVICE_NAME}/{method_name}"


def _print_message(message) -> None:
    print(MessageToJson(message, preserving_proto_field_name=True).rstrip())


def _make_control_task_request(args):
    request = proto.ControlTaskRequest()
    request.request_id = args.request_id or f"grpc-cli-{int(time.time())}"
    request.session_id = args.session_id
    request.task_type = args.task_type
    request.target_item = args.target_item
    request.delivery_zone = args.delivery_zone
    request.delivery_position.x = args.x
    request.delivery_position.y = args.y
    request.delivery_position.z = args.z
    request.delivery_z_is_surface = args.delivery_z_is_surface
    request.timeout_sec = args.timeout_sec
    request.max_retries = args.max_retries
    request.execute = args.execute
    return request


def _make_submit_call(channel):
    return channel.unary_unary(
        _rpc_path("SubmitTask"),
        request_serializer=lambda message: message.SerializeToString(),
        response_deserializer=proto.ControlTaskResponse.FromString,
    )


def _make_stream_call(channel):
    return channel.unary_stream(
        _rpc_path("StreamTaskEvents"),
        request_serializer=lambda message: message.SerializeToString(),
        response_deserializer=proto.ControlTaskEvent.FromString,
    )


def _health(args) -> int:
    grpc = _import_grpc()
    if grpc is None:
        return 2
    with _make_channel(grpc, args.address) as channel:
        call = channel.unary_unary(
            _rpc_path("Health"),
            request_serializer=lambda message: message.SerializeToString(),
            response_deserializer=proto.HealthResponse.FromString,
        )
        try:
            response = call(proto.HealthRequest(), timeout=args.timeout)
        except grpc.RpcError as error:
            print(f"Health RPC failed: {error}", file=sys.stderr)
            return 2
    _print_message(response)
    return 0 if response.ready else 1


def _submit(args) -> int:
    grpc = _import_grpc()
    if grpc is None:
        return 2
    request = _make_control_task_request(args)

    with _make_channel(grpc, args.address) as channel:
        call = _make_submit_call(channel)
        try:
            response = call(request, timeout=args.rpc_timeout)
        except grpc.RpcError as error:
            print(f"SubmitTask RPC failed: {error}", file=sys.stderr)
            return 2
    _print_message(response)
    return 0 if response.success else 2


def _submit_watch(args) -> int:
    grpc = _import_grpc()
    if grpc is None:
        return 2

    request = _make_control_task_request(args)
    event_filter = proto.TaskEventFilter()
    event_filter.request_id = request.request_id
    event_filter.session_id = request.session_id

    stop_event = threading.Event()
    stream_error = []
    stream_call_holder = {"call": None}

    def stream_worker(channel) -> None:
        call = _make_stream_call(channel)
        timeout = args.stream_timeout
        if timeout is None:
            timeout = max(args.rpc_timeout + args.stream_tail_sec, request.timeout_sec + 20.0)
        try:
            stream_call = call(event_filter, timeout=timeout)
            stream_call_holder["call"] = stream_call
            for event in stream_call:
                print("event:", end=" ")
                _print_message(event)
                if stop_event.is_set():
                    break
        except grpc.RpcError as error:
            if stop_event.is_set() or error.code() == grpc.StatusCode.CANCELLED:
                return
            if error.code() == grpc.StatusCode.DEADLINE_EXCEEDED:
                return
            stream_error.append(error)

    with _make_channel(grpc, args.address) as stream_channel, _make_channel(
        grpc, args.address
    ) as submit_channel:
        thread = threading.Thread(target=stream_worker, args=(stream_channel,), daemon=True)
        thread.start()
        time.sleep(max(0.0, args.stream_warmup_sec))

        call = _make_submit_call(submit_channel)
        try:
            response = call(request, timeout=args.rpc_timeout)
        except grpc.RpcError as error:
            stop_event.set()
            stream_call = stream_call_holder.get("call")
            if stream_call is not None:
                stream_call.cancel()
            thread.join(timeout=1.0)
            print(f"SubmitTask RPC failed: {error}", file=sys.stderr)
            return 2

        print("response:", end=" ")
        _print_message(response)

        if args.stream_tail_sec > 0.0:
            time.sleep(args.stream_tail_sec)
        stop_event.set()
        stream_call = stream_call_holder.get("call")
        if stream_call is not None:
            stream_call.cancel()
        thread.join(timeout=1.0)

    if stream_error:
        print(f"StreamTaskEvents RPC failed: {stream_error[0]}", file=sys.stderr)
        return 2
    return 0 if response.success else 2


def _stream(args) -> int:
    grpc = _import_grpc()
    if grpc is None:
        return 2
    request = proto.TaskEventFilter()
    request.request_id = args.request_id
    request.session_id = args.session_id

    deadline = time.monotonic() + args.duration if args.duration > 0.0 else None
    count = 0
    rpc_timeout = args.rpc_timeout
    if rpc_timeout is None and args.duration > 0.0:
        rpc_timeout = args.duration + 2.0
    with _make_channel(grpc, args.address) as channel:
        call = _make_stream_call(channel)
        try:
            for event in call(request, timeout=rpc_timeout):
                _print_message(event)
                count += 1
                if args.limit > 0 and count >= args.limit:
                    return 0
                if deadline is not None and time.monotonic() >= deadline:
                    return 0
        except grpc.RpcError as error:
            if error.code() == grpc.StatusCode.DEADLINE_EXCEEDED:
                return 0
            print(f"StreamTaskEvents RPC failed: {error}", file=sys.stderr)
            return 2
    return 0


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--address",
        default="localhost:50051",
        help="gRPC server address, for example localhost:50051.",
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Small gRPC client for the parametric arm ControlTaskService."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    health = subparsers.add_parser("health", help="Check gRPC adapter readiness.")
    _add_common(health)
    health.add_argument("--timeout", type=float, default=3.0)
    health.set_defaults(func=_health)

    submit = subparsers.add_parser("submit", help="Submit one control task.")
    _add_common(submit)
    submit.add_argument("--request-id", default="")
    submit.add_argument("--session-id", default="grpc-cli")
    submit.add_argument("--task-type", default="PICK_AND_DELIVER")
    submit.add_argument("--target-item", default="bottle")
    submit.add_argument("--delivery-zone", default="patient_hand_zone")
    submit.add_argument("--x", type=float, default=0.0)
    submit.add_argument("--y", type=float, default=0.0)
    submit.add_argument("--z", type=float, default=0.0)
    submit.add_argument("--delivery-z-is-surface", action="store_true", default=True)
    submit.add_argument(
        "--delivery-z-as-point",
        dest="delivery_z_is_surface",
        action="store_false",
        help="Treat delivery z as an exact point height instead of a surface height.",
    )
    submit.add_argument("--timeout-sec", type=float, default=45.0)
    submit.add_argument("--max-retries", type=int, default=0)
    submit.add_argument("--execute", action="store_true", default=False)
    submit.add_argument("--plan-only", dest="execute", action="store_false")
    submit.add_argument("--rpc-timeout", type=float, default=180.0)
    submit.set_defaults(func=_submit)

    submit_watch = subparsers.add_parser(
        "submit-watch",
        help="Submit one task and print matching StreamTaskEvents until the response returns.",
    )
    _add_common(submit_watch)
    submit_watch.add_argument("--request-id", default="")
    submit_watch.add_argument("--session-id", default="grpc-cli")
    submit_watch.add_argument("--task-type", default="PICK_AND_DELIVER")
    submit_watch.add_argument("--target-item", default="bottle")
    submit_watch.add_argument("--delivery-zone", default="patient_hand_zone")
    submit_watch.add_argument("--x", type=float, default=0.0)
    submit_watch.add_argument("--y", type=float, default=0.0)
    submit_watch.add_argument("--z", type=float, default=0.0)
    submit_watch.add_argument("--delivery-z-is-surface", action="store_true", default=True)
    submit_watch.add_argument(
        "--delivery-z-as-point",
        dest="delivery_z_is_surface",
        action="store_false",
        help="Treat delivery z as an exact point height instead of a surface height.",
    )
    submit_watch.add_argument("--timeout-sec", type=float, default=45.0)
    submit_watch.add_argument("--max-retries", type=int, default=0)
    submit_watch.add_argument("--execute", action="store_true", default=False)
    submit_watch.add_argument("--plan-only", dest="execute", action="store_false")
    submit_watch.add_argument("--rpc-timeout", type=float, default=180.0)
    submit_watch.add_argument(
        "--stream-timeout",
        type=float,
        default=None,
        help="Optional total timeout for the event stream RPC.",
    )
    submit_watch.add_argument(
        "--stream-warmup-sec",
        type=float,
        default=0.2,
        help="Short delay after opening the stream before submitting the task.",
    )
    submit_watch.add_argument(
        "--stream-tail-sec",
        type=float,
        default=0.5,
        help="How long to keep the stream open after SubmitTask returns.",
    )
    submit_watch.set_defaults(func=_submit_watch)

    stream = subparsers.add_parser("stream", help="Stream task status events.")
    _add_common(stream)
    stream.add_argument("--request-id", default="")
    stream.add_argument("--session-id", default="")
    stream.add_argument("--duration", type=float, default=0.0)
    stream.add_argument("--limit", type=int, default=0)
    stream.add_argument("--rpc-timeout", type=float, default=None)
    stream.set_defaults(func=_stream)

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
