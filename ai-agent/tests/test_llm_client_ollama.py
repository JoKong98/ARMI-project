from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest

from app.clients.llm_client import (
    GemmaOllamaLLMClient,
    LLMJsonParseError,
    MockLLMClient,
    QwenOllamaLLMClient,
    extract_json_from_text,
    get_llm_client,
)
from app.config import Settings, build_dependencies


def test_provider_mock_selects_mock_client() -> None:
    client = get_llm_client(Settings(llm_provider="mock"))

    assert isinstance(client, MockLLMClient)


def test_provider_qwen_selects_qwen_client() -> None:
    settings = Settings(llm_provider="ollama_qwen", ollama_model="custom-qwen")

    client = get_llm_client(settings)

    assert isinstance(client, QwenOllamaLLMClient)
    assert client.model == "custom-qwen"
    assert client.provider == "ollama_qwen"


def test_response_role_uses_shorter_ollama_generation_options() -> None:
    dependencies = build_dependencies(
        Settings(
            llm_provider="ollama_qwen",
            ollama_model="qwen-test",
            ollama_num_ctx=16384,
            ollama_num_predict=2048,
            response_ollama_num_ctx=4096,
            response_ollama_num_predict=64,
        )
    )

    assert isinstance(dependencies.reasoning_client, QwenOllamaLLMClient)
    assert isinstance(dependencies.response_client, QwenOllamaLLMClient)
    assert dependencies.reasoning_client is not dependencies.response_client
    assert dependencies.reasoning_client.num_ctx == 16384
    assert dependencies.reasoning_client.num_predict == 2048
    assert dependencies.response_client.num_ctx == 4096
    assert dependencies.response_client.num_predict == 64


def test_ollama_model_env_is_used(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "ollama_qwen")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3:30b-a3b-instruct-2507-q4_K_M")

    client = get_llm_client(Settings())

    assert isinstance(client, QwenOllamaLLMClient)
    assert client.model == "qwen3:30b-a3b-instruct-2507-q4_K_M"


def test_provider_env_takes_precedence_over_model_name_family() -> None:
    settings = Settings(llm_provider="ollama_qwen", ollama_model="gemma4:31b-it-q4_K_M")

    client = get_llm_client(settings)

    assert isinstance(client, QwenOllamaLLMClient)
    assert client.provider == "ollama_qwen"
    assert client.model == "gemma4:31b-it-q4_K_M"


def test_provider_gemma_selects_gemma_client() -> None:
    settings = Settings(llm_provider="ollama_gemma", ollama_model="custom-gemma")

    client = get_llm_client(settings)

    assert isinstance(client, GemmaOllamaLLMClient)
    assert client.model == "custom-gemma"
    assert client.provider == "ollama_gemma"


def test_ollama_provider_requires_model() -> None:
    with pytest.raises(ValueError, match="OLLAMA_MODEL"):
        get_llm_client(Settings(llm_provider="ollama_qwen", ollama_model=None))


def test_extract_json_from_fenced_response() -> None:
    result = extract_json_from_text('```json\n{"intent":"DELIVER_OBJECT"}\n```')

    assert result == {"intent": "DELIVER_OBJECT"}


def test_extract_json_from_response_with_explanation() -> None:
    result = extract_json_from_text('prefix\n{"intent":"CALL_NURSE"}\nsuffix')

    assert result == {"intent": "CALL_NURSE"}


def test_json_parse_failure_raises_structured_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.clients.llm_client._try_repair_json", lambda candidate: None)

    with pytest.raises(LLMJsonParseError):
        extract_json_from_text("json object not found")


def test_complete_json_sends_ollama_chat_options_and_parses_response() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content.decode())
        return httpx.Response(
            200,
            json={"message": {"content": '```json\n{"intent":"DELIVER_OBJECT"}\n```'}},
        )

    client = QwenOllamaLLMClient(
        base_url="http://ollama.local",
        model="qwen-test",
        timeout=12,
        temperature=0.2,
        top_p=0.8,
        think=False,
        transport=httpx.MockTransport(handler),
    )

    result = asyncio.run(client.complete_json([{"role": "user", "content": "bring water"}]))

    assert result == {"intent": "DELIVER_OBJECT"}
    assert captured["url"] == "http://ollama.local/api/chat"
    assert captured["body"]["model"] == "qwen-test"
    assert captured["body"]["stream"] is False
    assert captured["body"]["think"] is False
    assert captured["body"]["format"] == "json"
    assert captured["body"]["messages"][0]["content"].startswith("/no_think\n")
    assert captured["body"]["messages"][-1]["content"].endswith("\n/no_think")
    assert captured["body"]["keep_alive"] == "30m"
    assert captured["body"]["options"] == {
        "temperature": 0.2,
        "top_p": 0.8,
        "num_ctx": 16384,
        "num_predict": 2048,
    }


def test_ollama_option_env_values_are_sent_in_chat_payload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content.decode())
        return httpx.Response(200, json={"message": {"content": '{"ok": true}'}})

    monkeypatch.setenv("OLLAMA_NUM_CTX", "4096")
    monkeypatch.setenv("OLLAMA_NUM_PREDICT", "128")
    monkeypatch.setenv("OLLAMA_KEEP_ALIVE", "45m")
    settings = Settings(llm_provider="ollama_qwen", ollama_model="qwen-test")
    client = QwenOllamaLLMClient(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model or "qwen-test",
        timeout=settings.ollama_timeout_seconds,
        temperature=settings.ollama_temperature,
        top_p=settings.ollama_top_p,
        think=settings.ollama_think,
        num_ctx=settings.ollama_num_ctx,
        num_predict=settings.ollama_num_predict,
        keep_alive=settings.ollama_keep_alive,
        transport=httpx.MockTransport(handler),
    )

    asyncio.run(client.complete_json([{"role": "user", "content": "test"}]))

    assert captured["body"]["keep_alive"] == "45m"
    assert captured["body"]["options"]["num_ctx"] == 4096
    assert captured["body"]["options"]["num_predict"] == 128
