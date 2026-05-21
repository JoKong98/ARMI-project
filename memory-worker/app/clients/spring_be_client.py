from __future__ import annotations

import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from app.schemas.memory import SessionMemoryRequest, StoredMemory

logger = logging.getLogger(__name__)


@dataclass
class SpringBeClient:
    base_url: str
    token: str
    header_name: str = "X-Internal-Token"
    timeout: float = 10.0

    def save_memory(self, stored: StoredMemory, request: SessionMemoryRequest) -> None:
        payload = {
            "datapointId": stored.vector_datapoint_id,
            "patientId": stored.patient_id,
            "sessionId": stored.session_id,
            "tabletId": request.tablet_id,
            "bedStationId": request.bed_station_id,
            "sessionStartedAt": request.started_at.isoformat(),
            "sessionEndedAt": request.ended_at.isoformat() if request.ended_at else None,
            "memoryCategory": stored.memory_category,
            "memoryType": stored.memory_type,
            "content": stored.content,
            "chunkText": stored.chunk_text,
            "evidenceSnippet": stored.evidence_snippet,
            "importance": stored.importance,
            "confidence": stored.confidence,
            "sourceChatMessageIds": stored.source_chat_message_ids,
            "sourceRequestIds": stored.source_request_ids,
            "embeddingModel": stored.embedding_model,
        }
        url = f"{self.base_url}/internal/api/v1/agent/memories"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                self.header_name: self.token,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                logger.info(
                    "Saved memory to Spring BE: datapointId=%s status=%s",
                    stored.vector_datapoint_id,
                    response.status,
                )
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8")
            logger.error("Failed to save memory to Spring BE: status=%s body=%s", e.code, body)
            raise
        except Exception as e:
            logger.error("Failed to save memory to Spring BE: %s", e)
            raise

    def get_memories(self, datapoint_ids: list[str]) -> list[dict[str, Any]]:
        if not datapoint_ids:
            return []
        query_string = urllib.parse.urlencode(
            [("datapointIds", did) for did in datapoint_ids]
        )
        url = f"{self.base_url}/internal/api/v1/agent/memories?{query_string}"
        req = urllib.request.Request(
            url,
            headers={
                "Accept": "application/json",
                self.header_name: self.token,
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
                return body.get("data", [])
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8")
            logger.error("Failed to get memories from Spring BE: status=%s body=%s", e.code, body)
            raise
        except Exception as e:
            logger.error("Failed to get memories from Spring BE: %s", e)
            raise


def build_spring_be_client(settings) -> SpringBeClient | None:
    if not settings.spring_be_base_url:
        logger.info("SPRING_BE_BASE_URL not set, Spring BE client disabled")
        return None
    if not settings.agent_to_spring_token:
        logger.warning("AGENT_TO_SPRING_TOKEN not set, Spring BE client disabled")
        return None
    return SpringBeClient(
        base_url=settings.spring_be_base_url.rstrip("/"),
        token=settings.agent_to_spring_token,
        header_name=settings.internal_api_token_header,
    )
