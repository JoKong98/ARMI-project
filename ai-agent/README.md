# AI Agent Server

병원 입원실 환자의 발화를 해석해 Spring Boot가 실행할 `actionPlan`과 `payload`를 생성하는 FastAPI/LangGraph 기반 Agent 서버입니다.

현재 문서는 `dev-ai` 브랜치의 `ai-agent` 폴더 기준으로 작성되어 있습니다. Agent는 planner/responder 역할을 담당하며, DB 저장, Redis 조회, Control PC 호출, 간호사 호출 실행, 로봇팔 제어, STT/TTS는 Spring Boot와 Control PC 책임입니다.

## 1. ai-agent 역할

ai-agent가 하는 일:

- 환자 발화 또는 퀵 버튼 입력을 `taskType` / `intent`로 분류합니다.
- 환자 요청을 Spring에서 이해할 수 있는 `problemDefinition`으로 정리합니다.
- intent별 필수 slot을 추출하고, 부족하거나 위험한 요청을 fallback 또는 policy blocked로 보정합니다.
- 최근 대화/진행 중 미션/간호사 호출/태블릿 런타임 상태가 필요한 경우 Spring Runtime Tool을 통해 조회합니다.
- 물품 전달 요청은 물품 정책을 확인한 뒤 허용된 물품에만 로봇 작업 payload를 만듭니다.
- 날씨, 뉴스, 스포츠, 주가 등 최신 정보 요청은 Web Search를 호출하고 결과를 검증한 뒤 답변합니다.
- Spring이 실행할 `actionPlan`, `payload`, 환자에게 들려줄 `responseText`를 반환합니다.
- `loopMeta`에 노드 trace, LLM trace, latency, 검색 판단, 정책 판단, fallback 사유를 남깁니다.

ai-agent가 하지 않는 일:

- DB/Redis에 직접 접근하지 않습니다.
- Control PC, 로봇팔, 간호사 호출 시스템을 직접 실행하지 않습니다.
- 의료 진단, 처방, 치료 판단을 하지 않습니다.
- 실행 완료를 단정하지 않습니다. 예: "저장 완료", "호출 완료", "로봇이 집었습니다" 같은 표현은 금지합니다.

## 2. ai-agent 구조

### 런타임 구성

- Web server: FastAPI (`app/main.py`)
- API: `/health`, `/internal/api/v1/agent/health`, `/agent/plan`, `/internal/api/v1/agent/plan`
- Orchestration: LangGraph `StateGraph` (`app/core/graph.py`)
- State: `AgentState` TypedDict (`app/core/state.py`)
- Node implementation: `GraphNodes` (`app/core/nodes.py`)
- Routing: conditional edge functions (`app/core/router.py`)
- Schema: Pydantic v2 camelCase contract (`app/schemas/*`)
- External tools: Spring context/object-policy HTTP clients, Tavily Web Search client

### 활용 모델

모델 클라이언트는 `app/config.py`에서 생성됩니다.

| 역할 | 설정 | 사용 위치 |
| --- | --- | --- |
| reasoning model | `REASONING_MODEL` 또는 `OLLAMA_MODEL` | router, planning, action selection, reflection |
| response model | `RESPONSE_MODEL` 또는 reasoning model | small talk, 실행 요청 응답 polish |
| info model | `INFO_MODEL` 또는 response/reasoning model | 정보 검색 결과 답변 polish |
| reference model | `REFERENCE_MODEL` 또는 reasoning model | "그거", "아까 말한 것" 같은 참조 해소 |

지원 provider:

- `mock`: 테스트용 deterministic/mock LLM
- `ollama_qwen`: Qwen 계열 Ollama 모델
- `ollama_gemma`: Gemma 계열 Ollama 모델

주요 환경 변수:

