from __future__ import annotations

import hashlib
import json
import logging
import os
from collections.abc import Mapping
from typing import Any

from app.monitoring.log_config import (
    LOG_PROFILE_PROD,
    detailed_node_logging_enabled,
    llm_detail_logging_enabled,
    log_profile,
    logging_enabled,
    slow_request_ms,
)

logger = logging.getLogger(__name__)

_LOG_INITIALIZED = False
NODE_INPUT_TEXT_LIMIT = 260
NODE_INPUT_SAMPLE_LIMIT = 2600
NODE_OUTPUT_TEXT_LIMIT = 260


def is_enabled() -> bool:
    return logging_enabled()


def initialize_loop_logging() -> None:
    global _LOG_INITIALIZED
    if not is_enabled() or _LOG_INITIALIZED:
        return
    _LOG_INITIALIZED = True
    if not logging.getLogger().handlers:
        logging.basicConfig(level=logging.INFO)

    if not _env_bool("AGENT_GCP_LOGGING_ENABLED", False):
        return

    try:
        from google.cloud import logging as gcp_logging
    except Exception:
        logger.debug("google.cloud.logging is not available. Fallback to local logs.")
        return

    project_id = os.getenv("GCP_LOGGING_PROJECT")
    try:
        client = gcp_logging.Client(project=project_id) if project_id else gcp_logging.Client()
        client.setup_logging(log_level=logging.INFO)
        logger.info(
            "GCP Logging connected for agent loop telemetry.",
            extra={"event": "agent.loop.telemetry_init"},
        )
    except Exception as exc:
        logger.warning(
            "Failed to initialize GCP Logging. Continue with local logs.",
            extra={"event": "agent.loop.telemetry_init_failed"},
            exc_info=exc,
        )


def log_plan_event(
    phase: str,
    request: Any,
    state: dict[str, Any] | None = None,
    *,
    elapsed_ms: int | None = None,
    success: bool | None = None,
    error: Exception | None = None,
) -> None:
    if not is_enabled():
        return
    profile = log_profile()
    if profile == LOG_PROFILE_PROD and phase == "start":
        return
    request_data = _as_mapping(request)
    event = {
        "event": f"agent.loop.plan.{phase}",
        "requestId": request_data.get("request_id"),
        "traceId": request_data.get("trace_id"),
        "channel": request_data.get("input_type") or request_data.get("channel"),
        "utteranceBytes": _size_bytes(str(request_data.get("utterance") or request_data.get("text") or "")),
        "utteranceChars": len(
            str(request_data.get("utterance") or request_data.get("text") or "")
        ),
        "conversationLen": len(request_data.get("conversation_history") or []),
    }
    if elapsed_ms is not None:
        event["elapsedMs"] = int(elapsed_ms)
    if success is not None:
        event["success"] = bool(success)
    if error is not None:
        event["errorType"] = type(error).__name__
        if profile != LOG_PROFILE_PROD:
            event["errorMessage"] = str(error)
    if state is not None:
        event.update(_state_core_fields(state))
        event["stateBytes"] = _json_size(_compact_state_for_logging(state))
        event["loopCount"] = int(state.get("loop_count", 0) or 0)
        event["loopTrace"] = ",".join(state.get("loop_trace", []))
    if profile == LOG_PROFILE_PROD:
        event.pop("sessionId", None)
        event.pop("patientId", None)
    if profile != LOG_PROFILE_PROD:
        event["sessionId"] = request_data.get("session_id")
        event["patientId"] = request_data.get("patient_id")

    is_slow = elapsed_ms is not None and elapsed_ms >= slow_request_ms()
    if profile == LOG_PROFILE_PROD and phase == "end":
        event["event"] = "agent.request.completed"
        event["nodeCount"] = len(state.get("loop_trace", [])) if state is not None else 0
        event["llmCallCount"] = int(state.get("llm_call_count", 0) or 0) if state else 0
        event["runtimeToolCallCount"] = (
            int(state.get("runtime_tool_call_count", 0) or 0) if state else 0
        )
        event["finalReason"] = state.get("final_reason") if state else None
        event["slow"] = is_slow
        log_method = logger.warning if is_slow or success is False else logger.info
        log_method("agent.request.completed", extra=event)
        return

    logger.info("agent.loop.plan.%s", phase, extra=event)


