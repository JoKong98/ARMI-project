from __future__ import annotations

import pytest

from app.clients.embedding_client import VertexEmbeddingClient, build_embedding_client
from app.clients.vector_search_client import VertexVectorSearchClient, build_vector_search_client
from app.config import Settings


def test_build_embedding_client_requires_project_for_vertex() -> None:
    with pytest.raises(ValueError, match="GCP_PROJECT_ID"):
        build_embedding_client(Settings(memory_embedding_provider="vertex", gcp_project_id=None))


def test_vertex_embedding_client_uses_model() -> None:
    client = VertexEmbeddingClient(
        project_id="project",
        location="asia-northeast3",
        model_name="text-embedding-005",
        output_dimensionality=4,
        model=FakeEmbeddingModel(),
    )

    embedding = client.embed("환자의 개인 추억")

    assert embedding == [0.1, 0.2, 0.3, 0.4]


def test_build_vector_search_client_requires_project_for_vertex() -> None:
    with pytest.raises(ValueError, match="GCP_PROJECT_ID"):
        build_vector_search_client(
            Settings(memory_vector_store="vertex", gcp_project_id=None, vertex_vector_index_name="idx")
        )


def test_build_vector_search_client_requires_index_name_for_vertex() -> None:
    with pytest.raises(ValueError, match="VERTEX_VECTOR_INDEX_NAME"):
        build_vector_search_client(
            Settings(memory_vector_store="vertex", gcp_project_id="project", vertex_vector_index_name=None)
        )


def test_vertex_vector_search_client_upserts_datapoint_with_restricts() -> None:
    fake_index = FakeVectorIndex()
    client = VertexVectorSearchClient(
        project_id="project",
        location="asia-northeast3",
        index_name="index",
        index=fake_index,
    )

    client.upsert(
        datapoint_id="memory-1",
        embedding=[0.1, 0.2],
        restricts={
            "patient_id": ["101"],
            "memory_category": ["EPISODIC"],
        },
    )

    assert len(fake_index.datapoints) == 1
    datapoint = fake_index.datapoints[0]
    assert datapoint.datapoint_id == "memory-1"
    assert list(datapoint.feature_vector) == pytest.approx([0.1, 0.2])
    restricts = {restrict.namespace: list(restrict.allow_list) for restrict in datapoint.restricts}
    assert restricts == {
        "patient_id": ["101"],
        "memory_category": ["EPISODIC"],
    }


class FakeEmbedding:
    values = [0.1, 0.2, 0.3, 0.4]


class FakeEmbeddingModel:
    def get_embeddings(self, texts, **kwargs):
        assert texts == ["환자의 개인 추억"]
        assert kwargs == {"output_dimensionality": 4}
        return [FakeEmbedding()]


class FakeVectorIndex:
    def __init__(self) -> None:
        self.datapoints = []

    def upsert_datapoints(self, datapoints):
        self.datapoints.extend(datapoints)
