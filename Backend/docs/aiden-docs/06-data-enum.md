# Data / Enum

## Purpose

Backend에서 사용하는 enum의 목적, 저장 위치, 실제 서비스 연결 여부를 정리한다.

이 문서는 2026-05-13 현재 코드와 Control PC gRPC disconnect 구현 기준이다. ErrorCode enum은 예외 응답 체계도 포함하지만, 여기서는 상태/계약 데이터에 직접 연결된 enum을 중심으로 다룬다.

## Reading Guide

- `DB`: Entity 필드에 `@Enumerated(EnumType.STRING)`으로 저장된다.
- `Redis`: runtime model에 포함되어 Redis JSON value로 저장된다.
- `Service`: 상태 전이, 정책 판단, action routing 등 실제 비즈니스 로직에서 사용된다.
- `API/WS`: REST response/request 또는 WebSocket event에 노출된다.
- `Partial`: enum은 구현되어 있지만 일부 값이 현재 서비스 흐름에서 생성되지 않거나 단순 표시값으로만 쓰인다.

## Current Status Matrix

| enum | file | storage/contract | current connection |
| --- | --- | --- | --- |
| `PatientStatus` | `domain.patient.entity` | DB `patients.patient_status` | DB + Service |
| `Sex` | `domain.patient.entity` | DB `patients.sex`, staff list DTO | DB + API |
| `TabletStatus` | `domain.tablet.entity` | DB `tablets.tablet_status` | DB + Service |
| `VoiceState` | `domain.tablet.entity` | tablet response 표시값 | Partial |
| `RobotStatus` | `domain.robot.entity` | DB `robots.robot_status` | DB + Service |
| `RobotRuntimeStatus` | `common.runtime.model` | Redis `robot_status.robotStatus` | Redis + Service |
| `BedStationStatus` | `domain.bedstation.entity` | DB `bed_stations.bed_station_status` | DB, mutation method only |
| `StaffRole` | `domain.staff.entity` | DB `staff.role`, JWT principal | DB + Auth |
| `TokenType` | `common.security.jwt` | JWT claim | Auth |
| `RequestStatus` | `domain.request.entity` | DB `requests.request_status` | DB + Service |
| `TaskType` | `domain.mission.entity` | DB `missions.task_type`, `chat_messages.task_type`, Agent DTO | DB + Agent |
| `Intent` | `domain.mission.entity` | DB `missions.intent`, `chat_messages.intent`, Agent DTO | DB + Agent + Service |
| `InputType` | `domain.mission.entity` | DB `missions.input_type` | DB + request creation |
| `MissionStatus` | `domain.mission.entity` | DB `missions.mission_status`, Redis mission state | DB + Redis + Service |
| `NurseCallPriority` | `domain.nursecall.entity` | DB `nurse_calls.priority`, Redis nurse call state | DB + Redis + Service |
| `NurseCallStatus` | `domain.nursecall.entity` | DB `nurse_calls.nurse_call_status`, Redis nurse call state | DB + Redis + Service |
| `InquiryCategory` | `domain.patientinquiry.entity` | DB `patient_inquiries.category` | DB + Service |
| `InquiryStatus` | `domain.patientinquiry.entity` | DB `patient_inquiries.inquiry_status` | DB + Service |
| `ProhibitedItemCategory` | `domain.prohibiteditem.entity` | DB `prohibited_items.category` | Partial |
| `ProhibitedItemStatus` | `domain.prohibiteditem.entity` | DB `prohibited_items.prohibited_item_status` | DB + Agent object-policy |
| `RobotActionType` | `domain.robotactionlog.entity` | DB `robot_action_logs.action_type` | DB + Control PC, partial values |
| `RobotActionResult` | `domain.robotactionlog.entity` | DB `robot_action_logs.result` | DB + Control PC, partial values |
| `RobotTaskStatus` | `domain.robotactionlog.entity` | DB log, Redis mission/robot runtime, WS payload | DB + Redis + Control PC |
| `RobotErrorCode` | `domain.robotactionlog.entity` | DB log, Redis error string | DB + Redis + Control PC |
| `ControlTaskType` | `controlpc.dto` | Spring -> Control PC `submit_task.task_type` | Control PC |
| `WebSocketEventType` | `common.websocket.enums` | STOMP event type | WS |
| `AgentPlanResponse.AgentState` | `agent.dto.response` | Agent response | Agent + Service |
| `AgentPlanResponse.Urgency` | `agent.dto.response` | Agent payload urgency. Public contract values are `NORMAL`, `HIGH`, `EMERGENCY`; Backend accepts inbound `LOW` as `NORMAL` for Agent compatibility. | Agent + Service |
| `AgentPlanResponse.ActionType` | `agent.dto.response` | Agent action routing | Agent + Service |
| `AgentPlanResponse.ActionCategory` | `agent.dto.response` | Agent response metadata | Partial |
| `AgentPlanResponse.ExecutionMode` | `agent.dto.response` | Agent response metadata | Partial |
| `AgentPlanResponse.PayloadRef` | `agent.dto.response` | Agent action payload mapping | Agent + Service |

