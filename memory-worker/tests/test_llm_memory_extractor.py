from __future__ import annotations

import httpx
import pytest

from app.config import Settings
from app.schemas.memory import SessionMemoryRequest
from app.services.memory_extractor import LlmMemoryExtractor, build_memory_extractor


def test_build_memory_extractor_requires_llm_base_url() -> None:
    with pytest.raises(ValueError, match="MEMORY_LLM_BASE_URL"):
        build_memory_extractor(
            Settings(memory_extractor_provider="llm", memory_llm_base_url=None, memory_llm_model="gpt")
        )


def test_build_memory_extractor_requires_llm_model() -> None:
    with pytest.raises(ValueError, match="MEMORY_LLM_MODEL"):
        build_memory_extractor(
            Settings(
                memory_extractor_provider="llm",
                memory_llm_base_url="http://llm.test/v1",
                memory_llm_model=None,
            )
        )


def test_llm_memory_extractor_parses_memories() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers.get("authorization")
        body = request.read().decode("utf-8")
        captured["body"] = body
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": """
                            {
                              "memories": [
                                {
                                  "memoryCategory": "EPISODIC",
                                  "memoryType": "life_story",
                                  "content": "환자는 부산 바닷가에서 가족과 산책했던 추억을 회상했다.",
                                  "chunkText": "환자의 개인 추억. 부산 바닷가, 가족과 산책.",
                                  "evidenceSnippet": "부산 바닷가에서 가족들이랑 산책",
                                  "sourceRequestIds": [7001],
                                  "sourceChatMessageIds": [9001],
                                  "importance": 3,
                                  "confidence": 0.92
                                }
                              ]
                            }
                            """
                        }
                    }
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    extractor = LlmMemoryExtractor(
        base_url="http://llm.test/v1",
        model="memory-model",
        api_key="secret",
        client=client,
    )

    memories = extractor.extract(
        SessionMemoryRequest.model_validate(_payload()),
        "USER: 부산 바닷가에서 가족들이랑 산책하던 게 참 좋았어",
    )

    assert captured["url"] == "http://llm.test/v1/chat/completions"
    assert captured["authorization"] == "Bearer secret"
    assert "memory-model" in captured["body"]
    assert len(memories) == 1
    assert memories[0].memory_category == "EPISODIC"
    assert memories[0].memory_type == "life_story"


def test_llm_memory_extractor_returns_empty_for_empty_transcript() -> None:
    extractor = LlmMemoryExtractor(base_url="http://llm.test/v1", model="memory-model")

    assert extractor.extract(SessionMemoryRequest.model_validate(_payload()), "") == []


def _payload() -> dict:
    return {
        "sessionId": 3001,
        "patientId": 101,
        "tabletId": "TAB-05",
        "bedStationId": 12,
        "startedAt": "2026-05-13T09:00:00+09:00",
        "endedAt": "2026-05-13T10:30:00+09:00",
        "messages": [
            {
                "chatMessageId": 9001,
                "requestId": 7001,
                "speaker": "USER",
                "text": "부산 바닷가에서 가족들이랑 산책하던 게 참 좋았어",
                "intent": None,
                "taskType": None,
                "createdAt": "2026-05-13T10:00:00+09:00",
            }
        ],
    }
