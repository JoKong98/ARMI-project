# Backend Architecture

## Purpose

이 문서는 Backend의 책임 경계와 서비스 흐름을 정리한다.

Codex, Gemini는 비즈니스 로직, 외부 연동, 서비스 흐름을 작성하기 전에 이 문서를 확인한다.

## Read When

- Service flow를 작성하거나 수정할 때
- Agent, Control PC, Frontend와의 책임 경계를 다룰 때
- 요청 생성, 상태 전이, WebSocket 발행, 외부 호출 흐름을 변경할 때
- Controller/Service/Repository 외에 facade, client, handler가 필요한지 판단할 때
- Mission 생성, actionPlan 실행, 후속 action의 missionId 참조 방식을 변경할 때

## Core Principle

프로젝트 한 줄 정의:

> 병상 환자 요청을 Spring Boot 중심의 오케스트레이션 구조로 관리하고, AI 처리와 로봇 제어를 분리하여 안정적으로 운영하는 병상 보조 서비스 백엔드 아키텍처다.

핵심 원칙:

> 판단과 실행은 분리할 수 있어도, 상태 관리와 제어 책임은 하나로 모아야 한다.

Spring Boot는 ARMI Backend의 유일한 제어 주체(Orchestrator)다.

AI Agent는 판단과 응답 생성만 담당하고, 실제 요청 상태 관리, DB 기록, Redis 갱신, WebSocket push, Control PC gRPC 호출은 모두 Spring Boot를 통해 수행한다.

올바른 흐름:

```text
Client -> Spring Boot
Spring Boot -> 상태 저장 / 권한 검증 / 요청 분기
Spring Boot -> AI Agent 내부 API 호출
AI Agent -> 분석 결과 반환
Spring Boot -> 결과 반영 / WebSocket push / gRPC 호출
```

잘못된 구조:

- Client가 AI Agent 또는 Control PC를 직접 호출한다.
- AI Agent가 DB/Redis를 직접 수정한다.
- AI Agent가 Control PC를 직접 호출한다.
- Control PC가 DB/Redis를 직접 수정한다.

Spring Boot를 단일 오케스트레이터로 두는 이유:

- Single Source of Truth: 요청 상태 변경과 기록 책임을 한 곳으로 모은다.
- 예외 처리 일원화: 실패 시 DB 반영, 로그 기록, 알림 전송을 통합 처리한다.
- 보안 일원화: 사용자 권한, 세션, 요청 유효성 검사를 단일 계층에서 수행한다.
- 확장성 확보: AI Agent나 Control PC가 늘어나도 중심 제어 구조를 유지한다.

## System Components

| 구성 요소 | 정의 | 역할 |
| --- | --- | --- |
| Spring Boot | Java 기반 메인 백엔드 서버 | 인증, 인가, 요청 상태 관리, 전체 오케스트레이션 |
| AI Agent 서버 | Python 기반 AI 처리 서버 | 의도 분류, 대화 응답, 정보검색, 로봇 명령 데이터 생성 |
| PostgreSQL | 영속 데이터 저장소 | 요청 이력, 사용자 정보, 로그 등 저장 |
| Redis | 인메모리 저장소 | Refresh Token, 세션성 상태, 휘발성 캐시 관리 |
| Control PC / Robot Control Server | 로컬 gRPC 서버 | 로봇 제어 명령 수신 및 실행 결과 반환 |

AI Agent 서버 내부 구조:

```text
AI Agent 서버
├── AI Agent (의도 분류)
├── 대화 AI (일반 대화 응답 생성)
├── 정보검색 AI (날씨, 뉴스 등 응답 생성)
├── 로봇 명령 생성 모듈
└── 안전 필터링
```

## Deployment Shape

| 영역 | 배포 위치 | 내용 |
| --- | --- | --- |
| 메인 백엔드 서버 | 클라우드(AWS 등) | Spring Boot, PostgreSQL, Redis |
| AI 처리 서버 | 클라우드(AWS 등) 또는 동일 EC2 내부 | AI Agent 서버 |
| 로봇 제어 서버 | 로컬호스트(Ubuntu 24.04) | gRPC 서버, 로봇 제어 실행 |

## Backend Responsibility

Spring Boot가 담당한다.

