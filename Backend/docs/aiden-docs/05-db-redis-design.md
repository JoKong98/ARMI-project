# DB / Redis Design

## Purpose

Backend에서 PostgreSQL과 Redis가 각각 어떤 데이터를 책임지는지 정리한다.

- PostgreSQL: 영속 데이터, 이력, 최종 대표 상태의 기준 저장소
- Redis: 현재 화면/제어 흐름에 필요한 runtime state, Control PC 연결 보조 정보, staff 인증 토큰 보조 저장소

이 문서는 2026-05-13 현재 코드와 Control PC gRPC disconnect 구현 기준이다.

## Current Implementation Summary

Backend는 Flyway migration으로 PostgreSQL schema를 관리하고, JPA Entity는 대부분 FK 객체 관계가 아니라 scalar id 컬럼으로 매핑한다. Redis는 hash가 아니라 `StringRedisTemplate.opsForValue()`에 JSON 문자열을 저장한다.

현재 구현된 Redis key는 아래 7개다.

- `tablet_runtime:{tabletId}`
- `mission_state:{missionId}`
- `robot_status:{robotId}`
- `nurse_call_state:{nurseCallId}`
- `control_request_map:{controlRequestId}`
- `staff_auth:refresh:{sha256(refreshToken)}`
- `staff_auth:blacklist:{jti}`

아래 key는 아이디어로만 남아 있고 현재 코드에는 store/model/update 로직이 없다.

- `stt_partial:{sessionId}`
- `answer_payload:{sessionId}`
- `chat_buffer:{sessionId}`
- `request_runtime:{requestId}`
- `patient_inquiry_state:{patientInquiryId}`

## PostgreSQL

### Configuration

- `application-dev.yml`: `jdbc:postgresql://${DB_HOST:postgres}:${DB_PORT:5432}/${DB_NAME:armi_dev}`
- `application-prod.yml`: `DB_URL`, `DB_USERNAME`, `DB_PASSWORD` 환경변수 사용
- `application.yml`: `spring.jpa.hibernate.ddl-auto=none`
- Flyway: `classpath:db/migration`
- Test profile: JPA/DataSource/Redis auto configuration 제외

### Migrations

| version | file | role |
| --- | --- | --- |
| V1 | `V1__init_schema.sql` | 전체 초기 schema, FK, index 생성 |
| V2 | `V2__dev_seed_data.sql` | dev seed data |
| V3 | `V3__add_patient_demographics.sql` | `patients.age`, `patients.sex` 추가 |
| V4 | `V4__add_session_active_unique_constraint.sql` | active session tablet 중복 방지 unique partial index 추가 |

### Tables

| table | role | main enum/status columns |
| --- | --- | --- |
| `patients` | 환자 기본 정보, 입원/퇴원 상태, 음성 등록 여부 | `patient_status`, `sex` |
| `tablets` | 병상에 붙는 태블릿 장비 정보 | `tablet_status` |
| `robots` | 로봇 장비 등록/운영 가능 상태 | `robot_status` |
| `staff` | 의료진/관리자 로그인 계정 | `role` |
| `bed_stations` | 병실/침상과 tablet/robot/patient 매핑 | `bed_station_status` |
| `sessions` | 태블릿에서 열린 환자 대화 세션 | 없음 |
| `requests` | 환자 요청 1건의 처리 상태 | `request_status` |
| `missions` | Agent가 해석한 실행 단위 | `task_type`, `intent`, `input_type`, `mission_status` |
| `chat_messages` | 사용자 발화와 AI 응답 저장 | `intent`, `task_type` |
| `nurse_calls` | 간호사 호출 이력/상태 | `priority`, `nurse_call_status` |
| `patient_inquiries` | 의료진에게 남기는 환자 문의/불편사항 | `category`, `inquiry_status` |
| `robot_action_logs` | Control PC 요청/응답, 로봇 작업 결과 로그 | `action_type`, `result`, `task_status`, `error_code` |
| `prohibited_items` | Agent object-policy에서 조회하는 금지 물품 | `category`, `prohibited_item_status` |

