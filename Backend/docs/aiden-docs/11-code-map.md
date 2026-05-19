# Code Map

최종 업데이트: 2026-05-13

## Purpose

이 문서는 현재 Backend 코드의 실제 위치와 역할을 빠르게 찾기 위한 코드 맵이다.

`02-project-structure.md`가 “앞으로 어디에 코드를 둘지”에 대한 규칙이라면, 이 문서는 “현재 어떤 코드가 어디에 있고 무엇을 담당하는지”에 대한 색인이다.

Codex, Gemini는 새 기능을 만들거나 기존 기능을 수정하기 전에 이 문서를 먼저 보고, 같은 역할의 클래스나 패키지를 중복 생성하지 않는다.

## Read When

- 기존 기능을 수정할 때
- 새 Controller, Facade, Service, Repository, Entity, DTO를 만들 때
- 기능이 어느 도메인에 속하는지 판단할 때
- Agent, Redis runtime, WebSocket, Control PC 연동 위치를 결정할 때
- 이미 구현된 API와 미구현 API를 구분해야 할 때

## Update Rules

- 패키지, 클래스, API path, 주요 책임이 바뀌면 이 문서도 함께 수정한다.
- 이 문서와 실제 코드가 충돌하면 실제 코드를 우선 확인한다.
- 이 문서는 상세 설계서가 아니라 탐색용 색인이다. 상세 규칙은 각 `docs/aiden-docs` 문서를 따른다.

## Current Root

```text
src/main/java/com/armi/project
├── ProjectApplication.java
├── agent
├── common
├── controlpc
├── domain
└── realtime
```

현재 base package는 `com.armi.project`다.

`com.armi.backend`, `global` 패키지를 새로 만들지 않는다.

## Build / Resource Map

| 영역 | 파일 | 역할 |
| --- | --- | --- |
| Gradle 설정 | `build.gradle.kts` | Spring Boot 3.4.4, Java 21, JPA, Redis, Security, WebSocket, Flyway, JWT, Swagger, Actuator/Prometheus, gRPC/protobuf 의존성 |
| Gradle 프로젝트명 | `settings.gradle.kts` | `rootProject.name = "project"` |
| 공통 설정 | `src/main/resources/application.yml` | local profile 기본값, JPA, security public path, agent 기본 URL/timeout |
| local profile 예시 | `src/main/resources/application-local.example.yml` | local PostgreSQL/Redis/JWT/Agent/Control PC 설정 예시 |
| dev profile | `src/main/resources/application-dev.yml` | 개발 환경 DB/Redis/JWT/Agent/Control PC/Actuator 설정 |
| prod profile | `src/main/resources/application-prod.yml` | 운영 환경변수 기반 DB/Redis/JWT/Agent 설정 |
| test profile | `src/main/resources/application-test.yml` | 테스트용 auto config 제외 및 테스트 secret |
| DB migration | `src/main/resources/db/migration` | `V1__init_schema.sql`, `V2__dev_seed_data.sql`, `V3__add_patient_demographics.sql`, `V4__add_session_active_unique_constraint.sql` |
| gRPC proto | `src/main/proto/parametric_arm/control/v1/control_task.proto` | Spring Boot와 Control PC 간 ControlBridgeService/SubmitTask/TaskEvent 계약 |
| AutoConfiguration import | `src/main/resources/META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports` | `StaffSecurityBeanConfig` 자동 구성 등록 |

현재 gRPC/protobuf dependency와 proto 계약은 존재한다. Control PC 연동은 `ControlPcClient` contract를 유지하고, 실제 gRPC 입출력은 `controlpc.client.GrpcControlPcClient`와 `controlpc.stream.GrpcControlBridgeService`를 통해 처리한다.

## Top-level Package Map

| Package | 역할 |
| --- | --- |
| `agent` | FastAPI Agent 연동 client, Agent가 호출하는 Tool API, Agent DTO/예외/facade/service/logging |
| `common.config` | Security, CORS, Swagger, JWT 설정 |
| `common.exception` | 공통 예외, ErrorCode, ControllerAdvice |
| `common.logging` | 민감 정보 로그 마스킹 |
| `common.monitoring` | Agent/Control PC Micrometer metric recorder |
| `common.response` | 공통 API 응답 wrapper |
| `common.runtime` | Redis runtime 상태 모델, store interface, Redis 구현체 |
| `common.websocket` | WebSocket STOMP config, destination rule, publisher contract/implementation, event envelope DTO, payload DTO, event type enum 계약 |
| `common.security.blacklist` | Staff access token logout blacklist store |
| `common.security.internalapi` | Agent Tool API 내부 token 인증 |
| `common.security.jwt` | Tablet/Staff JWT 발급과 검증 |
| `common.security.refresh` | Staff refresh token 발급/session/store |
| `common.security.websocket` | WebSocket CONNECT JWT 검증 interceptor |
| `controlpc` | Control PC client/fake/gRPC client, gRPC server stream, command/result/event DTO, dispatch service, request map store, WebSocket payload mapper |
| `domain` | 실제 비즈니스 도메인 |
| `realtime` | 도메인/facade/service가 바라보는 실시간 발행 추상화와 WebSocket adapter |

## Common Package Map

### `common.config`

| 파일 | 역할 |
| --- | --- |
| `SecurityConfig` | JWT filter, internal API filter, path별 권한, stateless security 설정 |
| `CorsConfig`, `CorsProperties` | CORS 설정 |
| `JwtConfig`, `JwtProperties` | JWT 설정 properties 등록 |
| `SecurityProperties` | public path 등 security properties |
| `TabletSetupProperties` | 태블릿 setup password 설정 |
| `SwaggerConfig` | OpenAPI/Swagger 설정 |
| `JsonAuthenticationEntryPoint` | 인증 실패 JSON 응답 |
| `JsonAccessDeniedHandler` | 인가 실패 JSON 응답 |

### `common.exception`

| 파일 | 역할 |
| --- | --- |
| `BusinessException` | 도메인/비즈니스 예외 wrapper |
| `ErrorCode` | ErrorCode interface |
| `GlobalExceptionHandler` | 공통 예외 응답 처리 |
| `CommonErrorCode` | 공통 HTTP/validation/server error |
| `SecurityErrorCode` | 인증/인가 error |
| `AuthErrorCode` | 인증 관련 error |
| `RequestErrorCode` | 요청 흐름 관련 error |

도메인별 error code는 각 `domain/{domain}/exception` 아래에 있다.

### `common.response`

| 파일 | 역할 |
| --- | --- |
| `ApiResponse` | 성공 응답 wrapper |
| `ErrorResponse` | 에러 응답 wrapper와 field error |

### `common.security`

| 파일 | 역할 |
| --- | --- |
| `internalapi/InternalApiAuthenticationFilter` | `/internal/api/v1/agent-tools/**` 요청의 내부 token 검증 |
| `internalapi/InternalApiConstants` | `X-Internal-Token`, `INTERNAL_API`, Agent Tool path 상수 |
| `jwt/JwtProvider` | tablet/staff token 발급과 token validation |
| `jwt/JwtAuthenticationFilter` | REST 요청 JWT 인증 |
| `jwt/JwtAuthenticationPrincipal` | 인증 principal |
| `jwt/JwtClaims`, `JwtConstants`, `TokenType` | JWT claim과 token type |
| `blacklist/StaffTokenBlacklistStore`, `blacklist/RedisStaffTokenBlacklistStore` | Staff logout access token blacklist contract와 Redis 구현체 |
| `refresh/StaffRefreshTokenGenerator`, `refresh/StaffRefreshTokenStore`, `refresh/RedisStaffRefreshTokenStore`, `refresh/StaffRefreshTokenSession` | Staff refresh token 발급, 저장, 회전, 만료 관리 |
| `config/StaffSecurityBeanConfig` | Staff refresh/blacklist 보안 bean 구성 |
| `websocket/JwtChannelInterceptor` | STOMP CONNECT 시 tablet/staff token 검증 |
| `websocket/TabletSubscriptionChannelInterceptor` | `/topic/tablets/{tabletId}` SUBSCRIBE 시 tabletId 일치 검증 |
| `websocket/MissionSubscriptionChannelInterceptor` | `/topic/missions/{missionId}` SUBSCRIBE 시 해당 미션의 session tabletId와 요청자 tabletId 일치 검증 |
| `websocket/StaffSubscriptionChannelInterceptor` | `/topic/staff/**` SUBSCRIBE 시 STAFF token 검증 및 명시된 staff topic 허용 목록 검증 |
| `websocket/WebSocketStompErrorHandler` | STOMP ERROR 프레임을 JSON(`WebSocketErrorResponse`)으로 변환 |
| `websocket/WebSocketErrorCode` | STOMP ERROR 발생 시 사용할 에러 코드 enum |
| `websocket/WebSocketErrorResponse` | STOMP ERROR 응답 JSON 규격 DTO |
| `websocket/WebSocketSubscriptionException` | 커스텀 WebSocket 구독 예외 |

