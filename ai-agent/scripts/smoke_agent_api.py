from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import httpx

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run an HTTP smoke test against the Agent /agent/plan API."
    )
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--path", default="/agent/plan")
    parser.add_argument("--request-id", default="SMOKE-API-001")
    parser.add_argument("--session-id", default="SMOKE-SESSION-001")
    parser.add_argument("--patient-id", default="PATIENT-001")
    parser.add_argument("--utterance", default="오늘 날씨 알려줘")
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--full", action="store_true", help="Print the full API response JSON.")
    args = parser.parse_args()

    from app.config import Settings

    settings = Settings()
    headers = _build_headers(settings)
    payload = {
        "requestId": args.request_id,
        "sessionId": args.session_id,
        "patientId": args.patient_id,
        "text": args.utterance,
        "conversationHistory": [],
        "metadata": {
            "deviceId": "DEVICE-001",
            "roomId": "ROOM-501",
            "bedId": "BED-01",
        },
    }

    url = f"{args.base_url.rstrip('/')}/{args.path.lstrip('/')}"
    with httpx.Client(timeout=args.timeout) as client:
        response = client.post(url, headers=headers, json=payload)

    body: Any
    try:
        body = response.json()
    except ValueError:
        body = {"rawText": response.text}

    output = body if args.full else _summary(url, response.status_code, headers, body)
    print(json.dumps(output, ensure_ascii=False, indent=2))


def _build_headers(settings: Any) -> dict[str, str]:
    header_name = getattr(settings, "internal_api_token_header", "X-Internal-Token")
    token = getattr(settings, "spring_to_agent_token", None)
    if not token:
        raise SystemExit(
            "Missing internal API token. Set SPRING_TO_AGENT_TOKEN, "
            "AGENT_OUTBOUND_TOKEN, or AGENT_INTERNAL_TOKEN in the environment."
        )

    header_value = f"Bearer {token}" if header_name.lower() == "authorization" else token
    return {
        "Content-Type": "application/json",
        header_name: header_value,
    }


def _summary(
    url: str,
    status_code: int,
    headers: dict[str, str],
    body: Any,
) -> dict[str, Any]:
    data = body.get("data") if isinstance(body, dict) else None
    loop_meta = data.get("loopMeta") if isinstance(data, dict) else None
    return {
        "url": url,
        "statusCode": status_code,
        "tokenHeader": next((name for name in headers if name != "Content-Type"), None),
        "success": body.get("success") if isinstance(body, dict) else None,
        "agentState": data.get("agentState") if isinstance(data, dict) else None,
        "intent": data.get("intent") if isinstance(data, dict) else None,
        "intentConfidence": data.get("intentConfidence") if isinstance(data, dict) else None,
        "detectedIntent": loop_meta.get("detectedIntent") if isinstance(loop_meta, dict) else None,
        "responseText": data.get("responseText") if isinstance(data, dict) else None,
        "usedTools": loop_meta.get("usedTools") if isinstance(loop_meta, dict) else None,
        "loopTrace": loop_meta.get("loopTrace") if isinstance(loop_meta, dict) else None,
        "llmTrace": loop_meta.get("llmTrace") if isinstance(loop_meta, dict) else None,
        "latency": loop_meta.get("latency") if isinstance(loop_meta, dict) else None,
        "dataError": data.get("error") if isinstance(data, dict) else None,
        "error": body.get("error") if isinstance(body, dict) else None,
        "detail": body.get("detail") if isinstance(body, dict) else None,
    }


if __name__ == "__main__":
    main()