| 변수 | 의미 | 기본값 |
| --- | --- | --- |
| `LLM_PROVIDER` | `mock`, `ollama_qwen`, `ollama_gemma` | `ollama_qwen` |
| `OLLAMA_BASE_URL` | Ollama API base URL | `http://localhost:11434` |
| `OLLAMA_MODEL` | Ollama 모델명 | 없음 |
| `REASONING_MODEL` | reasoning 전용 모델 override | `OLLAMA_MODEL` |
| `RESPONSE_MODEL` | 응답 polish 전용 모델 override | 없음 |
| `INFO_MODEL` | 정보 답변 전용 모델 override | 없음 |
| `REFERENCE_MODEL` | 참조 해소 전용 모델 override | 없음 |
| `USE_MOCK_CLIENTS` | Spring/Web Search mock client 사용 | `false` |
| `SPRING_BASE_URL` | Spring Runtime Tool base URL | 없음 |
| `SPRING_TO_AGENT_TOKEN` | Spring -> Agent 내부 인증 token | 없음 |
| `AGENT_TO_SPRING_TOKEN` | Agent -> Spring Runtime Tool 인증 token | 없음 |
| `INTERNAL_API_TOKEN_HEADER` | 내부 인증 header 이름 | `X-Internal-Token` |
| `WEB_SEARCH_PROVIDER` | `auto`, `tavily` | `auto` |
| `TAVILY_API_KEY` | Tavily API key | 없음 |
| `AGENT_TOTAL_TIMEOUT_SECONDS` | 요청 전체 실행 예산 | `10` |
| `MAX_LLM_CALL_COUNT` | 요청당 최대 LLM 호출 횟수 | `3` |
| `WEB_SEARCH_TIMEOUT_SECONDS` | Web Search timeout 상한 | `4` |
| `VALIDATION_TIMEOUT_SECONDS` | 검색 결과 검증 timeout | `INFO_MODEL_TIMEOUT_SECONDS` 또는 `2` |
| `INFO_ANSWER_POLISH_ENABLED` | 정보 답변 LLM polish 사용 | `false` |
| `ACTION_RESPONSE_POLISH_ENABLED` | 실행 요청 응답 LLM polish 사용 | `false` |
| `MAX_LOOP_COUNT` | reflection loop 최대 횟수 | `3` |
| `AGENT_SESSION_MEMORY_ENABLED` | process-local session memory 사용 | `!USE_MOCK_CLIENTS` |
| `AGENT_LOG_PROFILE` | `dev`, `prod`, `off` 로깅 프로필 | `dev` |
| `AGENT_LOG_NODE_EVENTS` | 노드 입출력 상세 로그 override | dev에서 `true` |
| `AGENT_LOG_LLM_DETAILS` | LLM 호출 상세 로그 override | dev에서 `true` |
| `AGENT_LOG_HTTP_DETAILS` | Spring/외부 HTTP 상세 로그 override | dev에서 `true` |
| `AGENT_LOG_BODY` | HTTP body 샘플 로그 허용 | `false` |
| `AGENT_SLOW_REQUEST_MS` | 운영 slow request 경고 기준 | `3000` |
| `AGENT_LOOP_MONITORING` | 이전 버전 graph/node/llm 로그 호환 스위치 | 미설정 |
| `AGENT_GCP_LOGGING_ENABLED` | GCP Logging handler 활성화 | `false` |
| `HTTPX_LOGGING_ENABLED` | httpx 요청/응답 로그 활성화 | `false` |

### 노드 구조

현재 active graph에는 별도 `problem_definition` 노드가 없습니다. 발화 해석, 문제 정의, 의도 분류는 `router` 노드가 한 번에 처리합니다.

```text
START
  -> state_init
  -> router
  -> get_recent_context -> reference_resolution -> slot_fill
  -> slot_fill
  -> planning(optional)
  -> action_selection
  -> fetch_object_policy | internal_tool_execution | payload_build | final_answer
  -> reflection(optional recovery)
  -> finalization
  -> END
```

주요 노드:

| 노드 | 역할 |
| --- | --- |
| `state_init` | 입력 정규화, 초기 state/latency/trace 생성, 직접 위험 물품 요청 pre-policy guard |
| `router` | LLM 또는 deterministic guard로 `taskType`, `intent`, `problemDefinition`, required tool/action 결정 |
| `get_recent_context` | Spring Runtime Tool에서 최근 대화, active mission, active nurse call, tablet runtime 조회 |
| `reference_resolution` | 대화 맥락 기반 지시어/대명사 해소 |
| `slot_fill` | intent별 세부 entity 추출 및 검색 plan/slot 보정 |
| `planning` | 복잡한 요청에 대한 고수준 plan 생성, 현재는 선택적으로 사용 |
| `action_selection` | 다음 행동을 `WEB_SEARCH`, `BUILD_PAYLOAD`, `GENERATE_ANSWER`, `FINAL`, `FALLBACK` 중 선택 |
| `fetch_object_policy` | 물품 전달 가능 여부 조회 및 policy 판단 |
| `internal_tool_execution` | Web Search 실행, 현재 시간/날짜 deterministic 처리, 검색 결과 검증 및 retry |
| `payload_build` | Spring 실행 payload와 actionPlan 생성/검증 |
| `final_answer` | 환자에게 전달할 최종 응답 생성 |
| `reflection` | 오류/불완전 결과의 복구 경로 결정, 최대 loop 초과 방지 |
| `fallback` | 처리 불가/오류/정책 문제에 대한 fallback 응답 구성 |
| `finalization` | latency 완성, final reason 결정, 응답 state 마감 |

### 루프 구조

- 정상 `final_answer`는 검증 후 바로 `finalization`으로 이동합니다.
- `reflection`은 오류/불완전 상태에서 추가 tool 호출이나 payload 재생성이 필요한지 결정합니다.
- `route_after_reflection()`은 `nextAction`에 따라 다시 `get_recent_context`, `fetch_object_policy`, `internal_tool_execution`, `payload_build`, `final_answer`, `fallback`, `finalization`으로 보냅니다.
- loop 횟수는 `MAX_LOOP_COUNT`로 제한됩니다.
- 응답의 `loopMeta.loopTrace`, `loopMeta.reflections`, `loopMeta.finalReason`으로 실제 경로를 확인할 수 있습니다.

### 빠른 경로

- Fast path: 명확한 로봇팔/간호사 호출/의료진 전달/긴급정지 요청은 LLM 의존도를 낮추고 deterministic builder를 우선 사용합니다.
- Light path: 명확한 small talk, 정보 요청, 맥락 참조 전달 요청 등은 필요한 최소 노드만 통과하도록 보정합니다.
- 그래도 최종 계약은 동일하게 `AgentPlanResponse` schema를 통과합니다.

## 3. ai-agent 로직

### 공통 처리 흐름

