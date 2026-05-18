# AI Agent Architecture Presentation README

## 1. 한 줄 요약

우리 AI Agent는 환자의 자연어 발화를 바로 실행하지 않고, LangGraph 기반 LLM 루프를 통해 `의도 분류 -> 슬롯 추출 -> 도구 조회 -> 실행 계획 생성 -> 검증 -> 최종 응답`으로 변환하는 planner입니다.

실제 DB 저장, 간호사 호출, WebSocket 이벤트 발행, Control PC 호출, 로봇 제어는 Spring Boot와 Control PC가 담당합니다. Agent는 실행자가 아니라 Spring이 실행할 `actionPlan`과 `payload`를 만드는 계획 생성 계층입니다.

## 2. 참고한 LangGraph 개념

WikiDocs의 LangGraph 가이드북 기준으로 보면 핵심 개념은 다음과 같습니다.

- `State`: 그래프 전체에서 공유되는 상태입니다. 각 노드는 이 상태를 읽고 필요한 필드만 갱신합니다.
- `Node`: 실제 작업 단위입니다. LLM 호출, 도구 실행, payload 생성, 검증 같은 처리를 담당합니다.
- `Edge`: 노드 간 실행 흐름입니다.
- `Conditional Edge`: 현재 상태를 보고 다음 노드를 동적으로 결정합니다.
- `ReAct`: LLM이 한 번에 답하지 않고 `Thought -> Action -> Observation`을 반복한 뒤 최종 답변을 만드는 패턴입니다.
- `Guardrails`: 규칙 기반 검증, LLM 기반 검증, 도구 호출 제한 등을 조합해 Agent가 위험한 동작을 하지 않도록 막는 안전장치입니다.

참고 자료:

- LangGraph 소개: https://wikidocs.net/261577
- StateGraph / Edge / Conditional Edge: https://wikidocs.net/262302
- StateGraph와 ReAct 패턴 매핑: https://wikidocs.net/294465
- Guardrails & Safety: https://wikidocs.net/319079

우리 구현은 위 개념을 그대로 복사한 것이 아니라, 병원 환자 돌봄과 로봇 제어 도메인에 맞게 제한한 controlled ReAct loop입니다.

## 3. 전체 시스템에서 Agent의 위치

```text
Patient Tablet / Frontend
        |
        | utterance, patient/session/tablet metadata
        v
Spring Boot
        |
        | POST /internal/api/v1/agent/plan
        v
AI Agent Server (FastAPI + LangGraph)
        |
        | responseText + actionPlan + payload
        v
Spring Boot Executor
        |
        +--> DB 저장
        +--> Redis/WebSocket 이벤트
        +--> Nurse call 처리
        +--> Control PC gRPC 호출
                    |
                    v
              Robot / Control PC
```

역할 분리는 명확합니다.

| 컴포넌트 | 책임 |
| --- | --- |
| AI Agent | 발화 해석, 의도 분류, context/tool 조회 판단, 응답 문구 생성, `actionPlan`/`payload` 생성 |
| Spring Boot | Agent 응답 실행, DB 저장, Redis 갱신, WebSocket 발행, Control PC 호출 |
| Control PC | 실제 로봇 작업 수행 |
| Memory Worker | 세션 종료 후 장기 기억 추출, embedding, vector store 저장 |

중요한 점은 Agent가 직접 로봇을 움직이지 않는다는 것입니다. 의료/로봇 도메인에서 LLM이 직접 side effect를 일으키면 위험하므로, Agent는 실행 계획만 만들고 Spring이 계약에 따라 실행합니다.

관련 문서:

- `Backend/docs/aiden-docs/15-agent-api-contract.md`
- `Backend/docs/aiden-docs/14-spring-action-contract.md`
- `ai-agent/README.md`

## 4. 우리 Agent는 어떤 종류의 LLM 루프인가

일반적인 ReAct는 다음과 같습니다.

```text
Thought -> Action(tool call) -> Observation(tool result)
        -> Thought -> Action -> Observation
        -> Final Answer
```

우리 구조는 다음처럼 변형했습니다.

```text
State Init
  -> Router
  -> Context / Reference Resolution / Slot Fill
  -> Planning(optional)
  -> Action Selection
  -> Runtime Tool or Payload Build or Final Answer
  -> Reflection
      -> Finalization
      -> or retry previous step
```

즉, `Thought`를 하나의 LLM 호출로 끝내지 않고 다음 노드들로 쪼갰습니다.

| ReAct 개념 | 우리 구현 |
| --- | --- |
| Thought | `router`, `slot_fill`, `planning`, `action_selection`, `reflection` |
| Action | `get_recent_context`, `fetch_object_policy`, `internal_tool_execution` |
| Observation | `tool_results`, `search_results`, `target_object_validation`, `observations` |
| Final Answer | `final_answer`, `finalization` |

이 구조의 핵심은 "LLM이 자유롭게 아무 tool이나 부르는 구조"가 아니라는 점입니다. LLM 또는 deterministic rule이 `nextAction`을 정하더라도, 실제 이동 가능한 노드는 `router.py`의 조건부 라우팅과 `graph.py`의 edge mapping에 의해 제한됩니다.

관련 코드:

- `ai-agent/app/core/graph.py`
- `ai-agent/app/core/router.py`
- `ai-agent/app/core/nodes.py`
- `ai-agent/app/core/state.py`

## 5. LangGraph 구성

그래프는 `ai-agent/app/core/graph.py`의 `compile_graph()`에서 구성합니다.

```python
graph = StateGraph(AgentState)

graph.add_node("state_init", ...)
graph.add_node("router", ...)
graph.add_node("slot_fill", ...)
graph.add_node("get_recent_context", ...)
graph.add_node("reference_resolution", ...)
graph.add_node("planning", ...)
graph.add_node("action_selection", ...)
graph.add_node("fetch_object_policy", ...)
graph.add_node("internal_tool_execution", ...)
graph.add_node("payload_build", ...)
graph.add_node("final_answer", ...)
graph.add_node("reflection", ...)
graph.add_node("finalization", ...)
graph.add_node("fallback", ...)
```

