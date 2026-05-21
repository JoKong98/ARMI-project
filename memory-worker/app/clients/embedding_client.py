from __future__ import annotations

import hashlib
from typing import Protocol

from app.config import Settings


class EmbeddingClient(Protocol):
    model_name: str

    def embed(self, text: str, task_type: str = "RETRIEVAL_DOCUMENT") -> list[float]:
        """Return an embedding vector for text."""


class MockEmbeddingClient:
    model_name = "mock-embedding-v1"

    def embed(self, text: str, task_type: str = "RETRIEVAL_DOCUMENT") -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        return [round(byte / 255, 6) for byte in digest[:8]]


class VertexEmbeddingClient:
    def __init__(
        self,
        project_id: str,
        location: str,
        model_name: str,
        output_dimensionality: int | None = None,
        model=None,
    ) -> None:
        self.model_name = model_name
        self._project_id = project_id
        self._location = location
        self._output_dimensionality = output_dimensionality
        self._model = model

    def embed(self, text: str, task_type: str = "RETRIEVAL_DOCUMENT") -> list[float]:
        from vertexai.language_models import TextEmbeddingInput

        model = self._model or self._load_model()
        text_input = TextEmbeddingInput(text, task_type)
        kwargs = {}
        if self._output_dimensionality is not None:
            kwargs["output_dimensionality"] = self._output_dimensionality
        embeddings = model.get_embeddings([text_input], **kwargs)
        if not embeddings:
            raise RuntimeError("Vertex AI embedding response is empty.")
        return list(embeddings[0].values)

    def _load_model(self):
        import vertexai
        from vertexai.language_models import TextEmbeddingModel

        vertexai.init(project=self._project_id, location=self._location)
        self._model = TextEmbeddingModel.from_pretrained(self.model_name)
        return self._model


def build_embedding_client(settings: Settings) -> EmbeddingClient:
    if settings.memory_embedding_provider == "mock":
        return MockEmbeddingClient()
    if settings.memory_embedding_provider == "vertex":
        if not settings.gcp_project_id:
            raise ValueError("GCP_PROJECT_ID is required when MEMORY_EMBEDDING_PROVIDER=vertex")
        return VertexEmbeddingClient(
            project_id=settings.gcp_project_id,
            location=settings.gcp_location,
            model_name=settings.memory_embedding_model,
            output_dimensionality=settings.memory_embedding_output_dimensionality,
        )
    raise ValueError(f"Unsupported memory embedding provider: {settings.memory_embedding_provider}")