## Physical Resource Enums

### `RobotStatus`

값:

- `ACTIVE`: 운영 가능 장비
- `MAINTENANCE`: 점검 중

목적:

- 로봇 장비 등록/운영 상태를 표현한다.

연결 상태:

- DB `robots.robot_status`
- `RobotService.isRobotAvailable()`와 home context에서 `ACTIVE` 여부를 본다.

주의:

- 이 enum은 "장비가 운영 대상인지"를 표현한다.
- "지금 작업을 받을 수 있는지", "Control PC stream이 연결되어 있는지"는 Redis `RobotRuntimeStatus`가 기준이다.
- `OFFLINE` 또는 `DISCONNECTED`를 DB `RobotStatus`에 추가하지 않는다.

### `RobotRuntimeStatus`

값:

- `IDLE`: 작업 대기, 일반 task dispatch 가능
- `EXECUTING`: 작업 수행 중
- `RETURNING_HOME`: 원위치 복귀 중
- `STOPPED`: 안전정지/취소 후 멈춤 상태
- `ERROR`: 오류 상태
- `OFFLINE`: Control PC gRPC stream 연결 끊김 또는 로봇 연결 불가
- `UNKNOWN`: 상태 불명

목적:

- Redis `robot_status:{robotId}`에서 로봇의 현재 작업 가능 상태를 표현한다.
- `IDLE`은 task status가 아니라 robot-wide runtime 준비 상태다.

연결 상태:

- Redis `RobotRuntimeState.robotStatus`
- `RobotAvailabilityPolicy`
- `RobotControlDispatchService`
- `ControlPcTaskEventProcessor`
- `GrpcControlBridgeService`

주요 정책:

- 일반 배송 task는 `IDLE`만 허용한다.
- `RETURN_HOME`은 `IDLE`, `STOPPED`, `ERROR`, `UNKNOWN`에서 허용한다.
- `OFFLINE`은 `ROBOT_DISCONNECTED`로 차단한다.
- `EMERGENCY_STOP`은 availability 검사를 우회하지만 stream 자체가 없으면 `ROBOT_DISCONNECTED` 실패가 된다.
- gRPC `onError/onCompleted` 시 `OFFLINE`으로 저장하며, 이 상태는 5분 TTL로 사라지지 않는다.

## Request / Mission Enums

### `RequestStatus`

값:

- `RECEIVED`
- `AI_PROCESSING`
- `PARSED`
- `ACTION_PLANNED`
- `COMPLETED`
- `FAILED`
- `FALLBACK`
- `POLICY_BLOCKED`

목적:

- 환자 요청 1건이 Agent 처리 pipeline에서 어디까지 진행됐는지 저장한다.

DB:

- `requests.request_status`

전이 규칙:

- `RECEIVED -> AI_PROCESSING | FAILED | POLICY_BLOCKED | COMPLETED`
- `AI_PROCESSING -> PARSED | COMPLETED | FAILED | FALLBACK | POLICY_BLOCKED`
- `PARSED -> ACTION_PLANNED | FAILED | FALLBACK | POLICY_BLOCKED`
- `ACTION_PLANNED -> COMPLETED | FAILED | POLICY_BLOCKED`
- `COMPLETED`, `FAILED`, `FALLBACK`, `POLICY_BLOCKED`는 terminal이다.