실제 흐름은 다음과 같습니다.

```text
START
  -> state_init
  -> router
  -> get_recent_context
  -> reference_resolution
  -> slot_fill
  -> planning(optional)
  -> action_selection
  -> fetch_object_policy
  -> internal_tool_execution
  -> payload_build
  -> final_answer
  -> reflection
  -> finalization
  -> END
```

단, 모든 요청이 이 경로를 전부 타는 것은 아닙니다. 조건부 엣지로 요청 유형에 따라 건너뛰거나 되돌아갑니다.

예를 들어:

- 스몰톡: `router -> slot_fill -> action_selection -> final_answer -> reflection -> finalization`
- 정보 요청: `router -> slot_fill -> action_selection -> internal_tool_execution -> final_answer -> reflection -> finalization`
- 물품 전달: `router -> slot_fill -> action_selection -> fetch_object_policy -> payload_build -> final_answer -> reflection -> finalization`
- 응급 정지: `router -> slot_fill/action_selection -> payload_build -> final_answer -> reflection -> finalization`

## 6. AgentState 설계

LangGraph에서 `State`는 루프 전체의 공유 메모리입니다. 우리 구현에서는 `AgentState`가 이 역할을 합니다.

위치:

- `ai-agent/app/core/state.py`

주요 필드:

| 필드 | 의미 |
| --- | --- |
| `request_id`, `trace_id`, `session_id`, `patient_id` | 요청 추적 및 세션 식별 |
| `utterance`, `normalized_text` | 원본 발화와 정규화된 발화 |
| `recent_context`, `active_mission`, `active_nurse_call`, `tablet_runtime` | Spring에서 조회한 현재 문맥 |
| `task_type`, `intent`, `intent_confidence` | 의도 분류 결과 |
| `entities` | 슬롯 추출 결과 |
| `required_tools`, `used_tools` | 필요한 runtime tool과 이미 사용한 tool |
| `next_action` | 다음에 이동할 논리 액션 |
| `tool_results` | runtime tool 결과 |
| `search_plan`, `search_results`, `search_validation` | 검색 계획, 검색 결과, 검색 품질 검증 결과 |
| `target_object_validation`, `object_policy` | 물품 정책 검증 결과 |
| `action_plan` | Spring이 실행할 action 목록 |
| `robot_task_payload`, `request_record_payload`, `staff_payload`, `nurse_call_payload`, `system_control_payload` | Spring 실행용 payload |
| `response_text` | 환자에게 반환할 문장 |
| `loop_count`, `continue_loop`, `reflections` | reflection loop 제어 |
| `llm_trace`, `llm_call_count`, `latency` | LLM 호출 관측성 |
| `agent_state`, `final_reason`, `error_code` | 최종 처리 상태 |

이렇게 상태를 명시적으로 설계한 이유는 다음과 같습니다.

- 노드 간 데이터를 명확하게 공유할 수 있습니다.
- LLM 출력이 잘못되어도 validator나 router가 보정할 수 있습니다.
- `loopMeta`로 디버깅 가능한 trace를 만들 수 있습니다.
- 테스트에서 특정 상태 필드를 기준으로 계약 검증이 가능합니다.

## 7. 노드별 역할

### 7.1 state_init

요청을 내부 `AgentState`로 변환합니다.

주요 처리:

- camelCase API 요청을 Python 내부 snake_case state로 정규화
- KST 기준 metadata 보강
- 초기 payload를 비어 있는 구조로 생성
- `agent_state=SUCCESS`, `task_type=FALLBACK`, `intent=UNKNOWN` 등 기본값 설정

이 단계에서 아직 LLM은 호출하지 않습니다.

### 7.2 router

첫 번째 핵심 LLM 판단 노드입니다.

역할:

- 환자 발화를 읽고 `taskType`, `intent`, `problemDefinition`을 생성합니다.
- 필요한 tool을 결정합니다.
- Spring action이 필요한지 판단합니다.
- deterministic route guard 결과를 우선 적용하거나 LLM 결과를 보정합니다.

예시:

| 발화 | taskType | intent |
| --- | --- | --- |
| "휴대폰 가져다줘" | `ROBOT_ACTION` | `DELIVER_OBJECT` |
| "간호사 불러줘" | `NURSE_CALL` | `CALL_NURSE` |
| "선생님한테 허리가 아프다고 전해줘" | `STAFF_MESSAGE` | `SAVE_STAFF_MESSAGE` |
| "오늘 날씨 알려줘" | `INFO_REQUEST` | `INFO_REQUEST` |
| "안녕" | `SMALL_TALK` | `SMALL_TALK` |
| "멈춰" | `SYSTEM_CONTROL` | `EMERGENCY_STOP` |

기술적으로 중요한 점은 router가 단순 분류기가 아니라는 것입니다. 이 노드는 이후 루프에서 어떤 tool과 action이 필요한지까지 결정합니다.

### 7.3 get_recent_context

Spring Runtime Tool을 호출해서 현재 문맥을 조회합니다.

조회 대상:

- 최근 대화
- 현재 active mission
- active nurse call
- tablet runtime 상태

왜 필요한가:

- "그거 가져다줘" 같은 지시어를 이전 문맥으로 해석해야 합니다.
- 이미 진행 중인 로봇 작업이 있는지 확인해야 합니다.
- 간호사 호출이 이미 활성화되어 있는지 확인해야 합니다.

이 tool은 read-only입니다. Spring에서 상태를 조회할 뿐, 실행 side effect를 만들지 않습니다.

### 7.4 reference_resolution

문맥 기반 참조 해소 노드입니다.

예시:

- "그거 가져다줘"에서 "그거"가 이전에 말한 "휴대폰"인지 확인
- "아까 말한 거 취소해줘" 같은 표현에서 대상이 되는 active mission 확인

이 노드는 발화 하나만으로 부족한 정보를 `recent_context`와 결합해 보정합니다.

### 7.5 slot_fill

의도별 상세 정보를 추출합니다.

예시:

| intent | 추출 슬롯 |
| --- | --- |
| `DELIVER_OBJECT` | 대상 물품, 목표 위치, 환자 위치 |
| `SAVE_STAFF_MESSAGE` | 전달 내용, 부위, 긴급도, 대상 역할 |
| `CALL_NURSE` | 호출 사유, 긴급도 |
| `INFO_REQUEST` | 검색 질의, 정보 유형, 시간 범위 |
| `EMERGENCY_STOP` | 제어 명령 |

router가 "무슨 요청인가"를 판단한다면, slot_fill은 "실행하려면 어떤 값이 필요한가"를 채웁니다.

### 7.6 planning

복잡한 요청일 때만 선택적으로 사용하는 계획 노드입니다.

역할:

- 내부 plan list 생성
- 여러 후보 action이 있을 때 고수준 실행 순서 정리
- 이후 `action_selection`이 판단할 수 있도록 후보를 정리

현재 구조에서는 모든 요청에 강제 적용하지 않습니다. 단순 요청은 fast/light path로 줄여 latency를 낮춥니다.

### 7.7 action_selection

다음에 수행할 논리 액션을 결정합니다.

가능한 `NextAction`:

| NextAction | 의미 |
| --- | --- |
| `GET_RECENT_CONTEXT` | Spring context tool 조회 |
| `GET_OBJECT_POLICY` | 물품 정책 조회 |
| `WEB_SEARCH` | 웹 검색 실행 |
| `BUILD_PAYLOAD` | Spring 실행 payload 생성 |
| `GENERATE_ANSWER` | 환자 응답 문구 생성 |
| `REFLECT` | 현재 상태 검토 |
| `FINAL` | 종료 |
| `FALLBACK` | fallback 처리 |

중요한 점:

- deterministic rule로 대부분의 next action을 먼저 정합니다.
- 후보가 여러 개이고 판단이 애매할 때만 LLM action selection을 사용합니다.
- LLM이 고른 action도 허용 후보 안에 없으면 기본 action으로 보정합니다.

즉, LLM이 임의의 노드로 점프할 수 없습니다.

### 7.8 fetch_object_policy

물품 전달 요청일 때 Spring object-policy tool을 호출합니다.

목적:

- 환자가 요청한 물품이 로봇 전달 가능 대상인지 확인
- 위험 물품, 제한 물품, 미등록 물품을 차단

결과 예시:

| 결과 | 처리 |
| --- | --- |
| `ALLOWED` | `payload_build`로 진행 |
| `DANGEROUS` | 정책 차단 |
| `BLOCKED` | 정책 차단 |
| `RESTRICTED` | 정책 차단 |
| `NOT_REGISTERED` | fallback 또는 정책 차단 응답 |
| `LOOKUP_FAILED` | 안전하게 종료 또는 fallback |

의료/병원 환경에서는 "가져다줘"라는 요청을 바로 로봇 명령으로 바꾸면 안 됩니다. 이 노드가 LLM 판단과 실제 로봇 작업 사이의 안전 게이트 역할을 합니다.

### 7.9 internal_tool_execution

Agent 내부 runtime tool 실행 노드입니다.

현재 주요 역할:

- `WEB_SEARCH`
- `SYSTEM_TIME`
- 정보 요청 검색 결과 검증
- 검색 실패 시 retry query 생성

정보 요청 처리 흐름:

```text
사용자 정보 요청
  -> search plan 생성
  -> web search 실행
  -> 검색 결과 품질 검증
  -> 충분하면 final_answer
  -> 부족하면 backup query / retry
  -> 계속 부족하면 fallback
```

이 구조는 RAG/검색 기반 응답에서 흔한 hallucination을 줄이기 위한 장치입니다. 검색 결과가 질문을 충분히 뒷받침하지 못하면 자신 있게 답하지 않고 fallback reason을 남깁니다.

### 7.10 payload_build

Spring이 실행할 payload와 actionPlan을 생성합니다.

예시:

| intent | actionPlan |
| --- | --- |
| `DELIVER_OBJECT` | `SAVE_REQUEST_MISSION -> INVOKE_CONTROL_PC` |
| `RETURN_HOME` | `SAVE_REQUEST_MISSION -> INVOKE_CONTROL_PC` |
| `EMERGENCY_STOP` | `INVOKE_CONTROL_PC` |
| `SAVE_STAFF_MESSAGE` | `SAVE_REQUEST_MISSION -> SAVE_STAFF_MESSAGE` |
| `CALL_NURSE` | `SAVE_REQUEST_MISSION -> TRIGGER_NURSE_CALL` |
| `INFO_REQUEST` | 빈 actionPlan |
| `SMALL_TALK` | 빈 actionPlan |

`payloadRef`를 통해 action과 payload를 연결합니다.

예시:

```json
{
  "actionType": "INVOKE_CONTROL_PC",
  "payloadRef": "robotTaskPayload"
}
```

payloadRef 검증도 수행합니다.

- actionPlan의 `payloadRef`가 실제 payload에 존재해야 합니다.
- 비어 있는 payload를 참조하면 안 됩니다.
- Runtime Tool은 actionPlan에 들어가면 안 됩니다.

관련 코드:

- `ai-agent/app/builders/action_plan_builder.py`
- `ai-agent/app/builders/payload_builder.py`
- `ai-agent/app/validators/action_validator.py`

### 7.11 final_answer

환자에게 보여주거나 들려줄 응답 문구를 생성합니다.

모드:

- action 요청: "요청을 접수했어요" 형태의 응답
- 정보 요청: 검색 결과 기반 답변
- 스몰톡: 자연스러운 짧은 대화 응답
- 정책 차단: 안전한 거절 또는 대체 안내
- fallback: 이해하지 못했거나 수행 불가한 상황 안내

중요한 점은 final answer가 실행 완료를 단정하지 않도록 설계되어 있다는 것입니다. Agent는 실제 실행자가 아니기 때문에 "가져다드렸어요"가 아니라 "가져다드릴게요", "요청을 전달했어요" 같은 계획/접수 표현을 사용해야 합니다.

### 7.12 reflection

LLM 루프의 핵심 검증 노드입니다.

역할:

- 현재 상태로 문제가 해결됐는지 판단
- 필요한 tool 결과가 누락됐는지 확인
- payload/actionPlan이 필요한데 비어 있지 않은지 확인
- 검색 결과가 부족하면 재검색 지시
- loop limit에 도달하면 fallback 또는 finalization

reflection 이후 가능한 경로:

```text
reflection
  -> finalization
  -> get_recent_context
  -> fetch_object_policy
  -> internal_tool_execution
  -> payload_build
  -> final_answer
  -> fallback
```

`MAX_LOOP_COUNT` 기본값은 3입니다. 즉, 무한히 고민하거나 도구를 반복 호출하지 못하도록 제한합니다.

### 7.13 fallback

처리 실패, 낮은 confidence, 정책 차단, tool 실패, loop limit 등에서 안전한 응답을 만듭니다.

fallback도 바로 끝나지 않고 reflection으로 한 번 들어갑니다. 이렇게 하는 이유는 fallback 상태에서도 최종 응답을 확정해도 되는지, 추가 보정이 가능한지 확인하기 위해서입니다.

### 7.14 finalization

최종 응답을 정리합니다.

역할:

- `elapsed_ms` 계산
- `final_reason` 확정
- response schema로 변환 가능한 상태 보장
- `loopMeta`에 trace/latency/tool/debug 정보 포함

## 8. 조건부 엣지 설계

WikiDocs의 조건부 엣지는 "상태에 따라 다른 노드로 라우팅"하는 구조입니다. 우리 구현에서 가장 중요한 조건부 라우팅 함수는 다음입니다.

위치:

- `ai-agent/app/core/router.py`

주요 함수:

| 함수 | 역할 |
| --- | --- |
| `route_after_router` | router 이후 context 조회가 필요한지, slot_fill로 갈지, policy 차단인지 결정 |
| `route_after_reference_resolution` | 참조 해소 후 slot_fill/action_selection/fallback 등으로 이동 |
| `route_after_slot_fill` | slot 추출 이후 planning 또는 action_selection으로 이동 |
| `route_after_action_selection` | `next_action`에 따라 tool/payload/answer/reflection/final로 이동 |
| `route_after_object_policy` | 물품 정책 결과에 따라 payload build 또는 종료 |
| `route_after_reflection` | reflection 결과에 따라 재시도 또는 종료 |

예시:

```python
if next_action == NextAction.WEB_SEARCH.value:
    return "internal_tool_execution"
if next_action == NextAction.BUILD_PAYLOAD.value:
    return "payload_build"
if next_action == NextAction.GENERATE_ANSWER.value:
    return "final_answer"
if next_action == NextAction.FINAL.value:
    return "finalization"
```

이 설계 덕분에 Agent는 상황에 따라 루프를 돌 수 있지만, 사전에 정의된 노드 사이에서만 움직입니다.

## 9. LLM 호출 지점

우리 Agent는 모든 단계에서 LLM을 호출하지 않습니다. 비용과 latency를 줄이기 위해 deterministic rule을 먼저 사용하고 필요한 경우에만 LLM을 호출합니다.

대표 LLM 호출 지점:

| 노드 | LLM 사용 목적 |
| --- | --- |
| `router` | 발화 해석, taskType/intent/problemDefinition 생성 |
| `slot_fill` | intent별 entity 추출 |
| `reference_resolution` | 지시어/생략 표현 해소 |
| `planning` | 복잡 요청의 내부 계획 생성 |
| `action_selection` | 후보 next action 중 선택 |
| `internal_tool_execution` | 검색 결과 품질 평가 |
| `reflection` | 현재 상태 검토 및 재시도 판단 |
| `final_answer` | 응답 문장 생성 또는 polish |

모델도 역할별로 분리되어 있습니다.

| 모델 설정 | 용도 |
| --- | --- |
| `REASONING_MODEL` | router, planning, action selection, reflection |
| `RESPONSE_MODEL` | 환자 응답 문구 생성 |
| `INFO_MODEL` | 정보 요청 답변 polish |
| `REFERENCE_MODEL` | 참조 해소 |

관련 코드:

- `ai-agent/app/config.py`

## 10. Controlled ReAct라고 부를 수 있는 이유

일반 ReAct와 우리 구조의 차이는 다음과 같습니다.

| 항목 | 일반 ReAct | 우리 Agent |
| --- | --- | --- |
| 도구 선택 | LLM이 tool call을 자유롭게 선택 | `required_tools`, `NextAction`, 조건부 엣지로 제한 |
| 실행 | tool이 직접 side effect를 만들 수 있음 | Agent tool은 read-only 중심, 실제 실행은 Spring |
| 루프 종료 | LLM이 final answer를 내면 종료 | reflection과 schema validation 후 finalization |
| 안전성 | prompt/tool schema 의존도가 큼 | deterministic guard, policy tool, action validator, payloadRef 검증 |
| 도메인 계약 | 일반 답변 중심 | Spring action contract에 맞춘 `actionPlan`/`payload` 생성 |
| 관측성 | 구현별 상이 | `llm_trace`, `loop_trace`, `latency`, `used_tools` 기록 |

즉, 우리 구조는 "LLM Agent"라기보다 "LLM을 포함한 결정론적 workflow planner"에 가깝습니다.

## 11. Guardrail 구조

