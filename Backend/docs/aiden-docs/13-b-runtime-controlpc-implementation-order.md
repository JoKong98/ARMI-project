# B Runtime / Control PC Implementation Order

최종 업데이트: 2026-05-06

## Purpose

B 담당 Jira 태스크의 권장 구현 순서와 의존성을 정리한다.

이 문서는 전체 백엔드 계획이 아니라, Control PC, Redis Runtime, WebSocket realtime 연동 영역의 작업 순서를 고정하기 위한 기준 문서다.

## Basis

기준 문서:

```text
Backend/docs/aiden-docs/12-b-runtime-controlpc-check.md
```

현재 확인된 상태:

- `domain.mission`, `domain.robot`은 이미 존재한다.
- `common.runtime.model`, `common.runtime.store` interface는 이미 존재한다.
- Redis dependency와 dev 설정은 이미 존재한다.
- WebSocket dependency와 STOMP CONNECT JWT interceptor는 이미 존재한다.
- Agent actionPlan Router/Executor 구조는 이미 존재한다.
- `RobotControlActionExecutor`는 `INVOKE_CONTROL_PC` action을 받아 `RobotControlDispatchService`를 통해 `ControlPcClient`를 호출한다.
- `controlpc.client.ControlPcClient`, `FakeControlPcClient`, Control PC command/result DTO는 이미 존재한다.
- `realtime` package와 `RealtimePublisher` interface는 존재하지만 구현체는 없다.
- gRPC/protobuf 설정은 아직 없다.
- `common.runtime.redis` Redis store 구현체는 추가되었다.
- `common.websocket.publisher.*` 기반 WebSocket 발행 유틸은 구현되었다.
- staff nurse-call/inquiry 전용 publisher 클래스는 없지만 `WebSocketEventPublisher`가 staff topic 발행 메서드를 제공한다.

## Implementation Order

```text
1. [완료] [BE - Chore] Control PC Client 기본 구조 및 Fake 구현

2. [완료] [BE - Feat] RobotControlActionExecutor ControlPcClient 연동
3. [완료] [BE - Feat] Redis Robot Runtime Status 기준 정의 및 active mission 조회 구현

4. [완료] S14P31A208-275 [BE - Feat] WebSocket 이벤트 DTO/Enum 정의
5. [완료] S14P31A208-276 [BE - Feat] WebSocket Publisher 공통 컴포넌트 구현
6. [완료] S14P31A208-274 [BE - Feat] WebSocket STOMP 연결 및 Broker 설정 구현

7. [완료] [BE - Feat] Redis Runtime State Store 구현

8. [완료] S14P31A208-277 [BE - Feat] 태블릿 채널 발행 유틸 구현
9. [완료] S14P31A208-278 [BE - Feat] 미션 채널 발행 유틸 구현
10. [부분] S14P31A208-279 [BE - Feat] 의료진 호출 채널 발행 유틸 구현
11. [부분] S14P31A208-280 [BE - Feat] 의료진 문의 채널 발행 유틸 구현

12. S14P31A208-263 [BE - Chore] Control PC gRPC Proto 및 Stub 설정
13. S14P31A208-264 [BE - Feat] Control PC Health 연동 구현
14. [Fake 기반 완료 / real gRPC 예정] S14P31A208-265 [BE - Feat] 로봇 작업 SubmitTask 연동 구현

15. S14P31A208-267 [BE - Feat] 로봇 상태 StreamTaskEvents 수신 처리 구현
16. S14P31A208-268 [BE - Feat] Control PC 이벤트 기반 MissionState Redis 갱신 구현
17. S14P31A208-270 [BE - Feat] Control PC 이벤트 기반 미션 WebSocket 발행 연동

18. [Fake 기반 완료 / real gRPC 예정] S14P31A208-271 [BE - Feat] Control PC EmergencyStop 연동 구현
19. [부분] S14P31A208-272 [BE - Feat] RobotActionLog 저장 구현
20. S14P31A208-273 [BE - Feat] 로봇 실패/하드웨어 오류 처리 구현

21. S14P31A208-257 [BE - Feat] 간호사 호출 Runtime/WebSocket 상태 반영 구현
22. S14P31A208-262 [BE - Feat] 의료진 문의 WebSocket 상태 반영 구현
```

의료진 호출/문의 채널은 staff 전용 publisher 클래스가 구현된 상태가 아니다. 현재는 `WebSocketEventPublisher`의
`publishToStaffNurseCalls(...)`, `publishToStaffInquiries(...)`로 destination 발행이 가능하다. 도메인 흐름 연결과
전용 publisher 추가 여부는 후속 작업에서 결정한다.

## Current Scope Split

