# Agent Checkpointer Decision

## 결론

Epic 1 MVP에서는 LangGraph checkpointer를 적용하지 않는다.

현재 Agent는 Spring의 동기 요청 `POST /internal/api/v1/agent/plan` 안에서 짧은 planning loop를 실행하고, 최종 `AgentPlanResponse`를 즉시 반환하는 구조다. 장기 대화 상태, multi-turn graph resume, human-in-the-loop interrupt가 아직 요구사항에 포함되어 있지 않으므로 checkpointer를 붙이지 않는 편이 운영 복잡도가 낮다.

## 현재 구조

- graph 생성: `compile_graph(dependencies=None, checkpointer=None)`
- 실행 방식: `graph.invoke(initial_state)`
- 상태 저장 위치: 요청 처리 중 메모리 state
- 최종 결과: Spring에 response JSON으로 반환
- 대화/운영 데이터 저장: Spring Boot가 담당

## 적용하지 않는 이유

1. Spring Boot가 SSoT이다.
   - Agent가 Redis/DB에 직접 상태를 쓰면 책임 경계가 흐려진다.
   - 요청/미션/대화 기록 저장은 Spring이 실행한다.

2. Epic 1 loop가 짧고 동기형이다.
   - Runtime Tool 호출은 request 안에서 완료된다.
   - LLM/WebSearch/Spring tool timeout은 fallback으로 처리한다.

3. resume 기준이 아직 runtime tool result 수준이다.
   - graph-level checkpoint보다 requestId/sessionId 기반 tool result 재사용 정책을 먼저 정의하는 것이 맞다.

## 추후 적용 후보

### MemorySaver

개발/로컬 검증용 후보.

- 장점: 설정이 간단하다.
- 단점: 프로세스 재시작 시 상태가 사라진다.
- 사용 시점: graph interrupt/resume 실험 단계

### Redis Checkpointer

운영 후보.

- 장점: 프로세스 재시작과 multi-instance에서 resume 가능
- 단점: Agent가 Redis와 직접 연결하면 현재 책임 경계와 충돌 가능
- 조건: Spring이 Redis access를 위임하거나, Agent Redis 접근이 아키텍처 결정으로 승인되어야 한다.

## 적용 기준

아래 조건이 생기면 checkpointer 적용을 재검토한다.

- graph가 한 HTTP request 안에서 끝나지 않는다.
- human approval 또는 interrupt/resume이 필요하다.
- tool call 결과를 graph 중간 상태로 장기간 보존해야 한다.
- multi-agent 또는 multi-step workflow가 수 초 이상 지속된다.
- Spring과 Agent 사이에 async job protocol이 도입된다.

## Epic 1 결정

- `checkpointer=None` 유지
- Agent는 DB/Redis에 직접 접근하지 않음
- tool result resume은 문서 기준만 정리
- 실제 persistence는 Spring Runtime Tool 또는 Spring 저장 action을 통해 처리