- 인증 / 인가
- 사용자 권한 검증
- 요청 유효성 및 도메인별 중복 검증 (ActivePolicy 적용)
- 요청 오케스트레이션
- 요청 상태 전이 및 관리
- AI Agent 내부 API 호출
- Agent 응답 검증
- action plan 실행
- DB 저장
- Redis 갱신
- WebSocket 상태 push
- Control PC gRPC client 호출
- 예외 처리 일원화
- 실패 상태 반영
- 로그 저장

Spring Boot는 외부 요청의 유일한 진입점이다.

## Agent Responsibility

AI Agent 서버는 판단 엔진이다.

AI Agent가 담당한다.

- 의도 분류
- 대화 응답 생성
- 정보 검색
- 로봇 명령 데이터 생성
- action plan 생성
- payload 생성
- 안전 필터링
- 위험 요청 차단
- 불확실성 보정

AI Agent는 실제 실행자가 아니다.

AI Agent가 하지 않는다.

- DB 직접 수정
- Redis 직접 조회/수정
- Control PC 직접 호출
- 사용자 권한 검증
- 요청 최종 상태 확정
- WebSocket push

## Control PC Responsibility

Control PC / 로봇 제어 서버는 로봇 작업 실행 엔진이다.

Control PC가 담당한다.

- gRPC 제어 명령 수신
- 로봇 작업 수행
- 로봇 상태 이벤트 반환
- 최종 성공/실패 결과 반환
- 비전/로봇 제어 내부 처리

Control PC가 하지 않는다.

- DB 직접 수정
- Redis 직접 수정
- Client 직접 응답
- AI 의도 분류
- Backend 요청 상태 최종 확정

## Frontend Responsibility

Frontend는 사용자 입력과 상태 표시를 담당한다.

Frontend가 담당한다.

- 환자/의료진 UI 표시
- REST API 요청
- WebSocket 이벤트 구독
- 사용자 입력 전달
- 상태 화면 표시

규칙:

- Frontend가 소비하는 상태값은 Backend 내부 상태를 그대로 노출한 값이 아니다.
- Backend는 DB/Redis/도메인/Agent 내부 상태를 유지하고, FE에는 `ExternalContractMapper`를 거친 외부 공개 계약만 전달한다.

Frontend가 하지 않는다.

- AI Agent 직접 호출
- Control PC 직접 호출
- Backend DB/Redis 직접 접근
- 내부 API 직접 호출

## Mission 생성 책임

Mission은 로봇 작업 전용 개념이 아니다.

Mission은 Agent가 판별한 실행성 요청을 Spring Boot가 추적하기 위한 요청 처리 단위다.

Spring Boot는 Agent가 반환한 `SAVE_REQUEST_MISSION` action을 실행해 Mission을 생성하고, 생성된 `missionId`를 후속 action 실행 context에 저장한다.

`SAVE_REQUEST_MISSION` 실행 결과의 `resultRefId`는 생성된 `missionId`로 사용한다.

후속 action executor는 Agent payload의 `missionId`를 기대하지 않고, `ActionExecutionContext`에 저장된 `SAVE_REQUEST_MISSION` 성공 결과에서 `missionId`를 조회한다.

### Mission을 생성하는 요청

아래 요청은 하위 도메인 기록 또는 제어 실행이 `mission_id`를 필요로 하므로 Mission을 생성한다.

| 요청 유형 | taskType | intent | actionPlan |
| --- | --- | --- | --- |
| 물품 전달 | `ROBOT_ACTION` | `DELIVER_OBJECT` | `SAVE_REQUEST_MISSION` -> `INVOKE_CONTROL_PC` |
| 로봇 복귀 | `ROBOT_ACTION` | `RETURN_HOME` | `SAVE_REQUEST_MISSION` -> `INVOKE_CONTROL_PC` |
| 간호사 호출 | `NURSE_CALL` | `CALL_NURSE` | `SAVE_REQUEST_MISSION` -> `TRIGGER_NURSE_CALL` |
| 의료진 전달 | `STAFF_MESSAGE` | `SAVE_STAFF_MESSAGE` | `SAVE_REQUEST_MISSION` -> `SAVE_STAFF_MESSAGE` |

### Mission을 생성하지 않는 요청

아래 요청은 Spring 실행 action이 없거나 새 Mission이 아니라 현재 active mission을 대상으로 하므로 새 Mission을 만들지 않는다.

