from __future__ import annotations

import json
from typing import Protocol

import httpx
from json_repair import repair_json

from app.config import Settings
from app.memory_types import EpisodicMemoryType, MemoryCategory, ProfileMemoryType
from app.prompts.memory_extraction import (
    MEMORY_EXTRACTION_SYSTEM_PROMPT,
    build_memory_extraction_prompt,
)
from app.schemas.memory import ExtractedMemory, SessionMemoryRequest


class MemoryExtractor(Protocol):
    def extract(self, request: SessionMemoryRequest, transcript: str) -> list[ExtractedMemory]:
        """Extract durable memory candidates from a session transcript."""


class MockMemoryExtractor:
    def extract(self, request: SessionMemoryRequest, transcript: str) -> list[ExtractedMemory]:
        memories: list[ExtractedMemory] = []
        user_messages = [message for message in request.messages if message.speaker.upper() == "USER"]
        for message in user_messages:
            text = message.text
            if "주스" in text:
                memories.append(
                    ExtractedMemory.model_validate(
                        {
                            "memoryCategory": MemoryCategory.PROFILE,
                            "memoryType": ProfileMemoryType.PREFERENCE,
                            "content": "선호하는 음료: 물보다 주스를 선호함",
                            "chunkText": "환자 선호 정보. 음료 요청 시 물보다 주스를 선호함.",
                            "evidenceSnippet": text,
                            "sourceRequestIds": [message.request_id],
                            "sourceChatMessageIds": [message.chat_message_id],
                            "importance": 3,
                            "confidence": 0.9,
                        }
                    )
                )
            if any(keyword in text for keyword in ("부산", "바닷가", "추억", "가족")):
                memories.append(
                    ExtractedMemory.model_validate(
                        {
                            "memoryCategory": MemoryCategory.EPISODIC,
                            "memoryType": EpisodicMemoryType.LIFE_STORY,
                            "content": "개인 경험 또는 사건: 부산 바닷가에서 가족과 산책했던 추억을 긍정적으로 회상했다.",
                            "chunkText": "환자의 개인 추억. 부산 바닷가, 가족과 산책, 긍정적인 감정.",
                            "evidenceSnippet": text,
                            "sourceRequestIds": [message.request_id],
                            "sourceChatMessageIds": [message.chat_message_id],
                            "importance": 3,
                            "confidence": 0.92,
                        }
                    )
                )
        return memories


class LlmMemoryExtractor:
    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str | None = None,
        timeout_seconds: float = 30.0,
        num_ctx: int = 8192,
        client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._num_ctx = num_ctx
        self._client = client

    def extract(self, request: SessionMemoryRequest, transcript: str) -> list[ExtractedMemory]:
        if not transcript.strip():
            return []
        response_text = self._call_llm(transcript)
        payload = _parse_json_object(response_text)
        memories = payload.get("memories", [])
        if not isinstance(memories, list):
            return []
        return [ExtractedMemory.model_validate(memory) for memory in memories]

    def _call_llm(self, transcript: str) -> str:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        body = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": MEMORY_EXTRACTION_SYSTEM_PROMPT},
                {"role": "user", "content": build_memory_extraction_prompt(transcript)},
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "options": {"num_ctx": self._num_ctx},
        }
        client = self._client or httpx.Client(timeout=self._timeout_seconds)
        should_close = self._client is None
        try:
            response = client.post(f"{self._base_url}/chat/completions", headers=headers, json=body)
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]
        finally:
            if should_close:
                client.close()


def build_memory_extractor(settings: Settings) -> MemoryExtractor:
    if settings.memory_extractor_provider == "mock":
        return MockMemoryExtractor()
    if settings.memory_extractor_provider == "llm":
        if not settings.memory_llm_base_url:
            raise ValueError("MEMORY_LLM_BASE_URL is required when MEMORY_EXTRACTOR_PROVIDER=llm")
        if not settings.memory_llm_model:
            raise ValueError("MEMORY_LLM_MODEL is required when MEMORY_EXTRACTOR_PROVIDER=llm")
        return LlmMemoryExtractor(
            base_url=settings.memory_llm_base_url,
            model=settings.memory_llm_model,
            api_key=settings.memory_llm_api_key,
            timeout_seconds=settings.memory_llm_timeout_seconds,
            num_ctx=settings.memory_llm_num_ctx,
        )
    raise ValueError(f"Unsupported memory extractor provider: {settings.memory_extractor_provider}")


def _parse_json_object(text: str) -> dict:
    repaired = repair_json(text, return_objects=True)
    if isinstance(repaired, dict):
        return repaired
    if isinstance(repaired, str):
        parsed = json.loads(repaired)
        if isinstance(parsed, dict):
            return parsed
    raise ValueError("LLM memory extraction response is not a JSON object.")
