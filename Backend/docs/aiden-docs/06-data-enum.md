# Data / Enum

## Purpose

이 문서는 Backend에서 사용하는 주요 상태값, type, enum 기준을 정리한다.

Codex, Gemini는 enum 추가/수정, 상태 분기 로직 작성 전에 이 문서를 확인한다.

## Read When

- Request, Mission, NurseCall, Agent, Robot 관련 상태값을 다룰 때
- enum을 새로 만들거나 기존 enum 값을 추가/수정할 때
- 상태 전이 로직, switch/if 분기, mapper를 작성할 때
- DB status 값과 Java enum을 연결할 때

## External Contract Boundary

이 문서는 Backend 내부 enum 원본을 관리한다.

- DB column enum
- Redis runtime status
- 도메인 상태머신
- Control PC / Agent 내부 연동 상태

Flutter/Frontend가 소비하는 외부 공개 enum은 이 문서에서 직접 관리하지 않는다.
외부 공개 enum과 Internal -> External 매핑 규칙은
`docs/aiden-docs/19-frontend-external-contract.md`를 기준으로 한다.

규칙:

- 내부 enum은 이 문서를 정본으로 유지한다.
- 내부 상태와 외부 공개 상태는 일치시킬 필요가 없다.
- DB/Redis/도메인/Agent 상태는 각 계층의 비즈니스 로직과 실행 제어 기준으로 유지한다.
- REST response, WebSocket payload에 값을 내려줄 때는 `ExternalContractMapper`를 거친다.
- 내부 enum 이름과 FE 공개 enum 이름이 같아 보여도 같은 계약이라고 가정하지 않는다.
- WebSocket `eventType`은 FE 공개 계약이므로 외부 계약 문서를 기준으로 본다.

## Request Enums

### Patient Status

- `ADMITTED`: 입원 중
- `DISCHARGED`: 퇴원

### Sex

`patients.sex` 기준:

- `MALE`: 남성
- `FEMALE`: 여성

### Tablet Status

- `ACTIVE`: 정상 사용 가능
- `BROKEN`: 고장
- `LOST`: 분실

### Voice State

태블릿 음성 처리 runtime 상태 기준:

- `IDLE`: ? ?? ?? + ? `DELIVER_OBJECT` ?? ?? ??
- `LISTENING`: 음성 입력 수신 중
- `PROCESSING`: 음성 처리 중

### Robot Status

`robots.robot_status` 기준의 물리 리소스 등록/운영 상태다.

- `ACTIVE`: 정상 사용 가능
- `MAINTENANCE`: 점검 중

주의:

- 이 enum은 DB `robots` 테이블의 기준 상태다.
- 로봇이 현재 다음 미션을 받을 수 있는지는 Redis runtime `robot_status:{robot_id}.robot_status` 기준으로 판단한다.

### Robot Runtime Status

Redis `robot_status:{robot_id}.robot_status` 기준의 로봇 실행 가능 상태다.

- `IDLE`: ? ?? ?? + ? `DELIVER_OBJECT` ?? ?? ??
- `RETURNING_HOME`: 원위치 복귀 중
- `EXECUTING`: ?? ?? ?? ?. ?? ? ??, ?? ??, ?? ?? ?? ?? ?? ?? ? ??? ????.
- `STOPPED`: ??, ????, ???? ??? ?? ?? ??? ?? ?? ??
- `ERROR`: 오류 상태
- `OFFLINE`: Control PC 또는 로봇 연결 불가
- `UNKNOWN`: 런타임 상태 확인 불가

가동 미션 판단 기준 (RobotAvailabilityPolicy):

- `DELIVER_OBJECT`: `robot_status:{robot_id}.robot_status`? `IDLE`? ?? ??
- `RETURN_HOME`: `IDLE`, `STOPPED`, `ERROR`, `UNKNOWN`?? ??. `EXECUTING`, `RETURNING_HOME`, `OFFLINE`??? **??**

주의:

- `IDLE`? ?? ?? ??? ??? ? ??? ???? ?? ?? ??? ???? ??? ? ?? ?? ???.
- `EXECUTING -> RETURNING_HOME`? ?? ?? ? ?? ?? ??? ?????, `EXECUTING` ???? ?? `RETURN_HOME` ??? ?? ???? ?? ????.
- Redis `robot_status:{robot_id}`가 없거나 TTL 만료로 확인할 수 없으면 안전하게 차단한다.
- DB `domain.robot.entity.RobotStatus`의 `ACTIVE`, `MAINTENANCE`와 섞지 않는다. `ACTIVE`는 로봇이 운영 가능한 장비라는 뜻이고, `IDLE`은 현재 작업을 받을 수 있는 런타임 상태라는 뜻이다.