### PostgreSQL Role Boundary

`robots.robot_status`는 장비 등록/운영 가능 상태다. 실시간 연결 상태나 작업 가능 여부는 DB가 아니라 Redis `robot_status:{robotId}.robotStatus`의 `RobotRuntimeStatus`가 기준이다.

`missions.mission_status`는 영속 대표 상태다. Control PC 세부 task 진행 단계는 DB 대표 상태와 합치지 않고 Redis `mission_state.taskStatus`, WebSocket payload, `robot_action_logs.task_status`로 보조 기록한다.

`robot_action_logs`는 Control PC submit 결과와 최종 task event 결과를 남긴다. Redis 장애가 있더라도 운영 이력은 이 테이블에 남는 것이 목표다.

## Redis

### Configuration

- `application-dev.yml`: `spring.data.redis.host=${REDIS_HOST:redis}`, `port=${REDIS_PORT:6379}`, `password=${REDIS_PASSWORD:change-me}`
- `application-prod.yml`: `REDIS_HOST`, `REDIS_PORT`
- `application-test.yml`: Redis auto configuration 제외
- Redis store bean은 대부분 `@ConditionalOnBean(StringRedisTemplate.class)` 조건을 가진다.

Redis store는 `ObjectProvider`로 optional 처리된다. Redis 갱신 실패는 대체로 warn log만 남기고 DB transaction이나 요청 처리를 중단하지 않는 방향이다.

### Serialization

`RedisRuntimeStateStoreSupport`가 `ObjectMapper`로 record model을 JSON 문자열로 직렬화한다.

- read: `redisTemplate.opsForValue().get(key)`
- write without TTL: `redisTemplate.opsForValue().set(key, json)`
- write with TTL: `redisTemplate.opsForValue().set(key, json, ttl)`

현재 Redis 자료구조는 Hash/List가 아니라 String value(JSON)다.

## Runtime Keys

### `tablet_runtime:{tabletId}`

구현 파일:

- `RedisTabletRuntimeStateStore`
- `TabletRuntimeState`
- `UpdateTabletRuntimeStateCommand`

TTL: 없음

역할:

- 태블릿/Agent context에서 현재 session, mission, nurse call 활성 여부를 빠르게 조회한다.
- `TabletHomeFacade`는 Redis가 있으면 `hasActiveMission`, `hasActiveNurseCall`을 Redis에서 읽고, Redis store가 없으면 DB 조회로 fallback한다.

주요 필드:

- `tabletId`
- `patientId`
- `bedStationId`
- `robotId`
- `sessionId`
- `missionId`
- `nurseCallId`
- `hasActiveSession`
- `hasActiveMission`
- `hasActiveNurseCall`
- `updatedAt`

주요 갱신 지점:

- `TabletRequestFacade`: 요청/mission 생성 후 session/mission 활성 상태 반영
- `NurseCallFacade`: 간호사 호출 생성 후 `nurseCallId`, `hasActiveNurseCall=true`
- `StaffNurseCallFacade`: terminal 상태가 되면 active nurse call 해제
- `MissionCancelFacade`, `ControlPcTaskEventProcessor`, `RobotControlDispatchService`: mission 종료/취소/실패 시 mission 해제
- `SessionCleanupService`: session cleanup 시 active session 해제

### `mission_state:{missionId}`

구현 파일:

- `RedisMissionRuntimeStateStore`
- `MissionRuntimeState`
- `UpdateMissionRuntimeStateCommand`

TTL:

- non-terminal: 없음
- terminal(`COMPLETED`, `FAILED`, `CANCELED`, `FALLBACK`, `POLICY_BLOCKED`): 30분

역할:

- mission 진행 화면과 Control PC event 처리 상태를 저장한다.
- DB `missions`는 최종/영속 대표 상태가 기준이고, Redis는 현재 step/progress/message/error를 담는다.

주요 필드:

- `missionId`, `requestId`, `sessionId`, `patientId`
- `tabletId`, `bedStationId`, `robotId`
- `intent`, `missionStatus`
- `requestedTarget`
- `currentStep`, `progressPercent`, `etaSeconds`, `stepList`
- `taskStatus`, `message`, `errorCode`, `retryCount`, `failReason`
- `updatedAt`

주요 갱신 지점:

- `TabletRequestFacade`: mission 생성 후 초기 runtime 생성
- `ControlPcTaskEventProcessor`: Control PC `task_event`를 받아 진행/최종 상태 반영
- `RobotControlDispatchService`: emergency stop 성공 시 `missionStatus=CANCELED`, `taskStatus=SAFETY_STOP`
- `MissionCancelFacade`: 사용자 mission cancel 시 `CANCELED` 반영
- `ControlPcTaskEventProcessor.handleRobotDisconnected`: gRPC stream disconnect 중 진행 mission이 있으면 `FAILED` 반영

Control PC disconnect 반영:

```json
{
  "missionStatus": "FAILED",
  "taskStatus": "FAILED",
  "currentStep": "grpc_disconnected",
  "message": "로봇 제어 PC 연결이 끊겼습니다.",
  "errorCode": "ROBOT_DISCONNECTED",
  "failReason": "로봇 제어 PC 연결이 끊겼습니다."
}
```

### `robot_status:{robotId}`

구현 파일:

- `RedisRobotRuntimeStateStore`
- `RobotRuntimeState`
- `UpdateRobotRuntimeStateCommand`

TTL:

- 일반 runtime 상태: 5분
- `RobotRuntimeStatus.OFFLINE`: TTL 없음

역할:

- 로봇이 지금 다음 작업을 받을 수 있는지 판단하는 runtime 기준이다.
- DB `robots.robot_status`는 등록/운영 상태이고, Redis `RobotRuntimeStatus`가 실제 작업 가능 여부를 결정한다.

주요 필드:

- `robotId`
- `robotStatus`
- `currentMissionId`
- `lastTaskStatus`
- `lastErrorCode`
- `lastSeenAt`

주요 갱신 지점:

- `GrpcControlBridgeService`: Control PC가 gRPC stream으로 connect하면 `IDLE` 초기화
- `GrpcControlBridgeService.onError/onCompleted`: channel 제거 후 disconnect 처리 위임
- `ControlPcTaskEventProcessor.handleRobotDisconnected`: `OFFLINE`, `lastTaskStatus=FAILED`, `lastErrorCode=ROBOT_DISCONNECTED`
- `RobotControlDispatchService`: 작업 dispatch 시 `EXECUTING` 또는 `RETURNING_HOME`, 실패 시 `ERROR`, emergency stop 성공 시 `STOPPED`
- `ControlPcTaskEventProcessor`: 최종 event에서 `COMPLETED -> IDLE`, `FAILED/HW_ERROR -> ERROR`, `CANCELED/SAFETY_STOP -> STOPPED`

작업 가능 정책:

- 일반 배송 task(`DELIVER_OBJECT`): `IDLE`만 허용
- `RETURN_HOME`: `IDLE`, `STOPPED`, `ERROR`, `UNKNOWN` 허용
- `RETURNING_HOME`: 이미 복귀 중
- `EXECUTING`: busy
- `OFFLINE`: `ROBOT_DISCONNECTED`로 차단
- `EMERGENCY_STOP`: availability 검사는 우회하지만 stream이 없으면 `ROBOT_DISCONNECTED`로 즉시 실패

OFFLINE 유지 정책:

- gRPC stream `onError` 또는 `onCompleted` 발생 시 `robot_status:{robotId}.robotStatus=OFFLINE` 저장
- `OFFLINE`은 5분 heartbeat TTL로 사라지지 않는다.
- 재연결 connect 또는 이후 정상 `IDLE` event/update 전까지 OFFLINE 상태를 유지한다.
- 진행 중 mission이 식별되면 MVP 기준 즉시 mission을 `FAILED`로 처리한다.

