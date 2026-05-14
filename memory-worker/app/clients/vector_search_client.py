from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from app.config import Settings


class VectorSearchClient(Protocol):
    def upsert(
        self,
        datapoint_id: str,
        embedding: list[float],
        restricts: dict[str, list[str]],
    ) -> None:
        """Upsert a vector datapoint."""


@dataclass
class VectorUpsertRecord:
    datapoint_id: str
    embedding: list[float]
    restricts: dict[str, list[str]]


@dataclass
class MockVectorSearchClient:
    upserts: list[VectorUpsertRecord] = field(default_factory=list)

    def upsert(
        self,
        datapoint_id: str,
        embedding: list[float],
        restricts: dict[str, list[str]],
    ) -> None:
        self.upserts.append(
            VectorUpsertRecord(
                datapoint_id=datapoint_id,
                embedding=embedding,
                restricts=restricts,
            )
        )


class VertexVectorSearchClient:
    def __init__(
        self,
        project_id: str,
        location: str,
        index_name: str,
        index=None,
    ) -> None:
        self._project_id = project_id
        self._location = location
        self._index_name = index_name
        self._index = index

    def upsert(
        self,
        datapoint_id: str,
        embedding: list[float],
        restricts: dict[str, list[str]],
    ) -> None:
        index = self._index or self._load_index()
        datapoint = self._build_datapoint(datapoint_id, embedding, restricts)
        index.upsert_datapoints(datapoints=[datapoint])

    def _load_index(self):
        from google.cloud import aiplatform

        aiplatform.init(project=self._project_id, location=self._location)
        self._index = aiplatform.MatchingEngineIndex(index_name=self._index_name)
        return self._index

    def _build_datapoint(
        self,
        datapoint_id: str,
        embedding: list[float],
        restricts: dict[str, list[str]],
    ):
        from google.cloud.aiplatform_v1.types import IndexDatapoint

        return IndexDatapoint(
            datapoint_id=datapoint_id,
            feature_vector=embedding,
            restricts=[
                IndexDatapoint.Restriction(namespace=namespace, allow_list=allow_list)
                for namespace, allow_list in restricts.items()
            ],
        )


def build_vector_search_client(settings: Settings) -> VectorSearchClient:
    if settings.memory_vector_store == "mock":
        return MockVectorSearchClient()
    if settings.memory_vector_store == "vertex":
        if not settings.gcp_project_id:
            raise ValueError("GCP_PROJECT_ID is required when MEMORY_VECTOR_STORE=vertex")
        if not settings.vertex_vector_index_name:
            raise ValueError("VERTEX_VECTOR_INDEX_NAME is required when MEMORY_VECTOR_STORE=vertex")
        return VertexVectorSearchClient(
            project_id=settings.gcp_project_id,
            location=settings.gcp_location,
            index_name=settings.vertex_vector_index_name,
        )
    raise ValueError(f"Unsupported memory vector store: {settings.memory_vector_store}")