| 요청 유형 | taskType | intent | actionPlan |
| --- | --- | --- | --- |
| 정보 요청 | `INFO_REQUEST` | `INFO_REQUEST` | 빈 배열 |
| 일반 대화 | `SMALL_TALK` | `SMALL_TALK` | 빈 배열 |
| Fallback | `FALLBACK` | `UNKNOWN` | 빈 배열 |
| 정책 차단 | `FALLBACK` | `UNKNOWN` | 빈 배열 |
| 긴급 정지 | `SYSTEM_CONTROL` | `EMERGENCY_STOP` | `INVOKE_CONTROL_PC` |

긴급 정지는 새 작업이 아니라 현재 작업 중단 명령이다. Spring Boot는 Redis runtime 또는 DB에서 현재 active missionId를 조회해 Control PC에 `EmergencyStopCommand`를 전송한다.

### 하위 도메인 연결 기준

| 하위 기록 | 연결 기준 | 생성 조건 |
| --- | --- | --- |
| `nurse_calls` | `mission_id` | `TRIGGER_NURSE_CALL` 실행 시 |
| `patient_inquiries` | `mission_id` | `SAVE_STAFF_MESSAGE` 실행 시 |
| `robot_action_logs` | `mission_id` | Control PC 또는 로봇 제어가 실제로 발생한 경우 |

`robot_action_logs`는 모든 Mission에 생성하지 않는다. Control PC 호출 또는 로봇 제어 결과가 실제로 발생한 경우에만 생성한다.

### 단독 실행 금지 action

아래 action은 `mission_id`가 필요한 하위 도메인 기록 또는 제어 요청을 생성하므로 단독 실행하면 안 된다.

| 단독 실행 금지 action | 이유 |
| --- | --- |
| `TRIGGER_NURSE_CALL` | `nurse_calls.mission_id`가 필요함 |
| `SAVE_STAFF_MESSAGE` | `patient_inquiries.mission_id`가 필요함 |
| `INVOKE_CONTROL_PC` | 제어 요청과 로봇 로그가 `missionId` 기준으로 연결됨 |

예외:

- `SYSTEM_CONTROL / EMERGENCY_STOP`은 새 Mission을 만들지 않는다.
- Spring Boot는 현재 active missionId를 조회해 기존 작업을 중단한다.

## Communication Rules

| 구간 | 프로토콜 | 이유 |
| --- | --- | --- |
| Client <-> Spring Boot | REST + WebSocket | 요청 생성/조회는 REST, 실시간 상태 알림은 WebSocket |
| Spring Boot <-> AI Agent | 내부 HTTP API | 의도 분류, 대화 응답, 로봇 명령 데이터 생성 요청 |
| Spring Boot <-> Control PC | gRPC(Protobuf) | 제어 명령 및 결과 응답 처리 |
| Spring Boot <-> PostgreSQL | SQL | 영속 데이터 저장 |
| Spring Boot <-> Redis | TCP 기반 캐시 접근 | 세션, 캐시, 휘발성 상태 관리 |

### Internal HTTP API for AI Agent

Spring Boot와 AI Agent 사이 통신은 내부 HTTP API 호출 방식으로 처리한다.

선택 이유:

- Spring Boot가 요청 상태와 흐름을 직접 제어한다.
- AI Agent는 판단 결과만 반환하면 된다.
- MVP 기준으로 메시지 브로커를 추가하면 구조가 불필요하게 복잡해진다.
- 같은 EC2 또는 내부 네트워크에서는 HTTP API만으로 충분하다.
- 장애 발생 시 Spring Boot가 timeout, 실패 상태 업데이트, WebSocket 알림을 직접 처리할 수 있다.

MVP 단계에서는 별도 메시지 브로커를 두지 않는다.

향후 병원 수 증가, AI Worker 수평 확장, 요청량 급증이 발생하면 메시지 브로커 도입을 다시 검토한다.

### gRPC for Control PC

AI 처리와 달리 로봇 제어는 명령과 응답 구조가 분명하므로 gRPC를 사용한다.

gRPC 유지 이유:

- Protobuf 기반 타입 안전성
- Deadline 기반 timeout 관리
- 로봇 제어 명령/응답 구조에 적합
- 명령 즉시성 확보에 유리

## Main Flows

### AI 분류가 필요한 일반 요청