def log_node_input(node_name: str, state: dict[str, Any], *, elapsed_ms: int | None = None) -> None:
    if not is_enabled() or not detailed_node_logging_enabled():
        return
    node_input_snapshot = _node_input_snapshot(node_name=node_name, state=state)
    event = {
        **_state_core_fields(state),
        "event": "agent.loop.node_input",
        "node": node_name,
        "loopCount": int(state.get("loop_count", 0) or 0),
        "stateBytes": _state_size(state),
        "nodeInputBytes": node_input_snapshot.get("nodeInputBytes"),
        "nodeInputKeys": node_input_snapshot.get("nodeInputKeys"),
        "nodeInputFingerprint": node_input_snapshot.get("nodeInputFingerprint"),
        "nodeInputSample": node_input_snapshot.get("nodeInputSample"),
        "stateKeys": len(state.keys()),
        "loopTrace": ",".join(state.get("loop_trace", [])),
    }
    if elapsed_ms is not None:
        event["elapsedMs"] = int(elapsed_ms)
    logger.info("agent.loop.node_input", extra=event)


def log_node_exit(node_name: str, state: dict[str, Any], *, elapsed_ms: int | None = None) -> None:
    if not is_enabled() or not detailed_node_logging_enabled():
        return
    loop_count = int(state.get("loop_count", 0) or 0)
    node_output_snapshot = _node_output_snapshot(node_name=node_name, state=state)
    event = {
        **_state_core_fields(state),
        "event": "agent.loop.node_exit",
        "node": node_name,
        "loopCount": loop_count,
        "nodeOutputBytes": _state_size(state),
        "stateBytes": _state_size(state),
        "nodeOutputSample": node_output_snapshot.get("nodeOutputSample"),
        "nodeOutputFingerprint": node_output_snapshot.get("nodeOutputFingerprint"),
        "loopTrace": ",".join(state.get("loop_trace", [])),
        "usedTools": len(state.get("used_tools", [])),
        "llmCallCount": int(state.get("llm_call_count", 0) or 0),
        "runtimeToolCallCount": int(state.get("runtime_tool_call_count", 0) or 0),
    }
    if elapsed_ms is not None:
        event["elapsedMs"] = int(elapsed_ms)
    logger.info("agent.loop.node_exit", extra=event)


def log_llm_call(
    node_name: str,
    schema_name: str,
    state: dict[str, Any],
    messages: list[dict[str, str]],
    trace: dict[str, Any],
) -> None:
    if not is_enabled():
        return
    detailed = llm_detail_logging_enabled()
    if not detailed and bool(trace.get("success")):
        return
    payload = {
        **_state_core_fields(state),
        "event": "agent.loop.llm_call",
        "node": node_name,
        "schema": schema_name,
        "success": bool(trace.get("success")),
        "model": trace.get("model"),
        "provider": trace.get("provider"),
        "modelRole": trace.get("modelRole"),
        "elapsedMs": int(trace.get("elapsedMs", 0) or 0),
        "inputChars": int(trace.get("inputChars", 0) or 0),
        "outputChars": int(trace.get("outputChars", 0) or 0),
        "messages": len(messages),
        "messageSystemChars": _size_chars(messages[0].get("content") if messages else ""),
        "messageUserChars": _size_chars(messages[1].get("content") if len(messages) > 1 else ""),
        "payloadBytes": _json_size(messages),
        "inputFingerprint": _fingerprint(messages),
        "errorType": trace.get("errorType"),
    }
    if detailed:
        payload["errorMessage"] = trace.get("errorMessage")
    log_method = logger.info if bool(trace.get("success")) else logger.warning
    log_method("agent.loop.llm_call", extra=payload)


def _state_core_fields(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "requestId": state.get("request_id"),
        "traceId": state.get("trace_id"),
        "sessionId": state.get("session_id"),
        "patientId": state.get("patient_id"),
        "agentState": state.get("agent_state"),
        "intent": state.get("intent"),
        "taskType": state.get("task_type"),
        "planningRequired": bool(state.get("planning_required", False)),
    }


def _state_size(state: dict[str, Any]) -> int:
    return _json_size(_compact_state_for_logging(state))


