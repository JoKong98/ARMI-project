from __future__ import annotations

import hashlib
from typing import Protocol


class EmbeddingClient(Protocol):
    model_name: str

    def embed(self, text: str) -> list[float]:
        """Return an embedding vector for text."""


class MockEmbeddingClient:
    model_name = "mock-embedding-v1"

    def embed(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        return [round(byte / 255, 6) for byte in digest[:8]]