### Bed Station Status

- `ACTIVE`: 사용 가능
- `INACTIVE`: 사용 불가

### Request Status

`requests.request_status` 기준:

- `RECEIVED`: 요청 접수
- `AI_PROCESSING`: AI 처리 중 (액션이 없는 대화 응답의 경우 `COMPLETED`, `FALLBACK` 등으로 직접 전이 가능)
- `PARSED`: 의도 분석 완료
- `ACTION_PLANNED`: action plan 생성 완료
- `COMPLETED`: 처리 완료
- `FAILED`: 처리 실패
- `FALLBACK`: fallback 처리
- `POLICY_BLOCKED`: 정책상 차단

## Mission Enums

### Task Type

Agent response 최상위 `taskType`, 실행 payload 내부 보조 분기값, `missions.task_type`, `chat_messages.task_type` 기준:

- `ROBOT_ACTION`: 로봇 작업
- `SMALL_TALK`: 일상 대화
- `INFO_REQUEST`: 정보 요청
- `NURSE_CALL`: 간호사 호출
- `STAFF_MESSAGE`: 의료진 전달 메시지
- `SYSTEM_CONTROL`: 시스템 제어
- `FALLBACK`: fallback

### Intent

Agent response 최상위 `intent`, 실행 payload 내부 세부 의도, `missions.intent`, `chat_messages.intent` 기준:

- `DELIVER_OBJECT`: 물품 전달
- `RETURN_HOME`: 원위치 복귀
- `EMERGENCY_STOP`: 긴급 정지
- `CALL_NURSE`: 간호사 호출
- `SMALL_TALK`: 일상 대화
- `INFO_REQUEST`: 정보 요청
- `SAVE_STAFF_MESSAGE`: 의료진 문의/불편 저장
- `UNKNOWN`: 알 수 없음

Intent와 Task Type 연결:

| intent | taskType |
| --- | --- |
| `DELIVER_OBJECT` | `ROBOT_ACTION` |
| `RETURN_HOME` | `ROBOT_ACTION` |
| `EMERGENCY_STOP` | `SYSTEM_CONTROL` |
| `CALL_NURSE` | `NURSE_CALL` |
| `SMALL_TALK` | `SMALL_TALK` |
| `INFO_REQUEST` | `INFO_REQUEST` |
| `SAVE_STAFF_MESSAGE` | `STAFF_MESSAGE` |
| `UNKNOWN` | `FALLBACK` |

주의:

- `SAVE_STAFF_MESSAGE`는 `intent`와 `actionType`에 모두 등장한다.
- `intent`로 사용될 때는 의료진 전달 기록 의도를 의미한다.
- `actionType`으로 사용될 때는 Spring이 의료진 전달사항을 저장하는 실행 단위를 의미한다.

### Input Type

`missions.input_type` 기준:

- `VOICE`: 음성 입력
- `TEXT`: 텍스트 입력
- `TOUCH`: 터치 입력
- `QUICK_BUTTON`: 빠른 버튼 입력

### Mission Status

`missions.mission_status` 기준:

- `RECEIVED`: 미션 접수
- `AI_PROCESSING`: AI 처리 중
- `READY`: 실행 준비 완료
- `IN_PROGRESS`: 실행 중
- `COMPLETED`: 완료
- `FAILED`: 실패
- `CANCELED`: 취소
- `FALLBACK`: fallback 처리
- `POLICY_BLOCKED`: 정책상 차단

긴급정지 운영 기준:

- MissionStatus에는 별도 `SAFETY_STOP`을 추가하지 않는다.
- 긴급정지로 중단된 Mission은 `CANCELED`를 사용한다.
- 긴급정지 사유는 `missions.fail_reason=EMERGENCY_STOP_REQUESTED`로 관리한다.
- DB 대표 상태인 `missions.mission_status`와 Control PC 세부 상태인 `taskStatus`는 분리한다.
- 최종 기준은 DB `missions.mission_status=CANCELED`, DB `missions.fail_reason=EMERGENCY_STOP_REQUESTED`,
  Redis/Control PC event `taskStatus=SAFETY_STOP`, Robot runtime `robotStatus=STOPPED`이다.