1. `AgentPlanRequest`가 들어오면 `initial_agent_state()`가 camelCase 요청을 내부 snake_case state로 변환합니다.
2. `state_init`이 발화를 정규화하고 위험 물품 직접 요청을 선제 감지합니다.
3. `router`가 `TaskType` / `Intent` / required tool/action / context 필요 여부를 결정합니다.
4. `route_guard`와 `task_intent_validator`가 명확한 키워드, task-intent 불일치, 의료진 전달/간호사 호출 오분류를 보정합니다.
5. 필요한 경우 Spring Runtime Tool 또는 Web Search를 호출합니다.
6. 실행 요청이면 `payload_build`, 대화/정보 요청이면 `final_answer`로 이동합니다.
7. 정상 결과는 바로 `finalization`에서 반환하며, 복구가 필요한 경우에만 `reflection`을 거칩니다.

의도 enum은 `app/schemas/enums.py`에 정의되어 있습니다.

| taskType | intent | 의미 |
| --- | --- | --- |
| `SMALL_TALK` | `SMALL_TALK` | 일상 대화, 감정 표현, 가벼운 불만, 화제 요청 |
| `INFO_REQUEST` | `INFO_REQUEST` | 날씨, 뉴스, 경기, 주가, 현재 날짜/시간 등 정보 요청 |
| `STAFF_MESSAGE` | `SAVE_STAFF_MESSAGE` | 증상/불편/요구사항을 의료진에게 기록 또는 전달 |
| `NURSE_CALL` | `CALL_NURSE` | 간호사 또는 병동 인력 호출 |
| `ROBOT_ACTION` | `DELIVER_OBJECT` | 로봇팔 물품 전달 |
| `ROBOT_ACTION` | `RETURN_HOME` | 로봇 복귀 |
| `SYSTEM_CONTROL` | `EMERGENCY_STOP` | 긴급 정지 |
| `FALLBACK` | `UNKNOWN` | 처리 불가, 불명확, 정책 차단 |

### 일상 대화 처리

대상 예:

- "안녕"
- "심심해"
- "이야기하자"
- "기분이 별로야"

처리 방식:

1. `route_guard.is_small_talk_text()` 또는 router가 `SMALL_TALK`로 분류합니다.
2. 필요하면 최근 대화 맥락을 조회합니다. 명확한 단발성 small talk는 light path를 사용할 수 있습니다.
3. `slot_fill`은 별도 실행 payload 없이 대화 전략을 정리합니다.
4. `action_selection`은 `GENERATE_ANSWER`를 선택합니다.
5. `final_answer`의 `_small_talk_final_answer()`가 `SMALL_TALK_RESPONSE_PROMPT` 또는 fallback template으로 짧고 자연스러운 답변을 만듭니다.
6. `actionPlan`은 비어 있고 모든 실행 payload는 `null`입니다.

### 정보 대화 처리

대상 예:

- "오늘 서울 날씨 알려줘"
- "오늘 뉴스 알려줘"
- "T1 경기 일정 알려줘"
- "엔비디아 주가 알려줘"
- "지금 몇 시야?"

처리 방식:

1. router/guard가 `INFO_REQUEST`로 분류합니다.
2. `slot_fill`에서 `query`, `infoKind`, `searchTopic`, `searchTimeRange`, `backupQueries`, `expectedAnswerType`을 추출합니다.
3. 현재 날짜/시간처럼 서버 시간으로 답할 수 있는 요청은 `SYSTEM_TIME`으로 처리하고 Web Search를 호출하지 않습니다.
4. 최신 외부 정보가 필요하면 `_build_search_plan()`이 primary query, backup query, exact terms, alias terms, domain/source policy를 구성합니다.
5. `internal_tool_execution()`이 Tavily 또는 mock Web Search를 호출합니다.
6. `_assess_info_search_result()`가 결과가 질문에 맞는지 검증합니다.
7. 불충분하면 `_build_retry_queries()`로 retry query를 만들고, source policy retry나 planned backup query를 순차적으로 시도합니다.
8. `_info_request_final_answer()`가 검색 결과 기반 draft를 만들고, `INFO_ANSWER_POLISH_ENABLED=true`일 때만 info model polish를 시도합니다.
9. 검색 결과에 없는 숫자, 날짜, 팀명, 고유명사는 임의로 만들지 않고 fallback합니다.

검색 판단은 `loopMeta.searchPlan`, `loopMeta.searchDebug`, `loopMeta.searchAttemptCount`, `loopMeta.searchValidation`, `loopMeta.infoFallbackReason`에서 확인합니다.

### 의료진 전달 처리

대상 예:

- "오른쪽 팔이 계속 저리다고 의료진에게 전달해줘"
- "허리가 아프다고 기록해줘"
- "담당 선생님께 물 좀 자주 마시고 싶다고 전해줘"

처리 방식:

1. `route_guard.requires_staff_message_routing()`과 router가 `STAFF_MESSAGE` / `SAVE_STAFF_MESSAGE`로 분류합니다.
2. 간호사 호출로 오분류될 수 있는 증상 전달 발화는 `should_repair_nurse_call_to_staff_message()`로 보정합니다.
3. `slot_fill`이 `message`, `messageType`, `bodyPart`, `targetRole`, `urgency`를 추출합니다.
4. `payload_build`가 `requestRecordPayload`와 `staffPayload`를 생성합니다.
5. `actionPlan`은 `SAVE_REQUEST_MISSION` -> `SAVE_STAFF_MESSAGE` 순서로 생성됩니다.
6. 응답은 "의료진에게 전달할게요" 수준의 준비/전달 톤으로 생성하며, 실제 저장 완료를 단정하지 않습니다.

