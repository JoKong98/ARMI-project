from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel


def build_json_messages(
    prompt: str,
    node_input: BaseModel | dict[str, Any],
) -> list[dict[str, str]]:
    if isinstance(node_input, BaseModel):
        payload = node_input.model_dump(mode="json", by_alias=True, exclude_none=True)
    else:
        payload = node_input
    return [
        {"role": "system", "content": prompt},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False, default=str)},
    ]