## NurseCall Enums

### Nurse Call Priority

`nurse_calls.priority` 기준:

- `NORMAL`: 일반 호출
- `HIGH`: 높은 우선순위 호출
- `EMERGENCY`: 긴급 호출

### Nurse Call Status

`nurse_calls.nurse_call_status` 기준:

- `PENDING`: 대기 중
- `IN_PROGRESS`: 처리 중
- `RESOLVED`: 처리 완료
- `CANCELED`: 취소

## Agent Enums

Agent가 반환하는 `taskType`, `intent`, `actionType`, `payloadRef`는 기존 Java enum과 이 문서 기준을 우선한다.

주의:

- Agent 응답 문자열을 그대로 신뢰하지 않는다.
- Spring Boot에서 지원 여부와 policy를 검증한 뒤 실행한다.
- Agent 응답 DTO와 DB Entity enum을 무분별하게 섞지 않는다.

### Agent Enum Usage

| enum | 사용 위치 | 생성/결정 주체 | 소비 주체 |
| --- | --- | --- | --- |
| `taskType` | Agent response 최상위, 실행 payload 내부 보조 분기값 | Agent | Spring, DB |
| `intent` | Agent response 최상위, 실행 payload 내부 세부 의도 | Agent | Spring, FE, 로그 |
| `actionType` | `action_plan[].actionType` | Agent | Spring |
| `executionMode` | `action_plan[].executionMode` | Agent 제안, Spring 최종 실행 | Spring |
| `urgency` | `staff_payload`, `nurse_call_payload`, `robot_task_payload` | Agent | Spring, 의료진 UI |
| `agentState` | Agent response status, `loop_meta` | Agent | Spring, 로그 |
| `errorCode` | `error.code` | Agent 또는 Spring | Spring, FE, 로그 |
| `payloadRef` | `action_plan[].payloadRef` | Agent | Spring |
| `staffMessageType` | `staff_payload.messageType` | Agent | Spring, 의료진 UI |

### Action Type

`action_plan[].actionType` 기준:

- `SAVE_REQUEST_MISSION`: 환자 요청 mission 저장
- `INVOKE_CONTROL_PC`: Control PC 로봇 작업 요청
- `SAVE_STAFF_MESSAGE`: 의료진 전달/환자 기록 저장
- `TRIGGER_NURSE_CALL`: 간호사 호출 실행

### Execution Mode

`action_plan[].executionMode` 기준:

- `SYNC`: Spring이 즉시 실행하고 결과를 확인한다.
- `ASYNC`: Spring이 요청만 보내고 진행 상태는 별도로 관리한다.

주의:

- `executionMode`는 Agent가 제안할 수 있지만 최종 실행 방식은 Spring이 결정한다.

### Urgency

`staff_payload`, `nurse_call_payload`, `robot_task_payload` 기준:

- `NORMAL`: 일반 요청
- `HIGH`: 빠른 확인이 필요한 요청
- `EMERGENCY`: 즉시 대응이 필요한 긴급 요청

### Agent State

Backend가 Agent 응답을 받은 뒤 성공, fallback, 정책 차단, 오류 여부를 분기할 때 사용한다.

- `SUCCESS`: 정상 처리
- `FALLBACK`: 의도 불명확, confidence 부족 등으로 fallback
- `POLICY_BLOCKED`: 위험 요청 또는 정책상 수행 불가
- `ERROR`: Agent 내부 오류
- `PARTIAL_SUCCESS`: 일부 action만 생성 또는 일부 처리 성공

### Agent Error Code

`error.code` 기준:

- `LOW_INTENT_CONFIDENCE`: 의도 신뢰도 낮음
- `POLICY_BLOCKED`: 정책상 수행 불가
- `INVALID_PAYLOAD`: payload schema 오류
- `LLM_PARSE_FAILED`: LLM JSON 파싱 실패
- `LLM_TIMEOUT`: LLM 응답 지연
- `SEARCH_FAILED`: 정보 검색 실패
- `CONTEXT_FETCH_FAILED`: 최근 맥락 조회 실패
- `ACTION_PLAN_BUILD_FAILED`: 계획 생성 실패
- `INTERNAL_ERROR`: 알 수 없는 Agent 오류

### Agent Object Policy