현재 WebSocket security 추가 구현:

- `common.security.websocket.JwtChannelInterceptor`: STOMP CONNECT tablet 및 staff token 검증
- `common.security.websocket.TabletSubscriptionChannelInterceptor`: `/topic/tablets/{tabletId}` 및 `/topic/tablets/{tabletId}/sessions/{sessionId}` SUBSCRIBE 권한 검증. 인증 tabletId와 destination tabletId를 비교
- `common.security.websocket.MissionSubscriptionChannelInterceptor`: `/topic/missions/{missionId}` SUBSCRIBE 권한 검증. 미션과 연관된 세션의 tabletId 일치 여부 비교
- `common.security.websocket.StaffSubscriptionChannelInterceptor`: `/topic/staff/**` SUBSCRIBE 권한 검증. STAFF token 검증 및 `/topic/staff/nurse-calls`, `/topic/staff/inquiries` 이외의 미정의 토픽 차단
- `common.security.websocket.WebSocketStompErrorHandler`: 인증/인가 실패 등 STOMP 예외를 표준 JSON 에러 형식으로 변환하여 ERROR 프레임으로 전달
- `common.websocket.config.WebSocketConfig`: inbound channel에 interceptor 등록 및 `StompSubProtocolErrorHandler` 등록

### `common.runtime`

| 파일 | 역할 |
| --- | --- |
| `model/TabletRuntimeState` | `tablet_runtime:{tablet_id}` 형태의 runtime 모델 |
| `model/MissionRuntimeState` | `mission_state:{mission_id}` 형태의 runtime 모델 |
| `model/NurseCallRuntimeState` | `nurse_call_state:{nurse_call_id}` 형태의 runtime 모델 |
| `model/UpdateTabletRuntimeStateCommand` | tablet runtime update command |
| `model/UpdateMissionRuntimeStateCommand` | mission runtime update command |
| `model/UpdateNurseCallRuntimeStateCommand` | nurse call runtime update command |
| `model/RobotRuntimeState` | `robot_status:{robot_id}` 형태의 runtime 모델 |
| `model/RobotRuntimeStatus` | Redis robot runtime 상태 enum. `IDLE`, `EXECUTING`, `RETURNING_HOME`, `STOPPED`, `ERROR`, `OFFLINE`, `UNKNOWN` |
| `model/UpdateRobotRuntimeStateCommand` | robot runtime update command |
| `store/TabletRuntimeStateStore` | tablet runtime 조회/저장/update contract |
| `store/MissionRuntimeStateStore` | mission runtime 조회/저장/update contract |
| `store/NurseCallRuntimeStateStore` | nurse call runtime 조회/저장/update contract |
| `store/RobotRuntimeStateStore` | robot runtime 조회/update contract |
| `redis/RedisTabletRuntimeStateStore` | `tablet_runtime:{tablet_id}` Redis JSON 구현체 |
| `redis/RedisMissionRuntimeStateStore` | `mission_state:{mission_id}` Redis JSON 구현체. terminal 상태 TTL 적용 |
| `redis/RedisNurseCallRuntimeStateStore` | `nurse_call_state:{nurse_call_id}` Redis JSON 구현체. terminal 상태 TTL 적용 |
| `redis/RedisRobotRuntimeStateStore` | `robot_status:{robot_id}` Redis JSON 구현체. 5분 TTL 적용 |

주의:

- Controller/Service/Facade에서 `RedisTemplate`을 직접 주입하지 않는다.
- runtime 상태는 store interface를 통해 접근한다.
- Redis 구현체는 `StringRedisTemplate` bean이 있을 때만 등록된다.

현재 runtime 갱신 연결:

- `TabletRequestFacade`는 요청 생성 시 `tablet_runtime:{tablet_id}`의 `session_id`, `has_active_session`을 갱신한다.
- `TabletRequestFacade`는 `MISSION_CREATED` 시 `tablet_runtime:{tablet_id}`와 `mission_state:{mission_id}`를 갱신한다.
- `TabletRequestFacade.returnHome(...)`는 request/mission 생성, `mission_state:{mission_id}` 초기화, `tablet_runtime:{tablet_id}` 활성 미션 갱신 후 Control PC `RETURN_HOME` dispatch를 수행한다.
- `MissionCancelFacade`는 `MISSION_CANCELED` 시 `mission_state:{mission_id}`와 `tablet_runtime:{tablet_id}`를 갱신하고, 가능한 경우 `robot_status:{robot_id}`도 갱신한다.
- `NurseCallFacade`는 `NURSE_CALL_CREATED` 시 `nurse_call_state:{nurse_call_id}`와 `tablet_runtime:{tablet_id}`를 갱신한다.
- `StaffNurseCallFacade`는 `NURSE_CALL_STATUS_CHANGED` 시 `nurse_call_state:{nurse_call_id}`와 `tablet_runtime:{tablet_id}`를 갱신한다.
- nurse call terminal 상태(`RESOLVED`, `CANCELED`)에서는 `tablet_runtime:{tablet_id}.nurse_call_id=null`, `has_active_nurse_call=false`로 clear한다.
- Redis 갱신 실패는 각 facade의 safe runtime update 경로에서 warn 로그 후 무시한다.

### `common.websocket`

| 파일 | 역할 |
| --- | --- |
| `config/WebSocketConfig` | STOMP endpoint `/ws`, broker prefix `/topic`, application prefix `/app`, simple broker heartbeat 10000 ms 설정. inbound channel에 WebSocket 인증/구독 interceptor 등록 |
| `config/WebSocketHeartbeatConfig` | simple broker heartbeat 전송용 `webSocketHeartbeatScheduler` bean 구성 |
| `destination/WebSocketDestinations` | `/topic/tablets/{tabletId}`, `/topic/tablets/{tabletId}/sessions/{sessionId}`, `/topic/missions/{missionId}`, staff topic destination 생성 규칙 |
| `dto/WebSocketEvent` | `eventId`, `eventType`, `occurredAt`, `payload`를 담는 공통 WebSocket envelope DTO |
| `dto/payload/*` | 태블릿, 미션 채널, 간호사 호출, 의료진 문의 이벤트 payload DTO |
| `dto/payload/NurseCallEventPayload` | 간호사 호출 관련 공통 이벤트 payload. 태블릿/호출상세 채널용 |
| `dto/payload/NurseCallCreatedEventPayload` | `/topic/staff/nurse-calls` 생성 이벤트 전용 payload. 병상/구역 정보 포함 |
| `dto/payload/NurseCallStatusChangedEventPayload` | `/topic/staff/nurse-calls` 상태 변경 이벤트 전용 payload. 처리자 정보 포함 |
| `dto/payload/PatientInquiryEventPayload` | 의료진 문의 관련 이벤트 payload |
| `dto/payload/SafetyStopEventPayload` | `/topic/missions/{missionId}` 안전정지 이벤트 payload |
| `dto/payload/MissionCanceledEventPayload` | `/topic/missions/{missionId}` 및 `/topic/tablets/{tabletId}` 미션 취소 이벤트 payload |
| `enums/WebSocketEventType` | FE 분기용 WebSocket event type enum. `REQUEST_RECEIVED`, `AI_RESPONSE`, `CHAT_MESSAGE_CREATED`, `CONFIRMATION_REQUIRED`, `MISSION_*`, `SAFETY_STOP`, `NURSE_CALL_*`, `INQUIRY_*`, `ERROR` 포함 |
| `publisher/WebSocketPayloadFlattener` | 내부 `WebSocketEvent` envelope의 `eventType + payload`를 외부 WebSocket flat payload로 변환하는 책임 클래스 |
| `publisher/WebSocketEventPublisher` | `SimpMessagingTemplate` 기반 공통 WebSocket publisher. 내부에서는 `WebSocketEvent` envelope를 유지하고, 실제 `convertAndSend(...)` 직전에 flat payload로 변환해 발행한다. 발행 실패 시 boolean false 반환 |
| `publisher/TabletWebSocketPublisher` | `/topic/tablets/{tabletId}` 및 세션 채널 전용 WebSocket event publisher. `REQUEST_RECEIVED`, `AI_RESPONSE`, `CHAT_MESSAGE_CREATED`, `CONFIRMATION_REQUIRED`, `MISSION_CREATED`, `MISSION_CANCELED`, `ERROR`, `NURSE_CALL_CREATED` 발행 지원 |
| `publisher/MissionWebSocketPublisher` | `/topic/missions/{missionId}` 채널 전용 WebSocket event publisher. `MISSION_PROGRESS`, `MISSION_COMPLETED`, `MISSION_FAILED`, `SAFETY_STOP`, `MISSION_CANCELED` 발행 지원 |
| `publisher/NurseCallWebSocketPublisher` | `/topic/tablets/{tabletId}/nurse-calls/{nurseCallId}` 호출 상세 채널 전용 publisher |
| `publisher/StaffNurseCallWebSocketPublisher` | `/topic/staff/nurse-calls` 의료진 공통 호출 채널 전용 publisher |
| `publisher/StaffInquiryWebSocketPublisher` | `/topic/staff/inquiries` 의료진 공통 문의 채널 전용 publisher |
| `publisher/SimpWebSocketEventPublisher` | 기존 이름 호출 호환용 subclass. Spring bean으로 등록하지 않음 |

