from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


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
