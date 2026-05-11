from __future__ import annotations

from collections.abc import Mapping
import json
from typing import Any

from pydantic import BaseModel

from app.prompting.token_budget import truncate_text
from app.schemas.node_inputs import (
    FinalAnswerInput,
    ReferenceResolutionInput,
    RouterInput,
    ReflectionInput,
)
from app.schemas.node_outputs import (
    SlotFillOutput,
    SlotFillOutput as _UnusedSlotFillOutputForDoc,
)


def build_json_messages(
    prompt: str,
    node_input: BaseModel | dict[str, Any],
    *,
    node_name: str | None = None,
    max_input_chars: int | None = None,
) -> list[dict[str, str]]:
    if isinstance(node_input, BaseModel):
        payload = node_input.model_dump(mode="json", by_alias=True, exclude_none=True)
    else:
        payload = node_input

    payload = _enforce_prompt_input_budget(
        payload=payload,
        budget=max_input_chars
        or _resolve_payload_budget(node_name=node_name, payload=payload),
        node_name=node_name,
    )
    return [
        {"role": "system", "content": prompt},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False, default=str)},
    ]


def _resolve_payload_budget(
    *,
    node_name: str | None,
    payload: Any,
) -> int:
    if max_chars := _node_budget_by_name(node_name):
        return max_chars

    if isinstance(payload, RouterInput):
        return 12000
    if isinstance(payload, ReferenceResolutionInput):
        return 6000
    if isinstance(payload, ReflectionInput):
        return 8000
    if isinstance(payload, FinalAnswerInput):
        return 10000

    return 16000


def _node_budget_by_name(node_name: str | None) -> int | None:
    if not node_name:
        return None
    budgets = {
        "router": 6000,
        "slot_fill": 4200,
        "reference_resolution": 2500,
        "planning": 3600,
        "action_selection": 4200,
        "fetch_object_policy": 6000,
        "internal_tool_execution": 10000,
        "payload_build": 7000,
        "reflection": 5600,
        "final_answer": 5600,
        "small_talk_final_answer": 3600,
        "info_final_answer": 3600,
        "payload_builder": 14000,
        "info_search_validation": 4200,
        "reflection_legacy": 3200,
    }
    return budgets.get(node_name)


def _node_compact_policy_by_name(node_name: str | None) -> tuple[int, int, int]:
    if not node_name:
        return 512, 30, 4
    compact_policies = {
        "router": (420, 14, 6),
        "slot_fill": (320, 12, 8),
        "reference_resolution": (280, 12, 7),
        "planning": (300, 12, 6),
        "action_selection": (280, 10, 5),
        "fetch_object_policy": (340, 14, 6),
        "internal_tool_execution": (340, 12, 8),
        "payload_build": (340, 12, 8),
        "reflection": (300, 10, 7),
        "final_answer": (360, 14, 8),
        "small_talk_final_answer": (320, 12, 8),
        "info_final_answer": (320, 12, 8),
        "payload_builder": (320, 12, 8),
        "info_search_validation": (260, 10, 6),
        "reflection_legacy": (260, 10, 6),
    }
    return compact_policies.get(node_name, (512, 30, 4))


def _enforce_prompt_input_budget(
    payload: Any,
    *,
    budget: int,
    node_name: str | None = None,
) -> dict[str, Any] | list[Any] | str:
    if not isinstance(payload, (dict, list)):
        payload = _compact_scalar(payload, max_chars=1024)
        return payload

    max_chars, max_list_len, max_depth = _node_compact_policy_by_name(node_name)
    current_payload = _compact_payload(
        payload,
        max_chars=max_chars,
        max_list_len=max_list_len,
        max_depth=max_depth,
    )
    if _payload_chars(current_payload) <= budget:
        return current_payload

    current_payload = _compact_payload(
        payload,
        max_chars=max(160, max_chars // 2),
        max_list_len=max(8, max_list_len - 2),
        max_depth=max_depth + 2,
    )
    if _payload_chars(current_payload) <= budget:
        return current_payload

    current_payload = _compact_payload(
        payload,
        max_chars=max(80, max_chars // 4),
        max_list_len=max(6, max_list_len - 4),
        max_depth=max_depth + 4,
    )
    if _payload_chars(current_payload) <= budget:
        return current_payload

    reduced = {
        "truncated": True,
        "reason": "prompt_input_budget_exceeded",
        "node": node_name,
        "keys": sorted(list(payload.keys())) if isinstance(payload, dict) else None,
        "originalBytes": _payload_chars(payload),
    }
    if isinstance(payload, dict):
        reduced["sample"] = {
            key: _compact_scalar(payload.get(key), max_chars=80)
            for key in list(payload.keys())[:8]
            if key not in {"llm_trace", "loop_trace"}
        }
    return reduced


def _compact_payload(
    value: Any,
    *,
    max_chars: int,
    max_list_len: int,
    max_depth: int,
    _depth: int = 0,
) -> Any:
    if _depth > max_depth:
        return _compact_scalar(value, max_chars=max_chars)
    if isinstance(value, str):
        return _compact_scalar(value, max_chars=max_chars)
    if isinstance(value, bool):
        return value
    if value is None or isinstance(value, (int, float)):
        return value
    if isinstance(value, list):
        compacted = [
            _compact_payload(item, max_chars=max_chars, max_list_len=max_list_len, max_depth=max_depth, _depth=_depth + 1)
            for item in value[:max_list_len]
        ]
        if len(value) > max_list_len:
            compacted.append(f"...truncated_items:{len(value) - max_list_len}")
        return compacted
    if isinstance(value, Mapping):
        compacted = {}
        for key, item in value.items():
            compacted[str(key)] = _compact_payload(
                item,
                max_chars=max_chars,
                max_list_len=max_list_len,
                max_depth=max_depth,
                _depth=_depth + 1,
            )
            if len(compacted) >= max_list_len:
                break
        if len(value) > max_list_len:
            compacted["...truncatedKeys"] = len(value) - max_list_len
        return compacted
    if isinstance(value, BaseModel):
        return _compact_payload(
            value.model_dump(mode="json", by_alias=True, exclude_none=True),
            max_chars=max_chars,
            max_list_len=max_list_len,
            max_depth=max_depth,
            _depth=_depth + 1,
        )
    return str(value)


def _compact_scalar(value: Any, *, max_chars: int) -> Any:
    if isinstance(value, str):
        return truncate_text(value, max_chars=max_chars)
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return value
    return truncate_text(value, max_chars=max_chars)


def _payload_chars(payload: Any) -> int:
    return len(json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8"))
