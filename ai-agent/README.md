# AI Agent Server

병원 입원실 환자 발화를 해석해 Spring Boot가 실행할 `actionPlan`과 `payload`를 생성하는 FastAPI/LangGraph 기반 Agent 서버입니다.

Agent는 planner/responder 역할만 수행합니다. DB 저장, Redis 조회, Control PC 호출, 간호사 호출 실행, 로봇 제어, STT/TTS는 Spring Boot와 Control PC 책임입니다.

## 현재 구조

현재 active graph에서는 별도 `problem_definition` 노드를 사용하지 않습니다. 환자 발화 해석, 문제 정의, 의도 분류는 `router` 노드가 한 번에 처리합니다.

주요 흐름:

```text
state_init
  -> router
  -> get_recent_context -> reference_resolution -> slot_fill
  -> slot_fill
  -> planning(optional)
  -> action_selection
  -> fetch_object_policy | internal_tool_execution | payload_build | final_answer
  -> reflection
  -> finalization
```

핵심 파일:

- `app/core/graph.py`: LangGraph 노드 및 edge 정의
- `app/core/nodes.py`: 각 노드의 실제 처리 로직
- `app/core/router.py`: 노드 이후 다음 노드 선택
- `app/prompts/router.py`: router와 slot fill 프롬프트
- `app/prompts/info_search.py`: 검색 결과 검증 프롬프트
- `app/prompts/response_generation.py`: small talk 및 정보 답변 polish 프롬프트
- `app/prompts/final_answer.py`: 실행 요청 응답 polish 프롬프트
- `app/builders/payload_builder.py`: Spring payload 생성
- `app/builders/action_plan_builder.py`: Spring actionPlan 생성
- `app/builders/response_builder.py`: deterministic 응답 및 정보 답변 정제

## Agent 책임

Agent가 하는 일:

- 환자 발화 정규화
- `taskType` / `intent` 분류
- `problemDefinition` 생성
- 필요한 slot 추출
- 최근 대화 맥락 조회 요청
- 물품 정책 조회 요청
- 정보 요청 시 Web Search 호출
- Spring이 실행할 `actionPlan` 생성
- Spring이 사용할 `payload` 생성
- 환자에게 전달할 `responseText` 생성

Agent가 하지 않는 일:

- DB 저장 직접 실행
- Redis 직접 조회
- Control PC 직접 호출
- 간호사 호출 직접 실행
- 로봇팔 직접 제어
- 의료 진단, 처방, 치료 판단

## 의도 분류

의도 enum은 `app/schemas/enums.py`에 정의되어 있습니다.

| taskType | intent | 의미 |
| --- | --- | --- |
| `ROBOT_ACTION` | `DELIVER_OBJECT` | 로봇팔 물품 전달 |
| `ROBOT_ACTION` | `RETURN_HOME` | 로봇 복귀 |
| `SYSTEM_CONTROL` | `EMERGENCY_STOP` | 긴급 정지 |
| `NURSE_CALL` | `CALL_NURSE` | 간호사/보호 인력 호출 |
| `STAFF_MESSAGE` | `SAVE_STAFF_MESSAGE` | 의료진에게 전달/기록 |
| `INFO_REQUEST` | `INFO_REQUEST` | 날씨, 뉴스, 경기, 주가 등 정보 요청 |
| `SMALL_TALK` | `SMALL_TALK` | 일반 대화, 감정 표현, 가벼운 불만, 화제 요청 |
| `FALLBACK` | `UNKNOWN` | 처리 불가 또는 불명확 |

`router`는 `INTENT_ROUTER_PROMPT`를 사용해 아래 값을 반환합니다.

- `problemDefinition`
- `taskType`
- `intent`
- `intentConfidence`
- `needsContext`
- `dialogueAct`
- `userGoal`
- `responseStrategy`
- `searchDecision`

명확한 키워드 보정은 `app/validators/route_guard.py`에서 수행합니다. 예를 들어 의료진 전달 요청이 간호사 호출로 오분류되는 경우 `post_router_guard`에서 `SAVE_STAFF_MESSAGE`로 보정합니다.

## Slot Fill

router 이후 `slot_fill`에서 intent별 세부 필드를 추출합니다.

