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
    GemmaOllamaLLMClient,
    LLMJsonParseError,
    QwenOllamaLLMClient,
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
    clients = [
        (
            settings.ollama_qwen_model,
            QwenOllamaLLMClient(
                base_url=settings.ollama_base_url,
                model=settings.ollama_qwen_model,
                timeout=settings.ollama_timeout_seconds,
                temperature=settings.ollama_temperature,
                top_p=settings.ollama_top_p,
                think=settings.ollama_think,
            ),
        ),
        (
            settings.ollama_gemma_model,
            GemmaOllamaLLMClient(
                base_url=settings.ollama_base_url,
                model=settings.ollama_gemma_model,
                timeout=settings.ollama_timeout_seconds,
                temperature=settings.ollama_temperature,
                top_p=settings.ollama_top_p,
                think=settings.ollama_think,
            ),
        ),
    ]

    for utterance in UTTERANCES:
        for model_name, client in clients:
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
                        "model": model_name,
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
