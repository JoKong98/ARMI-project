# B Runtime / Control PC Check

최종 업데이트: 2026-05-06

## Purpose

B 담당 범위에서 이미 구현된 코드와 아직 비어 있는 연결부를 빠르게 확인한 결과를 남긴다.

범위는 아래 영역으로 제한했다.

- `domain/mission`
- `domain/robot`
- `common/runtime`
- Redis 설정과 구현
- WebSocket/realtime/publisher
- Control PC/gRPC/protobuf

## Summary

결론: 바로 새로 전부 만들면 안 된다.

이미 있는 것:

- `domain.mission` Entity/Enum/Repository/Service/Facade/Controller
- `domain.robot` Entity/Enum/Repository/Service
- `common.runtime` runtime state model과 store interface
- Redis dependency와 `application-dev.yml` Redis 접속 설정
- WebSocket dependency와 STOMP CONNECT JWT interceptor
- Agent actionPlan Router/Executor 구조
- `SAVE_REQUEST_MISSION`, `SAVE_STAFF_MESSAGE`, `TRIGGER_NURSE_CALL` action의 도메인 연결
- `INVOKE_CONTROL_PC` action executor와 `RobotControlDispatchService` 연결
- `controlpc.client.ControlPcClient`, `FakeControlPcClient`, Control PC command/result DTO
- `common.runtime.redis` Redis runtime store 구현체
- WebSocket STOMP config와 `common.websocket.publisher.*` 발행 유틸
- `realtime` package와 `RealtimePublisher` interface

아직 없는 것:

- gRPC/protobuf dependency와 `src/main/proto`
- real gRPC Control PC client
- `StreamTaskEvents` 수신 루프
- `RealtimePublisher` 구현체
- `WebSocketRealtimePublisher` adapter
- 도메인 흐름과 WebSocket publisher 연결

따라서 B의 다음 구현은 새 runtime contract를 또 만들기보다, 기존 `common.runtime.store` interface와 기존
`controlpc.client.ControlPcClient` contract를 사용해 비어 있는 실행 연결부를 채우는 방향이 맞다.

## 2026-05-06 Recheck Result

이 섹션이 현재 기준이다. 아래의 과거 점검 기록은 당시 상태를 남긴 것이므로, 실제 작업 판단은 이 섹션과 `11-code-map.md`를 우선한다.

### Mock/Fake 기반으로 가능한 범위

- `FakeControlPcClient` 기반 `submitTask(ControlTaskCommand)` 흐름
- `FakeControlPcClient` 기반 `emergencyStop(EmergencyStopCommand)` 흐름
- `RobotControlActionExecutor` -> `RobotControlDispatchService` -> `ControlPcClient` 연결
- `DELIVER_OBJECT` -> `PICK_AND_DELIVER` 매핑
- `RETURN_HOME` -> `RETURN_HOME` 매핑
- Emergency Stop 시 active mission 조회
- Emergency Stop 성공 시 기존 Mission `CANCELED` 처리
- 현재 구현 기준 `missions.fail_reason=EMERGENCY_STOP_REQUESTED`, `error_code=ESTOP_TRIGGERED` 저장
- Redis mission/tablet/robot runtime store 갱신
- dispatch 요청/응답 기반 `RobotActionLog` 저장 시도
- WebSocket STOMP config, 공통 publisher, Tablet/Mission publisher 단위 테스트

### Real gRPC 연동 전 필요한 범위

- proto/stub 생성
- real gRPC client 구현
- Control PC Health 연동
- `StreamTaskEvents` 수신 루프
- Control PC 이벤트 기반 `mission_state:{missionId}` Redis 갱신
- Control PC 이벤트 기반 mission WebSocket 발행
- StreamTaskEvents 기반 최종 결과/하드웨어 오류/진행 이벤트 `RobotActionLog` 저장
- 로봇 실패/하드웨어 오류 처리

### WebSocket / Realtime 현재 경계