| 구분 | 현재 가능한 범위 | real gRPC 전 추가 필요 |
| --- | --- | --- |
| SubmitTask | FakeControlPcClient 기반 `PICK_AND_DELIVER`, `RETURN_HOME` 호출 가능 | proto/stub, real gRPC client, Health 선검증 |
| EmergencyStop | FakeControlPcClient 기반 별도 `emergencyStop(...)` 호출 가능. active mission 조회와 Mission `CANCELED` 처리 구현 | 최종 gRPC에서 별도 RPC인지 `SubmitTask.task_type=EMERGENCY_STOP`인지 확정 |
| Runtime Store | Redis mission/tablet/nurse-call/robot store 구현 | Control PC stream event 기반 갱신 |
| WebSocket Publisher | STOMP config, 공통 publisher, tablet/mission publisher 구현 | 도메인 흐름 연결, RealtimePublisher adapter |
| Staff WebSocket | 공통 publisher가 staff topic destination 발행 지원 | staff 전용 publisher 클래스 추가 여부 결정, nurse-call/inquiry flow 연결 |
| RobotActionLog | dispatch 요청/응답 기반 저장 구현 | stream 기반 terminal/hardware/progress 로그 저장 |
| StreamTaskEvents | DTO/mapper 단위 구현 | 수신 루프, Redis 갱신, WebSocket 발행 |

## Emergency Stop Development Plan

### 목표 상태

`EMERGENCY_STOP`은 새 Mission을 생성하지 않는다.

최종 상태 기준:

| 저장 위치 | 필드 | 값 |
| --- | --- | --- |
| DB `missions` | `mission_status` | `CANCELED` |
| DB `missions` | `fail_reason` | `EMERGENCY_STOP_REQUESTED` |
| Redis `mission_state:{mission_id}` | `mission_status` | `CANCELED` |
| Redis `mission_state:{mission_id}` | `task_status` | `SAFETY_STOP` |
| Redis `mission_state:{mission_id}` | `error_code` | `ESTOP_TRIGGERED` |
| Redis `mission_state:{mission_id}` | `fail_reason` | `EMERGENCY_STOP_REQUESTED` |
| Redis `robot_status:{robot_id}` | `robot_status` | `STOPPED` |
| Redis `robot_status:{robot_id}` | `current_mission_id` | active missionId |
| Redis `robot_status:{robot_id}` | `last_task_status` | `SAFETY_STOP` |
| Redis `robot_status:{robot_id}` | `last_error_code` | `ESTOP_TRIGGERED` |

### 구현 단계

1. 현재 코드의 action 실행 흐름 확인
   - `AgentActionExecutor` 계열과 `RobotControlActionExecutor`의 실행 contract를 확인한다.
   - `SAVE_REQUEST_MISSION` 결과가 `INVOKE_CONTROL_PC`로 전달되는 `resultRefId` 흐름을 확인한다.
   - `DELIVER_OBJECT`, `RETURN_HOME`, `EMERGENCY_STOP` intent 분기 위치를 확정한다.

2. missionId 획득 정책 구현
   - `DELIVER_OBJECT`: `SAVE_REQUEST_MISSION` 결과 missionId 사용.
   - `RETURN_HOME`: 새 복귀 Mission을 생성하고 그 missionId 사용.
   - `EMERGENCY_STOP`: Redis active mission을 우선 조회하고, 없으면 DB `IN_PROGRESS` mission을 fallback 조회.
   - active mission이 없으면 `ACTIVE_MISSION_NOT_FOUND` 실패 결과를 반환한다.

3. Control PC command mapping 구현
   - `DELIVER_OBJECT`는 `PICK_AND_DELIVER` command로 변환한다.
   - `RETURN_HOME`은 `RETURN_HOME` command로 변환한다.
   - `EMERGENCY_STOP`은 `EmergencyStopCommand`로 변환한다.
   - Agent DTO와 Control PC DTO를 직접 섞지 않고 mapper 또는 command factory에서 변환한다.

4. EMERGENCY_STOP 상태 전이 구현
   - Control PC 긴급정지 접수 성공 시 기존 active Mission을 `CANCELED`로 변경한다.
   - `missions.fail_reason=EMERGENCY_STOP_REQUESTED`를 저장한다.
   - Redis `mission_state:{mission_id}`를 `CANCELED`, `SAFETY_STOP`, `ESTOP_TRIGGERED`,
     `EMERGENCY_STOP_REQUESTED` 기준으로 갱신한다.
   - Redis `robot_status:{robot_id}`를 `STOPPED`로 갱신하고 `current_mission_id`는 active missionId로 유지한다.
   - `robot_action_logs`에 `action_type=EMERGENCY_STOP`과 Control PC 결과를 저장한다.

