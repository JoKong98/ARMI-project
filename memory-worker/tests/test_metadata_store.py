from __future__ import annotations

import pytest

from app.config import Settings
from app.schemas.memory import ExtractedMemory
from app.services.memory_worker_service import build_metadata_store
from app.services.metadata_store import InMemoryMetadataStore, PostgresMetadataStore, build_memory_hash


def test_build_metadata_store_defaults_to_memory() -> None:
    store = build_metadata_store(Settings(memory_metadata_store="memory"))

    assert isinstance(store, InMemoryMetadataStore)


def test_build_metadata_store_requires_dsn_for_postgres() -> None:
    with pytest.raises(ValueError, match="MEMORY_DB_DSN"):
        build_metadata_store(Settings(memory_metadata_store="postgres", memory_db_dsn=None))


def test_build_metadata_store_returns_postgres_store() -> None:
    store = build_metadata_store(
        Settings(memory_metadata_store="postgres", memory_db_dsn="postgresql://user:pass@host/db")
    )

    assert isinstance(store, PostgresMetadataStore)


def test_memory_hash_is_stable_for_same_content() -> None:
    memory = _memory(content=" 환자는   물보다 주스를 선호한다. ")
    same_memory = _memory(content="환자는 물보다 주스를 선호한다.")

    assert build_memory_hash(101, memory) == build_memory_hash(101, same_memory)


def test_memory_hash_changes_by_patient() -> None:
    memory = _memory()

    assert build_memory_hash(101, memory) != build_memory_hash(102, memory)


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