주의:

- `StaffNurseCallWebSocketPublisher`는 구현되어 있으며 `WebSocketEventPublisher`에 위임을 통해 발행한다.
- `StaffInquiryWebSocketPublisher`도 구현되어 있으며 `WebSocketEventPublisher`에 위임을 통해 발행한다.
- 도메인 흐름(Facade)에서 `RealtimePublisher`를 통해 이벤트를 발행하면 `WebSocketRealtimePublisher`가 적절한 전용 publisher로 분배한다.
- 내부 WebSocket 구조는 `WebSocketEvent(eventId, eventType, occurredAt, payload)` envelope를 유지한다.
- 외부 WebSocket 응답은 `type` 최상위 필드 기반 flat payload로 발행한다.
- 외부 응답에는 `eventType`, `payload`, `data`, `eventId`, `occurredAt`을 포함하지 않는다.
- `MISSION_CANCELED`는 미션 상태가 `CANCELED`로 전이되었음을 알리는 상태 이벤트다.
- `SAFETY_STOP`은 Control PC/Robot 안전정지 상황 이벤트다. `MISSION_CANCELED`와 의미를 합치지 않는다.

## Realtime Package Map

### `realtime`

| 파일 | 역할 |
| --- | --- |
| `event/TabletEvent` | 도메인 계층용 태블릿 실시간 이벤트 record. 태블릿 채널 미션 취소 이벤트 전달에 사용 |
| `event/MissionEvent` | 도메인 계층용 미션 실시간 이벤트 record. 미션 취소 이벤트 전달에 사용 |
| `event/NurseCallEvent` | 도메인 계층용 간호사 호출 실시간 이벤트 record. `nurseCallId`, `tabletId`, `bedStationId`, `roomCode`, `nurseCallStatus`, `priority`, `resolvedBy` 등 포함 |
| `event/InquiryEvent` | 도메인 계층용 문의 실시간 이벤트 record. |
| `event/spring/MissionCanceledSpringEvent` | 미션 취소 도메인 이벤트를 Spring event로 전달 |
| `event/spring/NurseCallCreatedSpringEvent` | 간호사 호출 생성 도메인 이벤트를 Spring event로 전달 |
| `listener/RealtimeEventBridge` | Spring event를 `RealtimePublisher` 호출로 연결하는 bridge |
| `publisher/RealtimePublisher` | 도메인/facade/service가 바라보는 실시간 발행 추상 인터페이스 |
| `publisher/WebSocketRealtimePublisher` | `RealtimePublisher` 구현체. 도메인 이벤트를 내부 WebSocket event type/payload로 변환하고 `common.websocket.publisher.*`에 위임한다. 최종 외부 발행 flat 변환은 `WebSocketEventPublisher`가 담당한다. |

현재 상태:

- `WebSocketRealtimePublisher`가 `RealtimePublisher` 구현체로 등록되어 있다.
- 간호사 호출 생성(`NURSE_CALL_CREATED`)과 상태 변경(`NURSE_CALL_STATUS_CHANGED`) 시 의료진 공통 채널 발행이 연결되어 있다.
- 도메인/facade/service는 topic 문자열을 직접 만들지 않고 `RealtimePublisher` contract를 바라본다.
- `WebSocketRealtimePublisher`는 `SimpMessagingTemplate`을 직접 사용하지 않는다.
- 실제 WebSocket envelope 발행은 기존 `MissionWebSocketPublisher`, `TabletWebSocketPublisher`, `StaffNurseCallWebSocketPublisher`, `WebSocketEventPublisher`에 위임한다.
- 미션 취소 이벤트는 다음 흐름으로 발행된다.

```text
MissionCancelFacade
-> RealtimePublisher
-> WebSocketRealtimePublisher
-> MissionWebSocketPublisher / TabletWebSocketPublisher
-> WebSocketEventPublisher
```

주의:

- `WebSocketRealtimePublisher`는 새 WebSocket 발행 시스템이 아니라 adapter다.
- WebSocket topic 문자열은 `common.websocket.destination.WebSocketDestinations`와 전용 publisher를 통해 관리한다.
- `MISSION_CANCELED`와 `SAFETY_STOP`은 별도 이벤트 의미를 유지한다.

현재 tablet request 흐름 추가 구현:

- `TabletRequestFacade`는 `RealtimePublisher`를 통해 `REQUEST_RECEIVED`, USER/AI `CHAT_MESSAGE_CREATED`, `AI_RESPONSE`, `CONFIRMATION_REQUIRED`, `MISSION_CREATED`를 발행한다.
- `NurseCallFacade`와 `StaffNurseCallFacade`는 `RealtimePublisher`를 통해 간호사 호출 이벤트를 태블릿 및 의료진 채널에 발행한다.
- `CHAT_MESSAGE_CREATED` 외부 payload는 `speaker`, `text`를 사용한다.
- `MISSION_CREATED` 외부 payload는 `taskType`을 포함한다.
- 요청 생성과 mission 생성 시 runtime store 계층으로 `tablet_runtime:{tablet_id}`, `mission_state:{mission_id}`를 갱신한다.

## Control PC Integration Package Map

| Package/File | 역할 |
| --- | --- |
| `client/ControlPcClient` | Spring Boot -> Control PC 작업 요청/긴급정지/health contract |
| `client/FakeControlPcClient` | local/dev/test profile용 Control PC fake 구현 |
| `client/GrpcControlPcClient` | dev/prod profile용 실제 gRPC Control PC client. `GrpcControlBridgeService`의 연결 channel로 SubmitTask 전송 |
| `config/ControlPcConfig`, `ControlPcProperties` | profile별 fake/gRPC Control PC client 설정과 properties |
| `config/GrpcServerConfig` | dev/prod profile에서 gRPC server/service 등록 |
| `config/ControlPcGrpcAuthServerInterceptor` | Control PC gRPC stream 인증 interceptor |
| `dto/ControlTaskCommand` | Control PC 작업 요청 command |
| `dto/EmergencyStopCommand` | Control PC 긴급정지 command |
| `dto/ControlSubmitResult` | Control PC 작업 요청/긴급정지 최종 응답 DTO |
| `dto/ControlHealthResult` | Control PC health 응답 DTO |
| `dto/ControlPcTaskEvent` | Control PC task stream 이벤트 입력 DTO |
| `dto/ControlRequestMapEntry` | `controlRequestId`와 mission/request/session/tablet/robot context 매핑 DTO |
| `service/RobotControlDispatchService` | Control PC 호출, Mission 전이, RobotActionLog 저장, runtime 갱신 |
| `service/ControlPcTaskEventProcessor` | Control PC task event 수신 후 metric 기록, runtime/WebSocket throttle 판단, terminal DB/RobotActionLog/TabletRuntime 처리 |
| `store/ControlRequestMapStore`, `store/RedisControlRequestMapStore` | gRPC controlRequestId와 backend context 매핑 저장 |
| `stream/GrpcControlBridgeService` | Control PC 양방향 gRPC stream 수신, submitTask 전송, 연결/해제 runtime 처리 |
| `mapper/ControlPcMissionWebSocketMapper` | Control PC task event를 미션 WebSocket event type/payload로 변환 |
| `mapper/MappedMissionWebSocketEvent` | mapper가 반환하는 WebSocket event type과 payload 묶음 |

## Agent Package Map