5. 다음 미션 제한 정책 구현
   - 로봇 미션 생성 또는 Control PC 호출 전 Redis `robot_status:{robot_id}.robot_status`를 확인한다.
   - `IDLE`이 아니면 `DELIVER_OBJECT`, `RETURN_HOME` 외 일반 로봇 작업을 제한한다.
   - 긴급정지 후 복귀는 `RETURN_HOME`만 허용한다.
   - `RETURN_HOME` 완료 이벤트 수신 시 `robot_status=IDLE`, `current_mission_id=null`로 갱신한다.

6. API 연결
   - `POST /api/v1/tablets/{tabletId}/emergency-stop` controller/facade/service 흐름을 구현한다.
   - 태블릿 기준 현재 환자, 세션, 연결 로봇, active mission을 조회한다.
   - 새 Mission 저장 로직을 호출하지 않는다.
   - 성공 응답은 긴급정지 접수 결과와 중단된 missionId를 포함한다.
   - active mission이 없거나 Control PC 접수 실패 시 명확한 error code를 반환한다.

7. 실시간 상태 조회와 이벤트 반영
   - `GET /api/v1/missions/{missionId}/state`에서 긴급정지 Mission을
     `missionStatus=CANCELED`, `taskStatus=SAFETY_STOP`, `failReason=EMERGENCY_STOP_REQUESTED`로 반환한다.
   - `/topic/tablets/{tabletId}`와 `/topic/missions/{missionId}`에 `SAFETY_STOP` 이벤트를 발행한다.
   - 이벤트 payload에는 `missionId`, `robotId`, `taskStatus`, `errorCode`, `failReason`, `statusMessage`를 포함한다.

8. 테스트
   - `DELIVER_OBJECT`가 기존 `SAVE_REQUEST_MISSION -> INVOKE_CONTROL_PC` 흐름을 유지하는지 검증한다.
   - `RETURN_HOME`이 새 Mission을 만들고 Control PC에 복귀 command를 보내는지 검증한다.
   - `EMERGENCY_STOP`이 새 Mission을 만들지 않는지 검증한다.
   - `EMERGENCY_STOP` active mission 조회 fallback 순서를 검증한다.
   - `EMERGENCY_STOP` 성공 시 DB/Redis/WebSocket/log 상태가 최종 기준과 일치하는지 검증한다.
   - `STOPPED` 상태에서 다음 일반 로봇 미션이 차단되고 `RETURN_HOME` 후 `IDLE`로 풀리는지 검증한다.

### 작업 분해

| 순서 | 작업 | 주요 파일/영역 | 완료 기준 |
| --- | --- | --- | --- |
| 1 | 기존 action 실행 흐름 정리 | `agent`, `domain.mission` | missionId 전달 지점과 transaction boundary 확정 |
| 2 | active mission 조회 컴포넌트 구현 | `common.runtime`, `domain.mission` | Redis 우선, DB fallback 조회 가능 |
| 3 | `RobotControlActionExecutor` 연동 | `controlpc`, `agent action executor` | 세 intent가 올바른 command로 매핑됨 |
| 4 | EmergencyStop 상태 전이 | `domain.mission`, `common.runtime` | DB/Redis 최종 기준 반영 |
| 5 | 로봇 미션 제한 정책 | mission 생성/실행 service | `STOPPED` 상태에서 다음 미션 차단 |
| 6 | Emergency Stop API | tablet controller/facade/service | 새 Mission 없이 active mission 중단 |
| 7 | WebSocket/상태 조회 반영 | `realtime`, mission state API | `SAFETY_STOP` 상태가 FE에 노출됨 |
| 8 | 테스트 보강 | unit/integration test | 핵심 성공/실패/제한 시나리오 검증 |

### 리스크와 확인 포인트

- `RobotControlActionExecutor`가 하나의 transaction 안에서 DB 상태 변경과 Control PC 호출을 함께 처리하면
  Control PC 호출 전 `IN_PROGRESS` 상태가 확정되지 않을 수 있다. action 실행 transaction boundary를 먼저 확인한다.
- Redis active mission이 stale할 수 있으므로 DB fallback 조회와 mission status 검증을 함께 수행한다.
- `SAFETY_STOP`은 DB MissionStatus가 아니므로 Entity enum에 추가하지 않는다.
- 긴급정지 후 `current_mission_id`를 즉시 비우면 stopped mission 화면과 복귀 command 기준이 사라질 수 있다.
- Control PC `success=true`는 접수 성공이며, 로봇 실제 상태 확정은 event stream 또는 emergency stop 결과 처리 정책에 맞춰 별도 반영한다.

## Dependency Flow