- `DELIVER_OBJECT`: `targetObject`, `targetLocationHint`, `handoverTargetLocation`
- `INFO_REQUEST`: `query`, `infoKind`, `searchTopic`, `searchTimeRange`, `backupQueries`, `expectedAnswerType`
- `SAVE_STAFF_MESSAGE`: `message`, `messageType`, `bodyPart`, `targetRole`, `urgency`
- `CALL_NURSE`: `callReason`, `urgency`
- `EMERGENCY_STOP`: `systemCommand`, `urgency`
- `RETURN_HOME`: `systemCommand`, `urgency`

slot prompt는 `app/prompts/router.py`에 있습니다.

## 검색 흐름

정보 요청은 `INFO_REQUEST`로 분류됩니다.

검색 쿼리 생성과 실행 흐름:

1. `INFO_SLOT_PROMPT`가 검색용 query와 search plan 필드를 추출합니다.
2. `_normalize_info_request_query()`가 대화체 표현을 검색어로 정규화합니다.
3. `_build_search_plan()`이 primary query, backup query, exact terms, alias terms, topic, time range를 구성합니다.
4. `internal_tool_execution()`이 Web Search를 호출합니다.
5. `_assess_info_search_result()`가 검색 결과가 질문에 맞는지 검증합니다.
6. 필요하면 `_build_retry_queries()`로 재검색합니다.
7. 사용 가능한 결과만 final answer로 전달합니다.

검색 관련 주요 수정 지점:

- 검색 쿼리 정책: `app/prompts/router.py`의 `INFO_SLOT_PROMPT`
- 쿼리 정규화: `app/core/nodes.py`의 `_normalize_info_request_query()`
- search plan 생성: `app/core/nodes.py`의 `_build_search_plan()`
- retry query 생성: `app/core/nodes.py`의 `_build_retry_queries()`
- 검색 결과 검증: `app/prompts/info_search.py`, `app/core/nodes.py`의 `_assess_info_search_result()`

응답의 `loopMeta.searchPlan`, `loopMeta.searchDebug`, `loopMeta.searchAttemptCount`, `loopMeta.searchValidation`을 보면 검색 판단 과정을 확인할 수 있습니다.

## 최종 응답 생성

최종 응답 진입점은 `app/core/nodes.py`의 `final_answer()`입니다.

분기:

- `SMALL_TALK`: `_small_talk_final_answer()`가 `SMALL_TALK_RESPONSE_PROMPT`로 생성
- `INFO_REQUEST`: `_info_request_final_answer()`가 검색 결과 기반 draft를 만들고 필요 시 `INFO_ANSWER_POLISH_PROMPT`로 polish
- 실행 요청: `_action_response_final_answer()`가 deterministic draft를 사용하거나 `FINAL_ANSWER_PROMPT`로 polish

기본 deterministic 응답은 `app/builders/response_builder.py`의 `build_response_text()`에서 만듭니다.

중요한 안전 원칙:

- Agent는 실행 완료를 말하지 않습니다.
- “저장 완료”, “호출 완료”, “로봇이 집었습니다” 같은 표현은 금지됩니다.
- Spring이 실행할 요청을 준비하거나 전달한다는 톤으로 응답합니다.
- 검색 답변은 검색 결과에 근거한 값만 말하고 숫자, 날짜, 팀명, 고유명사를 임의로 만들지 않습니다.

## Payload와 ActionPlan

payload는 `app/builders/payload_builder.py`에서 intent 기준으로 생성됩니다.

| intent | 생성 payload |
| --- | --- |
| `DELIVER_OBJECT` | `robotTaskPayload`, `requestRecordPayload` |
| `RETURN_HOME` | `robotTaskPayload`, `requestRecordPayload` |
| `EMERGENCY_STOP` | `systemControlPayload` |
| `SAVE_STAFF_MESSAGE` | `requestRecordPayload`, `staffPayload` |
| `CALL_NURSE` | `requestRecordPayload`, `nurseCallPayload` |
| 그 외 | 모든 payload `null` |

actionPlan은 `app/builders/action_plan_builder.py`에서 생성됩니다.

