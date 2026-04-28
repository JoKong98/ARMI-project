#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"
ENDPOINT="$BASE_URL/internal/api/v1/agent/plan"

utterances=(
  "휴대폰 좀 줘"
  "핸드폰 가져다줘"
  "약 가져다줘"
  "진통제 가져다줘"
  "가위 가져다줘"
  "노트북 가져다줘"
  "오른쪽 팔이 불편한데 기록해줘"
  "속이 안 좋다고 전달해줘"
  "간호사 불러줘"
  "호출벨 눌러줘"
  "멈춰"
  "그거 가져다줘"
  "오늘 날씨 알려줘"
  "심심해"
)

for utterance in "${utterances[@]}"; do
  printf '\n## %s\n' "$utterance"
  curl -sS -X POST "$ENDPOINT" \
    -H 'Content-Type: application/json' \
    -d "{
      \"requestId\":\"REQ-MANUAL-001\",
      \"sessionId\":\"SESSION-MANUAL-001\",
      \"patientId\":\"PATIENT-MANUAL-001\",
      \"utterance\":\"$utterance\",
      \"contextWindowSize\":5,
      \"channel\":\"VOICE\",
      \"metadata\":{\"roomId\":\"ROOM-501\",\"bedId\":\"BED-01\",\"deviceId\":\"DEVICE-001\"}
    }" | python -c 'import json, sys
d = json.load(sys.stdin)
lm = d.get("loopMeta", {})
summary = {
    "agentState": d.get("agentState"),
    "taskType": d.get("taskType"),
    "intent": d.get("intent"),
    "responseText": d.get("responseText"),
    "actionPlan": [item.get("actionType") for item in d.get("actionPlan", [])],
    "elapsedMs": lm.get("elapsedMs"),
    "latency": lm.get("latency"),
    "llmCallCount": lm.get("llmCallCount"),
    "fastPathUsed": lm.get("fastPathUsed"),
    "fastPathReason": lm.get("fastPathReason"),
    "usedTools": lm.get("usedTools"),
}
print(json.dumps(summary, ensure_ascii=False, indent=2))'
  printf '\n'
done
