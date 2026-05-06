# AI Agent Server

병원 입원실 환자를 위한 로봇팔 기반 케어 서비스의 FastAPI/LangGraph Agent 서버입니다.

Agent는 환자 발화를 해석하고 Spring Boot가 실행할 수 있는 `actionPlan`과 `payload`를 생성합니다. 실제 DB 저장, Control PC 호출, 간호사 호출 실행은 Spring Boot가 담당합니다.

## 1. 프로젝트 개요

이 서버는 Spring Boot에서 전달받은 환자 발화 텍스트를 기반으로 다음을 수행합니다.

- 환자 요청의 문제 정의
- intent/taskType 분류
- entity 추출
- Spring Runtime Tool 조회
- actionPlan 생성
- payload 생성
- 환자에게 전달할 responseText 생성

MVP는 외부 LLM, Spring API, Web Search 없이 Mock client로 동작합니다.

## 2. Agent 책임 범위

Agent가 수행하는 일:

- `POST /internal/api/v1/agent/plan` 요청 수신
- `AgentState` 초기화
- LangGraph 기반 planning loop 실행
- 최근 대화 맥락 조회 요청
- 물품 정책 조회 요청
- 정보 요청용 Web Search interface 호출
- Spring이 실행할 actionPlan/payload 생성
- 환자 안내 문장 생성

Agent가 직접 하지 않는 일:

- DB 저장
- Redis 직접 조회
- Control PC 직접 호출
- 간호사 호출 직접 실행
- STT/TTS/호출어 처리
- YOLO/로봇 제어 실행
- 의료 진단/처치/치료 판단

## 3. 책임 경계

### Spring Boot

- SSoT
- executor
- DB 저장
- Redis 조회
- Control PC 호출
- 간호사 호출 실행
- 운영 정책 데이터 관리

### Agent

- planner
- responder
- payload builder
- Runtime Tool 조회 client
- 실행 전 안내 응답 생성

### Control PC

- 로봇팔 제어 실행
- YOLO/비전 기반 제어
- emergency stop 등 실제 제어 명령 수행

Agent는 Control PC를 직접 호출하지 않고, `INVOKE_CONTROL_PC` action과 payload만 Spring에 반환합니다.

## 4. 실행 방법

Git Bash 기준:

```bash
cd /c/Users/SSAFY/Desktop/pjt3/S14P31A208/ai-agent
source .venv/Scripts/activate
python -m uvicorn app.main:app --reload --port 8000
```

WSL 기준:

```bash
cd /mnt/c/Users/SSAFY/Desktop/pjt3/S14P31A208/ai-agent
source .venv/Scripts/activate
python -m uvicorn app.main:app --reload --port 8000
```

가상환경이 없으면:

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
```

Health check:

```bash
curl http://localhost:8000/health
```

## 5. 테스트 방법

```bash
cd /c/Users/SSAFY/Desktop/pjt3/S14P31A208/ai-agent
source .venv/Scripts/activate

python -m pytest -p no:cacheprovider
python -m ruff check .
```

## Internal API token split

Use separate tokens per direction:

- `SPRING_TO_AGENT_TOKEN`: Spring -> Agent request verification token.
- `AGENT_TO_SPRING_TOKEN`: Agent -> Spring Runtime Tool request token.
- `INTERNAL_API_TOKEN_HEADER`: shared internal token header name. Default: `X-Internal-Token`.

Legacy `SPRING_API_KEY` and `SPRING_API_KEY_HEADER` are still accepted as fallbacks for local compatibility.

현재 테스트는 Mock client 기반으로 외부 API 없이 통과해야 합니다.

## 6. 환경변수

| 이름 | 설명 | 기본값 |
| --- | --- | --- |
| `LLM_PROVIDER` | LLM provider 선택. `mock`, `ollama_gemma`, `ollama_qwen` | `mock` |
| `LLM_API_KEY` | 실제 LLM 연동 시 사용할 API key | 없음 |
| `OLLAMA_BASE_URL` | Ollama API base URL | `http://localhost:11434` |
| `OLLAMA_MODEL` | Ollama에서 사용할 실제 모델명. Ollama provider 사용 시 필수 | 없음 |
| `OLLAMA_TIMEOUT_SECONDS` | Ollama chat timeout | `30` |
| `OLLAMA_TEMPERATURE` | Ollama generation temperature | `0.1` |
| `OLLAMA_TOP_P` | Ollama top_p | `0.9` |
| `OLLAMA_THINK` | Ollama think 옵션 | `false` |
| `SPRING_BASE_URL` | Spring Runtime Tool base URL | 없음 |
| `SPRING_API_KEY` | Spring Runtime Tool 인증 key | 없음 |
| `SPRING_API_KEY_HEADER` | Spring 인증 헤더명. `Authorization`이면 Bearer로 전송 | `Authorization` |
| `SPRING_TOOL_TIMEOUT_SECONDS` | Spring Runtime Tool timeout | `3` |
| `WEB_SEARCH_TIMEOUT_SECONDS` | Web Search timeout | `3` |
| `LLM_TIMEOUT_SECONDS` | LLM timeout | `5` |
| `AGENT_TIMEOUT_SECONDS` | Agent 전체 timeout 권장값. 현재 MVP에서는 문서화만 되어 있음 | `8` 권장 |
| `MAX_LOOP_COUNT` | LangGraph loop max count | `3` |
| `USE_MOCK_CLIENTS` | `true`면 Mock client 강제 사용. `false`이고 `SPRING_BASE_URL`이 있으면 HTTP client 사용 | `false` |

