#!/usr/bin/env python3
from google.protobuf import descriptor_pb2, message_factory


PACKAGE = "parametric_arm.control.v1"
SERVICE_NAME = f"{PACKAGE}.ControlTaskService"


def _field(message, name, number, field_type, type_name=""):
    item = message.field.add()
    item.name = name
    item.number = number
    item.label = descriptor_pb2.FieldDescriptorProto.LABEL_OPTIONAL
    item.type = field_type
    if type_name:
        item.type_name = type_name
    return item


def _build_descriptor():
    file_descriptor = descriptor_pb2.FileDescriptorProto()
    file_descriptor.name = "control_task.proto"
    file_descriptor.package = PACKAGE
    file_descriptor.syntax = "proto3"

    point = file_descriptor.message_type.add()
    point.name = "Point"
    _field(point, "x", 1, descriptor_pb2.FieldDescriptorProto.TYPE_DOUBLE)
    _field(point, "y", 2, descriptor_pb2.FieldDescriptorProto.TYPE_DOUBLE)
    _field(point, "z", 3, descriptor_pb2.FieldDescriptorProto.TYPE_DOUBLE)

    request = file_descriptor.message_type.add()
    request.name = "ControlTaskRequest"
    _field(request, "request_id", 1, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(request, "session_id", 2, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(request, "task_type", 3, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(request, "target_item", 4, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(request, "delivery_zone", 5, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(
        request,
        "delivery_position",
        6,
        descriptor_pb2.FieldDescriptorProto.TYPE_MESSAGE,
        f".{PACKAGE}.Point",
    )
    _field(
        request, "delivery_z_is_surface", 7, descriptor_pb2.FieldDescriptorProto.TYPE_BOOL
    )
    _field(request, "timeout_sec", 8, descriptor_pb2.FieldDescriptorProto.TYPE_DOUBLE)
    _field(request, "max_retries", 9, descriptor_pb2.FieldDescriptorProto.TYPE_INT32)
    _field(request, "execute", 10, descriptor_pb2.FieldDescriptorProto.TYPE_BOOL)

    response = file_descriptor.message_type.add()
    response.name = "ControlTaskResponse"
    _field(response, "success", 1, descriptor_pb2.FieldDescriptorProto.TYPE_BOOL)
    _field(response, "result", 2, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(response, "task_status", 3, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(response, "error_code", 4, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(response, "message", 5, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(response, "selected_label", 6, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(response, "selected_score", 7, descriptor_pb2.FieldDescriptorProto.TYPE_FLOAT)
    _field(
        response,
        "selected_position",
        8,
        descriptor_pb2.FieldDescriptorProto.TYPE_MESSAGE,
        f".{PACKAGE}.Point",
    )
    _field(response, "snapshot_path", 9, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(response, "retry_count", 10, descriptor_pb2.FieldDescriptorProto.TYPE_INT32)
    _field(
        response,
        "execution_time_ms",
        11,
        descriptor_pb2.FieldDescriptorProto.TYPE_INT64,
    )
    _field(response, "selected_grasp_type", 12, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(response, "selected_grasp_quality", 13, descriptor_pb2.FieldDescriptorProto.TYPE_FLOAT)
    _field(response, "selected_grasp_source", 14, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(response, "plan_mode", 15, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)

    event_filter = file_descriptor.message_type.add()
    event_filter.name = "TaskEventFilter"
    _field(event_filter, "request_id", 1, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event_filter, "session_id", 2, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)

    event = file_descriptor.message_type.add()
    event.name = "ControlTaskEvent"
    _field(event, "timestamp_unix_ms", 1, descriptor_pb2.FieldDescriptorProto.TYPE_INT64)
    _field(event, "request_id", 2, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "session_id", 3, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "task_type", 4, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "task_status", 5, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "current_step", 6, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "progress_percent", 7, descriptor_pb2.FieldDescriptorProto.TYPE_FLOAT)
    _field(event, "message", 8, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "error_code", 9, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "selected_label", 10, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "selected_score", 11, descriptor_pb2.FieldDescriptorProto.TYPE_FLOAT)
    _field(
        event,
        "selected_position",
        12,
        descriptor_pb2.FieldDescriptorProto.TYPE_MESSAGE,
        f".{PACKAGE}.Point",
    )
    _field(event, "snapshot_path", 13, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "retry_count", 14, descriptor_pb2.FieldDescriptorProto.TYPE_INT32)
    _field(event, "selected_grasp_type", 15, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "selected_grasp_quality", 16, descriptor_pb2.FieldDescriptorProto.TYPE_FLOAT)
    _field(event, "selected_grasp_source", 17, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "plan_mode", 18, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)

    health_request = file_descriptor.message_type.add()
    health_request.name = "HealthRequest"

    health_response = file_descriptor.message_type.add()
    health_response.name = "HealthResponse"
    _field(health_response, "ready", 1, descriptor_pb2.FieldDescriptorProto.TYPE_BOOL)
    _field(health_response, "message", 2, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)

    service = file_descriptor.service.add()
    service.name = "ControlTaskService"
    method = service.method.add()
    method.name = "SubmitTask"
    method.input_type = f".{PACKAGE}.ControlTaskRequest"
    method.output_type = f".{PACKAGE}.ControlTaskResponse"
    method = service.method.add()
    method.name = "StreamTaskEvents"
    method.input_type = f".{PACKAGE}.TaskEventFilter"
    method.output_type = f".{PACKAGE}.ControlTaskEvent"
    method.server_streaming = True
    method = service.method.add()
    method.name = "Health"
    method.input_type = f".{PACKAGE}.HealthRequest"
    method.output_type = f".{PACKAGE}.HealthResponse"

    return file_descriptor


_CLASSES = message_factory.GetMessages([_build_descriptor()])

Point = _CLASSES[f"{PACKAGE}.Point"]
ControlTaskRequest = _CLASSES[f"{PACKAGE}.ControlTaskRequest"]
ControlTaskResponse = _CLASSES[f"{PACKAGE}.ControlTaskResponse"]
TaskEventFilter = _CLASSES[f"{PACKAGE}.TaskEventFilter"]
ControlTaskEvent = _CLASSES[f"{PACKAGE}.ControlTaskEvent"]
HealthRequest = _CLASSES[f"{PACKAGE}.HealthRequest"]
HealthResponse = _CLASSES[f"{PACKAGE}.HealthResponse"]