### `TaskType`

값:

- `UNKNOWN`
- `ROBOT_ACTION`
- `SMALL_TALK`
- `INFO_REQUEST`
- `NURSE_CALL`
- `STAFF_MESSAGE`
- `SYSTEM_CONTROL`
- `FALLBACK`

목적:

- Agent가 분류한 요청의 큰 작업 유형이다.

DB/API:

- `missions.task_type`
- `chat_messages.task_type`
- `AgentPlanResponse.data.taskType`

연결 상태:

- `ROBOT_ACTION`은 Control PC dispatch 대상으로 이어진다.
- `NURSE_CALL`은 nurse call 생성으로 이어진다.
- `STAFF_MESSAGE`는 patient inquiry 저장으로 이어진다.

### `Intent`

값:

- `DELIVER_OBJECT`
- `RETURN_OBJECT_TO_ORIGIN`
- `RETURN_HOME`
- `EMERGENCY_STOP`
- `CALL_NURSE`
- `SMALL_TALK`
- `INFO_REQUEST`
- `SAVE_STAFF_MESSAGE`
- `UNKNOWN`

목적:

- 구체적인 사용자 의도와 실행 분기를 표현한다.

연결 상태:

- `DELIVER_OBJECT`: Control PC `PICK_AND_DELIVER`, robot action log `PICK_AND_PLACE`
- `RETURN_OBJECT_TO_ORIGIN`: Control PC `RETURN_OBJECT_TO_ORIGIN`, robot action log `PICK_AND_PLACE`
- `RETURN_HOME`: Control PC `RETURN_HOME`, robot action log `HOME`
- `EMERGENCY_STOP`: 별도 mission 생성보다 active mission cancel/stop 흐름에서 사용
- `CALL_NURSE`: nurse call 생성
- `SAVE_STAFF_MESSAGE`: patient inquiry 저장

### `MissionStatus`

값:

- `RECEIVED`
- `AI_PROCESSING`
- `READY`
- `IN_PROGRESS`
- `COMPLETED`
- `FAILED`
- `CANCELED`
- `FALLBACK`
- `POLICY_BLOCKED`

목적:

- mission의 영속 대표 상태다.

DB/Redis:

- DB `missions.mission_status`
- Redis `mission_state.missionStatus`

전이 규칙:

- `RECEIVED -> AI_PROCESSING | READY | FAILED | CANCELED | POLICY_BLOCKED | COMPLETED`
- `AI_PROCESSING -> READY | FAILED | CANCELED | FALLBACK | POLICY_BLOCKED`
- `READY -> IN_PROGRESS | FAILED | CANCELED | POLICY_BLOCKED | COMPLETED`
- `IN_PROGRESS -> COMPLETED | FAILED | CANCELED | FALLBACK`
- `COMPLETED`, `FAILED`, `CANCELED`, `FALLBACK`, `POLICY_BLOCKED`는 terminal이다.

주의:

- `SAFETY_STOP`은 `MissionStatus`가 아니다.
- Control PC 세부 작업 상태는 `RobotTaskStatus`로 분리한다.
- gRPC disconnect 중 진행 mission이 있으면 MVP 기준 `MissionStatus.FAILED`로 즉시 처리한다.

## Robot / Control PC Enums

### `RobotActionType`

값:

- `PICK_AND_PLACE`
- `PICK`
- `PLACE`
- `FIND_OBJECT`
- `MOVE_TO_DELIVERY_ZONE`
- `HOME`
- `STOP`
- `UNKNOWN`

목적:

- `robot_action_logs.action_type`에 저장되는 로봇 작업 종류다.

현재 실제 생성:

- `DELIVER_OBJECT -> PICK_AND_PLACE`
- `RETURN_OBJECT_TO_ORIGIN -> PICK_AND_PLACE`
- `RETURN_HOME -> HOME`
- emergency stop -> `STOP`

현재 미연결/부분 구현:

- `PICK`, `PLACE`, `FIND_OBJECT`, `MOVE_TO_DELIVERY_ZONE`, `UNKNOWN`은 enum에 있지만 현재 service mapping에서 생성하지 않는다.
- Control PC 내부 단계를 action log로 분리 저장하려면 별도 mapping 확장이 필요하다.

### `RobotActionResult`

값:

- `SUCCESS`
- `FAIL`
- `TIMEOUT`
- `CANCELED`

목적:

- `robot_action_logs.result`에 저장되는 작업 결과다.

현재 실제 생성:

- submit accepted 또는 Control PC `COMPLETED` -> `SUCCESS`
- 실패/취소/HW_ERROR/SAFETY_STOP 계열 -> 현재 대부분 `FAIL`

현재 미연결/부분 구현:

- `TIMEOUT`, `CANCELED` 값은 enum에 있지만 현재 mapper가 적극적으로 생성하지 않는다.
- 취소를 result까지 `CANCELED`로 남기려면 `ControlPcTaskEventProcessor.toActionResult()` 확장이 필요하다.

### `RobotTaskStatus`

값:

- `READY`
- `RECEIVED`
- `VALIDATED`
- `MOVING_TO_VIEW`
- `DETECTING`
- `PENDING`
- `TARGET_SELECTED`
- `PLANNING`
- `EXECUTING`
- `PICKED`
- `DELIVERING`
- `COMPLETED`
- `FAILED`
- `CANCELED`
- `HW_ERROR`
- `SAFETY_STOP`
- `WAITING_CONFIRMATION`
- `UNKNOWN`

목적:

- Control PC 내부 task 상태를 Backend가 저장/중계하기 위한 enum이다.
- robot-wide 준비 상태인 `IDLE`은 여기에 넣지 않는다. `IDLE`은 `RobotRuntimeStatus.IDLE`만 사용한다.

저장/계약:

- DB `robot_action_logs.task_status`
- Redis `mission_state.taskStatus`
- Redis `robot_status.lastTaskStatus`
- WebSocket mission progress/complete/fail/canceled/safety stop payload

연결 상태:

- `RobotControlDispatchService`가 submit 결과 문자열을 enum으로 변환한다.
- `ControlPcTaskEventProcessor`가 Control PC event `taskStatus`를 enum으로 변환한다.
- `RobotTaskStatus.from(String)`은 알 수 없는 문자열이나 blank 값을 `UNKNOWN`으로 매핑한다.

Terminal task status:

- `COMPLETED`
- `FAILED`
- `HW_ERROR`
- `CANCELED`
- `SAFETY_STOP`

주의:

- `SAFETY_STOP`은 MissionStatus가 아니라 Control PC task status다.
- `READY`는 기존 호환 값으로 남아 있지만, robot-wide ready 판단은 `RobotRuntimeStatus.IDLE`이 기준이다.

### `RobotErrorCode`

값:

- `SERVICE_UNAVAILABLE`
- `CONTROL_TIMEOUT`
- `ROS_ERROR`
- `TARGET_NOT_FOUND`
- `MULTIPLE_TARGETS`
- `DEPTH_ESTIMATION_FAILED`
- `UNREACHABLE_TARGET`
- `GRASP_FAILED`
- `COLLISION_RISK`
- `DELIVERY_POSE_INVALID`
- `HW_ERROR`
- `ESTOP_TRIGGERED`
- `USER_CONFIRMATION_REQUIRED`
- `ROBOT_DISCONNECTED`

목적:

- Control PC/로봇 작업 오류 원인을 저장한다.

연결 상태:

- DB `robot_action_logs.error_code`
- Redis `mission_state.errorCode`
- Redis `robot_status.lastErrorCode`
- WebSocket mission failed/canceled/safety stop payload

정책:

- `SERVICE_UNAVAILABLE`: ROS service 등 내부 service 미준비 의미로 유지한다.
- `ROBOT_NOT_READY`: enum이 아니라 dispatch error string으로, IDLE 전 busy/not ready 거절 의미다.
- `ROBOT_DISCONNECTED`: gRPC stream 끊김 또는 Control PC stream 미연결 의미다.

### `ControlTaskType`