### `nurse_call_state:{nurseCallId}`

구현 파일:

- `RedisNurseCallRuntimeStateStore`
- `NurseCallRuntimeState`
- `UpdateNurseCallRuntimeStateCommand`

TTL:

- non-terminal: 없음
- terminal(`RESOLVED`, `CANCELED`): 30분

역할:

- 간호사 호출의 현재 상태를 Agent context와 tablet/staff 화면 보조 정보로 제공한다.
- 영속 기준은 DB `nurse_calls`다.

주요 필드:

- `nurseCallId`
- `missionId`
- `patientId`
- `bedStationId`
- `priority`
- `nurseCallStatus`
- `resolvedBy`
- `createdAt`
- `resolvedAt`
- `updatedAt`

### `control_request_map:{controlRequestId}`

구현 파일:

- `RedisControlRequestMapStore`
- `ControlRequestMapEntry`

TTL: 2시간

역할:

- Spring이 Control PC로 보낸 `controlRequestId`와 내부 `missionId`를 연결한다.
- Control PC event에 `missionId`가 없거나 0이면 이 key로 mission context를 복원한다.

주요 필드:

- `controlRequestId`
- `missionId`
- `requestId`
- `sessionId`
- `tabletId`
- `patientId`
- `bedStationId`
- `robotId`
- `createdAt`

주요 갱신/조회 지점:

- `RobotControlDispatchService`: robot task dispatch, emergency stop 전 저장
- `ControlPcTaskEventProcessor`: task event 처리 시 조회

### `staff_auth:refresh:{sha256(refreshToken)}`

구현 파일:

- `RedisStaffRefreshTokenStore`
- `StaffRefreshTokenSession`

TTL: `app.jwt.staff-refresh-expiration-seconds`

역할:

- staff refresh token session 저장
- token 원문은 key로 쓰지 않고 SHA-256 hash를 suffix로 사용한다.
- `consume()`은 `getAndDelete()`로 refresh token rotation 흐름을 지원한다.

### `staff_auth:blacklist:{jti}`

구현 파일:

- `RedisStaffTokenBlacklistStore`

TTL: access token 잔여 만료 시간

역할:

- staff logout 시 access token `jti`를 blacklist로 저장한다.
- value는 `"logout"`이고, 검증은 key 존재 여부로 한다.

## Data Flow

### Robot Control

1. `RobotControlDispatchService`가 Redis `robot_status:{robotId}`로 작업 가능 여부를 확인한다.
2. 일반 배송 task는 `RobotRuntimeStatus.IDLE`일 때만 통과한다.
3. mission을 `READY -> IN_PROGRESS`로 전이한다.
4. `control_request_map:{controlRequestId}`를 저장한다.
5. Control PC로 `OpenControlChannel` stream을 통해 `SpringMessage.submit_task`를 전송한다.
6. submit 결과를 `robot_action_logs`에 기록하고 Redis `robot_status`를 갱신한다.
7. 이후 Control PC `ControlPcMessage.task_event`는 `ControlPcTaskEventProcessor`가 받아 `mission_state`, DB `missions`, `robot_action_logs`, `tablet_runtime`, `robot_status`, WebSocket event를 갱신한다.

### Robot Mission Failure Safety Net

- `RobotMissionTimeoutScheduler`는 `robot_action_logs.created_at` 기준으로 제한 시간을 넘긴 활성 로봇 작동 미션만 조회한다.
- 대상은 `task_type=ROBOT_ACTION`, `intent IN (DELIVER_OBJECT, RETURN_OBJECT_TO_ORIGIN, RETURN_HOME)`, `mission_status IN (READY, IN_PROGRESS)`인 미션이다.
- `SMALL_TALK`, `INFO_REQUEST`, `STAFF_MESSAGE`, `NURSE_CALL`, terminal mission은 timeout/HW_ERROR 실패 대상이 아니다.
- `RobotMissionFailureCoordinator`는 DB 조건부 `FAILED` 전이, `mission_state`, `tablet_runtime`, `robot_status`, WebSocket 발행을 각각 독립 try-catch로 시도한다.
- mission 없는 `HW_ERROR` task event는 `robotId` 기준 현재 활성 로봇 작동 미션을 찾아 `FAILED` 처리한다.
- `robot_status:{robotId}`는 `robotStatus=ERROR`, `lastTaskStatus=HW_ERROR`, `lastErrorCode=<event.errorCode>`로 표현한다. `robotStatus=HW_ERROR` 값은 사용하지 않는다.