- 실제 STOMP 발행 구현은 `common.websocket.publisher.*`에 있다.
- `WebSocketEventPublisher`는 공통 envelope 생성, destination 발행, staff topic 발행을 지원한다.
- `TabletWebSocketPublisher`와 `MissionWebSocketPublisher`는 각각 tablet/mission topic 전용 publisher다.
- staff nurse-call/inquiry 전용 publisher 클래스는 없다.
- `RealtimePublisher`는 현재 interface만 있고 구현체가 없다.
- `MissionCancelFacade`는 `ObjectProvider<RealtimePublisher>`로 optional 주입하므로 Bean이 없으면 취소 이벤트 발행은 no-op 가능성이 있다.
- `RealtimePublisher`를 유지할 경우 `WebSocketRealtimePublisher` adapter를 추가해 기존 `common.websocket.publisher.*`에 연결해야 한다.

### RobotActionLog 현재 경계

- dispatch 요청/응답 기반 `RobotActionLog` 저장은 구현되어 있다.
- StreamTaskEvents 기반 최종 결과/하드웨어 오류/진행 이벤트 로그 저장은 추가 구현이 필요하다.

## Checked Files

### Domain Mission

현재 존재:

```text
src/main/java/com/armi/project/domain/mission/entity/Mission.java
src/main/java/com/armi/project/domain/mission/entity/MissionStatus.java
src/main/java/com/armi/project/domain/mission/entity/TaskType.java
src/main/java/com/armi/project/domain/mission/entity/Intent.java
src/main/java/com/armi/project/domain/mission/entity/InputType.java
src/main/java/com/armi/project/domain/mission/repository/MissionRepository.java
src/main/java/com/armi/project/domain/mission/service/MissionService.java
src/main/java/com/armi/project/domain/mission/service/MissionServiceImpl.java
src/main/java/com/armi/project/domain/mission/facade/MissionStateFacade.java
src/main/java/com/armi/project/domain/mission/controller/MissionStateController.java
src/main/java/com/armi/project/domain/mission/converter/MissionStateConverter.java
src/main/java/com/armi/project/domain/mission/dto/response/MissionStateResponse.java
```

확인 내용:

- `MissionStatus`는 `RECEIVED`, `AI_PROCESSING`, `READY`, `IN_PROGRESS`, `COMPLETED`, `FAILED`, `CANCELED`, `FALLBACK`, `POLICY_BLOCKED`를 가진다.
- `MissionStateFacade`는 `MissionRuntimeStateStore`, `TabletRuntimeStateStore`를 `ObjectProvider`로 optional lookup 한다.
- 즉 runtime store 구현체가 들어오면 기존 mission state 조회 API가 바로 연결될 수 있다.

### Domain Robot

현재 존재:

```text
src/main/java/com/armi/project/domain/robot/entity/Robot.java
src/main/java/com/armi/project/domain/robot/entity/RobotStatus.java
src/main/java/com/armi/project/domain/robot/repository/RobotRepository.java
src/main/java/com/armi/project/domain/robot/service/RobotService.java
src/main/java/com/armi/project/domain/robot/service/RobotServiceImpl.java
src/main/java/com/armi/project/domain/robot/dto/response/RobotHomeContext.java
```

확인 내용:

- `RobotStatus`는 현재 `ACTIVE`, `MAINTENANCE`만 있다.
- `RobotService.isRobotAvailable(String robotId)`는 DB robot 상태가 `ACTIVE`인지 확인한다.
- Control PC의 최근 상태 cache가 필요하면 DB Entity를 확장하기보다 Redis `robot_status:{robot_id}` 쪽으로 먼저 붙이는 것이 기존 문서 방향과 맞다.

## Runtime / Redis

현재 존재:

```text
src/main/java/com/armi/project/common/runtime/model/TabletRuntimeState.java
src/main/java/com/armi/project/common/runtime/model/MissionRuntimeState.java
src/main/java/com/armi/project/common/runtime/model/NurseCallRuntimeState.java
src/main/java/com/armi/project/common/runtime/model/RobotRuntimeState.java
src/main/java/com/armi/project/common/runtime/model/UpdateTabletRuntimeStateCommand.java
src/main/java/com/armi/project/common/runtime/model/UpdateMissionRuntimeStateCommand.java
src/main/java/com/armi/project/common/runtime/model/UpdateNurseCallRuntimeStateCommand.java
src/main/java/com/armi/project/common/runtime/model/UpdateRobotRuntimeStateCommand.java
src/main/java/com/armi/project/common/runtime/store/TabletRuntimeStateStore.java
src/main/java/com/armi/project/common/runtime/store/MissionRuntimeStateStore.java
src/main/java/com/armi/project/common/runtime/store/NurseCallRuntimeStateStore.java
src/main/java/com/armi/project/common/runtime/store/RobotRuntimeStateStore.java
```

현재 구현됨:

```text
RedisMissionRuntimeStateStore
RedisTabletRuntimeStateStore
RedisNurseCallRuntimeStateStore
RedisRobotRuntimeStateStore
```

판단:

- `RuntimeStateService`라는 새 통합 interface를 만들지 않고 기존 store interface 뒤에 Redis 구현체를 둔 현재 방향이 맞다.
- 구현 위치는 `common.runtime.redis`다.
- Controller/Facade에서 RedisTemplate을 직접 주입하지 말고 기존 store interface를 유지한다.

## WebSocket / Realtime

현재 존재:

```text
src/main/java/com/armi/project/common/security/websocket/JwtChannelInterceptor.java
src/main/java/com/armi/project/common/websocket/config/WebSocketConfig.java
src/main/java/com/armi/project/common/websocket/destination/WebSocketDestinations.java
src/main/java/com/armi/project/common/websocket/dto/WebSocketEvent.java
src/main/java/com/armi/project/common/websocket/enums/WebSocketEventType.java
src/main/java/com/armi/project/common/websocket/publisher/WebSocketEventPublisher.java
src/main/java/com/armi/project/common/websocket/publisher/TabletWebSocketPublisher.java
src/main/java/com/armi/project/common/websocket/publisher/MissionWebSocketPublisher.java
src/main/java/com/armi/project/realtime/publisher/RealtimePublisher.java
```

`build.gradle.kts`에는 아래 의존성이 있다.

```kotlin
implementation("org.springframework.boot:spring-boot-starter-websocket")
```

이미 구현됨:

```text
RealtimePublisher 구현체
WebSocketRealtimePublisher adapter
StaffNurseCallWebSocketPublisher
도메인 흐름과 WebSocket publisher 연결
```

아직 없음:

```text
StaffInquiryWebSocketPublisher
```

판단:

- STOMP broker 설정과 실제 `SimpMessagingTemplate` 기반 발행 유틸은 구현되어 있다.
- 현재 도메인 계층용 `RealtimePublisher`는 구현체가 없어 `MissionCancelFacade`의 취소 이벤트 발행은 no-op 가능성이 있다.
- `RealtimePublisher`를 유지할 경우 `WebSocketRealtimePublisher` 구현체를 추가하고 기존 `common.websocket.publisher.*`에 위임한다.

## Control PC / gRPC

현재 존재:

```text
src/main/java/com/armi/project/agent/service/RobotControlActionExecutor.java
```

확인 내용:

- `RobotControlActionExecutor`는 `INVOKE_CONTROL_PC` action을 지원한다.
- `robotTaskPayload`, `systemControlPayload`를 분기 처리한다.
- 실제 호출은 `RobotControlDispatchService`를 통해 `ControlPcClient` contract로 연결되어 있다.
- local/dev/test에서는 `FakeControlPcClient`가 주입된다.
- real gRPC 구현 시 새 action executor를 중복 생성하지 말고 `ControlPcClient` 뒤에 adapter를 둔다.

현재 없음:

```text
src/main/proto
gRPC dependency
protobuf Gradle plugin
controlpc/grpc config
```

판단:

