#!/usr/bin/env python3
from google.protobuf import descriptor_pb2, message_factory

PACKAGE = "parametric_arm.control.v1"
SERVICE_NAME = f"{PACKAGE}.ControlBridgeService"

def _field(message, name, number, field_type, label=descriptor_pb2.FieldDescriptorProto.LABEL_OPTIONAL, type_name=""):
    item = message.field.add()
    item.name = name
    item.number = number
    item.label = label
    item.type = field_type
    if type_name:
        item.type_name = type_name
    return item

def _build_descriptor():
    file_descriptor = descriptor_pb2.FileDescriptorProto()
    file_descriptor.name = "control_bridge.proto"
    file_descriptor.package = PACKAGE
    file_descriptor.syntax = "proto3"

    # Point
    point = file_descriptor.message_type.add()
    point.name = "Point"
    _field(point, "x", 1, descriptor_pb2.FieldDescriptorProto.TYPE_DOUBLE)
    _field(point, "y", 2, descriptor_pb2.FieldDescriptorProto.TYPE_DOUBLE)
    _field(point, "z", 3, descriptor_pb2.FieldDescriptorProto.TYPE_DOUBLE)

    # ConnectMessage
    connect = file_descriptor.message_type.add()
    connect.name = "ConnectMessage"
    _field(connect, "robot_id", 1, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)

    # SubmitTaskRequest
    submit = file_descriptor.message_type.add()
    submit.name = "SubmitTaskRequest"
    _field(submit, "control_request_id", 1, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(submit, "mission_id", 2, descriptor_pb2.FieldDescriptorProto.TYPE_INT64)
    _field(submit, "request_id", 3, descriptor_pb2.FieldDescriptorProto.TYPE_INT64)
    _field(submit, "session_id", 4, descriptor_pb2.FieldDescriptorProto.TYPE_INT64)
    _field(submit, "tablet_id", 5, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(submit, "patient_id", 6, descriptor_pb2.FieldDescriptorProto.TYPE_INT64)
    _field(submit, "bed_station_id", 7, descriptor_pb2.FieldDescriptorProto.TYPE_INT64)
    _field(submit, "robot_id", 8, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(submit, "task_type", 9, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(submit, "target_item", 10, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(submit, "delivery_zone", 11, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(submit, "delivery_position", 12, descriptor_pb2.FieldDescriptorProto.TYPE_MESSAGE, type_name=f".{PACKAGE}.Point")
    _field(submit, "delivery_z_is_surface", 13, descriptor_pb2.FieldDescriptorProto.TYPE_BOOL)
    _field(submit, "timeout_sec", 14, descriptor_pb2.FieldDescriptorProto.TYPE_INT32)
    _field(submit, "max_retries", 15, descriptor_pb2.FieldDescriptorProto.TYPE_INT32)
    _field(submit, "plan_only", 16, descriptor_pb2.FieldDescriptorProto.TYPE_BOOL)
    _field(submit, "plan_mode", 17, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)

    # ControlTaskEvent
    event = file_descriptor.message_type.add()
    event.name = "ControlTaskEvent"
    _field(event, "timestamp_unix_ms", 1, descriptor_pb2.FieldDescriptorProto.TYPE_INT64)
    _field(event, "control_request_id", 2, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "mission_id", 3, descriptor_pb2.FieldDescriptorProto.TYPE_INT64)
    _field(event, "robot_id", 4, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "task_type", 5, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "task_status", 6, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "current_step", 7, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "progress_percent", 8, descriptor_pb2.FieldDescriptorProto.TYPE_FLOAT)
    _field(event, "message", 9, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "error_code", 10, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "selected_label", 11, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "selected_score", 12, descriptor_pb2.FieldDescriptorProto.TYPE_FLOAT)
    _field(event, "selected_position", 13, descriptor_pb2.FieldDescriptorProto.TYPE_MESSAGE, type_name=f".{PACKAGE}.Point")
    _field(event, "selected_grasp_type", 14, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "selected_grasp_quality", 15, descriptor_pb2.FieldDescriptorProto.TYPE_FLOAT)
    _field(event, "selected_grasp_source", 16, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "plan_mode", 17, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "snapshot_path", 18, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "retry_count", 19, descriptor_pb2.FieldDescriptorProto.TYPE_INT32)
    _field(event, "result", 20, descriptor_pb2.FieldDescriptorProto.TYPE_STRING)
    _field(event, "execution_time_ms", 21, descriptor_pb2.FieldDescriptorProto.TYPE_INT64)

    # ControlPcMessage
    cpcm = file_descriptor.message_type.add()
    cpcm.name = "ControlPcMessage"
    oneof = cpcm.oneof_decl.add()
    oneof.name = "msg"
    _field(cpcm, "connect", 1, descriptor_pb2.FieldDescriptorProto.TYPE_MESSAGE, type_name=f".{PACKAGE}.ConnectMessage")
    cpcm.field[-1].oneof_index = 0
    _field(cpcm, "task_event", 2, descriptor_pb2.FieldDescriptorProto.TYPE_MESSAGE, type_name=f".{PACKAGE}.ControlTaskEvent")
    cpcm.field[-1].oneof_index = 0

    # SpringMessage
    sm = file_descriptor.message_type.add()
    sm.name = "SpringMessage"
    oneof = sm.oneof_decl.add()
    oneof.name = "msg"
    _field(sm, "submit_task", 1, descriptor_pb2.FieldDescriptorProto.TYPE_MESSAGE, type_name=f".{PACKAGE}.SubmitTaskRequest")
    sm.field[-1].oneof_index = 0

    # Service
    service = file_descriptor.service.add()
    service.name = "ControlBridgeService"
    method = service.method.add()
    method.name = "OpenControlChannel"
    method.input_type = f".{PACKAGE}.ControlPcMessage"
    method.output_type = f".{PACKAGE}.SpringMessage"
    method.client_streaming = True
    method.server_streaming = True

    return file_descriptor

_CLASSES = message_factory.GetMessages([_build_descriptor()])

Point = _CLASSES[f"{PACKAGE}.Point"]
ConnectMessage = _CLASSES[f"{PACKAGE}.ConnectMessage"]
SubmitTaskRequest = _CLASSES[f"{PACKAGE}.SubmitTaskRequest"]
ControlTaskEvent = _CLASSES[f"{PACKAGE}.ControlTaskEvent"]
ControlPcMessage = _CLASSES[f"{PACKAGE}.ControlPcMessage"]
SpringMessage = _CLASSES[f"{PACKAGE}.SpringMessage"]
