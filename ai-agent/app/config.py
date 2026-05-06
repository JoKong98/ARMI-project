from __future__ import annotations

import os
from dataclasses import dataclass, field

from app.clients.context_client import ContextClient, HttpContextClient, MockContextClient
from app.clients.llm_client import LLMClient, get_llm_client
from app.clients.object_policy_client import (
    HttpObjectPolicyClient,
    MockObjectPolicyClient,
    ObjectPolicyClient,
)
from app.clients.web_search_client import MockWebSearchClient, WebSearchClient

NODE_LLM_POLICY = {
    "router": {
        "model": "reasoning",
        "timeoutSeconds": 5.0,
        "required": True,
        "canSkip": False,
        "maxTokens": 512,
    },
    "reference_resolution": {
        "model": "reference",
        "timeoutSeconds": 5.0,
        "required": False,
        "canSkip": True,
        "maxTokens": 256,
    },
    "reflection": {
        "model": "reasoning",
        "timeoutSeconds": 2.0,
        "required": True,
        "canSkip": False,
        "maxTokens": 256,
    },
    "final_answer": {
        "model": "response",
        "timeoutSeconds": 2.5,
        "required": False,
        "canSkip": True,
        "maxTokens": 256,
    },
}


@dataclass(frozen=True)
class Settings:
    llm_provider: str = field(default_factory=lambda: os.getenv("LLM_PROVIDER", "mock"))
    llm_api_key: str | None = field(default_factory=lambda: os.getenv("LLM_API_KEY"))
    spring_base_url: str | None = field(default_factory=lambda: os.getenv("SPRING_BASE_URL"))
    spring_to_agent_token: str | None = field(
        default_factory=lambda: _env_first("SPRING_TO_AGENT_TOKEN", "SPRING_API_KEY")
    )
    agent_to_spring_token: str | None = field(
        default_factory=lambda: _env_first("AGENT_TO_SPRING_TOKEN", "SPRING_API_KEY")
    )
    internal_api_token_header: str = field(
        default_factory=lambda: _env_first("INTERNAL_API_TOKEN_HEADER", "SPRING_API_KEY_HEADER")
        or "X-Internal-Token"
    )
    spring_api_key: str | None = field(default_factory=lambda: os.getenv("SPRING_API_KEY"))
    spring_api_key_header: str = field(
        default_factory=lambda: os.getenv("SPRING_API_KEY_HEADER", "X-Internal-Token")
    )
    use_mock_clients: bool = field(default_factory=lambda: _env_bool("USE_MOCK_CLIENTS", False))
    spring_tool_timeout_seconds: float = field(
        default_factory=lambda: _env_float("SPRING_TOOL_TIMEOUT_SECONDS", 3.0)
    )
    web_search_timeout_seconds: float = field(
        default_factory=lambda: _env_float("WEB_SEARCH_TIMEOUT_SECONDS", 3.0)
    )
    llm_timeout_seconds: float = field(
        default_factory=lambda: _env_float("LLM_TIMEOUT_SECONDS", 5.0)
    )
    reasoning_model: str | None = field(
        default_factory=lambda: os.getenv("REASONING_MODEL") or os.getenv("OLLAMA_MODEL")
    )
    response_model: str | None = field(default_factory=lambda: os.getenv("RESPONSE_MODEL"))
    info_model: str | None = field(default_factory=lambda: os.getenv("INFO_MODEL"))
    reference_model: str | None = field(default_factory=lambda: os.getenv("REFERENCE_MODEL"))
    response_model_timeout_seconds: float = field(
        default_factory=lambda: _env_float("RESPONSE_MODEL_TIMEOUT_SECONDS", 2.5)
    )
    info_model_timeout_seconds: float = field(
        default_factory=lambda: _env_float("INFO_MODEL_TIMEOUT_SECONDS", 2.5)
    )
    reference_model_timeout_seconds: float = field(
        default_factory=lambda: _env_float("REFERENCE_MODEL_TIMEOUT_SECONDS", 5.0)
    )
    max_loop_count: int = field(default_factory=lambda: _env_int("MAX_LOOP_COUNT", 3))
    ollama_base_url: str = field(
        default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    )
    ollama_model: str | None = field(default_factory=lambda: os.getenv("OLLAMA_MODEL"))
    ollama_timeout_seconds: float = field(
        default_factory=lambda: _env_float("OLLAMA_TIMEOUT_SECONDS", 30.0)
    )
    ollama_temperature: float = field(
        default_factory=lambda: _env_float("OLLAMA_TEMPERATURE", 0.1)
    )
    ollama_top_p: float = field(default_factory=lambda: _env_float("OLLAMA_TOP_P", 0.9))
    ollama_think: bool = field(default_factory=lambda: _env_bool("OLLAMA_THINK", False))
    ollama_num_ctx: int = field(default_factory=lambda: _env_int("OLLAMA_NUM_CTX", 2048))
    ollama_num_predict: int = field(
        default_factory=lambda: _env_int("OLLAMA_NUM_PREDICT", 256)
    )
    ollama_keep_alive: str = field(
        default_factory=lambda: os.getenv("OLLAMA_KEEP_ALIVE", "30m")
    )