### 의료진 호출 처리

대상 예:

- "간호사 불러줘"
- "도와줄 사람 불러줘"
- "지금 바로 와달라고 해줘"

처리 방식:

1. `is_nurse_call_text()` 또는 router가 `NURSE_CALL` / `CALL_NURSE`로 분류합니다.
2. `slot_fill`이 `callReason`, `urgency`를 추출합니다.
3. `payload_build`가 `requestRecordPayload`와 `nurseCallPayload`를 생성합니다.
4. `actionPlan`은 `SAVE_REQUEST_MISSION` -> `TRIGGER_NURSE_CALL` 순서입니다.
5. 응답은 호출 요청을 준비/전달한다는 톤으로 생성합니다.

증상이나 불편사항을 "전달/기록"하라는 발화는 호출이 아니라 `SAVE_STAFF_MESSAGE`로 보정됩니다.

### 로봇팔 요청 처리

대상 예:

- "휴대폰 가져다줘"
- "물 가져다줘"
- "그거 가져다줘"
- "로봇 원위치로 돌아가"
- "멈춰"

처리 방식:

1. 물품 전달 발화는 `ROBOT_ACTION` / `DELIVER_OBJECT`로 분류합니다.
2. `slot_fill`이 `targetObject`, `targetLocationHint`, `handoverTargetLocation`을 추출합니다.
3. "그거" 같은 참조 표현이면 `get_recent_context`와 `reference_resolution`을 거쳐 이전 대화의 물품을 찾습니다.
4. `fetch_object_policy`가 Spring object-policy tool 또는 mock policy에서 물품 허용 여부를 확인합니다.
5. 허용된 물품만 `payload_build`로 이동합니다.
6. `payload_build`가 `robotTaskPayload`와 `requestRecordPayload`를 생성합니다.
7. `actionPlan`은 `SAVE_REQUEST_MISSION` -> `INVOKE_CONTROL_PC` 순서입니다.

정책 결과:

- `ALLOWED`: payload/actionPlan 생성
- `DANGEROUS`, `BLOCKED`, `RESTRICTED`: `POLICY_BLOCKED`
- `NOT_REGISTERED`, `LOOKUP_FAILED`, `INVALID_RESPONSE`: fallback 계열 finalization

복귀 요청은 `RETURN_HOME`으로 분류되어 `robotTaskPayload`와 `requestRecordPayload`를 만들고 `INVOKE_CONTROL_PC`를 포함합니다. 긴급 정지는 `SYSTEM_CONTROL` / `EMERGENCY_STOP`으로 분류되어 `systemControlPayload`와 `INVOKE_CONTROL_PC`를 생성합니다.

## 4. 폴더 구조

```text
ai-agent/
  app/
    api/
    builders/
    clients/
    core/
    data/
    monitoring/
    prompting/
    prompts/
    schemas/
    services/
    validators/
    config.py
    main.py
    robot_objects.py
    search_source_policy.py
  docs/
  outputs/
  scripts/
  tests/
    fixtures/
  .env.example
  Dockerfile
  pyproject.toml
  requirements.txt
  README.md
```

## 5. 폴더 및 파일별 역할

### 루트

| 경로 | 역할 |
| --- | --- |
| `README.md` | ai-agent 구조, 로직, 실행/테스트 방법 문서 |
| `AGENTS.md` | ai-agent 작업 시 에이전트/개발자용 로컬 지침 |
| `Dockerfile` | Python 3.11 slim 기반 컨테이너 이미지, uvicorn 실행, healthcheck 정의 |
| `pyproject.toml` | 프로젝트 메타데이터, pytest pythonpath/testpaths, ruff 설정 |
| `requirements.txt` | FastAPI, httpx, json-repair, LangGraph, Pydantic, pytest, ruff, uvicorn 의존성 |
| `.env.example` | Ollama, Spring Runtime Tool, Web Search, logging 환경 변수 예시 |
| `.dockerignore`, `.gitignore` | Docker/Git 제외 파일 |
| `test.txt` | 로컬 테스트용 임시 텍스트 파일 |

### `app/`

| 경로 | 역할 |
| --- | --- |
| `app/main.py` | FastAPI app 생성, dependency 구성, LangGraph compile, router 등록 |
| `app/config.py` | Settings, AgentDependencies, LLM/Spring/WebSearch client 생성, `.env` 로드 |
| `app/robot_objects.py` | 로컬 robot object yaml 로드, alias map, policy candidate 생성 |
| `app/search_source_policy.py` | 검색 도메인/source policy 선택, 제외 결과 필터링, retry tier 구성 |
| `app/__init__.py` | app package marker |

### `app/api/`

| 경로 | 역할 |
| --- | --- |
| `routes_agent.py` | health/plan API, 내부 token 검증, Spring 응답 header, 에러 응답 생성 |
| `__init__.py` | api package marker |

### `app/builders/`