| intent | actionPlan |
| --- | --- |
| `DELIVER_OBJECT` | `SAVE_REQUEST_MISSION` -> `INVOKE_CONTROL_PC` |
| `RETURN_HOME` | `SAVE_REQUEST_MISSION` -> `INVOKE_CONTROL_PC` |
| `EMERGENCY_STOP` | `INVOKE_CONTROL_PC` |
| `SAVE_STAFF_MESSAGE` | `SAVE_REQUEST_MISSION` -> `SAVE_STAFF_MESSAGE` |
| `CALL_NURSE` | `SAVE_REQUEST_MISSION` -> `TRIGGER_NURSE_CALL` |

payload schema는 `app/schemas/payloads.py`에 정의되어 있습니다.

## 자주 고치는 지점

| 고치고 싶은 부분 | 먼저 볼 파일 | 주로 바꾸는 로직 |
| --- | --- | --- |
| 인풋 해석 및 문제 정의 | `app/prompts/router.py`, `app/core/nodes.py`의 `router()` | `INTENT_ROUTER_PROMPT`, router 결과 보정, `problemDefinition` 생성 |
| 의도 분류 보정 | `app/validators/route_guard.py`, `app/core/nodes.py`의 `_route_guard_update()` | 명확한 키워드 override, 의료진 전달/간호사 호출 오분류 보정 |
| 검색 쿼리 점검 | `app/prompts/router.py`, `app/core/nodes.py`의 `_normalize_info_request_query()`, `_build_search_plan()` | `INFO_SLOT_PROMPT`, primary/backup query, exact/alias terms |
| 검색 결과 검증 | `app/prompts/info_search.py`, `app/core/nodes.py`의 `_assess_info_search_result()` | 검색 결과가 질문에 맞는지 판단, retry 여부 결정 |
| 검색 결과 기반 최종 응답 | `app/core/nodes.py`의 `_info_request_final_answer()`, `app/builders/response_builder.py` | 검색 결과 draft 생성, polish 여부, fallback 문구 |
| 환자에게 제공하는 최종 응답 | `app/core/nodes.py`의 `final_answer()`, `app/prompts/final_answer.py`, `app/prompts/response_generation.py` | small talk, 정보 응답, 실행 요청 응답의 최종 문구 |
| payload/actionPlan | `app/builders/payload_builder.py`, `app/builders/action_plan_builder.py` | intent별 Spring payload와 실행 단계 매핑 |

## Runtime Tool

Runtime Tool은 Agent가 직접 실행하지 않는 외부 정보를 조회하는 read-only 인터페이스입니다.

### GET_RECENT_CONTEXT

- Spring endpoint: `POST {SPRING_BASE_URL}/internal/api/v1/agent-tools/context`
- 목적: 최근 대화, active mission, active nurse call, tablet runtime 조회
- 사용 예: “그거 가져다줘”, “아까 말한 거” 같은 참조 발화

### GET_OBJECT_POLICY

- Spring endpoint: `POST {SPRING_BASE_URL}/internal/api/v1/agent-tools/object-policy`
- 목적: 물품 전달 가능 여부 확인
- `ALLOWED`: payload/actionPlan 생성
- `DANGEROUS` 또는 blocked 계열: `POLICY_BLOCKED`
- 미등록 물품: `OBJECT_NOT_REGISTERED`

### WEB_SEARCH

- provider: Tavily 또는 mock/disabled
- 목적: 최신 정보, 날씨, 뉴스, 스포츠, 주가 등 read-only 검색
- actionPlan에는 포함되지 않습니다.

## API

### GET `/health`

서버 health check입니다.

```bash
curl http://localhost:8000/health
```

### GET `/internal/api/v1/agent/health`

Spring 내부 health check입니다.

### POST `/internal/api/v1/agent/plan`

Spring이 환자 발화를 전달하면 Agent가 plan 결과를 반환합니다.

요청 예:

