from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from pathlib import Path

from app.clients.context_client import ContextClient, HttpContextClient, MockContextClient
from app.clients.llm_client import LLMClient, get_llm_client
from app.clients.object_policy_client import (
    HttpObjectPolicyClient,
    MockObjectPolicyClient,
    ObjectPolicyClient,
)
from app.clients.web_search_client import (
    BraveWebSearchClient,
    CachingWebSearchClient,
    GoogleCustomSearchClient,
    MockWebSearchClient,
    TavilyWebSearchClient,
    WebSearchClient,
)
from app.services.conversation_memory import InMemoryConversationStore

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
    web_search_provider: str = field(
        default_factory=lambda: os.getenv("WEB_SEARCH_PROVIDER", "auto")
    )
    web_search_api_key: str | None = field(
        default_factory=lambda: os.getenv("WEB_SEARCH_API_KEY")
    )
    tavily_api_key: str | None = field(default_factory=lambda: os.getenv("TAVILY_API_KEY"))
    brave_search_api_key: str | None = field(
        default_factory=lambda: os.getenv("BRAVE_SEARCH_API_KEY")
    )
    google_search_api_key: str | None = field(
        default_factory=lambda: os.getenv("GOOGLE_SEARCH_API_KEY")
    )
    google_search_engine_id: str | None = field(
        default_factory=lambda: os.getenv("GOOGLE_SEARCH_ENGINE_ID")
        or os.getenv("GOOGLE_CSE_ID")
    )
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
    brave_search_country: str = field(
        default_factory=lambda: os.getenv("BRAVE_SEARCH_COUNTRY", "KR")
    )
    web_search_language: str = field(
        default_factory=lambda: os.getenv("WEB_SEARCH_LANGUAGE", "ko")
    )
    google_language_restrict: str | None = field(
        default_factory=lambda: os.getenv("GOOGLE_SEARCH_LANGUAGE_RESTRICT")
    )
    web_search_cache_ttl_seconds: float = field(
        default_factory=lambda: _env_float("WEB_SEARCH_CACHE_TTL_SECONDS", 60.0)
    )
    info_answer_polish_enabled: bool = field(
        default_factory=lambda: _env_bool("INFO_ANSWER_POLISH_ENABLED", True)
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
        default_factory=lambda: _env_float("INFO_MODEL_TIMEOUT_SECONDS", 30.0)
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
    conversation_store: InMemoryConversationStore | None = None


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
    web_search_client = _build_web_search_client(settings)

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
        conversation_store=(
            InMemoryConversationStore(
                max_messages_per_session=settings.agent_session_memory_max_messages
            )
            if settings.agent_session_memory_enabled
            else None
        ),
    )


def _build_web_search_client(settings: Settings) -> WebSearchClient:
    provider = settings.web_search_provider.strip().lower()
    if settings.use_mock_clients or provider == "mock":
        return MockWebSearchClient()

    selected = provider
    if selected == "auto":
        if settings.tavily_api_key or settings.web_search_api_key:
            selected = "tavily"
        elif settings.brave_search_api_key:
            selected = "brave"
        elif settings.google_search_api_key and settings.google_search_engine_id:
            selected = "google"
        else:
            return MockWebSearchClient()

    if selected == "tavily":
        api_key = settings.tavily_api_key or settings.web_search_api_key
        if not api_key:
            return MockWebSearchClient()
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
    elif selected == "brave":
        api_key = settings.brave_search_api_key or settings.web_search_api_key
        if not api_key:
            return MockWebSearchClient()
        client = BraveWebSearchClient(
            api_key=api_key,
            timeout_seconds=settings.web_search_timeout_seconds,
            max_results=settings.web_search_max_results,
            country=settings.brave_search_country,
            search_lang=settings.web_search_language,
        )
    elif selected == "google":
        api_key = settings.google_search_api_key or settings.web_search_api_key
        if not api_key or not settings.google_search_engine_id:
            return MockWebSearchClient()
        client = GoogleCustomSearchClient(
            api_key=api_key,
            search_engine_id=settings.google_search_engine_id,
            timeout_seconds=settings.web_search_timeout_seconds,
            max_results=settings.web_search_max_results,
            language_restrict=settings.google_language_restrict,
        )
    else:
        return MockWebSearchClient()

    if settings.web_search_cache_ttl_seconds <= 0:
        return client
    return CachingWebSearchClient(
        client,
        ttl_seconds=settings.web_search_cache_ttl_seconds,
    )


def _build_web_search_client(settings: Settings) -> WebSearchClient:
    provider = settings.web_search_provider.strip().lower()
    if settings.use_mock_clients or provider == "mock":
        return MockWebSearchClient()

    selected = provider
    if selected == "auto":
        if settings.tavily_api_key or settings.web_search_api_key:
            selected = "tavily"
        elif settings.brave_search_api_key:
            selected = "brave"
        elif settings.google_search_api_key and settings.google_search_engine_id:
            selected = "google"
        else:
            return MockWebSearchClient()

    if selected == "tavily":
        api_key = settings.tavily_api_key or settings.web_search_api_key
        if not api_key:
            return MockWebSearchClient()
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
    elif selected == "brave":
        api_key = settings.brave_search_api_key or settings.web_search_api_key
        if not api_key:
            return MockWebSearchClient()
        client = BraveWebSearchClient(
            api_key=api_key,
            timeout_seconds=settings.web_search_timeout_seconds,
            max_results=settings.web_search_max_results,
            country=settings.brave_search_country,
            search_lang=settings.web_search_language,
        )
    elif selected == "google":
        api_key = settings.google_search_api_key or settings.web_search_api_key
        if not api_key or not settings.google_search_engine_id:
            return MockWebSearchClient()
        client = GoogleCustomSearchClient(
            api_key=api_key,
            search_engine_id=settings.google_search_engine_id,
            timeout_seconds=settings.web_search_timeout_seconds,
            max_results=settings.web_search_max_results,
            language_restrict=settings.google_language_restrict,
        )
    else:
        return MockWebSearchClient()

    if settings.web_search_cache_ttl_seconds <= 0:
        return client
    return CachingWebSearchClient(client, ttl_seconds=settings.web_search_cache_ttl_seconds)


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