| 경로 | 역할 |
| --- | --- |
| `action_plan_builder.py` | intent별 Spring 실행 단계 `ActionPlanItem` 생성 |
| `payload_builder.py` | intent별 `robotTaskPayload`, `requestRecordPayload`, `staffPayload`, `nurseCallPayload`, `systemControlPayload` 생성 |
| `response_builder.py` | deterministic 응답, 정보 답변 draft, polish 검증, 안전한 fallback 문구 생성 |
| `fast_path_builder.py` | 명확한 delivery/staff/nurse/emergency/small-talk/info 요청의 빠른 응답 skeleton 생성 |
| `__init__.py` | builders package marker |

### `app/clients/`

| 경로 | 역할 |
| --- | --- |
| `llm_client.py` | Mock/Ollama LLM client, JSON 추출/repair, provider별 analyze/text call |
| `context_client.py` | Spring context tool HTTP client와 mock client |
| `object_policy_client.py` | Spring object-policy tool HTTP client와 mock policy client |
| `web_search_client.py` | Tavily request 구성, mock/disabled/tavily/cache Web Search client |
| `__init__.py` | clients package marker |

### `app/core/`

| 경로 | 역할 |
| --- | --- |
| `graph.py` | LangGraph node 등록, conditional edge 연결, node progress logging wrapper |
| `nodes.py` | Agent 핵심 로직 전체 구현: router, slot fill, search, policy, payload, answer, reflection |
| `router.py` | 각 노드 이후 다음 노드 선택 함수 |
| `state.py` | `AgentState`, KST 기본값, `initial_agent_state()` 요청 정규화 |
| `checkpointing.py` | LangGraph checkpointer 생성 여부 결정 |
| `__init__.py` | core package marker |

### `app/data/`

| 경로 | 역할 |
| --- | --- |
| `robot_objects.yaml` | mock/local object policy에 쓰는 허용/위험 물품과 alias 정의 |

### `app/monitoring/`

| 경로 | 역할 |
| --- | --- |
| `loop_logger.py` | graph/node/LLM/API loop event 구조화 로깅, GCP logging 연동 |
| `spring_http_logging.py` | Spring plan request/response logging |
| `httpx_client_logging.py` | httpx request/response hook logging |
| `__init__.py` | monitoring package marker |

### `app/prompting/`

| 경로 | 역할 |
| --- | --- |
| `input_builders.py` | router/reference/reflection/final answer prompt 입력 요약 생성 |
| `message_builder.py` | system/user JSON message 구성, schema instruction 포함 |
| `token_budget.py` | prompt/debug text 길이 제한 |

### `app/prompts/`

| 경로 | 역할 |
| --- | --- |
| `system.py` | 공통 system prompt |
| `router.py` | intent router prompt와 intent별 slot fill prompt |
| `reference_resolution.py` | 참조 해소 prompt |
| `planning.py` | 선택적 planning prompt |
| `action_selection.py` | next action 선택 prompt |
| `payload_builder.py` | payload builder prompt placeholder/호환 파일 |
| `info_search.py` | 검색 결과 관련성/충분성 검증 prompt |
| `response_generation.py` | small talk, 정보 답변 polish prompt |
| `final_answer.py` | 실행 요청 최종 응답 polish prompt |
| `reflection.py` | 결과 검토 및 loop 지속 판단 prompt |
| `__init__.py` | prompts package marker |

### `app/schemas/`

| 경로 | 역할 |
| --- | --- |
| `base.py` | snake_case/camelCase alias 변환용 `CamelModel` |
| `enums.py` | `TaskType`, `Intent`, `RuntimeTool`, `ActionType`, `PayloadRef` 등 enum |
| `api.py` | `AgentPlanRequest`, `AgentPlanResponse`, `LoopMeta`, `response_from_state()` |
| `actions.py` | `ActionPlanItem`, `RetryPolicy` |
| `payloads.py` | intent별 payload Pydantic schema와 `empty_payload()` |
| `tools.py` | Spring Runtime Tool request/response schema |
| `node_inputs.py` | prompt 입력 schema |
| `node_outputs.py` | router/reflection LLM 출력 schema 및 normalization |
| `search_plan.py` | 검색 계획과 검색 검증 schema |
| `__init__.py` | schemas package marker |

### `app/services/`

| 경로 | 역할 |
| --- | --- |
| `agent_plan_service.py` | API request -> initial state -> graph invoke -> response 변환, session memory merge/record |
| `conversation_memory.py` | process-local session conversation store |
| `__init__.py` | services package marker |

### `app/validators/`

| 경로 | 역할 |
| --- | --- |
| `route_guard.py` | 키워드 기반 route override, object/info/small-talk/staff/nurse/emergency 감지 |
| `task_intent_validator.py` | `taskType`과 `intent` 조합 검증 및 보정 |
| `policy_guard.py` | 직접 의료 요청/위험 물품 요청 선제 차단 |
| `object_policy_validator.py` | Spring object policy 응답 정규화/검증 |
| `action_validator.py` | actionPlan과 payloadRef 계약 검증, runtime tool actionPlan 혼입 방지 |
| `schema_validator.py` | 응답/payload Pydantic schema validation helper |
| `__init__.py` | validators package marker |

### `scripts/`