`/internal/api/v1/agent-tools/object-policy` 응답 기준:

- `BLOCKED`: 정책상 로봇 전달 불가
- `NOT_BLOCKED`: 금지 품목에 해당하지 않음
- `UNKNOWN`: 판단 불가 또는 정책 조회 실패

주의:

- 현재 Backend 코드는 `NOT_BLOCKED`를 사용한다.
- Agent가 `ALLOWED`, `RESTRICTED` 같은 값을 기대한다면 mapper를 명시적으로 두거나 코드/문서를 함께 변경한다.
- 정책 차단은 `intent`가 아니라 `agentState`, `missionStatus`, `errorCode` 기준으로 처리한다.

### Payload Ref

`action_plan[].payloadRef` 기준:

- `robotTaskPayload`: 로봇 작업 payload
- `requestRecordPayload`: mission/request 저장 payload
- `staffPayload`: 의료진 전달 payload
- `nurseCallPayload`: 간호사 호출 payload
- `systemControlPayload`: 긴급 정지 등 시스템 제어 payload

주의:

- `payloadRef`는 action plan이 어떤 payload를 참조하는지 고정하기 위한 값이다.
- Spring은 `payloadRef`가 실제 응답 payload와 매칭되는지 검증한 뒤 실행한다.

### Staff Message Type

`staff_payload.messageType`, `patient_inquiries.category` 기준:

- `PATIENT_QUESTION`: 환자 질문
- `DISCOMFORT_REPORT`: 불편사항
- `SYMPTOM_REPORT`: 증상/통증 표현
- `CARE_REQUEST`: 케어 요청
- `OTHER`: 기타

예시:

```json
{
  "messageType": "DISCOMFORT_REPORT",
  "category": "ARM_DISCOMFORT",
  "rawText": "오른팔이 조금 욱신거리니까 불편해",
  "content": "오른쪽 팔이 불편함"
}
```

### Inquiry Category

`patient_inquiries.category` 기준:

- `PATIENT_QUESTION`: 환자 질문
- `DISCOMFORT_REPORT`: 불편사항 보고
- `SYMPTOM_REPORT`: 증상 보고
- `CARE_REQUEST`: 케어 요청
- `OTHER`: 기타

### Inquiry Status

`patient_inquiries.inquiry_status` 기준:

- `PENDING`: 대기 중
- `CHECKED`: 확인 완료
- `RESOLVED`: 처리 완료

### Prohibited Item Category

`prohibited_items.category` 기준:

- `HAZARD`: 위험 물품
- `FOOD`: 음식
- `DRUG`: 약품
- `GLASS`: 유리
- `SHARP_OBJECT`: 날카로운 물건
- `MEDICAL_DEVICE`: 의료기기
- `OTHER`: 기타

### Prohibited Item Status

`prohibited_items.prohibited_item_status` 기준:

- `ACTIVE`: 활성
- `INACTIVE`: 비활성
## WebSocket Enums

### WebSocket Event Type

`common.websocket.enums.WebSocketEventType` 기준:

#### Tablet Channel Events

`/topic/tablets/{tabletId}` 기준:

- `REQUEST_RECEIVED`: 환자 요청 접수 완료
- `AI_RESPONSE`: Agent 응답 생성 완료
- `CHAT_MESSAGE_CREATED`: 채팅 메시지 생성/갱신
- `MISSION_CREATED`: 미션 생성 완료
- `MISSION_PROGRESS`: 미션 진행 상태 변경
- `MISSION_COMPLETED`: 미션 완료
- `MISSION_FAILED`: 미션 실패
- `MISSION_CANCELED`: 미션 취소
- `NURSE_CALL_CREATED`: 간호사 호출 생성
- `NURSE_CALL_STATUS_CHANGED`: 간호사 호출 상태 변경
- `INQUIRY_SAVED`: 환자 문의 저장 완료
- `ERROR`: 요청 처리 중 오류

#### Mission Channel Events

`/topic/missions/{missionId}` 기준:

- `MISSION_PROGRESS`: Control PC 작업 진행 상태
- `MISSION_COMPLETED`: Control PC 작업 완료
- `MISSION_FAILED`: Control PC 작업 실패
- `MISSION_CANCELED`: DB Mission 상태가 `CANCELED`로 전이됨

#### Staff Channel Events

`/topic/staff/nurse-calls`, `/topic/staff/inquiries` 기준:

- `NURSE_CALL_CREATED`: 간호사 호출 생성
- `NURSE_CALL_STATUS_CHANGED`: 간호사 호출 상태 변경
- `INQUIRY_CREATED`: 환자 문의 생성
- `INQUIRY_STATUS_CHANGED`: 환자 문의 상태 변경

### `MISSION_CANCELED` vs `SAFETY_STOP`

`MISSION_CANCELED`와 `SAFETY_STOP`은 의미를 분리한다.

| Event Type | 의미 | 기준 상태 |
| --- | --- | --- |
| `MISSION_CANCELED` | DB Mission 상태가 취소됨 | `missions.mission_status = CANCELED` |
| `SAFETY_STOP` | Control PC/Robot 안전정지 상황 발생 | `taskStatus = SAFETY_STOP`, `robotStatus = STOPPED` |

운영 기준:

- `MISSION_CANCELED`는 미션 상태 전이 이벤트다.
- `SAFETY_STOP`은 로봇/Control PC의 안전정지 상황 이벤트다.
- Emergency Stop으로 active mission이 `CANCELED` 처리될 수 있어도 WebSocket에서는 `MISSION_CANCELED`와 `SAFETY_STOP`을 별도 의미로 유지한다.
- MissionStatus에는 별도 `SAFETY_STOP`을 추가하지 않는다.
- 긴급정지로 중단된 Mission은 `MissionStatus.CANCELED`와 `failReason=EMERGENCY_STOP_REQUESTED` 조합으로 표현한다.

## Robot / Control PC Enums

### Robot Action Type

`robot_action_logs.action_type` 기준:

- `PICK_AND_DELIVER`: 집어서 전달
- `RETURN_HOME`: 원위치 복귀
- `EMERGENCY_STOP`: 긴급 정지

### Robot Action Result

`robot_action_logs.result` 기준:

- `SUCCESS`: 성공
- `FAIL`: 실패
- `TIMEOUT`: timeout
- `CANCELED`: 취소

### Control PC Task Status

`robot_action_logs.task_status`, Redis `mission_state.task_status`, Redis `robot_status.last_task_status` 기준:

- `READY`
- `RECEIVED`
- `VALIDATED`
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

### Control PC Error Code

`robot_action_logs.error_code`, Redis `mission_state.error_code`, Redis `robot_status.last_error_code` 기준:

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

### Mission Fail Reason

`missions.fail_reason`, Redis `mission_state.fail_reason`, API `failReason` 기준:

- `EMERGENCY_STOP_REQUESTED`: 환자 또는 운영자가 긴급정지를 요청해 active Mission을 중단함

운영 기준:

- 긴급정지 시 새 MissionStatus를 만들지 않고 `CANCELED`와 `EMERGENCY_STOP_REQUESTED` 조합으로 표현한다.
- Control PC 이벤트의 `taskStatus=SAFETY_STOP`은 유지할 수 있다.
- `SAFETY_STOP`은 Control PC/Redis runtime의 세부 작업 상태이며 DB MissionStatus가 아니다.

## Status Handling Rules

### Security Token Type

JWT token type 기준:

- `TABLET`: 환자 태블릿용 token
- `STAFF`: 의료진/관리자용 token

- Java 코드에서는 문자열 리터럴 대신 enum을 사용한다.
- DB/API/Agent/Control PC 문자열 값은 Java enum으로 명시적으로 매핑한다.
- 외부에서 들어온 enum 문자열은 반드시 validation 또는 fallback 처리를 거친다.
- 새 상태값이 필요하면 DB, Redis, API, Agent, Control PC 영향 범위를 먼저 확인한다.
- 상태 전이는 Service 또는 명확한 상태 처리 컴포넌트에서 관리한다.

## Do Not

- 문자열 리터럴로 상태값을 직접 비교하지 않는다.
- 기존 enum으로 표현 가능한 값을 새 enum으로 중복 정의하지 않는다.
- DB/API/Agent/Control PC 간 상태값 매핑을 임의로 바꾸지 않는다.
- 상태값을 임의로 추가한 뒤 일부 계층에만 반영하지 않는다.
- Agent 또는 Control PC 응답값을 검증 없이 내부 enum으로 확정하지 않는다.
- `MISSION_CANCELED`와 `SAFETY_STOP`을 같은 WebSocket 이벤트로 합치지 않는다.