```text
1. Client -> Spring Boot: 요청 생성
2. Spring Boot: 인증/권한 검증 및 활성 세션 조회
3. Spring Boot: 세션 기반 대화 중복 검증 (hasActiveConversationRequest)
4. Spring Boot: 요청 DB 저장(RECEIVED)
5. Spring Boot: USER ChatMessage 저장 및 실시간 알림 발행
6. Spring Boot -> AI Agent: AI 처리 요청
7. AI Agent: 의도 분류 / 응답 생성 / actionPlan / payload 생성
8. AI Agent -> Spring Boot: 처리 결과 반환
9. Spring Boot: AI 응답 저장(respondToMessage) 및 실시간 알림 발행
10. Spring Boot: Agent 응답 검증 및 actionPlan 실행
11. Spring Boot: SAVE_REQUEST_MISSION이 있으면 Mission 생성 후 resultRefId를 missionId로 context에 저장
12. Spring Boot: 후속 action executor가 context의 missionId를 참조해 실행
13. Spring Boot: 액션 결과에 따라 요청 상태 전이 (COMPLETED, ACTION_PLANNED 등)
14. Spring Boot: 액션 결과들을 취합하여 Tablet 런타임 상태 최종 갱신
15. Spring Boot: 필요 시 WebSocket 상태 push (Mission 생성 등)
```

### 로봇 작업이 필요한 요청

```text
1. Spring Boot: Agent 처리 결과(ROBOT_ACTION) 수신
2. Spring Boot: Agent actionPlan 검증
3. Spring Boot: SAVE_REQUEST_MISSION 실행
4. Spring Boot: 생성된 missionId를 ActionExecutionContext에 저장
5. Spring Boot: 활성 전달 미션 중복 여부 검증 (hasActiveDeliveryMission)
6. Spring Boot: 로봇 런타임 가용 상태 검증 (RobotAvailabilityPolicy 적용)
7. Spring Boot: context의 missionId로 Control PC command 생성
8. Spring Boot -> gRPC -> Control PC: 명령 전송
9. Control PC: 작업 수행 및 상태 이벤트 반환
10. Spring Boot: DB/Redis 상태 업데이트 및 robot_action_logs 저장
11. Spring Boot: 필요 시 WebSocket push
```

로봇 작업 actionPlan 기준:

```text
DELIVER_OBJECT
-> SAVE_REQUEST_MISSION
-> INVOKE_CONTROL_PC

RETURN_HOME
-> SAVE_REQUEST_MISSION
-> INVOKE_CONTROL_PC
```

`RETURN_HOME`도 새 실행 추적 단위가 필요하므로 Mission을 생성한다. 단, 정상 미션 내부에서 발생하는 `EXECUTING -> RETURNING_HOME` 전이는 외부 신규 `RETURN_HOME` 요청과 구분한다.

### 간호사 호출 요청

```text
1. Spring Boot: 요청 접수 (태블릿 버튼 또는 음성 요청)
2. 대화 기반 요청이면 Agent Plan을 통해 NURSE_CALL / CALL_NURSE로 분류
3. Spring Boot: SAVE_REQUEST_MISSION 실행
4. Spring Boot: 생성된 missionId를 ActionExecutionContext에 저장
5. Spring Boot: 활성 긴급 간호사 호출 중복 여부 검증 (hasActiveEmergencyNurseCall)
6. Spring Boot: context의 missionId로 nurse_calls 생성
7. Spring Boot: Redis nurse_call_state 갱신
8. Spring Boot: 의료진 화면과 태블릿에 WebSocket push
```

대화 기반 간호사 호출 actionPlan 기준:

```text
NURSE_CALL / CALL_NURSE
-> SAVE_REQUEST_MISSION
-> TRIGGER_NURSE_CALL
```

`TRIGGER_NURSE_CALL`은 단독 실행하지 않는다. `nurse_calls.mission_id`는 앞선 `SAVE_REQUEST_MISSION` 실행 결과의 `resultRefId`를 사용한다.

직접 버튼 호출은 별도 API 흐름이지만 최종 저장 대상은 동일하게 `nurse_calls`다.

### 의료진 전달 요청

```text
1. Spring Boot: 환자 요청 접수
2. Agent: STAFF_MESSAGE / SAVE_STAFF_MESSAGE로 분류
3. Spring Boot: SAVE_REQUEST_MISSION 실행
4. Spring Boot: 생성된 missionId를 ActionExecutionContext에 저장
5. Spring Boot: context의 missionId로 patient_inquiries 생성
6. Spring Boot: 필요 시 문의 runtime 상태 갱신
7. Spring Boot: 태블릿과 의료진 문의 채널에 WebSocket push
```

