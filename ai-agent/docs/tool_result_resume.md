# Tool Result Resume Criteria

## 목적

Runtime Tool 호출 실패, timeout, 재시도, 중복 요청 상황에서 어떤 기준으로 tool result를 재사용하거나 fallback할지 정리한다.

Epic 1에서는 실제 resume 저장소를 구현하지 않고, 기준만 정의한다.

## Runtime Tool 목록

- `GET_RECENT_CONTEXT`
- `GET_OBJECT_POLICY`
- `WEB_SEARCH`

Spring Runtime Tool HTTP 경로:

- `POST {SPRING_BASE_URL}/internal/api/v1/agent-tools/context`
- `POST {SPRING_BASE_URL}/internal/api/v1/agent-tools/object-policy`

Runtime Tool은 read-only 조회 도구이며 `actionPlan`에 포함하지 않는다.

## 공통 원칙

1. Runtime Tool 결과는 실행 action이 아니다.
2. Runtime Tool 실패가 Spring Action으로 변환되면 안 된다.
3. 실행형 요청에서 안전성 검증이 실패하면 actionPlan을 만들지 않는다.
4. resume key는 최소한 `requestId`, `sessionId`, `patientId`, tool name, tool input hash를 포함해야 한다.
5. 같은 request 안에서 동일 tool/input을 반복 호출하지 않는 것이 원칙이다.

TODO: 동일 action/query 반복 방지 로직은 graph reflection 단계에 추가한다.

## GET_RECENT_CONTEXT

### 실패 기준

- Spring tool timeout
- HTTP 5xx/4xx
- invalid schema
- network error

### 실패 처리

- degraded 처리
- `recentContext=[]`
- planning 계속 진행
- `loopMeta.usedTools`에는 `GET_RECENT_CONTEXT` 기록

### resume 기준

- 같은 `sessionId`, `patientId`, `contextWindowSize` 요청이면 짧은 TTL 안에서 재사용 가능
- 단, 최신 대화 반영이 중요하므로 TTL은 짧게 둔다.

권장 TTL: 5~15초

## GET_OBJECT_POLICY

### 실패 기준

- Spring tool timeout
- HTTP 5xx/4xx
- invalid schema
- `success=false`
- `matchedObject` 정책 해석 불가

### 실패 처리

- `DELIVER_OBJECT` 요청에서는 fallback
- `actionPlan=[]`
- payload 5개 모두 `null`
- `error.code=OBJECT_POLICY_LOOKUP_FAILED`
- `loopMeta.usedTools`에는 `GET_OBJECT_POLICY` 기록

### resume 기준

- 같은 `patientId`, `candidateObject`, room/bed/device metadata가 같으면 재사용 가능
- object policy는 운영 정책 데이터이므로 정책 버전이 바뀌면 재사용하면 안 된다.
- Spring 응답의 `policyVersion`을 resume metadata에 포함해야 한다.

권장 TTL: 30~300초

### 정책별 처리

- `ALLOWED`: payload build 진행
- `DANGEROUS`: `POLICY_BLOCKED`, `actionPlan=[]`
- `matchedObject=null`: `OBJECT_NOT_REGISTERED`, `actionPlan=[]`
- lookup error: `OBJECT_POLICY_LOOKUP_FAILED`, `actionPlan=[]`

## WEB_SEARCH

### 실패 기준

- search provider timeout
- network error
- invalid result schema

### 실패 처리

- 정보 요청은 fallback 또는 제한된 안내 응답
- 실행형 actionPlan은 생성하지 않음
- `loopMeta.usedTools`에는 `WEB_SEARCH` 기록

### resume 기준

- 같은 query와 locale/time context면 짧은 TTL 안에서 재사용 가능
- 날씨처럼 시간 민감도가 높은 정보는 TTL을 짧게 둔다.

권장 TTL: 30~120초

## Epic 1 DoD 확인 기준

- Runtime Tool 실패가 executor action으로 변환되지 않는다.
- `GET_OBJECT_POLICY`, `GET_RECENT_CONTEXT`, `WEB_SEARCH`가 `actionPlan`에 들어가지 않는다.
- object policy 실패 시 DELIVER_OBJECT는 payload/actionPlan 없이 fallback한다.
- context 실패는 `recentContext=[]`로 degraded 처리한다.
- graph는 `checkpointer=None`으로 동기 실행 가능하다.