WikiDocs의 Guardrails & Safety 관점에서 보면, 우리는 여러 계층의 guardrail을 적용했습니다.

### 11.1 입력/라우팅 guardrail

위치:

- `ai-agent/app/validators/route_guard.py`
- `ai-agent/app/validators/task_intent_validator.py`

역할:

- 응급정지 키워드 감지
- 간호사 호출 감지
- 의료진 전달 메시지 감지
- 정보 요청 감지
- 스몰톡 감지
- LLM이 taskType/intent를 잘못 묶었을 때 보정

예시:

- "멈춰"는 LLM이 스몰톡으로 분류하면 안 됩니다.
- "허리가 아파요 선생님한테 전해주세요"는 간호사 호출이 아니라 staff message로 보정될 수 있습니다.
- "오늘 서울 날씨"는 로봇 작업이 아니라 정보 요청입니다.

### 11.2 정책 guardrail

위치:

- `fetch_object_policy`
- `ai-agent/app/validators/object_policy_validator.py`
- `ai-agent/app/validators/policy_guard.py`

역할:

- 로봇이 전달 가능한 물품인지 Spring 정책으로 확인
- 위험 물품/제한 물품 차단
- 미등록 물품 fallback

### 11.3 실행 계약 guardrail

위치:

- `ai-agent/app/validators/action_validator.py`

역할:

- Runtime Tool이 `actionPlan`에 섞이지 않도록 차단
- `payloadRef`가 실제 payload와 맞는지 검증
- Spring action contract 위반 방지

### 11.4 출력 guardrail

위치:

- `final_answer`
- `response_builder`
- response text safety tests

역할:

- Agent가 실제 실행 완료를 단정하지 않도록 문구 제한
- 정책 차단/실패 상황에서 안전한 응답 생성
- fallback 문구 생성

## 12. Runtime Tool과 ActionPlan의 차이

이 부분은 발표에서 반드시 구분해야 합니다.

### Runtime Tool

Agent가 판단을 위해 내부적으로 사용하는 도구입니다.

| Runtime Tool | 설명 |
| --- | --- |
| `GET_RECENT_CONTEXT` | Spring에서 최근 문맥/active mission/nurse call/tablet 상태 조회 |
| `GET_OBJECT_POLICY` | Spring에서 물품 허용 정책 조회 |
| `WEB_SEARCH` | 외부 최신 정보 검색 |
| `SYSTEM_TIME` | 현재 시간/날짜 처리 |

Runtime Tool은 `actionPlan`에 들어가면 안 됩니다.

### ActionPlan

Spring이 실제 실행할 작업 목록입니다.

| ActionType | 실행 주체 | 설명 |
| --- | --- | --- |
| `SAVE_REQUEST_MISSION` | Spring | 요청/mission 저장 |
| `INVOKE_CONTROL_PC` | Spring -> Control PC | 로봇 작업 또는 시스템 제어 호출 |
| `SAVE_STAFF_MESSAGE` | Spring | 의료진 전달사항 저장 |
| `TRIGGER_NURSE_CALL` | Spring | 간호사 호출 이벤트 실행 |

이 구분은 LLM이 조회 도구와 실행 명령을 혼동하지 않도록 하는 핵심 안전 설계입니다.

## 13. 요청 유형별 루프 예시

### 13.1 물품 전달: "휴대폰 가져다줘"

```text
state_init
  -> router
      taskType=ROBOT_ACTION
      intent=DELIVER_OBJECT
  -> slot_fill
      targetObject=휴대폰
  -> action_selection
      nextAction=BUILD_PAYLOAD
  -> fetch_object_policy
      validation=ALLOWED
  -> payload_build
      actionPlan=[
        SAVE_REQUEST_MISSION,
        INVOKE_CONTROL_PC
      ]
      payload.robotTaskPayload 생성
      payload.requestRecordPayload 생성
  -> final_answer
      "휴대폰을 가져다드리도록 요청할게요."
  -> reflection
      필요한 payload/actionPlan 있음
      policy 확인됨
      nextAction=FINAL
  -> finalization
```

기술 포인트:

- LLM이 바로 로봇 명령을 만들지 않습니다.
- 물품 정책 조회를 반드시 거칩니다.
- Mission ID는 Agent payload에 넣지 않고 Spring이 `SAVE_REQUEST_MISSION` 결과로 얻습니다.

### 13.2 간호사 호출: "간호사 불러줘"

```text
state_init
  -> router
      taskType=NURSE_CALL
      intent=CALL_NURSE
  -> slot_fill
      reason, urgency 추출
  -> action_selection
      nextAction=BUILD_PAYLOAD
  -> payload_build
      actionPlan=[
        SAVE_REQUEST_MISSION,
        TRIGGER_NURSE_CALL
      ]
      nurseCallPayload 생성
  -> final_answer
      "간호사 호출을 요청할게요."
  -> reflection
  -> finalization
```

기술 포인트:

- 호출 실행은 Spring이 담당합니다.
- Agent는 nurseCallPayload와 actionPlan만 생성합니다.

### 13.3 의료진 전달: "선생님한테 허리가 아프다고 전해줘"

```text
state_init
  -> router / route_guard
      taskType=STAFF_MESSAGE
      intent=SAVE_STAFF_MESSAGE
  -> slot_fill
      message="허리가 아프다"
      targetRole=DOCTOR
      bodyPart=허리
  -> action_selection
  -> payload_build
      actionPlan=[
        SAVE_REQUEST_MISSION,
        SAVE_STAFF_MESSAGE
      ]
      staffPayload 생성
  -> final_answer
  -> reflection
  -> finalization
```

기술 포인트:

- "아프다"가 포함되어도 무조건 간호사 호출로 보내지 않고, "전해줘" 문맥이면 staff message로 라우팅합니다.
- 의료진 전달과 간호사 호출을 분리합니다.