```json
{
  "requestId": "REQ-001",
  "sessionId": "SESSION-001",
  "patientId": "PATIENT-001",
  "utterance": "휴대폰 가져다줘",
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

응답의 주요 필드:

- `taskType`
- `intent`
- `problemDefinition`
- `responseText`
- `actionPlan`
- `payload`
- `loopMeta`

## 설정

주요 환경 변수:

| 변수 | 의미 | 기본값 |
| --- | --- | --- |
| `LLM_PROVIDER` | `ollama_qwen`, `ollama_gemma`, `mock` | `ollama_qwen` |
| `OLLAMA_BASE_URL` | Ollama API base URL | `http://localhost:11434` |
| `OLLAMA_MODEL` | Ollama model name | 없음 |
| `OLLAMA_TIMEOUT_SECONDS` | Ollama chat timeout | `30` |
| `USE_MOCK_CLIENTS` | Spring/Web Search mock 사용 | `false` |
| `SPRING_BASE_URL` | Spring Runtime Tool base URL | 없음 |
| `SPRING_TO_AGENT_TOKEN` | Spring -> Agent 인증 token | 없음 |
| `AGENT_TO_SPRING_TOKEN` | Agent -> Spring Runtime Tool 인증 token | 없음 |
| `INTERNAL_API_TOKEN_HEADER` | 내부 인증 header 이름 | `X-Internal-Token` |
| `SPRING_TOOL_TIMEOUT_SECONDS` | Spring Runtime Tool timeout | `3` |
| `WEB_SEARCH_PROVIDER` | `auto`, `tavily` | `auto` |
| `TAVILY_API_KEY` | Tavily API key | 없음 |
| `WEB_SEARCH_TIMEOUT_SECONDS` | Web Search timeout | `3` |
| `WEB_SEARCH_MAX_RESULTS` | 검색 결과 수 | `5` |
| `WEB_SEARCH_DEPTH` | Tavily search depth | `basic` |
| `WEB_SEARCH_COUNTRY` | Tavily general 검색 country | `south korea` |
| `WEB_SEARCH_CACHE_TTL_SECONDS` | Web Search cache TTL | `60` |
| `INFO_ANSWER_POLISH_ENABLED` | 정보 답변 polish LLM 사용 | `false` |
| `ACTION_RESPONSE_POLISH_ENABLED` | 실행 응답 polish LLM 사용 | `false` |
| `AGENT_SESSION_MEMORY_ENABLED` | sessionId 기반 in-memory memory 사용 | `!USE_MOCK_CLIENTS` |
| `AGENT_SESSION_MEMORY_MAX_MESSAGES` | 세션별 memory 최대 메시지 수 | `20` |
| `LLM_TIMEOUT_SECONDS` | router JSON LLM timeout | `5` |
| `ROUTER_LLM_TIMEOUT_SECONDS` | router 전용 JSON LLM timeout. 미설정 시 `LLM_TIMEOUT_SECONDS` 사용 | `LLM_TIMEOUT_SECONDS` |
| `MAX_LOOP_COUNT` | reflection loop 최대 횟수 | `3` |
| `AGENT_LOOP_MONITORING` | graph/node/llm 로그 활성화 | `false` |
| `HTTPX_LOGGING_ENABLED` | httpx 로그 활성화 | `false` |

## 실행

PowerShell:

```powershell
cd C:\Users\SSAFY\Desktop\pjt3\S14P31A208\ai-agent
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --port 8000
```

Git Bash:

```bash
cd /c/Users/SSAFY/Desktop/pjt3/S14P31A208/ai-agent
source .venv/Scripts/activate
python -m uvicorn app.main:app --reload --port 8000
```

의존성 설치:

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
```

## 테스트

```bash
cd ai-agent
python -m ruff check app tests
python -m pytest -p no:cacheprovider
```

특정 영역:

```bash
python -m pytest tests/test_response_generation_routing.py -p no:cacheprovider
python -m pytest tests/test_info_request_search_validation.py -p no:cacheprovider
python -m pytest tests/test_spring_agent_contract.py -p no:cacheprovider
python -m pytest tests/test_agent_plan_ollama_graph_usage.py -p no:cacheprovider
```

## 운영 메모

- `problemDefinitionLlmMs` latency key는 하위 호환을 위해 유지합니다. 현재는 router LLM 시간을 담습니다.
- `problemDefinition` 응답 필드도 유지합니다. 값은 router가 생성합니다.
- `problem_definition` graph node와 `PROBLEM_DEFINITION_PROMPT`는 제거되었습니다.
- `INFO_ANSWER_POLISH_ENABLED=false`이면 검색 답변 polish LLM을 줄여 latency를 낮출 수 있습니다.
- `WEB_SEARCH_CACHE_TTL_SECONDS`가 0보다 크면 같은 검색 요청은 TTL 동안 재사용됩니다.
- session memory는 process-local memory입니다. 멀티 worker 또는 운영 배포에서는 Redis/DB 기반 memory로 교체가 필요합니다.
