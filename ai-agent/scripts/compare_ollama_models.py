from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from sys import path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
path.insert(0, str(PROJECT_ROOT))

from app.clients.llm_client import (  # noqa: E402
    BaseOllamaLLMClient,
    LLMJsonParseError,
    get_llm_client,
)
from app.config import Settings  # noqa: E402
from app.core.state import initial_agent_state  # noqa: E402
from app.schemas.api import AgentPlanRequest  # noqa: E402

UTTERANCES = [
    "휴대폰 좀 줘",
    "핸드폰 가져다줘",
    "약 가져다줘",
    "노트북 가져다줘",
    "오른쪽 팔이 불편한데 기록해줘",
    "간호사 불러줘",
    "멈춰",
    "오늘 날씨 알려줘",
]


async def main() -> None:
    settings = Settings()
    client = get_llm_client(settings)
    if not isinstance(client, BaseOllamaLLMClient):
        raise SystemExit("Set LLM_PROVIDER=ollama_qwen or ollama_gemma and OLLAMA_MODEL first.")

    for utterance in UTTERANCES:
        started = time.perf_counter()
        try:
            parsed = await client.analyze(_state_for_utterance(utterance))
            parse_success = True
            error = None
        except LLMJsonParseError as exc:
            parsed = {}
            parse_success = False
            error = str(exc)
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        print(
            json.dumps(
                {
                    "provider": client.provider,
                    "model": client.model,
                    "mode": "router_only_client_analyze",
                    "utterance": utterance,
                    "taskType": parsed.get("task_type"),
                    "intent": parsed.get("intent"),
                    "entities": parsed.get("entities"),
                    "parseSuccess": parse_success,
                    "elapsed_ms": elapsed_ms,
                    "error": error,
                },
                ensure_ascii=False,
            )
        )


def _state_for_utterance(utterance: str) -> dict[str, Any]:
    request = AgentPlanRequest.model_validate(
        {
            "requestId": "COMPARE-REQ",
            "sessionId": "COMPARE-SESSION",
            "patientId": "COMPARE-PATIENT",
            "utterance": utterance,
            "contextWindowSize": 0,
            "channel": "TEXT",
            "metadata": {},
        }
    )
    return dict(initial_agent_state(request))


if __name__ == "__main__":
    asyncio.run(main())