의료진 전달 actionPlan 기준:

```text
STAFF_MESSAGE / SAVE_STAFF_MESSAGE
-> SAVE_REQUEST_MISSION
-> SAVE_STAFF_MESSAGE
```

`SAVE_STAFF_MESSAGE`는 단독 실행하지 않는다. `patient_inquiries.mission_id`는 앞선 `SAVE_REQUEST_MISSION` 실행 결과의 `resultRefId`를 사용한다.

### 긴급 요청

```text
1. Spring Boot: 긴급 요청 수신
2. Spring Boot: 최우선 순위로 상태 확인
3. 필요 시 최소한의 AI 분류만 수행
4. Spring Boot: 새 Mission을 만들지 않고 현재 active missionId 조회
5. 로봇 동작 중이면 Spring Boot -> gRPC: EmergencyStop 호출
6. Spring Boot: 기존 active Mission을 CANCELED 처리
7. Spring Boot: failReason은 EMERGENCY_STOP_REQUESTED로 저장
8. Spring Boot: robot runtime 상태를 STOPPED로 갱신
9. Spring Boot: robot_action_logs에 EMERGENCY_STOP 결과 저장
10. Spring Boot: 간호사 알림 / 관리자 로그 / 상태 push 수행
```

긴급 정지 actionPlan 기준:

```text
SYSTEM_CONTROL / EMERGENCY_STOP
-> INVOKE_CONTROL_PC
```

`EMERGENCY_STOP`은 새 Mission을 생성하지 않는다. 현재 active mission을 대상으로 하는 중단 명령이다.

### 미션 취소 요청

```text
1. Client -> Spring Boot: 미션 취소 요청
2. Spring Boot: 인증/권한 검증
3. Spring Boot: mission 상태 조회 및 취소 가능 상태 검증
4. Spring Boot: mission 상태를 CANCELED로 전이
5. Spring Boot: 필요 시 Redis mission/tablet runtime 상태 정리
6. Spring Boot: RealtimePublisher로 미션 취소 이벤트 발행
7. WebSocketRealtimePublisher: 도메인 이벤트를 WebSocket payload로 변환
8. MissionWebSocketPublisher / TabletWebSocketPublisher: MISSION_CANCELED 발행
```

주의:

- 미션 취소는 DB Mission 상태가 `CANCELED`로 전이되었음을 알리는 상태 이벤트다.
- Emergency Stop으로 active mission이 `CANCELED` 처리될 수 있어도 `MISSION_CANCELED`와 `SAFETY_STOP`은 별도 이벤트 의미를 유지한다.

## Security Rules

기본 원칙:

- 외부 요청은 반드시 Spring Boot를 먼저 거친다.
- Spring Boot가 JWT, 세션, 권한을 검증한다.
- 검증된 요청만 AI Agent 또는 Control PC로 전달한다.
- AI Agent 서버는 외부에 직접 노출하지 않는다.
- Control PC는 내부 gRPC 채널로만 접근한다.
- 직접 우회 호출이 불가능하도록 내부 네트워크 또는 내부 인증으로 보호한다.

장기 세션 유지:

- Access Token은 짧게 발급한다.
- Refresh Token은 Redis에 저장한다.
- 재발급은 Spring Boot가 담당한다.
- 강제 만료는 Redis token 삭제로 처리한다.

## Redis Usage Rules

Redis는 세션과 휘발성 상태 중심으로 최소 도입한다.

MVP Redis 용도:

- Refresh Token 저장
- 병실/기기 매핑 캐싱
- 휘발성 요청 상태 캐싱
- 최근 로봇 상태 캐시
- 태블릿 런타임 상태 캐시
- Mission 진행 상태 캐시
- 간호사 호출 런타임 상태 캐시

Redis 제외 용도:

- 메시지 큐 대체
- 영속 로그 저장
- 사용자 원문 장기 저장

세부 Redis key와 TTL은 `docs/aiden-docs/05-db-redis-design.md`를 따른다.

## Resilience Rules

### AI Agent timeout / failure

상황:

- AI Agent 서버 장애
- 모델 처리 지연
- 응답 timeout

