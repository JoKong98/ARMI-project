from __future__ import annotations

import argparse
import json
from collections import defaultdict
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

try:
    from google.cloud import logging as gcp_logging
except Exception:  # pragma: no cover - optional dependency
    gcp_logging = None


def _normalize_log_name(project_id: str | None, log_name: str | None) -> str | None:
    if not log_name:
        return None
    candidate = log_name.strip()
    if candidate.startswith("projects/") or candidate.startswith("logName="):
        if candidate.startswith("logName="):
            candidate = candidate.replace("logName=", "").strip().strip('"')
        return candidate
    if not candidate or not project_id:
        return None
    return f"projects/{project_id}/logs/{candidate}"


def _event_filter(*, event_prefix: str, event_names: list[str]) -> str | None:
    cleaned = [name.strip() for name in event_names if name.strip()]
    if cleaned:
        if len(cleaned) == 1:
            return f'jsonPayload.event="{cleaned[0]}"'
        return "(" + " OR ".join(f'jsonPayload.event="{name}"' for name in cleaned) + ")"
    if event_prefix:
        return f'jsonPayload.event="{event_prefix}"'
    return None


def build_filter(
    *,
    project_id: str | None,
    request_id: str | None,
    trace_id: str | None,
    event_prefix: str,
    event_names: list[str],
    since_hours: int | None,
    log_name: str | None,
    resource_type: str | None,
) -> str:
    filters: list[str] = []
    if resource_type and resource_type.strip():
        filters.append(f'resource.type="{resource_type.strip()}"')
    if resolved_log_name := _normalize_log_name(project_id, log_name):
        filters.append(f'logName="{resolved_log_name}"')

    event_query = _event_filter(event_prefix=event_prefix, event_names=event_names)
    if event_query:
        filters.append(event_query)

    if request_id and request_id.strip():
        filters.append(f'jsonPayload.requestId="{request_id}"')
    if trace_id and trace_id.strip():
        filters.append(f'jsonPayload.traceId="{trace_id}"')
    if since_hours is not None and since_hours > 0:
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=since_hours)).isoformat()
        filters.append(f'timestamp>="{cutoff}"')
    return " AND ".join(filters)


def extract_payload(entry: Any) -> dict[str, Any]:
    payload = getattr(entry, "payload", None)
    if isinstance(payload, Mapping):
        return dict(payload)
    if isinstance(payload, str):
        try:
            parsed = json.loads(payload)
            if isinstance(parsed, Mapping):
                return dict(parsed)
        except Exception:
            return {"rawPayload": payload}
    raw = getattr(entry, "to_api_repr", None)
    if callable(raw):
        data = raw()
        if isinstance(data, Mapping):
            json_payload = data.get("jsonPayload")
            if isinstance(json_payload, Mapping):
                return dict(json_payload)
            if isinstance(data.get("protoPayload"), Mapping):
                return dict(data["protoPayload"])
    return {}


def timestamp_utc(entry: Any) -> str:
    return str(getattr(entry, "timestamp", "")) or ""


def print_entry(entry: Any) -> None:
    payload = extract_payload(entry)
    event = payload.get("event") or payload.get("event_name")
    node = payload.get("node") or ""
    loop_count = payload.get("loopCount")
    request_id = payload.get("requestId")
    trace_id = payload.get("traceId")
    agent = payload.get("agentState") or payload.get("agent_state")
    node_input_bytes = payload.get("nodeInputBytes")
    node_output_bytes = payload.get("nodeOutputBytes")
    input_chars = payload.get("inputChars")
    output_chars = payload.get("outputChars")
    schema = payload.get("schema")
    latency_ms = payload.get("elapsedMs")
    sample = payload.get("nodeInputSample") or payload.get("nodeOutputSample")
    print(
        f"{timestamp_utc(entry)} | {event} | request={request_id} trace={trace_id} "
        f"node={node} loop={loop_count} nodeInputBytes={node_input_bytes} "
        f"nodeOutputBytes={node_output_bytes} schema={schema}"
        + (f" elapsedMs={latency_ms}" if latency_ms is not None else "")
    )
    if input_chars is not None or output_chars is not None:
        print(f"  llm_chars in={input_chars} out={output_chars} agent={agent}")
    if payload.get("nodeInputFingerprint") or payload.get("nodeOutputFingerprint"):
        print(
            "  fingerprints in="
            f"{payload.get('nodeInputFingerprint')} out={payload.get('nodeOutputFingerprint')}"
        )
    if sample:
        print(f"  sample={sample}")
    if payload.get("errorMessage"):
        print(f"  error={payload.get('errorType')}: {payload.get('errorMessage')}")