| Package/File | 역할 |
| --- | --- |
| `client/AgentPlanClient` | Spring Boot -> FastAPI Agent `POST /internal/api/v1/agent/plan` 호출 |
| `client/AgentHealthClient` | Spring Boot -> FastAPI Agent `GET /internal/api/v1/agent/health` 호출 |
| `client/AgentSessionMemoryClient` | Spring Boot -> FastAPI Agent `POST /internal/api/v1/agent/memory/session` 세션 메모리 추출 요청 |
| `config/AgentClientConfig` | Agent RestClient 설정 |
| `config/AgentProperties` | Agent baseUrl, internalToken, plan/health/memory path, timeout 설정 |
| `controller/AgentContextToolController` | Agent -> Spring `POST /internal/api/v1/agent-tools/context` |
| `controller/AgentObjectPolicyToolController` | Agent -> Spring `POST /internal/api/v1/agent-tools/object-policy` |
| `facade/AgentContextToolFacade` | 이전 대화, active mission, active nurse call, tablet/mission/nurse-call runtime 조회와 Tool 응답 조립 |
| `converter/AgentContextToolConverter` | Agent context tool 응답 DTO 변환 |
| `service/AgentObjectPolicyToolService` | 물품 정책 tool service contract |
| `service/AgentObjectPolicyToolServiceImpl` | `prohibited_items` 기준 `BLOCKED`, `NOT_BLOCKED`, `UNKNOWN` 반환 |
| `service/AgentPlanActionService` | Agent actionPlan 순차 실행, required action 실패 검증, 실행 결과 context 저장 |
| `service/AgentPlanActionRouter` | `ActionType`별 `AgentPlanActionExecutor` 매핑과 라우팅 |
| `service/SaveRequestMissionActionExecutor` | `SAVE_REQUEST_MISSION` action으로 mission 생성 및 request 상태 변경 |
| `service/StaffMessageActionExecutor` | `SAVE_STAFF_MESSAGE` action으로 patient inquiry 생성 |
| `service/NurseCallActionExecutor` | `TRIGGER_NURSE_CALL` action으로 nurse call 생성 |
| `service/RobotControlActionExecutor` | `INVOKE_CONTROL_PC` action 검증 후 `RobotControlDispatchService`를 통해 `ControlPcClient` 호출 |
| `service/AgentPlanActionExecutionContext` | request/inputType과 action 실행 결과를 후속 action에서 참조하기 위한 context |
| `exception/AgentClientException` | Agent outbound client 예외 |
| `exception/AgentClientFailureType` | Agent client failure type |
| `exception/AgentClientErrorCode` | Agent outbound client error code |
| `exception/AgentToolErrorCode` | Agent Tool API error code |
| `logging/AgentAuditLogger` | Agent 요청/응답 audit 로그와 민감 정보 마스킹 적용 |

Agent DTO:

- request: `AgentPlanRequest`, `AgentContextToolRequest`, `AgentObjectPolicyToolRequest`
- response: `AgentPlanResponse`, `AgentHealthResponse`, `AgentContextToolResponse`, `AgentObjectPolicyToolResponse`
- session memory: `AgentSessionMemoryRequest`

주의:

- `AgentPlanClient`, `AgentHealthClient`는 Backend Controller가 아니다. Backend가 FastAPI Agent를 호출하는 outbound client다.
- Agent Tool API만 Backend가 제공하는 internal API다.
- ActionPlan Router/Executor는 `agent.service` 아래에 있다.
- `INVOKE_CONTROL_PC` executor는 `RobotControlDispatchService`를 통해 `ControlPcClient` contract를 호출한다. local/dev/test에서는 `FakeControlPcClient`가 주입된다.

## Domain Code Map

### `domain.tablet`

역할: 환자 태블릿 홈, setup 인증, 음성 등록, 요청 생성의 진입점.

| 종류 | 파일 |
| --- | --- |
| Controller | `TabletAuthController`, `TabletHomeController`, `TabletVoiceRegistrationController`, `TabletRequestController` |
| Facade | `TabletAuthFacade`, `TabletHomeFacade`, `TabletVoiceRegistrationFacade`, `TabletRequestFacade` |
| Service | `TabletService`, `TabletServiceImpl` |
| Repository | `TabletRepository` |
| Entity/Enum | `Tablet`, `TabletStatus`, `VoiceState` |
| Converter | `TabletAuthConverter`, `TabletHomeConverter`, `TabletVoiceRegistrationConverter`, `TabletRequestConverter` |
| Request DTO | `TabletSetupRequest`, `VoiceRegistrationCompleteRequest`, `PatientRequestCreateRequest`, `QuickPutBackRequest` |
| Response DTO | `TabletSetupResponse`, `TabletHomeResponse`, `VoiceRegistrationCompleteResponse`, `PatientRequestCreateResponse`, `QuickPutBackResponse` |
| Quick action | `QuickPutBackItemSpec` itemCode -> target_item mapper, `QuickPutBackPolicy` user text/realtime ack/timeout/maxRetry policy |

현재 흐름:

- setup 인증: hardwareId/password 확인 후 tablet JWT 발급
- 홈 조회: tablet -> bed station -> patient/robot/session/mission/nurse call context 조립
- 음성 등록 완료: tablet 접근 검증 후 patient voice registration 완료 처리
- 환자 요청 생성: request 생성, chat message user_text 저장 후 Agent health/plan 호출과 actionPlan 실행까지 연결
- 로봇 긴급 정지: 태블릿 기준 active mission 조회 후 Control PC 긴급정지 호출과 Mission `CANCELED` 처리

주의:

- 환자 요청 생성 흐름의 일부 WebSocket 발행은 이미 연결되어 있다.
- `TabletRequestFacade` 이벤트 연결 확장과 Redis runtime 갱신은 현재 구현되어 있다.
- `INVOKE_CONTROL_PC` action은 `ControlPcClient` contract로 연결되며, local/dev/test에서는 `FakeControlPcClient`를 사용한다.
- Agent actionPlan 경로의 `DELIVER_OBJECT`, `RETURN_HOME`은 `SAVE_REQUEST_MISSION` 결과 missionId를 사용하고,
  `EMERGENCY_STOP`은 active missionId를 조회해 Control PC를 호출하는 정책이다.
- 버튼 기반 `POST /api/v1/tablets/{tabletId}/return-home`은 예외적으로 `TabletRequestFacade`가 직접 missionId를 만든 뒤 같은 dispatch/service 계층을 재사용한다.

## Control PC Detail Map

| Package/File | 역할 |
| --- | --- |
| `controlpc/client/ControlPcClient` | Spring이 Control PC 호출에 사용하는 client contract |
| `controlpc/client/FakeControlPcClient` | local/dev/test profile용 fake Control PC client |
| `controlpc/client/GrpcControlPcClient` | dev/prod profile용 실제 gRPC client. 연결된 Control PC stream에 `SubmitTaskRequest` 전송 |
| `controlpc/config/ControlPcConfig`, `ControlPcProperties` | fake/gRPC client bean 및 Control PC 설정 |
| `controlpc/config/GrpcServerConfig` | dev/prod profile용 gRPC server/service 등록 |
| `controlpc/config/ControlPcGrpcAuthServerInterceptor` | gRPC stream token 인증 |
| `controlpc/dto/ControlTaskCommand` | `PICK_AND_DELIVER`, `RETURN_OBJECT_TO_ORIGIN`, `RETURN_HOME` 명령 DTO |
| `controlpc/dto/EmergencyStopCommand` | active mission 긴급 정지 명령 DTO |
| `controlpc/dto/ControlSubmitResult` | Control PC 작업 접수/결과 응답 DTO |
| `controlpc/dto/ControlHealthResult` | Control PC readiness 응답 DTO |
| `controlpc/dto/ControlTaskType` | Control PC 작업 유형. 현재 `PICK_AND_DELIVER`, `RETURN_OBJECT_TO_ORIGIN`, `RETURN_HOME` |
| `controlpc/dto/PointCommand` | Control PC 좌표 전달 DTO |
| `controlpc/dto/RobotTaskDispatchCommand` | 내부 로봇 작업 dispatch command |
| `controlpc/dto/EmergencyStopDispatchCommand` | 내부 긴급정지 dispatch command |
| `controlpc/dto/RobotControlDispatchResult` | Control PC dispatch 결과 |
| `controlpc/dto/ControlRequestMapEntry` | controlRequestId와 mission/request/session/tablet/robot context 매핑 |
| `controlpc/service/RobotControlDispatchService` | Control PC 호출, Mission 전이, RobotActionLog 저장, optional runtime 갱신 |
| `controlpc/service/ControlPcTaskEventProcessor` | Control PC stream event 처리. metric 기록, runtime/WebSocket throttle 판단, terminal DB mission 상태 전이, RobotActionLog 갱신 |
| `controlpc/store/ControlRequestMapStore`, `RedisControlRequestMapStore` | Control PC event의 controlRequestId를 backend context로 복원하기 위한 Redis map |

- `RobotControlDispatchResult`는 Return Home API 응답 추적을 위해 `controlRequestId`를 포함한다.
- `RobotControlDispatchService`는 Return Home dispatch에서 `timeoutSec=60`, `maxRetries=0`, `planOnly=false`, `planMode=execute`를 고정 적용한다.
- `RobotControlDispatchService`는 quick put-back dispatch에서 `task_type=RETURN_OBJECT_TO_ORIGIN`, `target_item=<item mapping>`, `planOnly=false`를 적용하고 `deliveryZone`/`planMode`는 비운다. `robot_id`는 Control PC의 selected robot id 역할을 한다. timeout/maxRetry 정책값은 `QuickPutBackPolicy`에서 command로 전달한다.
| `controlpc/stream/GrpcControlBridgeService` | Control PC openControlChannel stream 수신/전송, 연결 상태와 disconnect 처리 |
| `controlpc/controller/DevGrpcSubmitTaskController` | dev profile 테스트용 `/internal/dev/grpc/submit-task` endpoint |
| `controlpc/policy/RobotAvailabilityPolicy` | 로봇 가용성 검증 정책 (작업/복귀 가능 여부 판단) |

