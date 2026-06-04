# Local Ollama LLM Test

## Ollama 실행

```bash
CUDA_VISIBLE_DEVICES=1 nohup ollama serve > ~/ollama.log 2>&1 &
```

GPU 서버에서 Ollama를 띄우는 경우 Agent 서버에서는 `OLLAMA_BASE_URL`만 해당 서버 주소로
설정한다.

## 모델 pull

```bash
ollama pull qwen3:30b-a3b-instruct-2507-q4_K_M
ollama pull gemma4:31b-it-q4_K_M
```

## Provider 전환

기본값은 mock이다. 환경변수만 바꿔서 Qwen/Gemma를 전환한다.

```bash
export LLM_PROVIDER=ollama_qwen
export OLLAMA_BASE_URL=http://localhost:11434
export OLLAMA_MODEL=qwen3:30b-a3b-instruct-2507-q4_K_M
export OLLAMA_TIMEOUT_SECONDS=120
```

```bash
export LLM_PROVIDER=ollama_gemma
export OLLAMA_BASE_URL=http://localhost:11434
export OLLAMA_MODEL=gemma4:31b-it-q4_K_M
```

```bash
export LLM_PROVIDER=mock
```

선택 옵션:

```bash
export OLLAMA_TIMEOUT_SECONDS=120
export OLLAMA_TEMPERATURE=0.1
export OLLAMA_TOP_P=0.9
export OLLAMA_THINK=false
```

## FastAPI Agent 실행

```bash
uvicorn app.main:app --reload
```

## /agent/plan curl 테스트

```bash
curl -X POST http://localhost:8000/internal/api/v1/agent/plan \
  -H "Content-Type: application/json" \
  -d '{
    "requestId": "REQ-OLLAMA-001",
    "sessionId": "SESSION-001",
    "patientId": "PATIENT-001",
    "utterance": "휴대폰 좀 줘",
    "contextWindowSize": 5,
    "channel": "VOICE",
    "metadata": {
      "timestamp": "2026-04-28T12:00:00+09:00",
      "roomId": "ROOM-501",
      "bedId": "BED-01",
      "deviceId": "DEVICE-001"
    }
  }'
```

## Qwen/Gemma router-only 호출 스크립트

FastAPI 서버를 띄우지 않고 LLM client의 `analyze()`만 직접 호출한다. 이 경로는
LangGraph, Object Policy Tool, payload builder, actionPlan builder를 통과하지 않으므로
정책 차단 최종 결과를 검증하는 용도가 아니다.

```bash
python scripts/compare_ollama_router_models.py
```

스크립트는 현재 `LLM_PROVIDER`와 `OLLAMA_MODEL` 조합의 모델에 아래 utterance를 보내고
JSON Lines 형태로 출력한다. Qwen/Gemma 비교는 환경변수를 바꿔서 각각 한 번씩 실행한다.

- 휴대폰 좀 줘
- 핸드폰 가져다줘
- 약 가져다줘
- 노트북 가져다줘
- 오른쪽 팔이 불편한데 기록해줘
- 간호사 불러줘
- 멈춰
- 오늘 날씨 알려줘

## 비교 지표

- JSON parse 성공률
- intent 정확도
- entity 추출 정확도
- latency
- fallback 발생률

운영 배포 목적이 아니라 모델별 JSON 출력 안정성, intent 분류, entity 추출, latency를
로컬 또는 GPU 서버에서 비교하기 위한 용도다.

## Full Agent graph 비교 스크립트

Object Policy Tool, validator, payload/actionPlan builder, finalization까지 포함한 최종
Agent 결과를 비교하려면 full graph 스크립트를 사용한다.

```bash
export LLM_PROVIDER=ollama_qwen
export OLLAMA_BASE_URL=http://localhost:11434
export OLLAMA_MODEL='qwen3:30b-a3b-instruct-2507-q4_K_M'
export USE_MOCK_CLIENTS=true
export OLLAMA_TIMEOUT_SECONDS=120
python scripts/evaluate_agent_graph_cases.py
```

`USE_MOCK_CLIENTS=true`이면 Spring Runtime Tool 대신 mock context/object policy/search
client를 사용한다. LLM은 `LLM_PROVIDER`와 `OLLAMA_MODEL` 환경변수를 따른다.