| 경로 | 역할 |
| --- | --- |
| `smoke_agent_utterance.py` | 서버 없이 graph를 직접 실행하는 단일 발화 smoke test |
| `smoke_agent_plan_api.py` | 실행 중인 Agent HTTP API에 plan 요청을 보내는 smoke test |
| `smoke_agent_payloads_no_spring.py` | Spring tool은 mock, LLM은 실제 provider로 payload/actionPlan smoke test |
| `evaluate_agent_graph_cases.py` | fixture 기반 full graph 케이스 평가, `outputs/`에 결과 저장 |
| `compare_ollama_router_models.py` | Ollama router-only JSON 안정성/latency 비교 |
| `inspect_agent_gcp_loops.py` | Google Cloud Logging에서 agent loop 로그 조회/그룹/통계/JSONL export |
| `agent_graph_case_assertions.py` | graph fixture 기대값 로딩 및 평가 helper |

### `tests/`

| 경로 | 역할 |
| --- | --- |
| `conftest.py` | 테스트용 FastAPI app/dependency/mock fixture |
| `fixtures/agent_graph_cases.json` | full graph 테스트 케이스 |
| `fixtures/agent_graph_context_cases.json` | 맥락 참조 테스트 케이스 |
| `test_api_routes.py` | API route, token, health/plan contract 테스트 |
| `test_spring_agent_contract.py` | Spring-Agent 응답 계약 정합성 테스트 |
| `test_agent_graph_contract.py` | fixture 기반 graph 결과 계약 테스트 |
| `test_agent_plan_*.py` | delivery/info/staff/nurse/return/emergency/policy 등 intent별 plan 테스트 |
| `test_fast_path_api_contract.py` | fast path 응답 계약 테스트 |
| `test_light_path.py` | light path 경로 테스트 |
| `test_response_generation_routing.py` | 최종 응답 생성 경로와 polish/fallback 테스트 |
| `test_info_request_*` | 정보 요청 검색 계획/검증/답변 품질 테스트 |
| `test_web_search_client.py` | Tavily request, cache, disabled/mock client 테스트 |
| `test_llm_client_ollama.py` | Ollama client 모델/env/JSON parsing 테스트 |
| `test_route_guard.py` | deterministic route guard 테스트 |
| `test_task_intent_validator.py` | task-intent pair 검증 테스트 |
| `test_action_plan_payload_ref.py` | actionPlan payloadRef 계약 테스트 |
| `test_handover_target_location.py` | 로봇 전달 위치 enum/validation 테스트 |
| `test_conversation_memory.py` | process-local session memory 테스트 |
| `test_runtime_tool_integration_ready.py` | runtime tool integration 준비 상태 테스트 |
| `test_search_source_policy.py` | 검색 source policy 테스트 |
| `test_agent_response_text_safety.py` | 실행 완료 단정 금지 등 응답 안전성 테스트 |
| `test_smoke_agent_api.py` | smoke API helper 테스트 |

### `docs/`

| 경로 | 역할 |
| --- | --- |
| `local_llm_test.md` | Ollama/Qwen/Gemma 로컬 또는 GPU 서버 테스트 절차 |
| `agent_checkpointer_decision.md` | 현재 checkpointer 미사용/선택 조건에 대한 설계 메모 |
| `tool_result_resume.md` | tool result와 graph resume 관련 설계 메모 |

### `outputs/`

`scripts/evaluate_agent_graph_cases.py`가 생성하는 케이스 평가 결과 파일이 저장됩니다.

## 6. 실행 방법

### 의존성 설치

PowerShell:

```powershell
cd C:\Users\SSAFY\Desktop\pjt3\S14P31A208\ai-agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Git Bash:

```bash
cd /c/Users/SSAFY/Desktop/pjt3/S14P31A208/ai-agent
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
```

### 서버 실행

```powershell
python -m uvicorn app.main:app --reload --port 8000
```

health check:

```bash
curl http://localhost:8000/health
```

내부 API는 token이 필요합니다.

```bash
curl -X POST http://localhost:8000/internal/api/v1/agent/plan \
  -H "Content-Type: application/json" \
  -H "X-Internal-Token: $SPRING_TO_AGENT_TOKEN" \
  -d '{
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
  }'
```

## 7. 테스트 방법

### Local 단위/계약 테스트

가장 기본 검증입니다.

```bash
cd ai-agent
python -m ruff check app tests
python -m pytest -p no:cacheprovider
```

영역별 실행:

```bash
python -m pytest tests/test_api_routes.py -p no:cacheprovider
python -m pytest tests/test_spring_agent_contract.py -p no:cacheprovider
python -m pytest tests/test_agent_graph_contract.py -p no:cacheprovider
python -m pytest tests/test_response_generation_routing.py -p no:cacheprovider
python -m pytest tests/test_info_request_search_validation.py -p no:cacheprovider
python -m pytest tests/test_web_search_client.py -p no:cacheprovider
```

서버 없이 graph 직접 실행:

```bash
python scripts/smoke_agent_utterance.py --utterance "오늘 서울 날씨 알려줘" --llm-provider mock --full
```

실행 중인 API smoke test:

Terminal 1:

```powershell
$env:SPRING_TO_AGENT_TOKEN="local-token"
python -m uvicorn app.main:app --reload --port 8000
```

Terminal 2:

```powershell
$env:SPRING_TO_AGENT_TOKEN="local-token"
python scripts/smoke_agent_plan_api.py --base-url http://127.0.0.1:8000 --path /internal/api/v1/agent/plan --utterance "간호사 불러줘"
```

실제 Ollama LLM + mock Spring tools:

```powershell
$env:LLM_PROVIDER="ollama_qwen"
$env:OLLAMA_BASE_URL="http://localhost:11434"
$env:OLLAMA_MODEL="qwen3:30b-a3b-instruct-2507-q4_K_M"
python scripts/smoke_agent_payloads_no_spring.py --utterance "휴대폰 가져다줘" --full
```

fixture 기반 full graph 평가:

```powershell
$env:LLM_PROVIDER="ollama_qwen"
$env:OLLAMA_BASE_URL="http://localhost:11434"
$env:OLLAMA_MODEL="qwen3:30b-a3b-instruct-2507-q4_K_M"
$env:USE_MOCK_CLIENTS="true"
python scripts/evaluate_agent_graph_cases.py --output-format json
```

특정 발화만 평가:

```bash
python scripts/evaluate_agent_graph_cases.py --utterance "휴대폰 좀 줘" --debug-final-answer --jsonl
```

### Jupyter 테스트

노트북 환경에서는 서버를 띄우지 않고 graph를 직접 import해서 테스트하는 방식이 가장 단순합니다.

```python
import os