주의:

- 실제 gRPC/protobuf dependency와 stub 구현이 있다. proto 계약은 `src/main/proto/parametric_arm/control/v1/control_task.proto`에 있다.
- gRPC 구현체가 추가되어도 Agent executor는 `ControlPcClient` contract만 호출한다.
- `SubmitTask success=true`는 명령 접수 성공이며 작업 완료는 Control PC event stream으로 판단한다.

### `domain.bedstation`

역할: tablet 기준 병상, 환자, 로봇 매핑 context 조회.

| 종류 | 파일 |
| --- | --- |
| Service | `BedStationService`, `BedStationServiceImpl` |
| Repository | `BedStationRepository` |
| Entity/Enum | `BedStation`, `BedStationStatus` |
| DTO | `BedStationSetupContext`, `BedStationHomeContext` |
| Exception | `BedStationErrorCode` |

주요 method:

- `getBedStationContextByTabletId(String tabletId)`
- `getHomeContextByTabletId(String tabletId)`
- `BedStationRepository.findByTabletId(String tabletId)`

### `domain.patient`

역할: 환자 기준 정보와 입원/음성 등록 상태 관리.

| 종류 | 파일 |
| --- | --- |
| Controller | `StaffPatientController` |
| Facade | `StaffPatientFacade` |
| Service | `PatientService`, `PatientServiceImpl` |
| Repository | `PatientRepository` |
| Entity/Enum | `Patient`, `PatientStatus`, `Sex` |
| Converter | `PatientConverter` |
| DTO | `PatientHomeContext`, `PatientListItemContext`, `PatientListResponse` |
| Exception | `PatientErrorCode` |

주요 method:

- `getHomeContext(Long patientId)`
- `validateAdmittedStatus(Long patientId)`
- `completeVoiceRegistration(Long patientId)`
- `validatePatientExists(Long patientId)`
- `getPatientList(String name)`

현재 `Patient`는 `age`, `sex`, `voiceRegistered`를 포함한다. 의료진 환자 목록 API는 `StaffPatientController`에서 제공한다.

### `domain.session`

역할: 환자 상호작용 session 관리와 세션 대화 내역 조회.

| 종류 | 파일 |
| --- | --- |
| Controller | `SessionMessagesController` |
| Facade | `SessionMessagesFacade` |
| Config | `SessionProperties`, `SessionSchedulingConfig` |
| Service | `SessionService`, `SessionServiceImpl`, `SessionCleanupService`, `SessionCleanupScheduler`, `SessionMemorySyncService` |
| Repository | `SessionRepository` |
| Entity | `Session` |
| Converter | `SessionMessagesConverter` |
| Response DTO | `SessionMessagesResponse` |
| Exception | `SessionErrorCode` |

주요 method:

- `findActiveSession(String tabletId)`
- `getSession(Long sessionId)`
- `getOrCreateSession(Long patientId, String tabletId, Long bedStationId)`
- `endSession(Long sessionId)`
- `findActiveSessions()`
- `SessionRepository.findTopByTabletIdAndEndedAtIsNullOrderByStartedAtDesc(String tabletId)`

주의:

- `SessionCleanupScheduler`는 만료된 active session을 정리한다.
- 세션 종료 시 `SessionMemorySyncService`가 `AgentSessionMemoryClient`를 통해 Agent 세션 메모리 추출을 요청한다.

### `domain.request`

역할: 사용자 요청 대표 상태 저장.

| 종류 | 파일 |
| --- | --- |
| Service | `RequestService`, `RequestServiceImpl`, `RequestActivePolicy` |
| Repository | `RequestRepository` |
| Entity/Enum | `Request`, `RequestStatus` |
| Fallback 조회 | `RequestStatusController`, `RequestStatusFacade`, `RequestStatusConverter`, `RequestStatusResponse` |

주요 method:

- `createRequest(Long sessionId, Long patientId)`
- `hasActiveConversationRequest(Long sessionId)`
- `hasActiveRequestByPatient(Long patientId)` (Deprecated)
- `Request.changeStatus(RequestStatus newStatus)`

주의:

- 사용자 원문은 `requests`가 아니라 `chat_messages.user_text`에 저장한다.
- 요청 상태 조회 API `GET /api/v1/requests/{requestId}`가 구현되어 있다.

### `domain.chatmessage`

역할: 사용자 원문과 AI 응답 저장, 세션 대화 조회, Agent context 조회용 대화 추출.

| 종류 | 파일 |
| --- | --- |
| Service | `ChatMessageService`, `ChatMessageServiceImpl` |
| Repository | `ChatMessageRepository` |
| Entity | `ChatMessage` |

주요 method:

- `createUserMessage(Long requestId, Long sessionId, Long patientId, String userText)`
- `getMessagesBySessionId(Long sessionId)`
- `ChatMessage.respond(String aiResponseText, Intent intent, TaskType taskType)`
- `ChatMessageRepository.findBySessionIdOrderByCreatedAtAsc(Long sessionId)`
- `ChatMessageRepository.findCompletedContextMessages(...)`

주의:

- `chat_messages.request_id`는 unique다.
- AI 응답 갱신 흐름은 `TabletRequestFacade`에서 `ChatMessageService.respondToMessage(...)`로 연결되어 있다.

### `domain.mission`

역할: Agent가 분해한 실행 단위, 미션 상태 조회, 미션 취소 처리.

| 종류 | 파일 |
| --- | --- |
| Controller | `MissionStateController`, `MissionCancelController` |
| Facade | `MissionStateFacade`, `MissionCancelFacade` |
| Service | `MissionService`, `MissionServiceImpl`, `MissionActivePolicy` |
| Repository | `MissionRepository` |
| Entity/Enum | `Mission`, `MissionStatus`, `TaskType`, `Intent`, `InputType` |
| Converter | `MissionStateConverter` |
| Response DTO | `MissionStateResponse` |
| Exception | `MissionErrorCode` |

주요 method:

- `createMission(Long requestId, Long sessionId, TaskType taskType, Intent intent, InputType inputType)`
- `createAgentPlanMission(Long requestId, Long sessionId, InputType inputType)`
- `changeStatus(Mission mission, MissionStatus status)`
- `failMission(Mission mission, String reason)`
- `getMission(Long missionId)`
- `findMission(Long missionId)`
- `hasActiveMission(Long sessionId)`
- `Mission.changeStatus(MissionStatus newStatus)`
- `Mission.fail(String failReason)`
- `MissionRepository.findTopBySessionIdAndMissionStatusInOrderByUpdatedAtDesc(...)`

상태 조회 흐름:

- `MissionStateController` -> `MissionStateFacade`
- `MissionStateFacade`는 `MissionRuntimeStateStore`를 우선 조회한다.
- runtime state가 없거나 만료되면 mission 상태에 따라 오류를 반환한다.

미션 취소 흐름:

- `MissionCancelController` -> `MissionCancelFacade`
- `MissionCancelFacade`는 미션 상태를 `CANCELED`로 전이한다.
- 취소 이벤트는 `RealtimePublisher`를 통해 발행한다.
- 실제 WebSocket 발행은 `WebSocketRealtimePublisher`가 기존 mission/tablet WebSocket publisher에 위임한다.

```text
MissionCancelFacade
-> RealtimePublisher
-> WebSocketRealtimePublisher
-> MissionWebSocketPublisher / TabletWebSocketPublisher
-> WebSocketEventPublisher
```

주의:

- 실제 Redis 연결이 있는 profile에서는 `RedisMissionRuntimeStateStore`가 `mission_state:{mission_id}`를 조회한다.
- 미션 취소 이벤트는 `MISSION_CANCELED`로 발행한다.
- Emergency Stop으로 active mission이 `CANCELED` 처리될 수 있어도 `MISSION_CANCELED`와 `SAFETY_STOP`은 별도 의미를 유지한다.

### `domain.nursecall`

역할: 환자 태블릿 간호사 호출 생성, 의료진 호출 목록/상태 변경.

| 종류 | 파일 |
| --- | --- |
| Controller | `NurseCallController`, `StaffNurseCallController` |
| Facade | `NurseCallFacade`, `StaffNurseCallFacade` |
| Service | `NurseCallService`, `NurseCallServiceImpl`, `NurseCallActivePolicy` |
| Repository | `NurseCallRepository` |
| Entity/Enum | `NurseCall`, `NurseCallPriority`, `NurseCallStatus` |
| Converter | `NurseCallConverter` |
| Request DTO | `CreateNurseCallRequest`, `NurseCallStatusUpdateRequest` |
| Response DTO | `CreateNurseCallResponse`, `NurseCallListResponse`, `NurseCallListItemContext`, `NurseCallStatusUpdateResponse` |
| Exception | `NurseCallErrorCode` |