값:

- `PICK_AND_DELIVER`
- `RETURN_OBJECT_TO_ORIGIN`
- `RETURN_HOME`
- `EMERGENCY_STOP`

목적:

- Spring이 Control PC로 보내는 `SpringMessage.submit_task.task_type` 계약값이다.

현재 실제 생성:

- `DELIVER_OBJECT -> PICK_AND_DELIVER`
- `RETURN_OBJECT_TO_ORIGIN -> RETURN_OBJECT_TO_ORIGIN`
- `RETURN_HOME -> RETURN_HOME`
- emergency stop flow -> `EMERGENCY_STOP`

제외한 값:

- `PICK`, `PLACE`, `FIND_OBJECT`, `MOVE_TO_DELIVERY_ZONE`, `UNKNOWN`은 공식 bridge 전송 enum에서 제거했다.
- `RECOVER_FROM_ESTOP`은 이번 범위에서 제외했다. Control PC whitelist에 들어간 뒤 별도 이슈로 추가한다.

## WebSocket Enums

### `WebSocketEventType`

값:

- `REQUEST_RECEIVED`
- `AI_RESPONSE`
- `CHAT_MESSAGE_CREATED`
- `CONFIRMATION_REQUIRED`
- `MISSION_CREATED`
- `MISSION_PROGRESS`
- `MISSION_COMPLETED`
- `MISSION_FAILED`
- `MISSION_CANCELED`
- `SAFETY_STOP`
- `NURSE_CALL_CREATED`
- `NURSE_CALL_STATUS_CHANGED`
- `NURSE_CALL_STATUS_UPDATED`
- `INQUIRY_SAVED`
- `INQUIRY_CREATED`
- `INQUIRY_STATUS_CHANGED`
- `ERROR`

목적:

- STOMP/WebSocket payload의 event type이다.

연결 상태:

- tablet topic, mission topic, staff nurse-call/inquiry topic publisher에서 사용한다.
- Control PC task event는 mapper를 통해 `MISSION_PROGRESS`, `MISSION_COMPLETED`, `MISSION_FAILED`, `MISSION_CANCELED`, `SAFETY_STOP` 계열로 발행된다.

주의:

- 이번 범위에서는 별도 `ROBOT_DISCONNECTED` WebSocket event를 만들지 않는다.
- 진행 중 mission이 있는 disconnect는 `MISSION_FAILED`로 전달한다.
- 미션 없는 robot 연결 상태 이벤트는 추후 관리자/홈 화면 요구가 확정되면 `ROBOT_STATUS_CHANGED` 계열로 별도 설계한다.
- `MISSION_CANCELED` payload는 기존 필드에 더해 `taskStatus`, `currentStep`, `errorCode`, `retryCount`를 포함한다.

## Mapping Rules

### Agent Intent To Task Type

| intent | task type |
| --- | --- |
| `DELIVER_OBJECT` | `ROBOT_ACTION` |
| `RETURN_OBJECT_TO_ORIGIN` | `ROBOT_ACTION` |
| `RETURN_HOME` | `ROBOT_ACTION` |
| `EMERGENCY_STOP` | `SYSTEM_CONTROL` |
| `CALL_NURSE` | `NURSE_CALL` |
| `SMALL_TALK` | `SMALL_TALK` |
| `INFO_REQUEST` | `INFO_REQUEST` |
| `SAVE_STAFF_MESSAGE` | `STAFF_MESSAGE` |
| `UNKNOWN` | `FALLBACK` |

### Intent To Control PC / Log

| intent/flow | `ControlTaskType` | `RobotActionType` |
| --- | --- | --- |
| `DELIVER_OBJECT` | `PICK_AND_DELIVER` | `PICK_AND_PLACE` |
| `RETURN_OBJECT_TO_ORIGIN` | `RETURN_OBJECT_TO_ORIGIN` | `PICK_AND_PLACE` |
| `RETURN_HOME` | `RETURN_HOME` | `HOME` |
| emergency stop flow | `EMERGENCY_STOP` | `STOP` |

### Control PC Task Status To Mission Status

