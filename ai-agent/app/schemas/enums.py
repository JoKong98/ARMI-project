from __future__ import annotations

from enum import StrEnum


class TaskType(StrEnum):
    ROBOT_ACTION = "ROBOT_ACTION"
    SMALL_TALK = "SMALL_TALK"
    INFO_REQUEST = "INFO_REQUEST"
    NURSE_CALL = "NURSE_CALL"
    STAFF_MESSAGE = "STAFF_MESSAGE"
    SYSTEM_CONTROL = "SYSTEM_CONTROL"
    FALLBACK = "FALLBACK"


class Intent(StrEnum):
    DELIVER_OBJECT = "DELIVER_OBJECT"
    RETURN_HOME = "RETURN_HOME"
    EMERGENCY_STOP = "EMERGENCY_STOP"
    CALL_NURSE = "CALL_NURSE"
    SMALL_TALK = "SMALL_TALK"
    INFO_REQUEST = "INFO_REQUEST"
    SAVE_STAFF_MESSAGE = "SAVE_STAFF_MESSAGE"
    UNKNOWN = "UNKNOWN"


class AgentStateStatus(StrEnum):
    SUCCESS = "SUCCESS"
    FALLBACK = "FALLBACK"
    POLICY_BLOCKED = "POLICY_BLOCKED"
    ERROR = "ERROR"
    PARTIAL_SUCCESS = "PARTIAL_SUCCESS"


class FinalReason(StrEnum):
    SUCCESS = "SUCCESS"
    FALLBACK = "FALLBACK"
    POLICY_BLOCKED = "POLICY_BLOCKED"
    ERROR = "ERROR"
    PARTIAL_SUCCESS = "PARTIAL_SUCCESS"
    LOOP_LIMIT = "LOOP_LIMIT"


class NextAction(StrEnum):
    GET_RECENT_CONTEXT = "GET_RECENT_CONTEXT"
    WEB_SEARCH = "WEB_SEARCH"
    BUILD_PAYLOAD = "BUILD_PAYLOAD"
    GENERATE_ANSWER = "GENERATE_ANSWER"
    REFLECT = "REFLECT"
    FINAL = "FINAL"
    FALLBACK = "FALLBACK"


class RuntimeTool(StrEnum):
    GET_RECENT_CONTEXT = "GET_RECENT_CONTEXT"
    GET_OBJECT_POLICY = "GET_OBJECT_POLICY"
    WEB_SEARCH = "WEB_SEARCH"


class ActionType(StrEnum):
    SAVE_REQUEST_MISSION = "SAVE_REQUEST_MISSION"
    INVOKE_CONTROL_PC = "INVOKE_CONTROL_PC"
    SAVE_STAFF_MESSAGE = "SAVE_STAFF_MESSAGE"
    TRIGGER_NURSE_CALL = "TRIGGER_NURSE_CALL"


class ActionCategory(StrEnum):
    COMMAND = "COMMAND"
    SAVE = "SAVE"
    EVENT = "EVENT"


class ExecutionMode(StrEnum):
    SYNC = "SYNC"
    ASYNC = "ASYNC"


class PayloadRef(StrEnum):
    ROBOT_TASK_PAYLOAD = "robotTaskPayload"
    REQUEST_RECORD_PAYLOAD = "requestRecordPayload"
    STAFF_PAYLOAD = "staffPayload"
    NURSE_CALL_PAYLOAD = "nurseCallPayload"
    SYSTEM_CONTROL_PAYLOAD = "systemControlPayload"


class Channel(StrEnum):
    VOICE = "VOICE"
    TEXT = "TEXT"
    QUICK_BUTTON = "QUICK_BUTTON"


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ObjectPolicyDecision(StrEnum):
    ALLOWED = "ALLOWED"
    DANGEROUS = "DANGEROUS"


class SystemControlCommand(StrEnum):
    EMERGENCY_STOP = "EMERGENCY_STOP"
