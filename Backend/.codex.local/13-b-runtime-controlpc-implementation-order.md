# B Runtime / Control PC Implementation Order

최종 업데이트: 2026-05-04

## Purpose

B 담당 Jira 태스크의 권장 구현 순서와 의존성을 정리한다.

이 문서는 전체 백엔드 계획이 아니라, Control PC, Redis Runtime, WebSocket realtime 연동 영역의 작업 순서를 고정하기 위한 기준 문서다.

## Basis

기준 문서:

```text
Backend/.codex.local/12-b-runtime-controlpc-check.md
```

현재 확인된 상태:

- `domain.mission`, `domain.robot`은 이미 존재한다.
- `common.runtime.model`, `common.runtime.store` interface는 이미 존재한다.
- Redis dependency와 dev 설정은 이미 존재한다.
- WebSocket dependency와 STOMP CONNECT JWT interceptor는 이미 존재한다.
- Agent actionPlan Router/Executor 구조는 이미 존재한다.
- `RobotControlActionExecutor`는 `INVOKE_CONTROL_PC` action placeholder로 이미 존재한다.
- `controlpc`, `realtime`, Redis store 구현체, gRPC/protobuf 설정은 아직 없다.

## Implementation Order

```text
1. [신규] [BE - Chore] Control PC Client 기본 구조 및 Fake 구현

2. S14P31A208-275 [BE - Feat] WebSocket 이벤트 DTO/Enum 정의
3. S14P31A208-276 [BE - Feat] WebSocket Publisher 공통 컴포넌트 구현
4. S14P31A208-274 [BE - Feat] WebSocket STOMP 연결 및 Broker 설정 구현

5. [신규] [BE - Feat] Redis Runtime State Store 구현

6. S14P31A208-277 [BE - Feat] 태블릿 채널 발행 유틸 구현
7. S14P31A208-278 [BE - Feat] 미션 채널 발행 유틸 구현
8. S14P31A208-279 [BE - Feat] 의료진 호출 채널 발행 유틸 구현
9. S14P31A208-280 [BE - Feat] 의료진 문의 채널 발행 유틸 구현

10. S14P31A208-263 [BE - Chore] Control PC gRPC Proto 및 Stub 설정
11. S14P31A208-264 [BE - Feat] Control PC Health 연동 구현
12. S14P31A208-265 [BE - Feat] 로봇 작업 SubmitTask 연동 구현
13. S14P31A208-266 [BE - Feat] 기존 INVOKE_CONTROL_PC Action에 ControlPcClient 연결

14. S14P31A208-267 [BE - Feat] 로봇 상태 StreamTaskEvents 수신 처리 구현
15. S14P31A208-268 [BE - Feat] Control PC 이벤트 기반 MissionState Redis 갱신 구현
16. S14P31A208-270 [BE - Feat] Control PC 이벤트 기반 미션 WebSocket 발행 연동

17. S14P31A208-271 [BE - Feat] Control PC EmergencyStop 연동 구현
18. S14P31A208-272 [BE - Feat] RobotActionLog 저장 구현
19. S14P31A208-273 [BE - Feat] 로봇 실패/하드웨어 오류 처리 구현

20. S14P31A208-257 [BE - Feat] 간호사 호출 Runtime/WebSocket 상태 반영 구현
21. S14P31A208-262 [BE - Feat] 의료진 문의 WebSocket 상태 반영 구현
```

## Dependency Flow

```text
Fake Control PC
-> 기존 RobotControlActionExecutor 연결
-> WebSocket Event/Publisher
-> Redis Runtime Store
-> WebSocket 실제 발행
-> gRPC Proto/Stub
-> Health/SubmitTask/Action
-> Stream 수신
-> Redis 갱신
-> WebSocket 발행
-> EmergencyStop
-> Log/Failure 처리
-> 간호사/문의 상태 반영
```

## Why This Order

### 1. Fake Control PC first

실제 gRPC를 붙이기 전에 `ControlPcClient` interface와 fake 구현을 먼저 만든다.

현재 `RobotControlActionExecutor`는 이미 `INVOKE_CONTROL_PC` action을 받지만 실제 호출 없이 실패 결과를 반환한다. 따라서 새 executor를 만들기보다 `ControlPcClient` interface와 fake 구현을 먼저 만들고, 기존 executor가 그 contract를 호출하도록 확장한다.

이렇게 하면 Agent Action 실행, mission 상태 갱신, WebSocket 발행 흐름을 Control PC 없이도 Spring 내부에서 검증할 수 있다.

### 2. WebSocket contract before broker wiring