주요 method:

- `createNurseCall(Long missionId, Long patientId, NurseCallPriority priority)`
- `getNurseCall(Long nurseCallId)`
- `updateNurseCallStatus(Long nurseCallId, NurseCallStatus status, Long staffId)`
- `getNurseCallList(...)`
- `hasActiveNurseCall(Long patientId)`
- `hasActiveEmergencyNurseCall(Long patientId)`
- `NurseCall.changeStatus(NurseCallStatus newStatus, Long staffId)`

현재 흐름:

- 환자 태블릿 직접 호출로 nurse call 생성 가능
- missionId가 없으면 `NurseCallFacade`가 request/mission/chat message 흐름을 준비한다.
- 의료진 목록/상태 변경 API가 구현되어 있다.

주의:

- nurse call runtime store 갱신과 tablet WebSocket 발행은 구현되어 있다.
- 호출 상태 변경 시 환자 공통 태블릿 채널, 호출 상세 채널, 의료진 호출 채널로 실시간 이벤트를 발행한다.

현재 nurse call 추가 구현:

- `NurseCallFacade`는 간호사 호출 생성 후 `NURSE_CALL_CREATED`를 tablet 공통 채널로 발행한다.
- `StaffNurseCallFacade`는 호출 상태 변경 후 `NURSE_CALL_STATUS_CHANGED`를 tablet 공통 채널, 상세 채널, 의료진 공통 채널로 발행한다.
- 생성 시 `nurse_call_state:{nurse_call_id}`와 `tablet_runtime:{tablet_id}`를 갱신한다.
- terminal 상태(`RESOLVED`, `CANCELED`)에서는 `tablet_runtime:{tablet_id}.nurse_call_id=null`, `has_active_nurse_call=false`로 clear한다.

### `domain.patientinquiry`

역할: 의료진 화면에서 환자 문의/불편사항 목록 조회, 상태 변경, 메모 저장.

| 종류 | 파일 |
| --- | --- |
| Controller | `StaffPatientInquiryController` |
| Facade | `StaffPatientInquiryFacade` |
| Service | `PatientInquiryService`, `PatientInquiryServiceImpl` |
| Repository | `PatientInquiryRepository` |
| Entity/Enum | `PatientInquiry`, `InquiryStatus`, `InquiryCategory` |
| Converter | `PatientInquiryConverter` |
| Request DTO | `PatientInquiryStatusUpdateRequest`, `PatientInquiryMemoUpdateRequest` |
| Response DTO | `PatientInquiryListResponse`, `PatientInquiryListItemContext`, `PatientInquiryStatusUpdateResponse`, `PatientInquiryMemoUpdateResponse` |
| Exception | `PatientInquiryErrorCode` |

주요 method:

- `createPatientInquiry(Long missionId, Long patientId, String rawText, String content, InquiryCategory category)`
- `getPatientInquiryList(...)`
- `updatePatientInquiryStatus(Long patientInquiryId, InquiryStatus status, Long staffId)`
- `updatePatientInquiryMemo(Long patientInquiryId, String memoText)`
- `PatientInquiry.changeStatus(InquiryStatus newStatus, Long staffId)`
- `PatientInquiry.updateMemo(String memoText)`

주의:

- `SAVE_STAFF_MESSAGE` action 실행 시 `PatientInquiryService.createPatientInquiry(...)`로 환자 문의를 생성한다.
- actionPlan 안에서 앞선 `SAVE_REQUEST_MISSION` 성공 결과의 missionId를 사용해 문의를 mission에 연결한다.
- 현재는 의료진 조회/상태/메모 API 중심이다.

### `domain.prohibiteditem`

역할: Agent 물품 정책 조회 기준 데이터.

| 종류 | 파일 |
| --- | --- |
| Repository | `ProhibitedItemRepository` |
| Entity/Enum | `ProhibitedItem`, `ProhibitedItemCategory`, `ProhibitedItemStatus` |

주요 method:

- `ProhibitedItemRepository.findByItemNameAndProhibitedItemStatus(...)`

현재 사용처:

- `AgentObjectPolicyToolServiceImpl`

주의:

- 관리자용 금지 물품 CRUD는 없다.

### `domain.robot`

역할: 로봇 기준 정보 조회와 사용 가능 여부 판단.

| 종류 | 파일 |
| --- | --- |
| Service | `RobotService`, `RobotServiceImpl` |
| Repository | `RobotRepository` |
| Entity/Enum | `Robot`, `RobotStatus` |
| DTO | `RobotHomeContext` |

주요 method:

- `isRobotAvailable(String robotId)`
- `getHomeContext(String robotId)`
- `RobotRepository.findBySerialNumber(String serialNumber)`

### `domain.robotactionlog`

역할: Control PC/로봇 실행 결과와 오류 로그 저장 구조.

| 종류 | 파일 |
| --- | --- |
| Repository | `RobotActionLogRepository` |
| Entity/Enum | `RobotActionLog`, `RobotActionType`, `RobotActionResult`, `RobotTaskStatus`, `RobotErrorCode` |

주요 method:

- `RobotActionLog.create(Long missionId, String robotId, RobotActionType actionType)`
- `RobotActionLog.recordResult(...)`
- `RobotActionLog.recordError(...)`

주의:

- Control PC stream final event 처리 시 `ControlPcTaskEventProcessor`가 `RobotActionLogRepository`를 통해 결과/오류를 갱신한다.

### `domain.staff`

역할: 의료진/관리자 계정 기준 정보.

| 종류 | 파일 |
| --- | --- |
| Controller | `StaffAuthController` |
| Facade | `StaffAuthFacade` |
| Service | `StaffService`, `StaffServiceImpl` |
| Repository | `StaffRepository` |
| Entity/Enum | `Staff`, `StaffRole` |
| Converter | `StaffAuthConverter` |
| Request DTO | `StaffLoginRequest`, `StaffRefreshRequest`, `StaffLogoutRequest` |
| Response DTO | `StaffLoginResponse`, `StaffLogoutResponse` |
| Exception | `StaffErrorCode` |

주요 method:

- `StaffAuthFacade.login(StaffLoginRequest request)`
- `StaffAuthFacade.refresh(StaffRefreshRequest request)`
- `StaffAuthFacade.logout(JwtAuthenticationPrincipal principal, StaffLogoutRequest request)`
- `StaffService.getByLoginId(String loginId)`
- `StaffRepository.findByLoginId(String loginId)`

주의:

- Staff 로그인/refresh/logout API가 구현되어 있다.
- refresh token은 `common.security.refresh`, logout access token blacklist는 `common.security.blacklist`를 사용한다.

## API Map

### Backend Provided API

| Method | Endpoint | Controller | Current state |
| --- | --- | --- | --- |
| `POST` | `/api/v1/tablets/auth/setup` | `TabletAuthController` | 구현됨 |
| `GET` | `/api/v1/tablets/{tabletId}/home` | `TabletHomeController` | 구현됨 |
| `PATCH` | `/api/v1/tablets/{tabletId}/voice-registration` | `TabletVoiceRegistrationController` | 구현됨 |
| `POST` | `/api/v1/tablets/{tabletId}/requests` | `TabletRequestController` | 구현됨. Agent plan/action, ChatMessage AI 응답 저장, runtime/WebSocket 발행 연결됨 |
| `POST` | `/api/v1/tablets/{tabletId}/emergency-stop` | `TabletRequestController` | 구현됨 |
| `POST` | `/api/v1/tablets/{tabletId}/return-home` | `TabletRequestController` | 구현됨. Agent/actionPlan 없이 request/mission 생성 후 Control PC `RETURN_HOME` dispatch |
| `POST` | `/api/v1/tablets/{tabletId}/quick-actions/put-back` | `TabletRequestController` | 구현됨. Agent/actionPlan 없이 request/chatMessage/mission 생성, 기존 tablet realtime 이벤트 발행 후 Control PC `RETURN_OBJECT_TO_ORIGIN` dispatch |
| `POST` | `/api/v1/tablets/{tabletId}/nurse-calls` | `NurseCallController` | 구현됨 |
| `GET` | `/api/v1/sessions/{sessionId}/messages` | `SessionMessagesController` | 구현됨 |
| `GET` | `/api/v1/missions/{missionId}/state` | `MissionStateController` | 구현됨. Redis runtime store 구현체 추가됨 |
| `GET` | `/api/v1/requests/{requestId}` | `RequestStatusController` | 구현됨. tablet token 인증 필요 |
| `POST` | `/api/v1/missions/{missionId}/cancel` | `MissionCancelController` | 구현됨. `MISSION_CANCELED` WebSocket 발행 연결됨 |
| `GET` | `/api/v1/staff/nurse-calls` | `StaffNurseCallController` | 구현됨 |
| `PATCH` | `/api/v1/staff/nurse-calls/{nurseCallId}/status` | `StaffNurseCallController` | 구현됨 |
| `GET` | `/api/v1/staff/inquiries` | `StaffPatientInquiryController` | 구현됨 |
| `PATCH` | `/api/v1/staff/inquiries/{patientInquiryId}/status` | `StaffPatientInquiryController` | 구현됨 |
| `PATCH` | `/api/v1/staff/inquiries/{patientInquiryId}/memo` | `StaffPatientInquiryController` | 구현됨 |
| `POST` | `/api/v1/staff/auth/login` | `StaffAuthController` | 구현됨 |
| `POST` | `/api/v1/staff/auth/refresh` | `StaffAuthController` | 구현됨 |
| `POST` | `/api/v1/staff/auth/logout` | `StaffAuthController` | 구현됨 |
| `GET` | `/api/v1/staff/patients` | `StaffPatientController` | 구현됨 |
| `POST` | `/internal/api/v1/agent-tools/context` | `AgentContextToolController` | 구현됨 |
| `POST` | `/internal/api/v1/agent-tools/object-policy` | `AgentObjectPolicyToolController` | 구현됨 |
| `POST` | `/internal/dev/grpc/submit-task` | `DevGrpcSubmitTaskController` | dev profile 테스트용 |