대응:

- Spring Boot가 AI Agent 호출 timeout을 설정한다.
- 응답 지연 또는 실패 시 request/mission 상태를 실패 또는 fallback 상태로 반영한다.
- 환자 태블릿으로 WebSocket 실패 알림을 push하여 무한 로딩을 방지한다.
- 실패 로그를 DB에 저장한다.

주의:

- 상태값은 `docs/aiden-docs/06-data-enum.md` 기준을 사용한다.
- 문서에 없는 `AI_FAILED`, `ROBOT_DISPATCHED` 같은 상태값을 임의로 추가하지 않는다.

### gRPC idempotency

상황:

- 네트워크 불안정으로 Spring Boot가 Control PC 완료 응답을 받지 못하고 retry할 수 있다.
- 같은 물리 동작이 중복 수행될 위험이 있다.

대응:

- 모든 gRPC 제어 명령에는 고유한 `mission_id` 또는 `control_request_id`를 포함한다.
- `DELIVER_OBJECT`, `RETURN_HOME`은 `SAVE_REQUEST_MISSION.resultRefId`를 missionId로 사용한다.
- `EMERGENCY_STOP`은 현재 active missionId를 조회해 사용한다.
- Control PC는 이미 처리 중이거나 완료된 요청을 중복 실행하지 않고 현재 상태만 반환해야 한다.
- Spring Boot는 retry 전에 현재 mission 상태와 control request mapping을 확인한다.

### Race condition defense

상황:

- AI가 의도를 분석하는 도중 환자가 요청 취소를 누를 수 있다.
- Agent 결과가 반환된 시점의 상태가 더 이상 유효하지 않을 수 있다.

대응:

- Spring Boot는 Agent 결과 처리 시 현재 DB mission/request 상태가 여전히 유효한지 재확인한다.
- gRPC 호출 직전 mission이 `CANCELED` 또는 terminal state가 아닌지 double-check한다.
- terminal state 이후에는 후속 action plan을 실행하지 않는다.
- `SAVE_REQUEST_MISSION` 성공 후 후속 action 실행 전에도 action execution context의 missionId와 현재 DB 상태를 검증한다.

## Contract-first Integration

업무 분배나 담당자는 바뀔 수 있으므로 이 문서는 사람 기준의 ownership을 기록하지 않는다.

대신 Backend 내부 경계는 contract-first로 고정한다. 외부 연동이나 런타임 상태가 필요한 비즈니스 로직은 Redis, WebSocket, gRPC 구현체를 직접 호출하지 않고 interface를 통해 접근한다.

현재 코드에 존재하는 주요 runtime / realtime / external integration contract:

```java
public interface TabletRuntimeStateStore {
    Optional<TabletRuntimeState> findByTabletId(String tabletId);
    void save(TabletRuntimeState state);
    void update(String tabletId, UpdateTabletRuntimeStateCommand command);
}
```

```java
public interface MissionRuntimeStateStore {
    Optional<MissionRuntimeState> findByMissionId(Long missionId);
    void save(MissionRuntimeState state);
    void update(Long missionId, UpdateMissionRuntimeStateCommand command);
}
```

```java
public interface NurseCallRuntimeStateStore {
    Optional<NurseCallRuntimeState> findByNurseCallId(Long nurseCallId);
    void save(NurseCallRuntimeState state);
    void update(Long nurseCallId, UpdateNurseCallRuntimeStateCommand command);
}
```

```java
public interface RealtimePublisher {
    void publishToTablet(String tabletId, TabletEvent event);
    void publishToMission(Long missionId, MissionEvent event);
    void publishNurseCallEvent(NurseCallEvent event);
    void publishInquiryEvent(InquiryEvent event);
}
```

```java
public interface ControlPcClient {
    ControlHealthResult health(String robotId);
    ControlSubmitResult submitTask(ControlTaskCommand command);
    ControlSubmitResult emergencyStop(EmergencyStopCommand command);
}
```

현재 `RealtimePublisher` 구현체:

```text
realtime.publisher.WebSocketRealtimePublisher
```

`WebSocketRealtimePublisher`는 도메인 이벤트를 WebSocket event type/payload DTO로 변환하고, 실제 발행은 기존 `common.websocket.publisher.*`에 위임한다.