- Control PC 쪽은 기존 코드와 충돌할 패키지가 없다.
- `com.armi.project.controlpc.client`와 `com.armi.project.controlpc.dto` 기본 구조는 이미 있다.
- 실제 gRPC stub을 붙일 때도 기존 `ControlPcClient` interface 뒤에 구현체를 둔다.
- `RobotControlActionExecutor`는 `agent.service`에 유지하고, Control PC 세부 구현은 `controlpc.client` 뒤에 숨긴다.
- `RobotControlActionExecutor`는 다음 missionId 정책을 따른다.
  - `DELIVER_OBJECT`: `SAVE_REQUEST_MISSION` 결과 missionId 사용
  - `RETURN_HOME`: `SAVE_REQUEST_MISSION` 결과 missionId 사용
  - `EMERGENCY_STOP`: 새 Mission 없이 현재 active missionId 조회

## Configuration Check

### `build.gradle.kts`

현재 있음:

```text
spring-boot-starter-data-redis
spring-boot-starter-websocket
```

현재 없음:

```text
io.grpc
protobuf-gradle-plugin
com.google.protobuf
net.devh grpc spring boot starter
```

### `application-dev.yml`

현재 Redis 설정 있음:

```yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST:redis}
      port: ${REDIS_PORT:6379}
      password: ${REDIS_PASSWORD:change-me}
```

현재 없음:

```text
app.controlpc.*
grpc.*
protobuf 관련 설정
websocket topic 관련 app 설정
```

## Recommended Next Implementation Order

1. `RealtimePublisher` 구현체인 `WebSocketRealtimePublisher` 추가
2. 도메인 흐름에서 WebSocket event 발행 연결
3. 실제 gRPC/protobuf dependency와 proto 연결
4. real `ControlPcClient` gRPC adapter 구현
5. Control PC Health 연동
6. Control PC `StreamTaskEvents` 수신 루프 구현
7. Stream event 기반 Redis mission state 갱신
8. Stream event 기반 mission WebSocket 발행
9. Stream event 기반 RobotActionLog terminal/hardware/progress 로그 저장

## Suggested Package Targets

새로 만들기 좋은 패키지:

```text
src/main/java/com/armi/project/controlpc/client
src/main/java/com/armi/project/controlpc/dto
src/main/java/com/armi/project/controlpc/mapper
src/main/java/com/armi/project/realtime/event
src/main/java/com/armi/project/realtime/publisher
src/main/java/com/armi/project/realtime/websocket
```

기존 구조를 확장해야 하는 패키지:

```text
src/main/java/com/armi/project/common/runtime/model
src/main/java/com/armi/project/common/runtime/store
```

Redis 구현 패키지는 아래 둘 중 하나로 정한다.

```text
src/main/java/com/armi/project/common/runtime/store
src/main/java/com/armi/project/common/runtime/redis
```

중복 방지:

- `domain/mission`, `domain/robot` Entity/Repository는 새로 만들지 않는다.
- `runtime/service/RuntimeStateService`를 새로 만들기 전 기존 `common.runtime.store.*`를 먼저 사용한다.
- WebSocket topic 문자열은 Facade/Service에 직접 흩뿌리지 말고 publisher contract 뒤에 숨긴다.
- gRPC stub은 Facade/Service에서 직접 쓰지 말고 `ControlPcClient` 뒤에 숨긴다.

## Implementation Decision

현재 상태 기준 B의 목표는 완성 구현보다 연결 지점 확보다.

이미 준비된 Control PC skeleton:

```text
controlpc/client/ControlPcClient.java
controlpc/client/FakeControlPcClient.java
controlpc/dto/ControlTaskCommand.java
controlpc/dto/EmergencyStopCommand.java
```

다음으로 진행할 최소 skeleton:

```text
realtime/publisher/WebSocketRealtimePublisher.java
```

Control PC action 연결 대상:

```text
agent/service/RobotControlActionExecutor.java
```

runtime은 신규 `RuntimeStateService`보다 기존 interface 구현 우선:

```text
common/runtime/store/MissionRuntimeStateStore.java
common/runtime/store/TabletRuntimeStateStore.java
common/runtime/store/NurseCallRuntimeStateStore.java
```

실제 Redis/WebSocket/gRPC 구현은 위 skeleton으로 내부 흐름을 만든 다음 붙인다.