### Missing Backend API

현재 기준 이번 태블릿 WebSocket dev 연동 범위에서 추가로 빠진 필수 backend API는 없다.

### Backend Outbound Agent API

| Method | Endpoint | Client | Direction |
| --- | --- | --- | --- |
| `POST` | `/internal/api/v1/agent/plan` | `AgentPlanClient` | Spring Boot -> FastAPI Agent |
| `GET` | `/internal/api/v1/agent/health` | `AgentHealthClient` | Spring Boot -> FastAPI Agent |
| `POST` | `/internal/api/v1/agent/memory/session` | `AgentSessionMemoryClient` | Spring Boot -> FastAPI Agent |

## Main Flow Map

### 태블릿 setup 인증

```text
TabletAuthController
-> TabletAuthFacade
-> TabletService.getActiveTablet
-> BedStationService.getBedStationContextByTabletId
-> JwtProvider.issueTabletToken
-> TabletAuthConverter
```

### 환자 홈 조회

```text
TabletHomeController
-> TabletHomeFacade
-> TabletService.getActiveTablet
-> BedStationService.getHomeContextByTabletId
-> PatientService.getHomeContext
-> RobotService.getHomeContext
-> SessionService.findActiveSession
-> MissionService.hasActiveMission(sessionId)
-> NurseCallService.hasActiveNurseCall(patientId)
-> TabletHomeConverter
```

### 환자 요청 생성

```text
TabletRequestController
-> TabletRequestFacade
-> TabletService.getActiveTablet
-> BedStationService.getHomeContextByTabletId
-> PatientService.validateAdmittedStatus
-> SessionService.getOrCreateSession
-> RequestService.hasActiveConversationRequest(sessionId)
-> RequestService.createRequest
-> ChatMessageService.createUserMessage
-> AgentHealthClient.isAgentReady
-> RequestService.changeStatus(AI_PROCESSING)
-> AgentPlanClient.call
-> AgentPlanActionService.execute
-> AgentPlanActionRouter
-> AgentPlanActionExecutor implementations
-> TabletRequestFacade.completeRequestAfterAgentPlan
-> TabletRequestConverter
```

현재 Agent Plan 호출과 actionPlan 실행은 연결되어 있다.

actionPlan 실행 세부 흐름:

```text
AgentPlanActionService
-> AgentPlanActionRouter
-> SaveRequestMissionActionExecutor
   -> MissionService.createMission
   -> RequestService.changeStatus(PARSED)
   -> RequestService.changeStatus(ACTION_PLANNED)
-> StaffMessageActionExecutor
   -> PatientInquiryService.createPatientInquiry
-> NurseCallActionExecutor
   -> NurseCallService.createNurseCall
-> RobotControlActionExecutor
   -> RobotControlDispatchService
   -> ControlPcClient
   -> Mission READY/IN_PROGRESS 전이 또는 긴급정지 CANCELED 전이
   -> RobotActionLogRepository
```

후속 action은 `AgentPlanActionExecutionContext`에 저장된 이전 성공 결과를 참조한다. 현재 `SAVE_STAFF_MESSAGE`,
`TRIGGER_NURSE_CALL`은 `SAVE_REQUEST_MISSION`의 resultRefId를 missionId로 사용한다. `INVOKE_CONTROL_PC`도
Agent actionPlan 경로의 `DELIVER_OBJECT`, `RETURN_HOME`에서는 같은 방식으로 missionId를 참조하고, `EMERGENCY_STOP`에서는 runtime/DB 기준
active missionId를 조회해야 한다.

버튼 기반 `POST /api/v1/tablets/{tabletId}/return-home`은 이 규칙의 예외로, Agent action result 대신 Spring이 직접 생성한 missionId를 사용한다.

### Agent context tool

```text
AgentContextToolController
-> AgentContextToolFacade
-> SessionRepository
-> ChatMessageRepository.findCompletedContextMessages
-> TabletRuntimeStateStore optional lookup
-> MissionRuntimeStateStore optional lookup
-> NurseCallRuntimeStateStore optional lookup
-> MissionRepository / NurseCallRepository fallback lookup
```

### Agent object policy tool

```text
AgentObjectPolicyToolController
-> AgentObjectPolicyToolServiceImpl
-> SessionRepository access validation
-> ProhibitedItemRepository.findByItemNameAndProhibitedItemStatus
-> BLOCKED / NOT_BLOCKED / UNKNOWN response
```

### 세션 정리와 Agent memory 동기화

```text
SessionCleanupScheduler
-> SessionCleanupService.cleanupExpiredSessions
-> SessionService.findActiveSessions
-> ChatMessageService.findLastActivityAt
-> SessionService.endSession
-> SessionMemorySyncService.requestMemoryExtraction
-> AgentSessionMemoryClient
```

### 미션 상태 조회

```text
MissionStateController
-> MissionStateFacade
-> MissionService.getMission
-> MissionRuntimeStateStore optional lookup
-> TabletRuntimeStateStore optional access check
-> RobotService.getHomeContext
-> MissionStateConverter
```

### 미션 취소

```text
MissionCancelController
-> MissionCancelFacade
-> MissionService.findMission / getMission
-> Mission.changeStatus(CANCELED) 또는 MissionService 상태 전이
-> RealtimePublisher
-> WebSocketRealtimePublisher
-> MissionWebSocketPublisher.publishCanceled
-> TabletWebSocketPublisher.missionCanceled
-> WebSocketEventPublisher
```

현재 미션 취소 flow는 `MISSION_CANCELED` WebSocket event 발행까지 연결되어 있다.

- `MissionCancelFacade -> RealtimePublisher -> WebSocketRealtimePublisher -> Tablet/MissionWebSocketPublisher -> WebSocketEventPublisher` 흐름은 유지된다.
- 최종 외부 WebSocket JSON은 `WebSocketPayloadFlattener`를 통해 flat payload로 변환되어 발행된다.

주의:

- 미션 취소는 DB Mission 상태가 `CANCELED`로 전이되었음을 알리는 상태 이벤트다.
- Emergency Stop으로 active mission이 `CANCELED` 처리될 수 있어도, `SAFETY_STOP`과 `MISSION_CANCELED`는 별도 이벤트 의미를 유지한다.

### 간호사 호출 생성

```text
NurseCallController
-> NurseCallFacade
-> TabletService / BedStationService / PatientService
-> SessionService
-> NurseCallService.hasActiveNurseCall
-> MissionService 또는 RequestService/ChatMessageService/MissionService
-> NurseCallService.createNurseCall
-> NurseCallConverter
```

### 의료진 호출 목록/상태 변경

```text
StaffNurseCallController
-> StaffNurseCallFacade
-> NurseCallService
-> NurseCallConverter
```

### 의료진 문의 목록/상태/메모

```text
StaffPatientInquiryController
-> StaffPatientInquiryFacade
-> PatientInquiryService
-> PatientInquiryConverter
```

### 의료진 인증

```text
StaffAuthController
-> StaffAuthFacade
-> StaffService.getByLoginId
-> JwtProvider.issueStaffToken
-> StaffRefreshTokenStore
-> StaffTokenBlacklistStore
-> StaffAuthConverter
```

### 의료진 환자 목록 조회

```text
StaffPatientController
-> StaffPatientFacade
-> PatientService.getPatientList
-> PatientConverter
```

### Control PC gRPC stream event 처리

```text
GrpcControlBridgeService.openControlChannel
-> ControlPcTaskEventProcessor.process
-> ControlRequestMapStore optional lookup
-> MissionRuntimeStateStore / RobotRuntimeStateStore / TabletRuntimeStateStore optional update
-> ControlPcMissionWebSocketMapper
-> MissionWebSocketPublisher
-> RobotActionLogRepository
-> MissionService 상태 전이
```