실제 Spring Runtime Tool을 호출하려면:

```bash
export USE_MOCK_CLIENTS=false
export SPRING_BASE_URL=http://localhost:8080
export SPRING_API_KEY=your-key
```

`SPRING_API_KEY_HEADER=X-API-Key`로 설정하면 `X-API-Key: <SPRING_API_KEY>` 형태로 전송합니다.

Ollama 서버 실행 예시:

```bash
CUDA_VISIBLE_DEVICES=1 nohup ollama serve > ~/ollama.log 2>&1 &
```

Gemma4 사용:

```bash
export LLM_PROVIDER=ollama_gemma
export OLLAMA_BASE_URL=http://localhost:11434
export OLLAMA_MODEL=gemma4:31b-it-q4_K_M
```

Qwen3 사용:

```bash
export LLM_PROVIDER=ollama_qwen
export OLLAMA_BASE_URL=http://localhost:11434
export OLLAMA_MODEL=qwen3:30b-a3b-instruct-2507-q4_K_M
export OLLAMA_TIMEOUT_SECONDS=120
```

Qwen3 30B router-only 비교:

```bash
export LLM_PROVIDER=ollama_qwen
export OLLAMA_BASE_URL=http://localhost:11434
export OLLAMA_MODEL='qwen3:30b-a3b-instruct-2507-q4_K_M'
export USE_MOCK_CLIENTS=true
export OLLAMA_TIMEOUT_SECONDS=120
python scripts/compare_ollama_models.py
```

Qwen3 30B full Agent graph 비교:

```bash
export LLM_PROVIDER=ollama_qwen
export OLLAMA_BASE_URL=http://localhost:11434
export OLLAMA_MODEL='qwen3:30b-a3b-instruct-2507-q4_K_M'
export USE_MOCK_CLIENTS=true
export OLLAMA_TIMEOUT_SECONDS=120
python scripts/compare_agent_graph.py
```

Mock 사용:

```bash
export LLM_PROVIDER=mock
```

## 7. API 명세

### POST `/internal/api/v1/agent/plan`

Spring이 환자 발화 텍스트를 Agent에 전달하면, Agent는 LangGraph를 실행하고 Spring이 실행할 actionPlan/payload를 반환합니다.

#### Request 예시

```json
{
  "requestId": "REQ-001",
  "sessionId": "SESSION-001",
  "patientId": "PATIENT-001",
  "utterance": "휴대폰 줘",
  "contextWindowSize": 5,
  "channel": "VOICE",
  "metadata": {
    "timestamp": "2026-04-24T10:00:00+09:00",
    "roomId": "ROOM-501",
    "bedId": "BED-01",
    "deviceId": "DEVICE-001"
  }
}
```

#### Response 예시

```json
{
  "requestId": "REQ-001",
  "sessionId": "SESSION-001",
  "patientId": "PATIENT-001",
  "agentState": "SUCCESS",
  "taskType": "ROBOT_ACTION",
  "intent": "DELIVER_OBJECT",
  "intentConfidence": 0.93,
  "problemDefinition": "환자가 특정 물품 전달을 요청했다.",
  "responseText": "휴대폰을 가져다드릴게요.",
  "actionPlan": [
    {
      "actionType": "SAVE_REQUEST_MISSION",
      "actionCategory": "SAVE",
      "executionMode": "SYNC",
      "payloadRef": "requestRecordPayload",
      "timeoutMs": null,
      "retryPolicy": null
    },
    {
      "actionType": "INVOKE_CONTROL_PC",
      "actionCategory": "COMMAND",
      "executionMode": "ASYNC",
      "payloadRef": "robotTaskPayload",
      "timeoutMs": null,
      "retryPolicy": null
    }
  ],
  "payload": {
    "robotTaskPayload": {
      "requestId": "REQ-001",
      "sessionId": "SESSION-001",
      "patientId": "PATIENT-001",
      "taskType": "DELIVER_OBJECT",
      "targetObject": "휴대폰",
      "command": null,
      "objectId": "OBJ-001",
      "policyVersion": "OBJ-POLICY-v1",
      "metadata": {
        "timestamp": "2026-04-24T10:00:00+09:00",
        "roomId": "ROOM-501",
        "bedId": "BED-01",
        "deviceId": "DEVICE-001"
      }
    },
    "requestRecordPayload": {
      "requestId": "REQ-001",
      "sessionId": "SESSION-001",
      "patientId": "PATIENT-001",
      "utterance": "휴대폰 줘",
      "taskType": "ROBOT_ACTION",
      "intent": "DELIVER_OBJECT",
      "targetObject": "휴대폰",
      "normalizedTargetObject": "휴대폰",
      "metadata": {
        "timestamp": "2026-04-24T10:00:00+09:00",
        "roomId": "ROOM-501",
        "bedId": "BED-01",
        "deviceId": "DEVICE-001"
      }
    },
    "staffPayload": null,
    "nurseCallPayload": null,
    "systemControlPayload": null
  },
  "loopMeta": {
    "loopCount": 1,
    "usedTools": ["GET_RECENT_CONTEXT", "GET_OBJECT_POLICY"],
    "finalReason": "SUCCESS",
    "elapsedMs": 12
  },
  "error": null
}
```

