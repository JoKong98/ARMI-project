# B Runtime / Control PC Check

최종 업데이트: 2026-05-04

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
- `INVOKE_CONTROL_PC` action placeholder executor
- `controlpc.client.ControlPcClient`, `FakeControlPcClient`, Control PC command/result DTO

아직 없는 것:

- gRPC/protobuf dependency와 `src/main/proto`
- `realtime` package
- WebSocket STOMP broker config
- Realtime publisher
- Redis runtime store implementation

따라서 B의 다음 구현은 새 runtime contract를 또 만들기보다, 기존 `common.runtime.store` interface와 기존
`controlpc.client.ControlPcClient` contract를 사용해 비어 있는 실행 연결부를 채우는 방향이 맞다. Agent action
실행 골격은 이미 있으므로 Control PC 쪽은 기존 `RobotControlActionExecutor`에 실제 client contract를 연결하는 방향으로 확장한다.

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
src/main/java/com/armi/project/common/runtime/model/UpdateTabletRuntimeStateCommand.java
src/main/java/com/armi/project/common/runtime/model/UpdateMissionRuntimeStateCommand.java
src/main/java/com/armi/project/common/runtime/model/UpdateNurseCallRuntimeStateCommand.java
src/main/java/com/armi/project/common/runtime/store/TabletRuntimeStateStore.java
src/main/java/com/armi/project/common/runtime/store/MissionRuntimeStateStore.java
src/main/java/com/armi/project/common/runtime/store/NurseCallRuntimeStateStore.java
```

아직 없음:

```text
RedisRuntimeStateService
RedisMissionRuntimeStateStore
RedisTabletRuntimeStateStore
RedisNurseCallRuntimeStateStore
RedisTemplate/StringRedisTemplate 사용 코드
Redis serializer config
```

판단:

- `RuntimeStateService`라는 새 통합 interface를 만들기 전에 기존 store interface 3개를 우선 구현하는 것이 맞다.
- 구현 위치는 기존 구조 기준으로 `common.runtime.store` 하위에 구현체를 두거나, 별도 구현 패키지가 필요하면 `common.runtime.redis` 정도가 적합하다.
- Controller/Facade에서 RedisTemplate을 직접 주입하지 말고 기존 store interface를 유지한다.

## WebSocket / Realtime

현재 존재:

```text
src/main/java/com/armi/project/common/security/websocket/JwtChannelInterceptor.java
```

`build.gradle.kts`에는 아래 의존성이 있다.

```kotlin
implementation("org.springframework.boot:spring-boot-starter-websocket")
```

아직 없음:

```text
realtime package
WebSocket STOMP broker config
RealtimePublisher
LoggingRealtimePublisher
SimpMessagingTemplate 사용 코드
topic/event DTO
```

판단:

- JWT interceptor만 있고 broker 설정은 없으므로 실제 WebSocket push는 아직 연결되지 않았다.
- B가 publisher contract를 먼저 만들 경우 권장 위치는 `com.armi.project.realtime.publisher`다.
- 초기는 `RealtimePublisher` interface와 `LoggingRealtimePublisher` fake로 내부 흐름만 확보하면 된다.

## Control PC / gRPC

현재 존재:

```text
src/main/java/com/armi/project/agent/service/RobotControlActionExecutor.java
```

확인 내용:

- `RobotControlActionExecutor`는 `INVOKE_CONTROL_PC` action을 지원한다.
- `robotTaskPayload`, `systemControlPayload` 존재 여부만 검증한다.
- 실제 Control PC 호출은 아직 하지 않고 `CONTROL_PC_EXECUTOR_NOT_CONNECTED` 실패 결과를 반환한다.
- 즉 Control PC 구현 시 새 action executor를 중복 생성하기보다 이 executor가 `ControlPcClient`를 호출하도록 바꾸는 것이 맞다.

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

1. 기존 `RobotControlActionExecutor`에서 `ControlPcClient` 호출
2. Mission `READY` / `IN_PROGRESS` 전이와 action transaction boundary 정리
3. Redis robot runtime status와 active mission 조회 구현
4. `realtime/publisher/RealtimePublisher.java`
5. `realtime/publisher/LoggingRealtimePublisher.java`
6. `common.runtime` 기존 store interface의 fake 또는 Redis 구현체
7. WebSocket broker config
8. 실제 gRPC/protobuf dependency와 proto 연결
9. Control PC event stream 처리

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
realtime/publisher/RealtimePublisher.java
realtime/publisher/LoggingRealtimePublisher.java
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