### 13.4 정보 요청: "오늘 서울 날씨 알려줘"

```text
state_init
  -> router
      taskType=INFO_REQUEST
      intent=INFO_REQUEST
      requiredTools=[WEB_SEARCH]
  -> slot_fill
      query="오늘 서울 날씨"
  -> action_selection
      nextAction=WEB_SEARCH
  -> internal_tool_execution
      searchPlan 생성
      Web Search 실행
      검색 결과 검증
      필요 시 retry
  -> final_answer
      검색 결과 기반 응답
  -> reflection
      검색 결과가 충분한지 확인
  -> finalization
```

기술 포인트:

- 최신 정보는 LLM 기억으로 답하지 않고 Web Search를 사용합니다.
- 검색 결과 검증과 retry가 있습니다.
- 정보 요청은 Spring actionPlan이 비어 있습니다.

### 13.5 스몰톡: "안녕"

```text
state_init
  -> router / route_guard
      taskType=SMALL_TALK
      intent=SMALL_TALK
  -> slot_fill
  -> action_selection
      nextAction=GENERATE_ANSWER
  -> final_answer
  -> reflection
  -> finalization
```

기술 포인트:

- 불필요한 runtime tool을 호출하지 않습니다.
- actionPlan과 payload는 비어 있습니다.
- latency를 줄이기 위해 light path로 처리할 수 있습니다.

### 13.6 응급 정지: "멈춰"

```text
state_init
  -> router / route_guard
      taskType=SYSTEM_CONTROL
      intent=EMERGENCY_STOP
  -> action_selection
      nextAction=BUILD_PAYLOAD
  -> payload_build
      actionPlan=[
        INVOKE_CONTROL_PC
      ]
      systemControlPayload 생성
  -> final_answer
  -> reflection
  -> finalization
```

기술 포인트:

- 응급 정지는 새 mission을 만들지 않습니다.
- Agent가 missionId를 내려주지 않습니다.
- Spring이 현재 active mission을 조회해 Control PC에 중단 명령을 보냅니다.

## 14. Memory Worker와 Agent 루프의 관계

`memory-worker`는 실시간 응답 루프에서 분리되어 있습니다.

흐름:

```text
Session 종료
  -> Spring이 session conversation payload 전달
  -> Memory Worker
      -> transcript 생성
      -> 장기 기억 후보 추출
      -> validation
      -> embedding
      -> vector store upsert
      -> metadata 저장
      -> Spring BE에 저장 결과 전달(optional)
```

분리 이유:

- 실시간 환자 응답 latency에 영향을 주지 않기 위해
- LLM memory extraction, embedding, vector upsert 같은 무거운 작업을 비동기로 처리하기 위해
- Agent planner의 책임과 장기 기억 저장 책임을 분리하기 위해

관련 코드:

- `memory-worker/app/api/routes_memory.py`
- `memory-worker/app/services/memory_worker_service.py`
- `memory-worker/app/services/memory_extractor.py`

## 15. 관측성과 디버깅

우리 Agent는 LLM 루프를 추적할 수 있도록 메타 정보를 남깁니다.

주요 필드:

| 필드 | 의미 |
| --- | --- |
| `loopTrace` | 어떤 노드를 거쳤는지 |
| `llmTrace` | LLM 호출별 provider, model, latency, 성공/실패 |
| `latency` | 노드/LLM 단계별 소요 시간 |
| `usedTools` | 사용한 runtime tool |
| `runtimeToolCallCount` | tool 호출 횟수 |
| `searchDebug` | 검색 query, retry, source policy |
| `searchValidation` | 검색 결과 품질 검증 |
| `targetObjectValidation` | 물품 정책 검증 결과 |
| `finalReason` | 최종 종료 사유 |

이 정보는 발표에서 "LLM이 왜 이런 판단을 했는지 추적 가능하게 만들었다"는 포인트로 설명할 수 있습니다.

관련 코드:

- `ai-agent/app/monitoring/loop_logger.py`
- `ai-agent/app/monitoring/spring_http_logging.py`
- `ai-agent/app/services/agent_plan_service.py`

## 16. 테스트 전략

테스트는 단순 API 테스트가 아니라 Agent 계약과 루프 결과를 검증합니다.

대표 테스트:

| 테스트 | 검증 내용 |
| --- | --- |
| `test_agent_graph_contract.py` | fixture 기반 전체 graph 결과 계약 |
| `test_agent_plan_delivery.py` | 물품 전달 actionPlan/payload |
| `test_agent_plan_nurse_call.py` | 간호사 호출 |
| `test_agent_plan_staff.py` | 의료진 전달 |
| `test_agent_plan_emergency_stop.py` | 응급 정지 |
| `test_agent_plan_info.py` | 정보 요청 |
| `test_route_guard.py` | deterministic route guard |
| `test_task_intent_validator.py` | taskType/intent pair 보정 |
| `test_action_plan_payload_ref.py` | actionPlan과 payloadRef 계약 |
| `test_info_request_search_validation.py` | 검색 결과 검증 |
| `test_web_search_client.py` | Tavily/mock search client |
| `test_conversation_memory.py` | process-local session memory |
| `test_runtime_tool_integration_ready.py` | runtime tool 연동 준비 상태 |

발표 포인트:

- LLM 출력 자체를 믿는 것이 아니라, schema/contract/test로 감싼 구조입니다.
- 각 intent별로 Spring이 실행 가능한 actionPlan이 만들어지는지 검증합니다.

## 17. 발표용 핵심 문장

아래 문장은 발표에서 그대로 사용하기 좋습니다.

> 저희 Agent는 일반 챗봇처럼 LLM 응답을 바로 사용자에게 반환하는 구조가 아닙니다. LangGraph의 StateGraph를 사용해서 환자 발화를 상태 기반 워크플로우로 처리하고, 각 노드가 의도 분류, 슬롯 추출, 도구 조회, payload 생성, reflection을 분담합니다.