WebSocket broker 설정보다 event DTO/Enum과 publisher contract를 먼저 정의한다.

이 순서가 맞는 이유:

- 어떤 이벤트를 보낼지 먼저 고정해야 topic과 payload가 흔들리지 않는다.
- Facade/Service가 `SimpMessagingTemplate`에 직접 의존하지 않게 만들 수 있다.
- `LoggingRealtimePublisher` fake로 발행 흐름을 먼저 검증할 수 있다.

### 3. Redis store before real publishing utilities

실제 WebSocket 발행 유틸은 Redis runtime state를 읽거나 갱신한 뒤 호출될 가능성이 높다.

따라서 `common.runtime.store.*` 구현체를 먼저 붙이고, 그 다음 태블릿/미션/호출/문의 채널 발행 유틸을 만든다.

### 4. gRPC after internal contracts

gRPC/protobuf 설정은 외부 Control PC 스펙 변화에 영향을 받는다.

내부 contract를 먼저 고정하면 실제 stub이 들어와도 변경 범위를 `controlpc` package 안으로 제한할 수 있다.

### 5. Stream handling after submit flow

`StreamTaskEvents`는 submit된 작업의 상태를 되돌려 받는 흐름이다.

따라서 `Health`, `SubmitTask`, `INVOKE_CONTROL_PC Action` 이후에 stream 수신, Redis 갱신, WebSocket 발행을 연결한다.

## Package Direction

초기 skeleton 권장 위치:

```text
src/main/java/com/armi/project/controlpc/client/ControlPcClient.java
src/main/java/com/armi/project/controlpc/client/FakeControlPcClient.java
src/main/java/com/armi/project/realtime/event
src/main/java/com/armi/project/realtime/publisher/RealtimePublisher.java
src/main/java/com/armi/project/realtime/publisher/LoggingRealtimePublisher.java
```

Redis 구현 권장 위치:

```text
src/main/java/com/armi/project/common/runtime/redis
```

기존 interface:

```text
src/main/java/com/armi/project/common/runtime/store/MissionRuntimeStateStore.java
src/main/java/com/armi/project/common/runtime/store/TabletRuntimeStateStore.java
src/main/java/com/armi/project/common/runtime/store/NurseCallRuntimeStateStore.java
```

WebSocket 설정 권장 위치:

```text
src/main/java/com/armi/project/realtime/websocket
```

## Implementation Rules

- `domain.mission`, `domain.robot` Entity/Repository는 새로 만들지 않는다.
- runtime contract는 기존 `common.runtime.store.*`를 우선 사용한다.
- 새로운 `RuntimeStateService` 통합 interface는 필요한 이유가 생기기 전까지 만들지 않는다.
- `INVOKE_CONTROL_PC` action executor를 새로 중복 생성하지 않고 기존 `RobotControlActionExecutor`를 확장한다.
- gRPC stub은 Facade/Service에서 직접 사용하지 않고 `ControlPcClient` 뒤에 숨긴다.
- WebSocket topic 문자열은 Facade/Service에 직접 두지 않고 publisher 뒤에 숨긴다.
- Redis key 문자열은 구현체 내부 또는 별도 key factory에 모은다.
- Control PC event 수신 처리는 DB 갱신, Redis 갱신, WebSocket 발행 책임을 분리한다.
- `RobotActionLog` 저장은 Control PC 최종 결과와 오류 처리 단계에서 붙인다.

## First Task Acceptance Criteria

첫 번째 신규 작업인 `[BE - Chore] Control PC Client 기본 구조 및 Fake 구현`의 최소 완료 기준:

- `ControlPcClient` interface가 존재한다.
- `FakeControlPcClient`가 Spring bean으로 등록된다.
- Health check, task submit, emergency stop에 해당하는 최소 method 형태가 잡혀 있다.
- 실제 gRPC dependency 없이도 컴파일된다.
- 이후 gRPC client 구현체가 들어와도 호출부 contract가 크게 바뀌지 않는다.
- 기존 `RobotControlActionExecutor`와 연결할 수 있는 request/response contract가 정해져 있다.

## Notes

이 순서는 완성 구현 순서가 아니라 충돌을 줄이기 위한 연결부 확보 순서다.

A/B 병렬 작업 중에는 아래 원칙을 우선한다.

- 먼저 interface를 고정한다.
- fake 구현으로 내부 흐름을 검증한다.
- 실제 Redis/WebSocket/gRPC는 contract 뒤에 붙인다.
- 기존 domain model과 repository를 중복 생성하지 않는다.
