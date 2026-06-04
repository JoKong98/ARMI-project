from __future__ import annotations

import json
import os
import urllib.error
import urllib.request


def main() -> None:
    base_url = os.getenv("MEMORY_WORKER_BASE_URL", "http://localhost:8001").rstrip("/")
    token = (
        os.getenv("SPRING_TO_AGENT_TOKEN")
        or os.getenv("AGENT_OUTBOUND_TOKEN")
        or os.getenv("AGENT_INTERNAL_TOKEN")
        or "local-outbound-token"
    )
    header_name = os.getenv("INTERNAL_API_TOKEN_HEADER", "X-Internal-Token")
    payload = {
        "sessionId": 3001,
        "patientId": 101,
        "tabletId": "TAB-05",
        "bedStationId": 12,
        "startedAt": "2026-05-13T09:00:00+09:00",
        "endedAt": "2026-05-13T10:30:00+09:00",
        "messages": [
            {
                "chatMessageId": 9001,
                "requestId": 7001,
                "speaker": "USER",
                "text": "예전에 부산 바닷가에서 가족들이랑 산책하던 게 참 좋았어",
                "intent": None,
                "taskType": None,
                "createdAt": "2026-05-13T10:00:00+09:00",
            }
        ],
    }
    request = urllib.request.Request(
        f"{base_url}/internal/api/v1/agent/memory/session",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            header_name: f"Bearer {token}" if header_name.lower() == "authorization" else token,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            body = json.loads(response.read().decode("utf-8"))
            print(json.dumps(body, ensure_ascii=False, indent=2))
            raise SystemExit(0 if response.status == 202 and body.get("success") is True else 1)
    except urllib.error.HTTPError as error:
        print(error.read().decode("utf-8"))
        raise


if __name__ == "__main__":
    main()
