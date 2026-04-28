from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest

from app.clients.llm_client import (
    GemmaOllamaLLMClient,
    LLMJsonParseError,
    QwenOllamaLLMClient,
    extract_json_from_text,
    get_llm_client,
)
from app.config import Settings


def test_provider_qwen_selects_qwen_client() -> None:
    settings = Settings(llm_provider="ollama_qwen", ollama_qwen_model="custom-qwen")

    client = get_llm_client(settings)

    assert isinstance(client, QwenOllamaLLMClient)
    assert client.model == "custom-qwen"
    assert client.provider == "ollama_qwen"


def test_provider_gemma_selects_gemma_client() -> None:
    settings = Settings(llm_provider="ollama_gemma", ollama_gemma_model="custom-gemma")

    client = get_llm_client(settings)

    assert isinstance(client, GemmaOllamaLLMClient)
    assert client.model == "custom-gemma"
    assert client.provider == "ollama_gemma"


def test_extract_json_from_fenced_response() -> None:
    result = extract_json_from_text('```json\n{"intent":"DELIVER_OBJECT"}\n```')

    assert result == {"intent": "DELIVER_OBJECT"}


def test_extract_json_from_response_with_explanation() -> None:
    result = extract_json_from_text('분석 결과입니다.\n{"intent":"CALL_NURSE"}\n확인했습니다.')

    assert result == {"intent": "CALL_NURSE"}


def test_json_parse_failure_raises_structured_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.clients.llm_client._try_repair_json", lambda candidate: None)

    with pytest.raises(LLMJsonParseError):
        extract_json_from_text("json object가 아닙니다.")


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

    result = asyncio.run(client.complete_json([{"role": "user", "content": "휴대폰 줘"}]))

    assert result == {"intent": "DELIVER_OBJECT"}
    assert captured["url"] == "http://ollama.local/api/chat"
    assert captured["body"]["model"] == "qwen-test"
    assert captured["body"]["stream"] is False
    assert captured["body"]["think"] is False
    assert captured["body"]["options"] == {"temperature": 0.2, "top_p": 0.8}