def log_api_plan_event(
    phase: str,
    request: Any,
    state: dict[str, Any] | None = None,
    *,
    elapsed_ms: int | None = None,
    success: bool | None = None,
    error: Exception | None = None,
) -> None:
    if not is_enabled() or log_profile() == LOG_PROFILE_PROD:
        return
    request_data = _as_mapping(request)
    event = {
        "event": f"agent.api.plan.{phase}",
        "requestId": request_data.get("request_id"),
        "traceId": request_data.get("trace_id"),
        "sessionId": request_data.get("session_id"),
        "patientId": request_data.get("patient_id"),
        "channel": request_data.get("input_type") or request_data.get("inputType") or request_data.get("channel"),
        "requestBytes": _json_size(request_data),
        "requestChars": len(
            str(
                request_data.get("utterance")
                or request_data.get("text")
                or request_data.get("request_text")
                or ""
            )
        ),
        "conversationLen": len(request_data.get("conversation_history") or []),
        "stateKeyCount": len(request_data.keys()) if isinstance(request_data, dict) else 0,
    }
    if elapsed_ms is not None:
        event["elapsedMs"] = int(elapsed_ms)
    if success is not None:
        event["success"] = bool(success)
    if error is not None:
        event["errorType"] = type(error).__name__
        event["errorMessage"] = str(error)
    if state is not None:
        event.update(_state_core_fields(state))
        event["stateBytes"] = _json_size(_compact_state_for_logging(state))
        event["loopCount"] = int(state.get("loop_count", 0) or 0)
        event["loopTrace"] = ",".join(state.get("loop_trace", []))
        event["responseTextBytes"] = _size_bytes(str(state.get("response_text") or ""))
    logger.info("agent api plan event", extra=event)


def _compact_state_for_logging(state: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "request_id": state.get("request_id"),
        "trace_id": state.get("trace_id"),
        "session_id": state.get("session_id"),
        "patient_id": state.get("patient_id"),
        "intent": state.get("intent"),
        "task_type": state.get("task_type"),
        "agent_state": state.get("agent_state"),
        "loop_count": state.get("loop_count"),
        "planning_required": state.get("planning_required"),
        "used_tools": state.get("used_tools", [])[:8],
        "action_plan_count": (
            len(state.get("action_plan"))
            if isinstance(state.get("action_plan"), list)
            else 0
        ),
        "recent_context_count": (
            len(state.get("recent_context")) if isinstance(state.get("recent_context"), list) else 0
        ),
    }


def _as_mapping(value: Any) -> dict[str, Any]:
    if isinstance(value, Mapping):
        return dict(value)
    if hasattr(value, "model_dump"):
        try:
            return dict(value.model_dump(mode="json"))
        except Exception:
            return {"raw": str(value)}
    return {"raw": str(value)}


def _node_input_snapshot(*, node_name: str, state: Mapping[str, Any]) -> dict[str, Any]:
    snapshot_fields = _NODE_INPUT_FIELD_MAP.get(
        node_name,
        _NODE_INPUT_FIELD_MAP["default"],
    )
    snapshot: dict[str, Any] = {}
    for key in snapshot_fields:
        if key in state:
            snapshot[key] = _compact_node_value(state.get(key))
    if not snapshot:
        snapshot = {
            "request_id": state.get("request_id"),
            "loop_count": state.get("loop_count", 0),
            "agent_state": state.get("agent_state"),
        }
    sample = json.dumps(snapshot, ensure_ascii=False, default=str)
    if len(sample) > NODE_INPUT_SAMPLE_LIMIT:
        sample = sample[: NODE_INPUT_SAMPLE_LIMIT - 3].rstrip() + "..."
    return {
        "nodeInputBytes": len(sample.encode("utf-8")),
        "nodeInputKeys": sorted(snapshot.keys()),
        "nodeInputFingerprint": _fingerprint(snapshot),
        "nodeInputSample": sample,
    }


def _node_output_snapshot(*, node_name: str, state: Mapping[str, Any]) -> dict[str, Any]:
    del node_name
    output_fields = ("agent_state", "task_type", "intent", "response_text", "next_action")
    snapshot: dict[str, Any] = {
        field: _compact_node_value(state.get(field))
        for field in output_fields
        if state.get(field) is not None
    }
    sample = json.dumps(snapshot, ensure_ascii=False, default=str)
    if len(sample) > NODE_OUTPUT_TEXT_LIMIT:
        sample = sample[: NODE_OUTPUT_TEXT_LIMIT - 3].rstrip() + "..."
    return {
        "nodeOutputSample": sample,
        "nodeOutputFingerprint": _fingerprint(snapshot),
    }


def _compact_node_value(value: Any, *, max_chars: int = NODE_INPUT_TEXT_LIMIT) -> Any:
    if value is None:
        return None
    if isinstance(value, (str, int, float, bool)):
        text = str(value)
        return text[: max_chars - 3] + "..." if len(text) > max_chars else text
    if isinstance(value, Mapping):
        compacted: dict[str, Any] = {}
        for key, item in list(value.items())[:8]:
            compacted[str(key)] = _compact_node_value(item, max_chars=max_chars)
        if len(value) > 8:
            compacted["...truncatedKeys"] = len(value) - 8
        return compacted
    if isinstance(value, (list, tuple)):
        compacted = [_compact_node_value(item, max_chars=max_chars) for item in list(value)[:8]]
        if len(value) > 8:
            compacted.append(f"...truncatedItems:{len(value)-8}")
        return compacted
    return str(value)[: max_chars - 3] + "..." if len(str(value)) > max_chars else str(value)