def _request_signature(payload: dict[str, Any]) -> tuple[str, str]:
    return (
        str(payload.get("requestId") or "unknown-request"),
        str(payload.get("traceId") or "unknown-trace"),
    )


def _compact_trace_line(payload: dict[str, Any], event_time: str) -> str:
    event = payload.get("event") or payload.get("event_name")
    node = payload.get("node") or ""
    loop_count = payload.get("loopCount")
    request_id = payload.get("requestId")
    trace_id = payload.get("traceId")
    node_input_bytes = payload.get("nodeInputBytes")
    node_output_bytes = payload.get("nodeOutputBytes")
    input_chars = payload.get("inputChars")
    output_chars = payload.get("outputChars")
    latency_ms = payload.get("elapsedMs")
    return (
        f"{event_time} | {event or 'unknown'} | req={request_id} | trace={trace_id} "
        f"node={node} loop={loop_count} inBytes={node_input_bytes} outBytes={node_output_bytes} "
        + (f" llmChars={input_chars}/{output_chars}" if input_chars is not None else "")
        + (f" elapsedMs={latency_ms}" if latency_ms is not None else "")
    )


def _print_request_timeline(events: list[tuple[str, Any, dict[str, Any]]], *, compact: bool) -> None:
    if not events:
        return
    first_payload = events[0][2]
    request_id, trace_id = _request_signature(first_payload)
    first_time = events[0][0]
    last_time = events[-1][0]
    nodes = {payload.get("node") for _, _, payload in events if payload.get("node")}
    loops = [payload.get("loopCount") for _, _, payload in events if payload.get("loopCount") is not None]
    loop_range = (
        min(loops) if loops else "unknown",
        max(loops) if loops else "unknown",
    )
    print(
        f"\n[request={request_id} trace={trace_id}] "
        f"events={len(events)} window=({first_time} ~ {last_time}) "
        f"nodes={sorted(nodes)} loop={loop_range[0]}~{loop_range[1]}"
    )

    for event_time, entry, payload in events:
        if compact:
            print(_compact_trace_line(payload, event_time))
            continue
        print_entry(entry)


