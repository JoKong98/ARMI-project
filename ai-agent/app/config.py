from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from app.clients.context_client import ContextClient, HttpContextClient, MockContextClient
from app.clients.llm_client import LLMClient, get_llm_client
from app.clients.memory_client import HttpMemoryClient, MemoryClient, MockMemoryClient
from app.clients.object_policy_client import (
    HttpObjectPolicyClient,
    MockObjectPolicyClient,
    ObjectPolicyClient,
)
from app.clients.web_search_client import (
    CachingWebSearchClient,
    DisabledWebSearchClient,
    MockWebSearchClient,
    TavilyWebSearchClient,
    WebSearchClient,
)
from app.core.async_runtime import get_async_runtime
from app.services.conversation_memory import InMemoryConversationStore

logger = logging.getLogger(__name__)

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
    agent_log_profile: str = field(
        default_factory=lambda: os.getenv("AGENT_LOG_PROFILE", "dev").strip().lower()
    )
    llm_provider: str = field(default_factory=lambda: os.getenv("LLM_PROVIDER", "ollama_qwen"))
    llm_api_key: str | None = field(default_factory=lambda: os.getenv("LLM_API_KEY"))
    spring_base_url: str | None = field(default_factory=lambda: os.getenv("SPRING_BASE_URL"))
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
    use_mock_clients: bool = field(default_factory=lambda: _env_bool("USE_MOCK_CLIENTS", False))
    spring_tool_timeout_seconds: float = field(
        default_factory=lambda: _env_float("SPRING_TOOL_TIMEOUT_SECONDS", 3.0)
    )
    agent_total_timeout_seconds: float = field(
        default_factory=lambda: _env_float("AGENT_TOTAL_TIMEOUT_SECONDS", 10.0)
    )
    max_llm_call_count: int = field(
        default_factory=lambda: _env_int("MAX_LLM_CALL_COUNT", 3)
    )
    web_search_timeout_seconds: float = field(
        default_factory=lambda: _env_float("WEB_SEARCH_TIMEOUT_SECONDS", 4.0)
    )
    validation_timeout_seconds: float = field(
        default_factory=lambda: _env_float(
            "VALIDATION_TIMEOUT_SECONDS",
            _env_float("INFO_MODEL_TIMEOUT_SECONDS", 2.0),
        )
    )
    web_search_provider: str = field(
        default_factory=lambda: os.getenv("WEB_SEARCH_PROVIDER", "auto")
    )
    tavily_api_key: str | None = field(default_factory=lambda: os.getenv("TAVILY_API_KEY"))
    web_search_max_results: int = field(
        default_factory=lambda: _env_int("WEB_SEARCH_MAX_RESULTS", 5)
    )
    web_search_depth: str = field(
        default_factory=lambda: os.getenv("WEB_SEARCH_DEPTH", "basic")
    )
    web_search_country: str | None = field(
        default_factory=lambda: os.getenv("WEB_SEARCH_COUNTRY", "south korea")
    )
    web_search_topic: str = field(default_factory=lambda: os.getenv("WEB_SEARCH_TOPIC", "general"))
    web_search_time_range: str | None = field(
        default_factory=lambda: os.getenv("WEB_SEARCH_TIME_RANGE")
    )
    web_search_include_domains: list[str] = field(
        default_factory=lambda: _env_csv("WEB_SEARCH_INCLUDE_DOMAINS")
    )
    web_search_news_include_domains: list[str] = field(
        default_factory=lambda: _env_csv("WEB_SEARCH_NEWS_INCLUDE_DOMAINS")
    )
    web_search_exclude_domains: list[str] = field(
        default_factory=lambda: _env_csv("WEB_SEARCH_EXCLUDE_DOMAINS")
    )
    web_search_cache_ttl_seconds: float = field(
        default_factory=lambda: _env_float("WEB_SEARCH_CACHE_TTL_SECONDS", 60.0)
    )
    info_answer_polish_enabled: bool = field(
        default_factory=lambda: _env_bool("INFO_ANSWER_POLISH_ENABLED", False)
    )
    action_response_polish_enabled: bool = field(
        default_factory=lambda: _env_bool("ACTION_RESPONSE_POLISH_ENABLED", False)
    )
    agent_session_memory_enabled: bool = field(
        default_factory=lambda: _env_bool(
            "AGENT_SESSION_MEMORY_ENABLED",
            not _env_bool("USE_MOCK_CLIENTS", False),
        )
    )
    agent_session_memory_max_messages: int = field(
        default_factory=lambda: _env_int("AGENT_SESSION_MEMORY_MAX_MESSAGES", 20)
    )
    llm_timeout_seconds: float = field(
        default_factory=lambda: _env_float("LLM_TIMEOUT_SECONDS", 5.0)
    )
    router_llm_timeout_seconds: float = field(
        default_factory=lambda: _env_float(
            "ROUTER_LLM_TIMEOUT_SECONDS",
            _env_float("LLM_TIMEOUT_SECONDS", 5.0),
        )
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
    response_ollama_num_ctx: int = field(
        default_factory=lambda: _env_int("RESPONSE_OLLAMA_NUM_CTX", 4096)
    )
    response_ollama_num_predict: int = field(
        default_factory=lambda: _env_int("RESPONSE_OLLAMA_NUM_PREDICT", 64)
    )
    info_model_timeout_seconds: float = field(
        default_factory=lambda: _env_float("INFO_MODEL_TIMEOUT_SECONDS", 2.0)
    )
    reference_model_timeout_seconds: float = field(
        default_factory=lambda: _env_float("REFERENCE_MODEL_TIMEOUT_SECONDS", 5.0)
    )
    memory_worker_base_url: str | None = field(
        default_factory=lambda: _env_value("MEMORY_WORKER_BASE_URL")
    )
    memory_query_timeout_seconds: float = field(
        default_factory=lambda: _env_float("MEMORY_QUERY_TIMEOUT_SECONDS", 3.0)
    )
    max_loop_count: int = field(default_factory=lambda: _env_int("MAX_LOOP_COUNT", 3))
    agent_graph_checkpointer_enabled: bool = field(
        default_factory=lambda: _env_bool("AGENT_GRAPH_CHECKPOINTER_ENABLED", False)
    )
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
    ollama_num_ctx: int = field(default_factory=lambda: _env_int("OLLAMA_NUM_CTX", 16384))
    ollama_num_predict: int = field(
        default_factory=lambda: _env_int("OLLAMA_NUM_PREDICT", 2048)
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
    memory_client: MemoryClient = field(default_factory=MockMemoryClient)
    reasoning_client: LLMClient | None = None
    response_client: LLMClient | None = None
    info_answer_client: LLMClient | None = None
    reference_resolution_client: LLMClient | None = None
    conversation_store: InMemoryConversationStore | None = None


def build_dependencies(settings: Settings | None = None) -> AgentDependencies:
    settings = settings or Settings()

    llm_clients: dict[tuple[str, int, int], LLMClient] = {}

    def _llm_for_model(
        model_override: str | None,
        *,
        num_ctx: int | None = None,
        num_predict: int | None = None,
    ) -> LLMClient:
        effective_num_ctx = num_ctx if num_ctx is not None else settings.ollama_num_ctx
        effective_num_predict = (
            num_predict if num_predict is not None else settings.ollama_num_predict
        )
        cache_key = (
            model_override or settings.ollama_model or "__provider_default__",
            effective_num_ctx,
            effective_num_predict,
        )
        client = llm_clients.get(cache_key)
        if client is None:
            client = get_llm_client(
                settings,
                model_override=model_override,
                num_ctx_override=effective_num_ctx,
                num_predict_override=effective_num_predict,
            )
            llm_clients[cache_key] = client
        return client

    reasoning_client = _llm_for_model(settings.reasoning_model)
    response_client = _llm_for_model(
        settings.response_model or settings.reasoning_model,
        num_ctx=settings.response_ollama_num_ctx,
        num_predict=settings.response_ollama_num_predict,
    )
    info_answer_client = _llm_for_model(
        settings.info_model or settings.response_model or settings.reasoning_model
    )
    reference_resolution_client = _llm_for_model(
        settings.reference_model or settings.reasoning_model
    )
    web_search_client = _build_web_search_client(settings)
    logger.info(
        "Agent dependencies initialized: use_mock_clients=%s, requested_web_search_provider=%s, selected_web_search_client=%s, tavily_key_present=%s, agent_total_timeout_seconds=%s, web_search_timeout_seconds=%s, validation_timeout_seconds=%s",
        settings.use_mock_clients,
        settings.web_search_provider,
        type(web_search_client).__name__,
        bool(settings.tavily_api_key),
        settings.agent_total_timeout_seconds,
        settings.web_search_timeout_seconds,
        settings.validation_timeout_seconds,
    )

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

    if settings.use_mock_clients or not settings.memory_worker_base_url:
        memory_client: MemoryClient = MockMemoryClient()
    else:
        memory_client = HttpMemoryClient(
            memory_worker_base_url=settings.memory_worker_base_url,
            api_key=settings.spring_to_agent_token,
            api_key_header=settings.internal_api_token_header,
            timeout_seconds=settings.memory_query_timeout_seconds,
        )

    return AgentDependencies(
        settings=settings,
        llm_client=reasoning_client,
        context_client=context_client,
        object_policy_client=object_policy_client,
        web_search_client=web_search_client,
        memory_client=memory_client,
        reasoning_client=reasoning_client,
        response_client=response_client,
        info_answer_client=info_answer_client,
        reference_resolution_client=reference_resolution_client,
        conversation_store=(
            InMemoryConversationStore(
                max_messages_per_session=settings.agent_session_memory_max_messages
            )
            if settings.agent_session_memory_enabled
            else None
        ),
    )


def close_dependencies(dependencies: AgentDependencies) -> None:
    clients = (
        dependencies.llm_client,
        dependencies.reasoning_client,
        dependencies.response_client,
        dependencies.info_answer_client,
        dependencies.reference_resolution_client,
        dependencies.context_client,
        dependencies.object_policy_client,
        dependencies.web_search_client,
        dependencies.memory_client,
    )
    unique_clients = []
    seen: set[int] = set()
    for client in clients:
        if client is None or id(client) in seen:
            continue
        seen.add(id(client))
        if callable(getattr(client, "aclose", None)):
            unique_clients.append(client)
    if not unique_clients:
        return

    async def _close_all() -> None:
        for client in unique_clients:
            await client.aclose()

    get_async_runtime().run(_close_all(), timeout_seconds=5.0)


def _build_web_search_client(settings: Settings) -> WebSearchClient:
    provider = settings.web_search_provider.strip().lower()
    if settings.use_mock_clients:
        return MockWebSearchClient()

    selected = provider
    if selected == "auto":
        if settings.tavily_api_key:
            selected = "tavily"
        else:
            return DisabledWebSearchClient(
                "WEB_SEARCH_NOT_CONFIGURED: TAVILY_API_KEY is missing while WEB_SEARCH_PROVIDER=auto."
            )

    if selected == "tavily":
        api_key = settings.tavily_api_key
        if not api_key:
            return DisabledWebSearchClient(
                "WEB_SEARCH_NOT_CONFIGURED: TAVILY_API_KEY is missing while WEB_SEARCH_PROVIDER=tavily."
            )
        client: WebSearchClient = TavilyWebSearchClient(
            api_key=api_key,
            timeout_seconds=settings.web_search_timeout_seconds,
            max_results=settings.web_search_max_results,
            search_depth=settings.web_search_depth,
            country=settings.web_search_country,
            topic=settings.web_search_topic,
            time_range=settings.web_search_time_range,
            include_domains=settings.web_search_include_domains,
            news_include_domains=settings.web_search_news_include_domains,
            exclude_domains=settings.web_search_exclude_domains,
        )
    else:
        return DisabledWebSearchClient(
            f"WEB_SEARCH_PROVIDER_UNSUPPORTED: {settings.web_search_provider}"
        )

    if settings.web_search_cache_ttl_seconds <= 0:
        return client
    return CachingWebSearchClient(client, ttl_seconds=settings.web_search_cache_ttl_seconds)


def _env_bool(name: str, default: bool) -> bool:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    return raw_value.lower() in {"1", "true", "yes", "on"}


def _env_value(name: str) -> str | None:
    raw_value = os.getenv(name)
    if raw_value is not None and raw_value.strip():
        return raw_value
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


def _env_int(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    return int(raw_value)


def _env_csv(name: str) -> list[str]:
    raw_value = os.getenv(name)
    if raw_value is None:
        return []
    return [item.strip() for item in raw_value.split(",") if item.strip()]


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
