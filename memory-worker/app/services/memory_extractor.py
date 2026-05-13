from __future__ import annotations

from typing import Protocol

from app.memory_types import EpisodicMemoryType, MemoryCategory, ProfileMemoryType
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
                            "content": "환자는 물보다 주스를 선호한다.",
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
                            "content": "환자는 부산 바닷가에서 가족과 산책했던 추억을 긍정적으로 회상했다.",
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