### Control PC gRPC Disconnect

1. `GrpcControlBridgeService.openControlChannel()`의 `onError` 또는 `onCompleted`가 호출된다.
2. 연결된 `robotId`의 stream channel을 제거한다.
3. `ControlPcTaskEventProcessor.handleRobotDisconnected(robotId)`를 호출한다.
4. Redis `robot_status:{robotId}`를 `OFFLINE`으로 저장한다.
5. `OFFLINE` 저장은 TTL 없이 수행한다.
6. 기존 robot runtime의 `currentMissionId`가 있으면 synthetic failed event를 만들어 mission을 실패 처리한다.
7. mission runtime에는 `FAILED`, `taskStatus=FAILED`, `errorCode=ROBOT_DISCONNECTED`, `currentStep=grpc_disconnected`가 저장된다.
8. WebSocket은 별도 robot event 없이 기존 `MISSION_FAILED`로 발행된다.

### Emergency Stop

1. 새 mission을 만들지 않는다.
2. `robot_status.currentMissionId`를 우선 조회하고, 없으면 `tablet_runtime.missionId`, 마지막으로 DB latest `IN_PROGRESS` mission을 찾는다.
3. Control PC에 `EMERGENCY_STOP` submit task를 보낸다.
4. availability 검사는 우회한다.
5. stream이 없으면 `ROBOT_DISCONNECTED` 실패를 반환한다.
6. 성공하면 DB mission은 `CANCELED`, Redis `mission_state.taskStatus=SAFETY_STOP`, `robot_status.robotStatus=STOPPED`로 갱신한다.

## Persistence Boundary

PostgreSQL에 저장해야 하는 것:

- 기준 정보: 환자, 태블릿, 로봇, 병상, staff, 금지 물품
- 요청/mission의 영속 상태
- 사용자 발화와 AI 응답
- 간호사 호출 이력
- 환자 문의/불편사항 이력
- Control PC 요청/응답 및 로봇 작업 로그

Redis에 저장하는 것:

- 태블릿 현재 runtime snapshot
- mission 진행 step/task event 상태
- 로봇 현재 작업 가능 상태와 연결 상태
- 간호사 호출 runtime snapshot
- Control PC request id와 mission id 매핑
- staff refresh token session
- staff access token blacklist

Redis에 저장하지 않는 것:

- 사용자 발화 원문
- AI 응답 영속 이력
- 환자 문의 목록 캐시
- robot action log 원본 이력
- STT partial, answer payload, chat buffer

## Rules

- Redis를 영속 저장소처럼 사용하지 않는다.
- DB schema 변경은 Flyway migration으로 추가한다. 기존 migration은 수정하지 않는다.
- enum/status 컬럼은 `EnumType.STRING` 기준을 유지한다.
- `robots.robot_status`에는 `OFFLINE`/`DISCONNECTED`를 추가하지 않는다.
- Control PC나 Agent가 DB/Redis를 직접 수정하는 구조를 만들지 않는다. Spring Backend가 단일 writer다.
- gRPC disconnect는 Redis runtime `RobotRuntimeStatus.OFFLINE`과 `RobotErrorCode.ROBOT_DISCONNECTED`로 표현한다.
- 미션 없는 robot 연결 상태 전용 WebSocket event는 현재 범위에 없다. 필요하면 추후 `ROBOT_STATUS_CHANGED` 계열로 별도 설계한다.
