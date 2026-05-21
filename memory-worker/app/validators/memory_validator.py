from __future__ import annotations

from app.memory_types import ALLOWED_MEMORY_TYPES
from app.schemas.memory import ExtractedMemory

MIN_CONFIDENCE = 0.7
MIN_IMPORTANCE = 1
MAX_CONTENT_LENGTH = 500

ACTION_REQUEST_KEYWORDS = (
    "가져다",
    "가져와",
    "호출",
    "불러",
    "올려줘",
    "내려줘",
    "켜줘",
    "꺼줘",
)
MEDICAL_JUDGMENT_KEYWORDS = (
    "진단",
    "처방",
    "약을 줄",
    "약을 늘",
    "폐렴",
    "수술",
    "치료해야",
)


def filter_valid_memories(memories: list[ExtractedMemory]) -> list[ExtractedMemory]:
    return [memory for memory in memories if is_valid_memory(memory)]


def deduplicate_memories(memories: list[ExtractedMemory]) -> list[ExtractedMemory]:
    seen: set[str] = set()
    result: list[ExtractedMemory] = []
    for memory in memories:
        if memory.content not in seen:
            seen.add(memory.content)
            result.append(memory)
    return result


def is_valid_memory(memory: ExtractedMemory) -> bool:
    if memory.confidence < MIN_CONFIDENCE:
        return False
    if memory.importance < MIN_IMPORTANCE:
        return False
    if not memory.source_chat_message_ids:
        return False
    if not memory.source_request_ids:
        return False
    if not memory.content.strip() or not memory.chunk_text.strip():
        return False
    if len(memory.content) > MAX_CONTENT_LENGTH:
        return False
    if not _is_allowed_type(memory):
        return False
    if _contains_medical_judgment(memory.content):
        return False
    if _looks_like_single_action_request(memory.content):
        return False
    return True


def _is_allowed_type(memory: ExtractedMemory) -> bool:
    allowed_types = ALLOWED_MEMORY_TYPES.get(memory.memory_category)
    return allowed_types is not None and memory.memory_type in allowed_types


def _contains_medical_judgment(text: str) -> bool:
    normalized = text.replace(" ", "")
    return any(keyword.replace(" ", "") in normalized for keyword in MEDICAL_JUDGMENT_KEYWORDS)


def _looks_like_single_action_request(text: str) -> bool:
    normalized = text.replace(" ", "")
    return any(keyword.replace(" ", "") in normalized for keyword in ACTION_REQUEST_KEYWORDS)