> WikiDocs에서 설명하는 ReAct 패턴이 Thought, Action, Observation을 반복하는 구조라면, 저희는 이를 병원 로봇 환경에 맞게 제한했습니다. LLM이 직접 실행 도구를 호출하는 대신, `NextAction`과 조건부 엣지로 허용된 경로만 이동하게 했고, 실제 실행은 Spring Boot가 담당하도록 분리했습니다.

> 특히 로봇 작업은 바로 Control PC로 보내지 않습니다. 먼저 object policy tool로 물품 허용 여부를 확인하고, 허용된 경우에만 Spring이 실행할 `SAVE_REQUEST_MISSION -> INVOKE_CONTROL_PC` actionPlan을 생성합니다.

> 정보 요청도 LLM 기억으로 답하지 않고, Web Search와 검색 결과 검증 루프를 거칩니다. 검색 결과가 충분하지 않으면 retry query를 만들거나 fallback으로 전환합니다.

> 최종적으로 reflection 노드가 현재 상태를 검토해서 필요한 도구 결과, payload, actionPlan, 응답 문구가 갖춰졌는지 확인합니다. 부족하면 다시 tool이나 payload 생성 단계로 돌아가고, 충분하면 finalization으로 종료합니다. 이때 loop count를 제한해 무한 루프를 방지합니다.

## 18. 발표용 1분 버전

저희 AI Agent는 LangGraph 기반의 controlled ReAct 구조입니다. 일반 ReAct가 `생각-도구실행-관찰`을 반복한다면, 저희는 이를 병원 로봇 도메인에 맞춰 `의도 분류-router`, `슬롯 추출-slot_fill`, `도구 조회-runtime tool`, `실행 계획 생성-payload_build`, `검증-reflection` 단계로 분리했습니다.

Agent는 로봇 제어나 DB 저장을 직접 하지 않습니다. 환자 발화를 분석해서 Spring이 실행할 `actionPlan`과 `payload`를 생성하고, Spring이 DB 저장, 간호사 호출, Control PC 호출을 담당합니다. 이 분리 덕분에 LLM이 직접 side effect를 만들지 않습니다.

또한 LLM 판단만 믿지 않고 deterministic route guard, object policy 검증, actionPlan-payloadRef 검증, reflection loop를 추가했습니다. 그래서 환자 요청이 들어오면 LLM이 자유롭게 도구를 호출하는 것이 아니라, 상태와 조건부 엣지에 의해 허용된 경로 안에서만 움직입니다.

## 19. 발표용 3분 버전

저희 Agent는 FastAPI 서버 안에서 LangGraph `StateGraph`로 구성되어 있습니다. 요청이 들어오면 먼저 `AgentState`를 만들고, 이 상태 안에 환자 발화, 세션 정보, 의도, 슬롯, 도구 결과, payload, LLM trace, loop count를 누적합니다.

첫 번째 핵심 노드는 `router`입니다. 여기서 발화를 보고 `ROBOT_ACTION`, `NURSE_CALL`, `STAFF_MESSAGE`, `INFO_REQUEST`, `SMALL_TALK`, `SYSTEM_CONTROL` 같은 taskType과 intent를 결정합니다. 다만 LLM만 쓰지 않고, 응급정지나 간호사 호출처럼 중요한 케이스는 deterministic route guard로 보정합니다.

그 다음 `slot_fill`에서 실행에 필요한 세부 정보를 추출합니다. 예를 들어 "휴대폰 가져다줘"면 대상 물품이 휴대폰이라는 슬롯을 만들고, "선생님한테 허리가 아프다고 전해줘"면 전달 내용, 부위, 대상 역할을 추출합니다.

이후 `action_selection`이 다음 액션을 고릅니다. 정보 요청이면 `WEB_SEARCH`, 물품 전달이면 `GET_OBJECT_POLICY` 후 `BUILD_PAYLOAD`, 스몰톡이면 `GENERATE_ANSWER`로 이동합니다. 이 이동은 LangGraph의 conditional edge로 제한되어 있어 LLM이 임의의 경로로 실행을 바꿀 수 없습니다.

물품 전달의 경우 `fetch_object_policy`에서 Spring에 물품 정책을 조회합니다. 허용된 물품이면 `payload_build`에서 Spring actionPlan을 만들고, 위험하거나 제한된 물품이면 정책 차단 응답으로 종료합니다.

마지막으로 `final_answer`가 환자 응답 문구를 만들고, `reflection`이 상태를 다시 검토합니다. 필요한 도구 결과가 없거나 payload가 부족하면 다시 이전 노드로 돌아가고, 충분하면 `finalization`으로 종료합니다. loop count는 기본 3회로 제한해 무한 루프를 막습니다.

이 구조의 핵심은 LLM을 사용하지만 LLM에게 실행 권한을 주지 않는다는 점입니다. Agent는 planner, Spring은 executor, Control PC는 robot actuator로 역할을 분리했습니다.

## 20. 기술적으로 강조할 차별점

### 20.1 LLM orchestration을 코드로 명시

프롬프트 하나로 모든 것을 처리하지 않고, `StateGraph`의 노드와 엣지로 LLM 루프를 명시했습니다. 이 덕분에 각 단계가 테스트 가능하고, 문제가 생긴 노드를 추적할 수 있습니다.

### 20.2 도메인 안전성을 그래프 흐름에 내장

로봇 작업은 object policy를 통과해야 payload가 만들어집니다. 응급정지는 별도 system control payload로 처리합니다. 의료진 전달과 간호사 호출도 분리합니다.

### 20.3 LLM 호출 최소화

모든 요청에서 모든 LLM 노드를 실행하지 않습니다. deterministic rule과 fast/light path를 먼저 사용하고, 애매하거나 복잡한 경우에만 LLM action selection/planning/reflection을 사용합니다.

### 20.4 실행 계약 중심 설계