os.environ["LLM_PROVIDER"] = "mock"
os.environ["USE_MOCK_CLIENTS"] = "true"
os.environ["AGENT_SESSION_MEMORY_ENABLED"] = "false"

from app.config import Settings, build_dependencies
from app.core.graph import compile_graph
from app.core.state import initial_agent_state
from app.schemas.api import AgentPlanRequest, response_from_state

dependencies = build_dependencies(Settings())
graph = compile_graph(dependencies)

request = AgentPlanRequest.model_validate({
    "requestId": "JUPYTER-001",
    "sessionId": "JUPYTER-SESSION",
    "patientId": "PATIENT-001",
    "utterance": "휴대폰 가져다줘",
    "contextWindowSize": 5,
    "channel": "TEXT",
    "metadata": {
        "timestamp": "2026-05-15T10:00:00+09:00",
        "roomId": "ROOM-501",
        "bedId": "BED-01",
        "deviceId": "DEVICE-001",
    },
})

state = graph.invoke(initial_agent_state(request))
response = response_from_state(state).model_dump(mode="json", by_alias=True)
response["data"]["intent"], response["data"]["actionPlan"], response["data"]["payload"]
```

Ollama 모델을 쓰는 경우 노트북 첫 셀에서 다음 환경 변수를 설정합니다.

```python
os.environ["LLM_PROVIDER"] = "ollama_qwen"
os.environ["OLLAMA_BASE_URL"] = "http://localhost:11434"
os.environ["OLLAMA_MODEL"] = "qwen3:30b-a3b-instruct-2507-q4_K_M"
os.environ["USE_MOCK_CLIENTS"] = "true"
```

Jupyter에서 반복 테스트할 때는 `Settings()`와 `compile_graph()`를 다시 실행해야 환경 변수 변경이 반영됩니다.

### GCP 테스트/로그 확인

운영 또는 GCP 배포 환경에서는 구조화 loop log를 켜고 요청 단위로 trace를 확인합니다.

Agent 환경 변수 예:

```bash
export AGENT_LOOP_MONITORING=true
export AGENT_GCP_LOGGING_ENABLED=true
export GCP_LOGGING_PROJECT=your-project-id
export SPRING_TO_AGENT_TOKEN=your-inbound-token
export AGENT_TO_SPRING_TOKEN=your-outbound-token
```

GCP 로그 조회 스크립트는 `google-cloud-logging` 패키지가 필요합니다.

```bash
python -m pip install google-cloud-logging
gcloud auth application-default login
```

최근 2시간 loop 로그 요약:

```bash
python scripts/inspect_agent_gcp_loops.py --project your-project-id --since-hours 2 --compact
```

특정 requestId timeline:

```bash
python scripts/inspect_agent_gcp_loops.py \
  --project your-project-id \
  --request-id REQ-001 \
  --group-by-request \
  --compact \
  --stats
```

traceId 기준 조회와 JSONL export:

```bash
python scripts/inspect_agent_gcp_loops.py \
  --project your-project-id \
  --trace-id TRACE-001 \
  --group-by-request \
  --export-jsonl outputs/trace-001.jsonl
