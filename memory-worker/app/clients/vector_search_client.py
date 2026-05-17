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

    def find_nearest(
        self,
        embedding: list[float],
        patient_id: int,
        top_k: int = 5,
    ) -> list[str]:
        """Return datapoint IDs nearest to the given embedding, filtered by patient_id."""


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

    def find_nearest(
        self,
        embedding: list[float],
        patient_id: int,
        top_k: int = 5,
    ) -> list[str]:
        return []


class VertexVectorSearchClient:
    def __init__(
        self,
        project_id: str,
        location: str,
        index_name: str,
        index_endpoint_name: str,
        deployed_index_id: str,
        index=None,
        index_endpoint=None,
    ) -> None:
        self._project_id = project_id
        self._location = location
        self._index_name = index_name
        self._index_endpoint_name = index_endpoint_name
        self._deployed_index_id = deployed_index_id
        self._index = index
        self._index_endpoint = index_endpoint

    def upsert(
        self,
        datapoint_id: str,
        embedding: list[float],
        restricts: dict[str, list[str]],
    ) -> None:
        index = self._index or self._load_index()
        datapoint = self._build_datapoint(datapoint_id, embedding, restricts)
        index.upsert_datapoints(datapoints=[datapoint])

    def find_nearest(
        self,
        embedding: list[float],
        patient_id: int,
        top_k: int = 5,
    ) -> list[str]:
        from google.cloud.aiplatform.matching_engine.matching_engine_index_endpoint import Namespace

        endpoint = self._index_endpoint or self._load_index_endpoint()
        response = endpoint.find_neighbors(
            deployed_index_id=self._deployed_index_id,
            queries=[embedding],
            num_neighbors=top_k,
            filter=[Namespace(name="patient_id", allow_tokens=[str(patient_id)])],
        )
        if not response or not response[0]:
            return []
        return [neighbor.id for neighbor in response[0]]

    def _load_index(self):
        from google.cloud import aiplatform

        aiplatform.init(project=self._project_id, location=self._location)
        self._index = aiplatform.MatchingEngineIndex(index_name=self._index_name)
        return self._index

    def _load_index_endpoint(self):
        from google.cloud import aiplatform

        aiplatform.init(project=self._project_id, location=self._location)
        self._index_endpoint = aiplatform.MatchingEngineIndexEndpoint(
            index_endpoint_name=self._index_endpoint_name
        )
        return self._index_endpoint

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
        if not settings.vertex_vector_index_endpoint_name:
            raise ValueError("VERTEX_VECTOR_INDEX_ENDPOINT_NAME is required when MEMORY_VECTOR_STORE=vertex")
        if not settings.vertex_vector_deployed_index_id:
            raise ValueError("VERTEX_VECTOR_DEPLOYED_INDEX_ID is required when MEMORY_VECTOR_STORE=vertex")
        return VertexVectorSearchClient(
            project_id=settings.gcp_project_id,
            location=settings.gcp_location,
            index_name=settings.vertex_vector_index_name,
            index_endpoint_name=settings.vertex_vector_index_endpoint_name,
            deployed_index_id=settings.vertex_vector_deployed_index_id,
        )
    raise ValueError(f"Unsupported memory vector store: {settings.memory_vector_store}")