## 8. Runtime Tool

Runtime Tool은 Agent 판단을 위한 read-only 조회 도구입니다. Runtime Tool은 `actionPlan`에 포함하지 않습니다.

### GET_RECENT_CONTEXT

- Spring endpoint: `POST {SPRING_BASE_URL}/internal/api/v1/agent-tools/context`
- 목적: 최근 대화 맥락 조회
- Agent 동작: 응답을 `recent_context`와 `tool_results`에 저장
- actionPlan 포함 여부: 포함하지 않음

### GET_OBJECT_POLICY

- Spring endpoint: `POST {SPRING_BASE_URL}/internal/api/v1/agent-tools/object-policy`
- 목적: 환자가 요청한 물품이 전달 가능한지 검증
- Agent 동작:
  - `ALLOWED`: `matchedObject.displayName`으로 target object 정규화 후 payload 생성
  - `DANGEROUS`: `POLICY_BLOCKED`, actionPlan 빈 배열
  - `matchedObject == null`: `OBJECT_NOT_REGISTERED`, fallback
- actionPlan 포함 여부: 포함하지 않음

### WEB_SEARCH

- MVP: `MockWebSearchClient`
- 목적: 날씨 등 정보성 요청에 대한 read-only 검색
- actionPlan 포함 여부: 포함하지 않음

## 9. Spring Action

Spring Action만 `actionPlan`에 포함됩니다.

### SAVE_REQUEST_MISSION

- category: `SAVE`
- 목적: Spring이 요청 mission을 저장
- payloadRef: `requestRecordPayload`

### INVOKE_CONTROL_PC

- category: `COMMAND`
- 목적: Spring이 Control PC에 실행 명령 전달
- payloadRef:
  - `robotTaskPayload`
  - `systemControlPayload`
- 긴급 정지도 이 actionType을 사용합니다.

### SAVE_STAFF_MESSAGE

- category: `SAVE`
- 목적: Spring이 의료진 전달 메시지를 저장
- payloadRef: `staffPayload`

### TRIGGER_NURSE_CALL

- category: `EVENT`
- 목적: Spring이 간호사 호출을 실행
- payloadRef: `nurseCallPayload`

## 10. 주의사항

- Runtime Tool은 `actionPlan`에 포함하지 않습니다.
- Agent는 실행하지 않고 계획과 payload만 반환합니다.
- Agent는 “저장 완료”, “간호사 호출 완료”, “로봇 실행 완료”처럼 실행 완료를 단정하지 않습니다.
- 긴급 정지는 `TRIGGER_EMERGENCY_STOP`을 만들지 않고 `INVOKE_CONTROL_PC + systemControlPayload`로 처리합니다.
- 위험 물품 또는 의료 직접 수행 요청은 `POLICY_BLOCKED`로 처리합니다.
- 등록되지 않은 물품은 실행형 actionPlan을 만들지 않고 fallback합니다.

## 11. 현재 Mock 구현과 추후 실제 연동 포인트

### 현재 Mock 구현

- `MockLLMClient`
  - rule-based intent 분류
  - 예: `휴대폰 줘`, `오늘 날씨 알려줘`, `간호사 불러줘`, `멈춰`
- `MockContextClient`
  - 고정 recentContext 반환
- `MockObjectPolicyClient`
  - `휴대폰`, `핸드폰`, `폰`: `ALLOWED`
  - `리모컨`: `ALLOWED`
  - `약`, `알약`, `진통제`, `수면제`: `BLOCKED`
  - `칼`, `가위`, `유리컵`, `노트북`: `BLOCKED` 또는 `RESTRICTED`
  - 등록되지 않은 물건: `matchedObject = null`
- `MockWebSearchClient`
  - 정보성 요청에 대한 테스트 응답 반환

### 추후 실제 연동 포인트

- LLM:
  - `app/clients/llm_client.py`
  - `LLMClient` interface를 실제 provider client로 교체
- Spring context tool:
  - `app/clients/context_client.py`
  - `HttpContextClient`
- Spring object policy tool:
  - `app/clients/object_policy_client.py`
  - `HttpObjectPolicyClient`
- Web Search:
  - `app/clients/web_search_client.py`
  - 실제 검색 provider client 추가
- Checkpointer:
  - `app/core/graph.py`
  - 현재 `compile_graph(checkpointer=None)` 형태이며, 추후 `MemorySaver` 또는 Redis checkpointer 연결 가능

## 12. 현재 검증 상태

```bash
python -m pytest -p no:cacheprovider
python -m ruff check .
```

현재 MVP는 Mock 기반으로 외부 API 없이 테스트 통과를 목표로 합니다.