```text
MissionCancelFacade
-> RealtimePublisher
-> WebSocketRealtimePublisher
-> MissionWebSocketPublisher / TabletWebSocketPublisher
-> WebSocketEventPublisher
```

참고:

- 현재 `AgentPlanClient`와 `AgentHealthClient`는 interface가 아니라 `agent.client` 패키지의 concrete client class다.
- 새 Agent router/executor를 만들 때 기존 `AgentPlanClient` 호출 방식을 먼저 확인한다.
- `ControlPcClient`는 실제 gRPC stub이 아니라 Control PC 호출 contract다.
- local/dev/test에서는 `FakeControlPcClient`가 주입된다.

현재 구현된 adapter / fake:

- `RedisTabletRuntimeStateStore`
- `RedisMissionRuntimeStateStore`
- `RedisNurseCallRuntimeStateStore`
- `RedisRobotRuntimeStateStore`
- `WebSocketRealtimePublisher`
- `FakeControlPcClient`

주의:

- `LoggingRealtimePublisher`는 현재 기준 권장 구현체가 아니다.
- 실시간 발행은 `RealtimePublisher` contract와 `WebSocketRealtimePublisher` adapter를 통해 연결한다.

## Adapter Boundary Rules

### Redis runtime state

- Controller/Service에서 `RedisTemplate`을 직접 주입하지 않는다.
- 런타임 상태 조회/갱신은 `common.runtime.store`의 store interface를 통해 수행한다.
- Redis key 이름은 Redis 구현체 내부에 숨긴다.

### WebSocket publishing

- 비즈니스 로직은 WebSocket topic 문자열을 직접 알 필요가 없다.
- Controller/Service/Facade는 `RealtimePublisher` contract를 통해 실시간 이벤트를 발행한다.
- `RealtimePublisher`의 WebSocket 구현체는 `realtime.publisher.WebSocketRealtimePublisher`다.
- `WebSocketRealtimePublisher`는 `SimpMessagingTemplate`을 직접 사용하지 않는다.
- `WebSocketRealtimePublisher`는 도메인 이벤트를 WebSocket payload로 변환한 뒤 기존 전용 publisher에 위임한다.
- 실제 STOMP 발행은 `common.websocket.publisher.WebSocketEventPublisher`가 담당한다.
- tablet 채널 발행은 `TabletWebSocketPublisher`를 사용한다.
- mission 채널 발행은 `MissionWebSocketPublisher`를 사용한다.
- staff nurse-call 채널 발행은 `NurseCallWebSocketPublisher` 또는 staff topic 발행 메서드를 사용한다.
- staff inquiry 채널 발행은 inquiry event publisher 또는 staff topic 발행 메서드를 사용한다.
- topic 문자열 생성은 `common.websocket.destination.WebSocketDestinations` 기준을 따른다.

미션 취소 이벤트 발행 흐름:

```text
MissionCancelFacade
-> RealtimePublisher
-> WebSocketRealtimePublisher
-> MissionWebSocketPublisher / TabletWebSocketPublisher
-> WebSocketEventPublisher
```

주의:

- `MISSION_CANCELED`는 DB Mission 상태가 `CANCELED`로 전이되었음을 알리는 상태 이벤트다.
- `SAFETY_STOP`은 Control PC/Robot 안전정지 상황 이벤트다.
- Emergency Stop으로 active mission이 `CANCELED` 처리될 수 있어도 두 이벤트 의미는 합치지 않는다.

### Control PC calls

- ActionPlan Router 또는 Executor는 gRPC stub을 직접 사용하지 않는다.
- Control PC 연동은 `ControlPcClient`를 통해 수행한다.
- `INVOKE_CONTROL_PC` action은 `robotTaskPayload`와 `systemControlPayload`를 모두 처리할 수 있어야 한다.
- EmergencyStop은 별도 Agent action이 아니라 `INVOKE_CONTROL_PC` action과 `systemControlPayload`로 처리한다.
- 모든 Control PC 명령에는 missionId가 필요하다.
- `DELIVER_OBJECT`, `RETURN_HOME`은 새 Mission을 만들고 `SAVE_REQUEST_MISSION` 성공 결과의 missionId로 Control PC를 호출한다.
- `EMERGENCY_STOP`은 새 Mission을 만들지 않고 Redis runtime 또는 DB에서 현재 active missionId를 조회해 Control PC를 호출한다.
- `SubmitTask success=true`는 명령 접수 성공만 의미하며, 작업 완료 여부는 Control PC event stream으로 판단한다.
- 다음 미션 허용 여부는 개별 MissionStatus가 아니라 Redis `robot_status:{robot_id}.robot_status == IDLE` 기준으로 판단한다.

