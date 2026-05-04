from __future__ import annotations

import os
from dataclasses import dataclass

from app.clients.context_client import ContextClient, HttpContextClient, MockContextClient
from app.clients.llm_client import LLMClient, MockLLMClient
from app.clients.object_policy_client import (
    HttpObjectPolicyClient,
    MockObjectPolicyClient,
    ObjectPolicyClient,
)
from app.clients.web_search_client import MockWebSearchClient, WebSearchClient


@dataclass(frozen=True)
class Settings:
    llm_provider: str = os.getenv("LLM_PROVIDER", "mock")
    llm_api_key: str | None = os.getenv("LLM_API_KEY")
    spring_base_url: str | None = os.getenv("SPRING_BASE_URL")
    spring_api_key: str | None = os.getenv("SPRING_API_KEY")
    spring_api_key_header: str = os.getenv("SPRING_API_KEY_HEADER", "Authorization")
    use_mock_clients: bool = os.getenv("USE_MOCK_CLIENTS", "false").lower() == "true"
    spring_tool_timeout_seconds: float = float(os.getenv("SPRING_TOOL_TIMEOUT_SECONDS", "3"))
    web_search_timeout_seconds: float = float(os.getenv("WEB_SEARCH_TIMEOUT_SECONDS", "3"))
    llm_timeout_seconds: float = float(os.getenv("LLM_TIMEOUT_SECONDS", "5"))
    max_loop_count: int = int(os.getenv("MAX_LOOP_COUNT", "3"))


@dataclass(frozen=True)
class AgentDependencies:
    settings: Settings
    llm_client: LLMClient
    context_client: ContextClient
    object_policy_client: ObjectPolicyClient
    web_search_client: WebSearchClient


def build_dependencies(settings: Settings | None = None) -> AgentDependencies:
    settings = settings or Settings()

    llm_client: LLMClient = MockLLMClient()
    web_search_client: WebSearchClient = MockWebSearchClient()

    if settings.use_mock_clients or not settings.spring_base_url:
        context_client: ContextClient = MockContextClient()
        object_policy_client: ObjectPolicyClient = MockObjectPolicyClient()
    else:
        context_client = HttpContextClient(
            spring_base_url=settings.spring_base_url,
            api_key=settings.spring_api_key,
            api_key_header=settings.spring_api_key_header,
            timeout_seconds=settings.spring_tool_timeout_seconds,
        )
        object_policy_client = HttpObjectPolicyClient(
            spring_base_url=settings.spring_base_url,
            api_key=settings.spring_api_key,
            api_key_header=settings.spring_api_key_header,
            timeout_seconds=settings.spring_tool_timeout_seconds,
        )

    return AgentDependencies(
        settings=settings,
        llm_client=llm_client,
        context_client=context_client,
        object_policy_client=object_policy_client,
        web_search_client=web_search_client,
    )