```

로그에서 우선 확인할 필드:

- `loopTrace`: 실제 통과한 노드 순서
- `llmTrace`: 노드별 모델, provider, success, latency, parse error
- `latency`: `problemDefinitionLlmMs`, `slotFillLlmMs`, `finalAnswerLlmMs`, `totalElapsedMs`
- `usedTools`: `GET_RECENT_CONTEXT`, `GET_OBJECT_POLICY`, `WEB_SEARCH`, `SYSTEM_TIME`
- `searchDebug`, `searchValidation`: 정보 요청 검색/검증 과정
- `targetObjectValidation`, `policyDecision`: 로봇팔 물품 정책 판단
- `finalReason`: 최종 성공/fallback/policy/error 사유

## 8. API 응답 계약

`POST /internal/api/v1/agent/plan` 응답 주요 필드:

- `success`: Agent 내부 오류가 아니면 true
- `data.agentState`: `SUCCESS`, `FALLBACK`, `POLICY_BLOCKED`, `ERROR`, `PARTIAL_SUCCESS`
- `data.taskType`
- `data.intent`
- `data.intentConfidence`
- `data.problemDefinition`
- `data.responseText`
- `data.actionPlan`
- `data.payload`
- `data.loopMeta`
- `data.error`

payload 생성 규칙:

| intent | payload |
| --- | --- |
| `DELIVER_OBJECT` | `robotTaskPayload`, `requestRecordPayload` |
| `RETURN_HOME` | `robotTaskPayload`, `requestRecordPayload` |
| `EMERGENCY_STOP` | `systemControlPayload` |
| `SAVE_STAFF_MESSAGE` | `requestRecordPayload`, `staffPayload` |
| `CALL_NURSE` | `requestRecordPayload`, `nurseCallPayload` |
| `INFO_REQUEST`, `SMALL_TALK`, `UNKNOWN` | 모든 실행 payload `null` |

actionPlan 생성 규칙:

| intent | actionPlan |
| --- | --- |
| `DELIVER_OBJECT` | `SAVE_REQUEST_MISSION` -> `INVOKE_CONTROL_PC` |
| `RETURN_HOME` | `SAVE_REQUEST_MISSION` -> `INVOKE_CONTROL_PC` |
| `EMERGENCY_STOP` | `INVOKE_CONTROL_PC` |
| `SAVE_STAFF_MESSAGE` | `SAVE_REQUEST_MISSION` -> `SAVE_STAFF_MESSAGE` |
| `CALL_NURSE` | `SAVE_REQUEST_MISSION` -> `TRIGGER_NURSE_CALL` |
| `INFO_REQUEST`, `SMALL_TALK`, `UNKNOWN` | 빈 배열 |

## 9. Runtime Tool

Runtime Tool은 Agent가 직접 실행하지 않는 외부 상태를 조회하는 인터페이스입니다.

### GET_RECENT_CONTEXT

- Spring endpoint: `POST {SPRING_BASE_URL}/internal/api/v1/agent-tools/context`
- 목적: 최근 대화, active mission, active nurse call, tablet runtime 조회
- 사용 예: "그거 가져다줘", "아까 말한 거", 맥락 기반 small talk

### GET_OBJECT_POLICY

- Spring endpoint: `POST {SPRING_BASE_URL}/internal/api/v1/agent-tools/object-policy`
- 목적: 로봇팔 물품 전달 가능 여부 확인
- `ALLOWED`: payload/actionPlan 생성
- `DANGEROUS`, `BLOCKED`, `RESTRICTED`: policy blocked
- 미등록/조회 실패: fallback

### WEB_SEARCH

- provider: Tavily, mock, disabled
- 목적: 최신 정보, 날씨, 뉴스, 스포츠, 주가 등 read-only 검색
- actionPlan에는 포함되지 않습니다.

### SYSTEM_TIME

- 외부 HTTP 호출 없이 서버/request metadata의 KST 기준 시간으로 현재 날짜/시간 요청을 처리합니다.

## 10. 자주 고치는 지점

| 고치고 싶은 부분 | 먼저 볼 파일 | 주로 바꾸는 로직 |
| --- | --- | --- |
| 발화 해석/문제 정의 | `app/prompts/router.py`, `app/core/nodes.py`의 `router()` | router prompt, route guard, `problemDefinition` 생성 |
| 의도 분류 보정 | `app/validators/route_guard.py`, `app/validators/task_intent_validator.py` | 키워드 override, staff/nurse/info/small-talk 보정 |
| slot 추출 | `app/prompts/router.py`, `app/core/nodes.py`의 `slot_fill()` | intent별 slot prompt와 slot normalization |
| 검색 쿼리/검색 정책 | `app/core/nodes.py`, `app/search_source_policy.py`, `app/clients/web_search_client.py` | search plan, retry query, source domain policy |
| 검색 결과 검증 | `app/prompts/info_search.py`, `app/core/nodes.py`의 `_assess_info_search_result()` | 관련성/충분성 판단, fallback reason |
| 최종 응답 | `app/builders/response_builder.py`, `app/prompts/response_generation.py`, `app/prompts/final_answer.py` | deterministic 문구, LLM polish, 안전 문구 |
| payload/actionPlan | `app/builders/payload_builder.py`, `app/builders/action_plan_builder.py` | Spring payload와 실행 단계 매핑 |
| API 계약 | `app/schemas/api.py`, `app/schemas/payloads.py`, `app/schemas/actions.py` | request/response/payload/action schema |

## 11. 운영 메모

- `problemDefinitionLlmMs` latency key는 하위 호환을 위해 유지합니다. 현재는 router LLM 시간을 담습니다.
- `problemDefinition` 응답 필드도 유지합니다. 값은 router가 생성합니다.
- `problem_definition` graph node와 `PROBLEM_DEFINITION_PROMPT`는 현재 active graph에서 사용하지 않습니다.
- `INFO_ANSWER_POLISH_ENABLED=false`이면 검색 답변 polish LLM 호출을 줄여 latency를 낮출 수 있습니다.
- `WEB_SEARCH_CACHE_TTL_SECONDS`가 0보다 크면 같은 검색 요청은 TTL 동안 재사용됩니다.
- session memory는 process-local memory입니다. 멀티 worker 또는 운영 배포에서는 Redis/DB 기반 memory로 교체가 필요합니다.
- checkpointer는 기본 비활성화입니다. 장기 graph resume, human-in-the-loop, async job protocol이 필요해질 때 재검토합니다.