```text
Fake Control PC
-> 기존 RobotControlActionExecutor 연결
-> Mission READY/IN_PROGRESS 전이와 transaction boundary 정리
-> Redis Robot Runtime Status와 active mission 조회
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

실제 gRPC를 붙이기 전에 `ControlPcClient` interface와 fake 구현을 먼저 고정한다.

현재 `RobotControlActionExecutor`는 이미 `INVOKE_CONTROL_PC` action을 받지만 실제 호출 없이 실패 결과를 반환한다.
`ControlPcClient`와 fake 구현은 이미 있으므로 새 executor를 만들지 않고 기존 executor가 그 contract를 호출하도록 확장한다.

이렇게 하면 Agent Action 실행, mission 상태 갱신, WebSocket 발행 흐름을 Control PC 없이도 Spring 내부에서 검증할 수 있다.

### 1-1. RobotControlActionExecutor ControlPcClient 연결

`RobotControlActionExecutor`는 아래 missionId 정책을 따른다.

| intent | missionId 기준 | actionPlan |
| --- | --- | --- |
| `DELIVER_OBJECT` | `SAVE_REQUEST_MISSION` 성공 결과의 `resultRefId` | `SAVE_REQUEST_MISSION` -> `INVOKE_CONTROL_PC` |
| `RETURN_HOME` | `SAVE_REQUEST_MISSION` 성공 결과의 `resultRefId` | `SAVE_REQUEST_MISSION` -> `INVOKE_CONTROL_PC` |
| `EMERGENCY_STOP` | Redis 또는 DB에서 조회한 현재 active missionId | `INVOKE_CONTROL_PC` |

구현 시 함께 정리할 항목:

- `SAVE_REQUEST_MISSION` 실행 후 Mission을 `READY`로 전이한다.
- `INVOKE_CONTROL_PC`에서 Control PC 호출 전 Mission을 `IN_PROGRESS`로 전이한다.
- Control PC 호출 전에 `IN_PROGRESS` 변경이 DB에 확정되도록 action 실행 전체 transaction boundary를 조정한다.
- `DELIVER_OBJECT`는 `targetObject`, `handoverTargetLocation`을 필수로 검증한다.
- `RETURN_HOME`은 새 복귀 Mission을 만들며 `targetObject`, `handoverTargetLocation`을 요구하지 않는다.
- `EMERGENCY_STOP`은 새 Mission을 만들지 않고 active mission을 중단한다.
- `SubmitTask success=true`는 접수 성공으로만 보고 완료 처리는 `StreamTaskEvents`에서 수행한다.

### 2. WebSocket contract before broker wiring

WebSocket broker 설정보다 event DTO/Enum과 publisher contract를 먼저 정의한다.

이 순서가 맞는 이유:

- 어떤 이벤트를 보낼지 먼저 고정해야 topic과 payload가 흔들리지 않는다.
- Facade/Service가 `SimpMessagingTemplate`에 직접 의존하지 않게 만들 수 있다.
- `RealtimePublisher`를 유지할 경우 `WebSocketRealtimePublisher` adapter로 도메인 흐름과 기존 `common.websocket.publisher.*`를 연결한다.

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
src/main/java/com/armi/project/realtime/publisher/WebSocketRealtimePublisher.java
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

첫 번째 작업인 `[BE - Chore] Control PC Client 기본 구조 및 Fake 구현`의 최소 완료 기준:

- `ControlPcClient` interface가 존재한다.
- `FakeControlPcClient`가 Spring bean으로 등록된다.
- Health check, task submit, emergency stop에 해당하는 최소 method 형태가 잡혀 있다.
- 실제 gRPC dependency 없이도 컴파일된다.
- 이후 gRPC client 구현체가 들어와도 호출부 contract가 크게 바뀌지 않는다.
- 기존 `RobotControlActionExecutor`와 연결할 수 있는 request/response contract가 정해져 있다.

다음 작업인 `[BE - Feat] RobotControlActionExecutor ControlPcClient 연동`의 최소 완료 기준:

- `DELIVER_OBJECT`는 새 Mission 결과 missionId로 `PICK_AND_DELIVER` command를 호출한다.
- `RETURN_HOME`은 새 Mission 결과 missionId로 `RETURN_HOME` command를 호출한다.
- `EMERGENCY_STOP`은 active missionId로 `EmergencyStopCommand`를 호출한다.
- Control PC 호출 전 Mission `IN_PROGRESS` 변경이 확정된다.
- Control PC 접수 실패 또는 예외 시 Mission을 `FAILED`로 변경한다.
- Control PC client bean이 없거나 active mission이 없으면 명확한 failure result를 반환한다.
- 정상 접수 결과는 완료가 아니라 accepted result로 반환한다.

## Notes

이 순서는 완성 구현 순서가 아니라 충돌을 줄이기 위한 연결부 확보 순서다.

A/B 병렬 작업 중에는 아래 원칙을 우선한다.

- 먼저 interface를 고정한다.
- fake 구현으로 내부 흐름을 검증한다.
- 실제 Redis/WebSocket/gRPC는 contract 뒤에 붙인다.
- 기존 domain model과 repository를 중복 생성하지 않는다.
