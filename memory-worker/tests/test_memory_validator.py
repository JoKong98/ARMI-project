from __future__ import annotations

from app.schemas.memory import ExtractedMemory
from app.validators.memory_validator import filter_valid_memories, is_valid_memory


def test_valid_profile_memory_passes() -> None:
    memory = _memory()

    assert is_valid_memory(memory) is True


def test_low_confidence_memory_is_filtered() -> None:
    memory = _memory(confidence=0.69)

    assert is_valid_memory(memory) is False


def test_low_importance_memory_is_filtered() -> None:
    memory = _memory(importance=0)

    assert is_valid_memory(memory) is False


def test_memory_without_source_chat_message_ids_is_filtered() -> None:
    memory = _memory(sourceChatMessageIds=[])

    assert is_valid_memory(memory) is False


def test_unknown_memory_type_is_filtered() -> None:
    memory = _memory(memoryType="unknown")

    assert is_valid_memory(memory) is False


def test_medical_judgment_memory_is_filtered() -> None:
    memory = _memory(content="환자는 폐렴으로 진단해야 한다.")

    assert is_valid_memory(memory) is False


def test_single_action_request_memory_is_filtered() -> None:
    memory = _memory(content="환자는 물을 가져다 달라고 요청했다.")

    assert is_valid_memory(memory) is False


def test_filter_valid_memories_keeps_only_valid_items() -> None:
    valid = _memory()
    invalid = _memory(confidence=0.1)

    assert filter_valid_memories([valid, invalid]) == [valid]


def _memory(**overrides) -> ExtractedMemory:
    data = {
        "memoryCategory": "PROFILE",
        "memoryType": "preference",
        "content": "환자는 물보다 주스를 선호한다.",
        "chunkText": "환자 선호 정보. 음료 요청 시 물보다 주스를 선호함.",
        "evidenceSnippet": "물 말고 주스가 좋아",
        "sourceRequestIds": [7001],
        "sourceChatMessageIds": [9001],
        "importance": 3,
        "confidence": 0.9,
    }
    data.update(overrides)
    return ExtractedMemory.model_validate(data)