## Test Map

현재 테스트는 단위 테스트와 일부 Spring MVC/Security 테스트 중심이다.

| 영역 | 주요 테스트 |
| --- | --- |
| Application | `ProjectApplicationTest` |
| Agent client/tool | `AgentPlanClientTest`, `AgentHealthClientTest`, `AgentSessionMemoryClientTest`, `AgentContextToolControllerTest`, `AgentContextToolFacadeTest` |
| Agent action execution | `AgentPlanActionServiceTest`, `AgentPlanActionRouterTest`, `AgentPlanActionExecutorTest`, `AgentPlanActionLinkedExecutorTest`, `SaveRequestMissionActionExecutorTest`, `NurseCallActionExecutorTest`, `StaffMessageActionExecutorTest` |
| Security/CORS/JWT | `SecurityConfigTest`, `CorsConfigTest`, `JwtProviderTest`, `JwtChannelInterceptorTest`, `TabletSubscriptionChannelInterceptorTest`, `MissionSubscriptionChannelInterceptorTest`, `StaffSubscriptionChannelInterceptorTest`, `WebSocketStompErrorHandlerTest`, `RedisStaffRefreshTokenStoreTest` |
| Exception | `GlobalExceptionHandlerTest` |
| Entity state machine | `RequestStatusTest`, `RequestTest`, `MissionStatusTest`, `MissionTest`, `NurseCallTest` |
| Domain service | `TabletServiceImplTest`, `PatientServiceImplTest`, `BedStationServiceImplTest`, `SessionServiceImplTest`, `SessionCleanupServiceTest`, `SessionMemorySyncServiceTest`, `MissionServiceImplTest`, `NurseCallServiceImplTest`, `PatientInquiryServiceImplTest`, `ChatMessageServiceImplTest` |
| Facade | `TabletRequestFacadeTest`, `MissionStateFacadeTest`, `MissionCancelFacadeTest`, `SessionMessagesFacadeTest`, `NurseCallFacadeTest`, `StaffNurseCallFacadeTest`, `StaffPatientInquiryFacadeTest`, `StaffAuthFacadeTest` |
| Controller | `TabletAuthControllerTest`, `TabletVoiceRegistrationControllerTest`, `TabletRequestControllerTest`, `RequestStatusControllerTest` |
| WebSocket | `WebSocketConnectionTest`, `WebSocketDestinationsTest`, `SimpWebSocketEventPublisherTest`, `WebSocketEventPublisherTest`, `WebSocketPayloadFlattenerTest`, `TabletWebSocketPublisherTest`, `MissionWebSocketPublisherTest`, `NurseCallWebSocketPublisherTest`, `StaffNurseCallWebSocketPublisherTest`, `StaffInquiryWebSocketPublisherTest`, `WebSocketRealtimePublisherTest`, `NurseCallStatusChangeRealtimeTest`, `WebSocketEventTypeTest` |
| Control PC | `FakeControlPcClientTest`, `GrpcControlPcClientMappingTest`, `GrpcControlBridgeServiceTest`, `ControlPcGrpcAuthServerInterceptorTest`, `ControlPcMissionWebSocketMapperTest`, `RobotAvailabilityPolicyTest`, `RobotControlDispatchServiceTest`, `ControlPcTaskEventProcessorTest` |
| Redis Runtime | `RedisMissionRuntimeStateStoreTest`, `RedisTabletRuntimeStateStoreTest`, `RedisNurseCallRuntimeStateStoreTest`, `RedisRobotRuntimeStateStoreTest` |

최근 검증된 WebSocket/Realtime 관련 테스트:

```text
./gradlew compileJava
./gradlew test --tests "*MissionWebSocketPublisherTest"
./gradlew test --tests "*WebSocketRealtimePublisherTest"
./gradlew test --tests "*MissionCancelFacadeTest"
./gradlew test --tests "*WebSocketEventPublisherTest"
./gradlew test --tests "*ControlPcMissionWebSocketMapperTest"
./gradlew test --tests "*WebSocketConnectionTest"
./gradlew test --tests "*WebSocketStompErrorHandlerTest"
./gradlew test --tests "*MissionSubscriptionChannelInterceptorTest"
```

## Known Gaps

2026-05-13 현재 남은 gap:

- Control PC gRPC 통신은 구현되어 있으나 실제 하드웨어/Control PC와의 end-to-end 운영 검증은 문서상 별도 확인이 필요하다.
- Control PC stream event 처리 경로는 runtime/WebSocket/DB mission/RobotActionLog까지 연결되어 있으나, 실제 장비 error code와 task status vocabulary가 바뀌면 `ControlPcMissionWebSocketMapper`, `ControlPcTaskEventProcessor`를 함께 갱신해야 한다.
- Staff 계정 생성/관리 CRUD는 없다. 현재 Staff API는 login/refresh/logout 중심이다.
- 금지 물품 관리자 CRUD는 없다.
- Agent session memory 요청 client와 세션 cleanup 연동은 있으나, Agent 쪽 memory 추출 결과를 Backend에서 조회/저장하는 구조는 없다.

완료된 구조:

- gRPC/protobuf dependency와 `control_task.proto` 추가됨
- `GrpcControlPcClient`, `GrpcControlBridgeService`, `ControlPcTaskEventProcessor` 구현됨
- Control PC stream event 수신 flow에서 MissionRuntime/RobotRuntime/TabletRuntime 갱신 연결됨
- Control PC stream event 수신 flow에서 mission WebSocket publisher 호출 연결됨
- StreamTaskEvents 기반 진행/완료/실패/취소/안전정지 event와 RobotActionLog 저장 연결됨
- `GET /api/v1/requests/{requestId}` 구현됨
- 환자 요청 생성 이후 Redis runtime 갱신과 WebSocket 발행 구현됨
- `responseText` ChatMessage 저장 구현됨
- staff nurse-call/inquiry 전용 publisher 클래스 구현됨
- Staff login/refresh/logout API flow 구현됨
- 의료진 환자 목록 API 구현됨

## Duplicate Prevention Rules

- `common`과 별개로 `global` 패키지를 만들지 않는다.
- `patientinquiry`와 별개로 `inquiry` 패키지를 만들지 않는다.
- `chatmessage`, `bedstation`, `robotactionlog`, `prohibiteditem`, `nursecall`처럼 현재 붙여 쓰는 도메인명을 유지한다.
- Runtime 관련 코드는 현재 `common.runtime`을 먼저 확인한다.
- Agent Plan API를 Backend Controller로 만들지 않는다. 현재 구조에서는 `AgentPlanClient`가 outbound 호출한다.
- Agent Tool API는 `agent.controller` 아래 기존 Controller를 확장한다.
- WebSocket topic 문자열은 비즈니스 Facade/Service에 직접 흩뿌리지 않는다. `RealtimePublisher` contract와 `common.websocket.publisher.*`를 먼저 확인한다.
- 도메인/facade/service에서 직접 `SimpMessagingTemplate`을 사용하지 않는다.
- 도메인 실시간 이벤트를 WebSocket으로 연결해야 할 때는 `realtime.publisher.WebSocketRealtimePublisher`를 먼저 확인한다.
- gRPC stub을 Facade/Service에서 직접 사용하지 않는다. `controlpc` client contract를 먼저 만든다.
- Entity를 API response로 직접 반환하지 않는다. 기존 converter/DTO 패턴을 따른다.

## Monitoring / Observability Code Map

| 영역 | 파일 |
| --- | --- |
| Prometheus dependency | `Backend/build.gradle.kts` |
| Actuator exposure | `Backend/src/main/resources/application.yml`, `application-dev.yml`, `application-test.yml` |
| Security public paths | `Backend/src/main/resources/application.yml`, `application-test.yml` |
| Agent metrics | `Backend/src/main/java/com/armi/project/common/monitoring/AgentMetricsRecorder.java` |
| Control PC metrics | `Backend/src/main/java/com/armi/project/common/monitoring/ControlPcMetricsRecorder.java` |
| Agent audit logging | `Backend/src/main/java/com/armi/project/agent/logging/AgentAuditLogger.java` |
| Sensitive masking | `Backend/src/main/java/com/armi/project/common/logging/SensitiveLogMasker.java` |
| Agent metric/log call site | `Backend/src/main/java/com/armi/project/agent/client/AgentPlanClient.java` |
| Agent health metric call site | `Backend/src/main/java/com/armi/project/agent/client/AgentHealthClient.java` |
| Control PC stream metric call site | `Backend/src/main/java/com/armi/project/controlpc/stream/GrpcControlBridgeService.java` |
| ControlTaskEvent metric call site | `Backend/src/main/java/com/armi/project/controlpc/service/ControlPcTaskEventProcessor.java` |