def _size_chars(value: Any) -> int:
    return len(str(value or ""))


def _size_bytes(value: str) -> int:
    return len(str(value or "").encode("utf-8"))


def _json_size(value: Any) -> int:
    try:
        payload = json.dumps(value, ensure_ascii=False, default=str)
    except TypeError:
        payload = json.dumps(_as_json_friendly(value), ensure_ascii=False)
    return len(payload.encode("utf-8"))


def _as_json_friendly(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            str(key): _as_json_friendly(item)
            for key, item in value.items()
            if key not in {"loop_trace", "llm_trace"}
        }
    if isinstance(value, list):
        return [_as_json_friendly(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _fingerprint(value: Any) -> str:
    raw = _as_json_friendly(value)
    digest = hashlib.sha256(json.dumps(raw, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()
    return digest[:16]


_NODE_INPUT_FIELD_MAP = {
    "default": {
        "request_id",
        "session_id",
        "patient_id",
        "utterance",
        "normalized_text",
        "intent",
        "task_type",
        "agent_state",
        "loop_count",
    },
    "router": {
        "request_id",
        "session_id",
        "patient_id",
        "trace_id",
        "utterance",
        "normalized_text",
        "context_summary",
        "entities",
        "intent",
        "task_type",
        "required_tools",
        "required_actions",
        "planning_required",
        "intent_confidence",
        "dialogue_act",
        "search_decision",
    },
    "slot_fill": {
        "request_id",
        "session_id",
        "patient_id",
        "utterance",
        "normalized_text",
        "task_type",
        "intent",
        "entities",
        "slot_fill_completed",
        "planning_required",
        "intent_confidence",
        "required_actions",
    },
    "reference_resolution": {
        "request_id",
        "session_id",
        "patient_id",
        "utterance",
        "task_type",
        "intent",
        "entities",
        "recent_context",
        "intent_confidence",
        "reference_resolution_mode",
    },
    "planning": {
        "request_id",
        "session_id",
        "patient_id",
        "task_type",
        "intent",
        "planning_required",
        "required_tools",
        "used_tools",
        "plan",
        "deterministic_plan",
    },
    "action_selection": {
        "request_id",
        "session_id",
        "patient_id",
        "task_type",
        "intent",
        "planning_required",
        "required_tools",
        "used_tools",
        "next_action",
        "agent_state",
    },
    "get_recent_context": {
        "request_id",
        "session_id",
        "patient_id",
        "task_type",
        "intent",
        "required_tools",
        "used_tools",
    },
    "payload_build": {
        "request_id",
        "session_id",
        "patient_id",
        "task_type",
        "intent",
        "action_plan",
        "required_actions",
    },
    "internal_tool_execution": {
        "request_id",
        "session_id",
        "patient_id",
        "task_type",
        "intent",
        "search_plan",
        "search_attempt_count",
        "progress_state",
        "search_validation",
        "search_queries_tried",
    },
    "fetch_object_policy": {
        "request_id",
        "session_id",
        "patient_id",
        "task_type",
        "intent",
        "entities",
        "target_object_validation",
    },
    "reflection": {
        "request_id",
        "session_id",
        "patient_id",
        "loop_count",
        "reflections",
        "next_action",
        "continue_loop",
        "agent_state",
        "error_code",
        "error_message",
    },
    "final_answer": {
        "request_id",
        "session_id",
        "patient_id",
        "utterance",
        "task_type",
        "intent",
        "agent_state",
        "action_plan",
        "response_goal",
        "search_summary",
        "search_decision",
    },
    "small_talk_final_answer": {
        "request_id",
        "session_id",
        "patient_id",
        "utterance",
        "task_type",
        "intent",
        "agent_state",
        "dialogue_act",
    },
    "info_final_answer": {
        "request_id",
        "session_id",
        "patient_id",
        "utterance",
        "task_type",
        "intent",
        "agent_state",
        "response_goal",
        "search_summary",
    },
    "fallback": {
        "request_id",
        "session_id",
        "patient_id",
        "agent_state",
        "task_type",
        "intent",
        "error_code",
        "error_message",
    },
    "finalization": {
        "request_id",
        "session_id",
        "patient_id",
        "loop_count",
        "agent_state",
        "task_type",
        "intent",
        "response_text",
    },
}


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}