| Control PC `taskStatus` | DB `MissionStatus` |
| --- | --- |
| `COMPLETED` | `COMPLETED` |
| `FAILED` | `FAILED` |
| `HW_ERROR` | `FAILED` |
| `CANCELED` | `CANCELED` |
| `SAFETY_STOP` | current policy: `CANCELED` |
| other progress status | current status 유지, 없으면 `IN_PROGRESS` |
| unknown string | `taskStatus=UNKNOWN`, mission status는 current 유지 |

### Control PC Task Status To Robot Runtime

| Control PC `taskStatus` | Redis `RobotRuntimeStatus` |
| --- | --- |
| `COMPLETED` | `IDLE` |
| `CANCELED` | `STOPPED` |
| `SAFETY_STOP` | `STOPPED` |
| `FAILED` | `ERROR` |
| `HW_ERROR` | `ERROR` |
| progress status | dispatch 시 잡힌 `EXECUTING`/`RETURNING_HOME` 유지 |
| gRPC disconnect | `OFFLINE` |

### gRPC Disconnect Mapping

| field | value |
| --- | --- |
| `RobotRuntimeStatus` | `OFFLINE` |
| `RobotTaskStatus` | `FAILED` |
| `RobotErrorCode` / error string | `ROBOT_DISCONNECTED` |
| `MissionStatus` when active mission exists | `FAILED` |
| `currentStep` | `grpc_disconnected` |
| `message` / `failReason` | `로봇 제어 PC 연결이 끊겼습니다.` |
| WebSocket event | `MISSION_FAILED` |

## Implemented But Not Fully Connected

| enum/value | current state | needed work if used |
| --- | --- | --- |
| `VoiceState.LISTENING`, `PROCESSING` | 응답 enum만 있고 runtime 전이 없음 | STT 상태 store 또는 WebSocket event 연결 |
| `BedStationStatus.INACTIVE` | Entity method만 있고 주요 조회 필터 미흡 | 병상 관리 API, 비활성 병상 차단 정책 연결 |
| `TabletStatus.BROKEN`, `LOST` | Entity method + active 검증만 있음 | 태블릿 관리 API 필요 시 상태 변경 endpoint 연결 |
| `RobotStatus.MAINTENANCE` | Entity method + active 검증만 있음 | 로봇 관리 API와 Redis runtime 초기화 정책 연결 |
| `ProhibitedItemCategory` | 저장용 분류, policy 분기 미사용 | category별 차단/경고 정책 필요 시 object-policy 확장 |
| `RobotActionType.PICK/PLACE/FIND_OBJECT/MOVE_TO_DELIVERY_ZONE/UNKNOWN` | 현재 생성되지 않음 | 내부 Control PC task dispatch/logging 연결 |
| `RobotActionResult.TIMEOUT/CANCELED` | 현재 mapper가 거의 생성하지 않음 | Control PC status/result mapping 확장 |
| `ActionCategory` | DTO metadata, 실행 분기 미사용 | category 기반 audit/command/save 정책 필요 시 연결 |
| `ExecutionMode` | DTO metadata, 실행 분기 미사용 | async executor/queue 도입 시 연결 |
| `RECOVER_FROM_ESTOP` | 공식 `ControlTaskType`에 없음 | Control PC whitelist 반영 후 별도 추가 |

## Rules

- DB에 저장되는 enum은 `EnumType.STRING`을 유지한다.
- 외부 문자열을 enum으로 바꿀 때는 `valueOf()` 실패 가능성을 처리한다.
- Control PC task status unknown 문자열은 `null`이 아니라 `RobotTaskStatus.UNKNOWN`으로 저장한다.
- `RobotTaskStatus.IDLE`은 추가하지 않는다.
- `IDLE`은 `RobotRuntimeStatus.IDLE`만 사용한다.
- `DISCONNECTED` enum은 새로 만들지 않고 `RobotRuntimeStatus.OFFLINE`을 사용한다.
- DB `RobotStatus`에는 `OFFLINE`/`DISCONNECTED`를 추가하지 않는다.
- enum 값을 추가할 때는 DB column length, Agent contract, Control PC contract, WebSocket payload, 테스트를 함께 확인한다.
