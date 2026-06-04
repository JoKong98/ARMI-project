from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    spring_to_agent_token: str | None = field(
        default_factory=lambda: _env_first(
            "SPRING_TO_AGENT_TOKEN",
            "AGENT_OUTBOUND_TOKEN",
            "AGENT_INTERNAL_TOKEN",
        )
    )
    agent_to_spring_token: str | None = field(
        default_factory=lambda: _env_first(
            "AGENT_TO_SPRING_TOKEN",
            "AGENT_INBOUND_TOKEN",
            "AGENT_INTERNAL_TOKEN",
        )
    )
    internal_api_token_header: str = field(
        default_factory=lambda: _env_value("INTERNAL_API_TOKEN_HEADER") or "X-Internal-Token"
    )
    memory_worker_env: str = field(default_factory=lambda: os.getenv("MEMORY_WORKER_ENV", "local"))
    memory_extractor_provider: str = field(
        default_factory=lambda: os.getenv("MEMORY_EXTRACTOR_PROVIDER", "mock")
    )
    memory_embedding_provider: str = field(
        default_factory=lambda: os.getenv("MEMORY_EMBEDDING_PROVIDER", "mock")
    )
    memory_vector_store: str = field(default_factory=lambda: os.getenv("MEMORY_VECTOR_STORE", "mock"))
    memory_metadata_store: str = field(
        default_factory=lambda: os.getenv("MEMORY_METADATA_STORE", "memory")
    )
    memory_db_dsn: str | None = field(default_factory=lambda: _env_value("MEMORY_DB_DSN"))
    gcp_project_id: str | None = field(default_factory=lambda: _env_value("GCP_PROJECT_ID"))
    gcp_location: str = field(default_factory=lambda: os.getenv("GCP_LOCATION", "asia-northeast3"))
    memory_llm_base_url: str | None = field(default_factory=lambda: _env_value("MEMORY_LLM_BASE_URL"))
    memory_llm_api_key: str | None = field(default_factory=lambda: _env_value("MEMORY_LLM_API_KEY"))
    memory_llm_model: str | None = field(default_factory=lambda: _env_value("MEMORY_LLM_MODEL"))
    memory_llm_timeout_seconds: float = field(
        default_factory=lambda: _env_float("MEMORY_LLM_TIMEOUT_SECONDS", 30.0)
    )
    memory_llm_num_ctx: int = field(
        default_factory=lambda: int(os.getenv("MEMORY_LLM_NUM_CTX", "8192"))
    )
    memory_embedding_model: str = field(
        default_factory=lambda: os.getenv("MEMORY_EMBEDDING_MODEL", "text-embedding-005")
    )
    memory_embedding_output_dimensionality: int | None = field(
        default_factory=lambda: _env_int("MEMORY_EMBEDDING_OUTPUT_DIMENSIONALITY")
    )
    vertex_vector_index_name: str | None = field(
        default_factory=lambda: _env_value("VERTEX_VECTOR_INDEX_NAME")
    )
    vertex_vector_index_endpoint_name: str | None = field(
        default_factory=lambda: _env_value("VERTEX_VECTOR_INDEX_ENDPOINT_NAME")
    )
    vertex_vector_deployed_index_id: str | None = field(
        default_factory=lambda: _env_value("VERTEX_VECTOR_DEPLOYED_INDEX_ID")
    )
    spring_be_base_url: str | None = field(
        default_factory=lambda: _env_value("SPRING_BE_BASE_URL")
    )


def _env_value(name: str) -> str | None:
    raw_value = os.getenv(name)
    if raw_value is not None and raw_value.strip():
        return raw_value.strip()
    return None


def _env_first(*names: str) -> str | None:
    for name in names:
        value = _env_value(name)
        if value is not None:
            return value
    return None


def _env_float(name: str, default: float) -> float:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    return float(raw_value)


def _env_int(name: str) -> int | None:
    raw_value = os.getenv(name)
    if raw_value is None or not raw_value.strip():
        return None
    return int(raw_value)


def _load_local_env() -> None:
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_local_env()