### RobotActionLog

- RobotActionLog Entity/Repository는 domain DB 구조 기준을 따른다.
- Control PC 최종 결과와 stream event 기반 저장은 별도 service를 통해 수행한다.
- gRPC 수신 코드가 Repository를 산발적으로 직접 호출하지 않도록 한다.
- `robot_action_logs`는 모든 Mission에 생성하지 않는다.
- Control PC 호출 또는 로봇 제어 결과가 실제로 발생한 경우에만 생성한다.

## Do Not

- Client가 Agent 또는 Control PC를 직접 호출하는 구조를 만들지 않는다.
- Agent 또는 Control PC가 Backend DB/Redis를 직접 수정하는 구조를 만들지 않는다.
- 외부 연동 응답을 검증 없이 실행하지 않는다.
- 메시지 브로커를 MVP 기본 구조에 임의 도입하지 않는다.
- Redis를 메시지 큐나 영구 저장소로 사용하지 않는다.
- Agent 판단 결과만으로 DB 최종 상태를 확정하지 않는다.
- gRPC 호출 전 상태 유효성 재확인을 생략하지 않는다.
- Controller/Service에서 `RedisTemplate`, `SimpMessagingTemplate`, gRPC stub을 직접 사용하지 않는다.
- 변동 가능한 개인별 담당 업무나 Jira owner 정보를 Codex, Gemini 규칙 문서에 고정하지 않는다.
- `WebSocketRealtimePublisher`에서 `SimpMessagingTemplate`을 직접 사용하지 않는다.
- `MISSION_CANCELED`와 `SAFETY_STOP`을 같은 이벤트로 처리하지 않는다.
- Mission을 로봇 작업 전용 개념으로 설명하지 않는다.
- `TRIGGER_NURSE_CALL`을 `SAVE_REQUEST_MISSION` 없이 단독 실행하지 않는다.
- `SAVE_STAFF_MESSAGE`를 `SAVE_REQUEST_MISSION` 없이 단독 실행하지 않는다.
- `ROBOT_ACTION / RETURN_HOME`을 `SAVE_REQUEST_MISSION` 없이 `INVOKE_CONTROL_PC` 단독으로 실행하지 않는다.
- 후속 action executor가 Agent payload의 `missionId`를 필수로 기대하게 만들지 않는다.

## Monitoring / Observability

Actuator / Prometheus 기준:

- `micrometer-registry-prometheus`를 사용해 Spring Actuator Prometheus metric을 노출한다.
- `/actuator/prometheus`는 Docker 내부 network에서 `backend:8080`으로 scrape하는 용도다.
- Nginx 외부 actuator routing은 `/actuator/health`만 허용한다.
- Backend host port를 외부에 publish하면 `/actuator/prometheus`도 인증 없이 노출될 수 있으므로 금지한다.

Agent metric 기록 위치:

- `AgentPlanClient.call`
- `AgentHealthClient.checkAgentHealth`

Control PC / Robot metric 기록 위치:

- `GrpcControlBridgeService.openControlChannel`
- `ControlPcTaskEventProcessor.process`

Control PC monitoring 기준:

- 현재 MVP는 `OpenControlChannel` bidirectional stream의 `ControlTaskEvent` 수신을 기준으로 한다.
- 현재 proto/code 기준으로 `StreamTaskEvents`는 monitoring 기준이 아니다.
- `armi_controlpc_last_seen_timestamp`는 마지막 `ControlTaskEvent` 수신 시각 또는 stream 연결 갱신 시각이다.
- FE-Spring WebSocket liveness uses STOMP heartbeat on `/ws` with 10000 ms outgoing/incoming intervals.
- WebSocket session registry and connection metrics remain follow-up scope.

Logging / masking 기준:

- Agent full request/response audit log는 `AgentAuditLogger`만 사용한다.
- full payload logging 전에는 `SensitiveLogMasker`로 secret-like 값을 마스킹한다.
- metric label에는 `patientId`, `sessionId`, `requestId`, `missionId`처럼 cardinality가 높은 값을 넣지 않는다.