def _render_stats(grouped_events: dict[tuple[str, str], list[tuple[str, Any, dict[str, Any]]]]) -> None:
    event_stats: dict[str, dict[str, int]] = defaultdict(
        lambda: {"count": 0, "totalInBytes": 0, "totalOutBytes": 0}
    )
    for _, events in grouped_events.items():
        for _, _, payload in events:
            node = str(payload.get("node") or payload.get("schema") or "unknown")
            stat = event_stats[node]
            stat["count"] += 1
            node_input_bytes = payload.get("nodeInputBytes")
            if isinstance(node_input_bytes, int):
                stat["totalInBytes"] += node_input_bytes
            node_output_bytes = payload.get("nodeOutputBytes")
            if isinstance(node_output_bytes, int):
                stat["totalOutBytes"] += node_output_bytes
    if not event_stats:
        print("\n[stats] no stats available")
        return
    print("\n[stats] node-wise event totals")
    print("node | event_count | totalInBytes | totalOutBytes")
    for node, value in sorted(event_stats.items()):
        print(f"{node} | {value['count']} | {value['totalInBytes']} | {value['totalOutBytes']}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Query agent loop logs from Google Cloud Logging."
    )
    parser.add_argument("--project", default=None, help="GCP project id.")
    parser.add_argument(
        "--request-id",
        default=None,
        help="Filter by requestId (for one conversation turn).",
    )
    parser.add_argument(
        "--trace-id",
        default=None,
        help="Filter by traceId (cross-service tracing).",
    )
    parser.add_argument(
        "--event-prefix",
        default="agent.loop.",
        help="Log event prefix. Default: agent.loop.",
    )
    parser.add_argument(
        "--event",
        action="append",
        default=[],
        help="Filter by exact event name. Can be used multiple times.",
    )
    parser.add_argument(
        "--log-name",
        default=None,
        help="Exact GCP log name (ex: python). If project is set, converted to projects/<project>/logs/<name>.",
    )
    parser.add_argument(
        "--resource-type",
        default="global",
        help="Filter by resource.type (ex: global).",
    )
    parser.add_argument(
        "--since-hours",
        type=int,
        default=2,
        help="How many hours back to search.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=300,
        help="Max entries to fetch.",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Print pretty JSON for each matched event.",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Only print one-line summary rows (suitable for quick scan).",
    )
    parser.add_argument(
        "--group-by-request",
        action="store_true",
        help="Group events by requestId/traceId and print per-request loop timeline.",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Print node-wise aggregate bytes/count after listing events.",
    )
    parser.add_argument(
        "--export-jsonl",
        default=None,
        help="Write matched payloads to a JSONL file path.",
    )
    return parser.parse_args()


def main() -> None:
    if gcp_logging is None:
        raise SystemExit(
            "google-cloud-logging package is required for this script. "
            "Install with `pip install google-cloud-logging`."
        )

    args = parse_args()
    client = gcp_logging.Client(project=args.project)
    filter_expr = build_filter(
        project_id=args.project,
        request_id=args.request_id,
        trace_id=args.trace_id,
        event_prefix=args.event_prefix,
        event_names=args.event,
        since_hours=args.since_hours,
        log_name=args.log_name,
        resource_type=args.resource_type,
    )

    entries = list(client.list_entries(filter_=filter_expr, page_size=args.limit))
    entries.sort(key=timestamp_utc)

    print(f"Matched {len(entries)} entries")
    print(f"Filter: {filter_expr}")
    payload_events = [(entry, extract_payload(entry)) for entry in entries]
    if args.export_jsonl:
        export_path = Path(args.export_jsonl)
        export_path.write_text(
            "\n".join(
                json.dumps(
                    {
                        "timestamp": timestamp_utc(entry),
                        "payload": payload,
                    },
                    ensure_ascii=False,
                    default=str,
                )
                for entry, payload in payload_events
            )
            + ("\n" if payload_events else ""),
            encoding="utf-8",
        )
        print(f"exported: {export_path}")

    if args.pretty and not args.group_by_request:
        for entry, payload in payload_events:
            print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return

    if args.group_by_request:
        grouped_events: dict[
            tuple[str, str],
            list[tuple[str, Any, dict[str, Any]]],
        ] = defaultdict(list)
        for entry, payload in payload_events:
            request_key = _request_signature(payload)
            grouped_events[request_key].append((timestamp_utc(entry), entry, payload))
        for _, events in sorted(
            grouped_events.items(),
            key=lambda item: item[1][0][0],
        ):
            _print_request_timeline(
                sorted(events, key=lambda item: item[0]),
                compact=args.compact,
            )
        if args.stats:
            _render_stats(grouped_events)
        return

    for entry, payload in payload_events:
        if args.pretty:
            print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
            continue
        if args.compact:
            print(_compact_trace_line(payload, timestamp_utc(entry)))
            continue
        print_entry(entry)


if __name__ == "__main__":
    import sys

    ROOT_DIR = Path(__file__).resolve().parents[1]
    if str(ROOT_DIR) not in sys.path:
        sys.path.insert(0, str(ROOT_DIR))
    main()