@dataclass(frozen=True)
class AgentDependencies:
    settings: Settings
    llm_client: LLMClient
    context_client: ContextClient
    object_policy_client: ObjectPolicyClient
    web_search_client: WebSearchClient
    reasoning_client: LLMClient | None = None
    response_client: LLMClient | None = None
    info_answer_client: LLMClient | None = None
    reference_resolution_client: LLMClient | None = None


def build_dependencies(settings: Settings | None = None) -> AgentDependencies:
    settings = settings or Settings()

    reasoning_client: LLMClient = get_llm_client(
        settings,
        model_override=settings.reasoning_model,
    )
    response_client: LLMClient = get_llm_client(
        settings,
        model_override=settings.response_model or settings.reasoning_model,
    )
    info_answer_client: LLMClient = get_llm_client(
        settings,
        model_override=settings.info_model or settings.response_model or settings.reasoning_model,
    )
    reference_resolution_client: LLMClient = get_llm_client(
        settings,
        model_override=settings.reference_model or settings.reasoning_model,
    )
    web_search_client: WebSearchClient = MockWebSearchClient()

    if settings.use_mock_clients or not settings.spring_base_url:
        context_client: ContextClient = MockContextClient()
        object_policy_client: ObjectPolicyClient = MockObjectPolicyClient()
    else:
        context_client = HttpContextClient(
            spring_base_url=settings.spring_base_url,
            api_key=settings.agent_to_spring_token,
            api_key_header=settings.internal_api_token_header,
            timeout_seconds=settings.spring_tool_timeout_seconds,
        )
        object_policy_client = HttpObjectPolicyClient(
            spring_base_url=settings.spring_base_url,
            api_key=settings.agent_to_spring_token,
            api_key_header=settings.internal_api_token_header,
            timeout_seconds=settings.spring_tool_timeout_seconds,
        )

    return AgentDependencies(
        settings=settings,
        llm_client=reasoning_client,
        context_client=context_client,
        object_policy_client=object_policy_client,
        web_search_client=web_search_client,
        reasoning_client=reasoning_client,
        response_client=response_client,
        info_answer_client=info_answer_client,
        reference_resolution_client=reference_resolution_client,
    )


def _env_bool(name: str, default: bool) -> bool:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    return raw_value.lower() in {"1", "true", "yes", "on"}


def _env_first(*names: str) -> str | None:
    for name in names:
        raw_value = os.getenv(name)
        if raw_value is not None and raw_value.strip():
            return raw_value
    return None


def _env_float(name: str, default: float) -> float:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    return float(raw_value)


def _env_int(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    return int(raw_value)