Agent output은 자유 텍스트가 아니라 Spring 계약에 맞춘 구조입니다.

```json
{
  "agentState": "SUCCESS",
  "taskType": "ROBOT_ACTION",
  "intent": "DELIVER_OBJECT",
  "responseText": "...",
  "actionPlan": [...],
  "payload": {...},
  "loopMeta": {...}
}
```

### 20.5 관측 가능한 LLM loop

`llmTrace`, `loopTrace`, `latency`, `usedTools`, `searchValidation`, `targetObjectValidation`을 통해 어떤 판단을 했고 어디서 시간이 걸렸는지 확인할 수 있습니다.

## 21. 예상 질문과 답변

### Q1. 그냥 LangChain agent를 쓰지 않고 LangGraph를 쓴 이유는?

일반 agent는 LLM의 tool call 자유도가 높습니다. 우리 서비스는 병원/로봇 도메인이라 실행 경로를 명시적으로 제한해야 했습니다. LangGraph는 node와 conditional edge로 흐름을 코드화할 수 있어, 의도 분류, 정책 조회, payload 생성, reflection을 명확히 분리할 수 있었습니다.

### Q2. ReAct와 뭐가 다른가?

ReAct의 기본 아이디어인 `생각-행동-관찰` 반복은 사용했습니다. 다만 LLM이 직접 tool을 자유롭게 호출하지 않고, `NextAction`과 조건부 엣지로 제한했습니다. 또한 실제 실행 action은 Agent tool이 아니라 Spring actionPlan으로 분리했습니다.

### Q3. LLM이 잘못 분류하면 어떻게 하나?

route guard와 task-intent validator가 보정합니다. 예를 들어 응급정지, 간호사 호출, 의료진 전달, 정보 요청, 스몰톡 등은 deterministic keyword/규칙 기반 보정이 있습니다. 그래도 실패하면 fallback 상태로 전환합니다.

### Q4. 로봇이 위험한 물건을 가져오면 어떻게 막나?

물품 전달은 `fetch_object_policy`를 통과해야 합니다. Spring의 object-policy tool이 허용/제한/차단 여부를 반환하고, `ALLOWED`일 때만 payload를 생성합니다.

### Q5. Agent가 직접 DB 저장이나 로봇 호출을 하지 않는 이유는?

LLM 계층에 side effect 권한을 주지 않기 위해서입니다. Agent는 계획만 만들고, Spring이 action contract에 따라 실행, retry, audit log를 담당합니다.

### Q6. Reflection은 왜 필요한가?

LLM/tool/payload 생성 과정에서 누락이 생길 수 있습니다. reflection은 최종 종료 전에 필요한 정보와 실행 계획이 갖춰졌는지 검사하고, 부족하면 적절한 노드로 되돌립니다.

### Q7. 무한 루프 가능성은?

`MAX_LOOP_COUNT`로 제한합니다. 기본값은 3입니다. 제한에 도달하면 fallback 또는 finalization으로 종료합니다.

### Q8. 최신 정보는 어떻게 답하나?

정보 요청은 Web Search runtime tool을 사용합니다. 검색 계획을 만들고, 결과 품질을 검증하며, 부족하면 retry query를 생성합니다. 검색이 실패하거나 근거가 부족하면 fallback합니다.

## 22. 발표 슬라이드 구성 제안

1. 문제 정의
   - 환자 자연어 요청을 로봇/간호/의료진 전달/정보 응답으로 변환해야 함
   - LLM이 직접 실행하면 위험함

2. 전체 아키텍처
   - Tablet -> Spring -> AI Agent -> Spring Executor -> Control PC
   - Agent는 planner, Spring은 executor

3. LangGraph 기반 LLM loop
   - State, Node, Conditional Edge
   - controlled ReAct 구조

4. AgentState
   - 발화, intent, entities, tools, payload, trace가 하나의 state에 누적

5. 노드 흐름
   - router -> slot_fill -> action_selection -> tool/payload/answer -> reflection

6. 요청 유형별 예시
   - 물품 전달
   - 간호사 호출
   - 정보 요청
   - 응급 정지

7. 안전장치
   - deterministic route guard
   - object policy
   - actionPlan/payloadRef 검증
   - reflection loop limit

8. 관측성과 테스트
   - loopTrace, llmTrace, latency
   - intent별 테스트

9. 결론
   - LLM을 사용하지만 실행 권한은 제한
   - 병원/로봇 도메인에 맞춘 안전한 planner 구조

## 23. 핵심 코드 위치

| 설명 | 파일 |
| --- | --- |
| FastAPI app 생성, graph compile | `ai-agent/app/main.py` |
| LangGraph node/edge 구성 | `ai-agent/app/core/graph.py` |
| 공유 state 정의 | `ai-agent/app/core/state.py` |
| 조건부 라우팅 | `ai-agent/app/core/router.py` |
| 노드 구현 전체 | `ai-agent/app/core/nodes.py` |
| task/intent/action enum | `ai-agent/app/schemas/enums.py` |
| API request/response schema | `ai-agent/app/schemas/api.py` |
| actionPlan 생성 | `ai-agent/app/builders/action_plan_builder.py` |
| payload 생성 | `ai-agent/app/builders/payload_builder.py` |
| 응답 생성 | `ai-agent/app/builders/response_builder.py` |
| route guard | `ai-agent/app/validators/route_guard.py` |
| actionPlan/payloadRef 검증 | `ai-agent/app/validators/action_validator.py` |
| Spring context tool client | `ai-agent/app/clients/context_client.py` |
| Spring object policy client | `ai-agent/app/clients/object_policy_client.py` |
| Web Search client | `ai-agent/app/clients/web_search_client.py` |
| loop logging | `ai-agent/app/monitoring/loop_logger.py` |
| Agent plan service | `ai-agent/app/services/agent_plan_service.py` |
| Memory Worker | `memory-worker/app/services/memory_worker_service.py` |

