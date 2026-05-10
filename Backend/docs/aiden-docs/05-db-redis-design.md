# DB / Redis Design

## Purpose

이 문서는 PostgreSQL 영속 데이터와 Redis 휘발/실시간 데이터의 책임 분리를 정리한다.

Codex, Gemini는 Entity, Repository, migration, Redis 코드를 작성하기 전에 이 문서를 확인한다.

## Read When

- Entity, Repository, Query, Migration을 작성하거나 수정할 때
- Redis key, TTL, cache/runtime state를 작성하거나 수정할 때
- DB schema와 API/DTO 간 매핑을 수정할 때
- 영속 데이터와 실시간 상태 데이터의 저장 위치를 결정할 때

## PostgreSQL Design

Source: 데이터베이스 스키마 정의서 Ver 2.1, 최종 업데이트 2026-04-27.

주의:

- Enum 값은 최신화되지 않았을 수 있으므로 `docs/aiden-docs/06-data-enum.md`를 기준으로 관리한다.
- DB/Redis 문서의 핵심 기준은 테이블 책임, PK 명칭, 영속/휘발 데이터 분리다.
- DB 컬럼명과 Redis 필드명은 가능한 한 동일하게 맞춘다.

### Latest PK Names

| 테이블 | 최신 PK 명칭 |
| --- | --- |
| `patients` | `patient_id` |
| `tablets` | `tablet_id` |
| `robots` | `robot_id` |
| `staff` | `staff_id` |
| `bed_stations` | `bed_station_id` |
| `sessions` | `session_id` |
| `requests` | `request_id` |
| `missions` | `mission_id` |
| `chat_messages` | `chat_message_id` |
| `nurse_calls` | `nurse_call_id` |
| `patient_inquiries` | `patient_inquiry_id` |
| `robot_action_logs` | `robot_action_log_id` |
| `prohibited_items` | `prohibited_item_id` |

### Physical Resources

기준 정보 테이블:

- `patients`: 환자 정보
- `tablets`: 태블릿 기기
- `robots`: 로봇팔 기기
- `staff`: 의료진/관리자
- `bed_stations`: 병상, 태블릿, 로봇, 환자 매핑
- `prohibited_items`: 금지 품목 관리

주요 규칙:

- `patients`는 현재 `name`, `patient_status`, `voice_registered`, `age`, `sex`를 포함한다.
- `patients.age`는 `SMALLINT`, `patients.sex`는 `VARCHAR(10)` 기준이다.
- `patients.sex` 값은 `docs/aiden-docs/06-data-enum.md`의 `Sex` enum을 따른다.
- `bed_stations`는 병상 스테이션 연결 테이블이다.
- 병상 위치 중복 방지를 위해 `(room_code, bed_number)`는 unique composite 기준이다.
- `bed_stations.tablet_id`, `bed_stations.robot_id`, `bed_stations.patient_id`는 현재 매핑 기준이다.
- 소프트 삭제가 있는 테이블은 `deleted_at` 기준을 유지한다.

### Events and Workflow

이벤트/흐름 테이블:

- `sessions`: 환자 상호작용 단위
- `requests`: 사용자 요청 단위
- `missions`: Agent가 분해한 개별 실행 단위
- `chat_messages`: 사용자 원문과 AI 응답 저장

주요 규칙:

- `sessions.bed_station_id`는 대화 발생 당시 병상 스테이션 스냅샷이다.
- `requests`에는 사용자 원문을 저장하지 않는다.
- 사용자 원문은 `chat_messages.user_text`에 저장한다.
- `requests.raw_text`는 사용하지 않는다.
- `requests`는 사용자 요청 대표 상태를 관리한다.
- `missions`는 Agent가 분해한 실행 단위와 대표 상태를 관리한다.
- `missions`의 진행률, 현재 단계, ETA, step list, Control PC 이벤트 상태는 Redis에서 관리한다.
- `chat_messages.request_id`는 연결된 사용자 요청 번호이며 unique 기준이다.

### Back-office and Logs

백오피스/로그 테이블:

- `nurse_calls`: 간호사 호출 및 알림
- `patient_inquiries`: 환자 질문/불편사항 저장
- `robot_action_logs`: 로봇 실행 결과 및 오류 기록
- `prohibited_items`: 금지 품목 관리

주요 규칙:

- `nurse_calls`는 `nurse_call_id` 기준으로 호출 상태를 저장한다.
- `patient_inquiries`는 원문(`raw_text`)과 의료진 화면 표시용 요약(`content`)을 함께 저장한다.
- `patient_inquiries`에는 `inquiry_status`, `resolved_by`, `resolved_at`, `category`를 사용한다.
- `patient_inquiries.is_reviewed`, `patient_inquiries.reviewed_by`는 사용하지 않는다.
- `patient_inquiries.body_part`, `patient_inquiries.urgency`, `inquiry_type`, `target_role`은 이번 범위에서 제외한다.
- `robot_action_logs`는 Control PC 최종 응답과 이벤트의 결과 필드를 수용한다.
- 로봇 실행 결과, 오류, 실행 시간, control request 식별자는 `robot_action_logs`에 영속 저장한다.

## Redis Design

Redis는 실시간 화면 상태, 세션성 데이터, Control PC 이벤트 연계 정보만 저장한다.

Redis 설계 원칙:

- Spring Boot만 Redis를 갱신한다.
- Control PC는 Redis를 직접 수정하지 않는다.
- Agent는 Redis를 직접 조회/수정하지 않는다.
- 영속 데이터는 PostgreSQL에 저장한다.
- Redis는 빠른 조회와 휘발성 상태 관리에만 사용한다.
- 사용자 원문은 Redis에 영구 저장하지 않는다.
- FE가 요구하는 실시간 값은 Redis에서 제공한다.

FE 실시간 값 예시:

- `has_active_session`
- `has_active_mission`
- `has_active_nurse_call`
- `current_step`
- `progress_percent`
- `eta_seconds`
- `step_list`

### `tablet_runtime:{tablet_id}`

용도: 환자 초기 홈 화면 진입 시 1회 조회용 현재 런타임 상태

자료구조: Hash 또는 JSON

TTL: 없음

필드:

- `tablet_id`
- `patient_id`
- `bed_station_id`
- `robot_id`
- `session_id`
- `mission_id`
- `nurse_call_id`
- `has_active_session`
- `has_active_mission`
- `has_active_nurse_call`
- `updated_at`

주의:

- 홈 화면 시작점은 `tablet_runtime:{tablet_id}`다.
- `station_id` 대신 `bed_station_id`를 사용한다.
- `call_id` 대신 `nurse_call_id`를 사용한다.
- 긴급정지 후에도 active mission은 기존 missionId 기준으로 유지하거나 화면 정책에 따라 stopped mission으로 표시한다.
- 다음 로봇 미션은 `robot_status:{robot_id}.robot_status == IDLE`이 될 때까지 제한한다.

### `mission_state:{mission_id}`

용도: 작업 진행 화면, 리스닝 상태, 취소/실패 UI 표시

자료구조: Hash 또는 JSON

TTL: 진행 중 없음, 완료 후 10~30분 유지 권장

필드:

- `mission_id`
- `request_id`
- `session_id`
- `patient_id`
- `tablet_id`
- `bed_station_id`
- `robot_id`
- `intent`
- `mission_status`
- `requested_target`
- `current_step`
- `progress_percent`
- `eta_seconds`
- `step_list`
- `task_status`
- `message`
- `error_code`
- `retry_count`
- `fail_reason`
- `updated_at`

주의:

- `missions`는 대표 상태 저장용이다.
- 진행률, 현재 단계, 제어 PC 이벤트 상태는 `mission_state:{mission_id}`에서 관리한다.
- 긴급정지 시 기존 missionId 기준으로 갱신한다.
- 긴급정지 최종 기준은 `mission_status=CANCELED`, `task_status=SAFETY_STOP`,
  `error_code=ESTOP_TRIGGERED`, `fail_reason=EMERGENCY_STOP_REQUESTED`이다.

### `control_request_map:{control_request_id}`

용도: Control PC 요청 ID와 내부 mission ID 연결

자료구조: String(JSON)

TTL: 생성 시점부터 2시간 유지

필드:

- `control_request_id`
- `request_id`
- `mission_id`
- `session_id`
- `tablet_id`
- `patient_id`
- `bed_station_id`
- `robot_id`
- `created_at`

주의:

- Control PC 이벤트의 `mission_id`가 비어 있거나 0이면 `control_request_id`로 이 캐시를 조회해 내부 mission을 식별한다.
- Spring이 생성한 `control_request_id` 기준의 best-effort 매핑 캐시다. Redis 저장소가 없거나 조회에 실패해도 Control PC 요청 자체를 막지 않는다.
- 최종 이벤트 수신 후 별도 삭제는 하지 않고 TTL 만료에 맡긴다.

### `stt_partial:{session_id}`

용도: 본인 확인/리스닝 중 실시간 STT 부분 결과 표시

자료구조: String 또는 Hash

TTL: 5분

필드:

- `session_id`
- `partial_text`
- `stt_status`
- `error_code`
- `updated_at`

주의:

- 실시간 음성 인식 중간 결과는 DB 저장 대상이 아니다.

### `answer_payload:{session_id}`

용도: 일상 정보 응답 임시 캐시

자료구조: JSON

TTL: 10분

필드:

- `title`
- `text`
- `source_type`
- `updated_at`

주의:

- 정보성 응답 화면 표시용 임시 데이터다.
- 영구 저장 대상이 아니다.

### `chat_buffer:{session_id}`

용도: 세션 중 최근 대화 UI 표시용 버퍼

자료구조: List 또는 JSON Array

TTL: 세션 종료 후 10분

필드:

- `messages`
- `updated_at`

주의:

- `messages` 내부 단건 식별자는 `chat_message_id`를 사용한다.
- 실제 대화 이력의 영구 저장은 `chat_messages`가 담당한다.

예시:

```json
{
  "messages": [
    {
      "chat_message_id": 101,
      "speaker": "USER",
      "text": "물 좀 가져다줘",
      "created_at": "2026-04-27T10:00:00+09:00"
    },
    {
      "chat_message_id": 101,
      "speaker": "AI",
      "text": "물을 가져다드릴게요.",
      "responded_at": "2026-04-27T10:00:03+09:00"
    }
  ],
  "updated_at": "2026-04-27T10:00:03+09:00"
}
```

### `robot_status:{robot_id}`

용도: 최근 로봇 상태 캐시와 다음 미션 수락 가능 여부 판단

자료구조: Hash

TTL: 5분

필드:

- `robot_id`
- `robot_status`
- `current_mission_id`
- `last_task_status`
- `last_error_code`
- `last_seen_at`

주의:

- 최근 로봇 상태는 자주 바뀌므로 DB보다 Redis 캐시가 적합하다.
- `robot_status` 값은 `docs/aiden-docs/06-data-enum.md`의 Robot Runtime Status를 따른다.
- 다음 미션 허용 여부는 DB `robots.robot_status`가 아니라 Redis `robot_status:{robot_id}.robot_status == IDLE`
  여부로 판단한다.
- `current_mission_id`는 현재 Control PC가 수행 중이거나 정지 대상이 되는 active mission ID다.
- `EMERGENCY_STOP`은 새 Mission을 만들지 않고 `robot_status:{robot_id}.current_mission_id`를 우선 사용한다.
- Redis에 active mission ID가 없으면 tablet runtime 또는 DB `missions`의 `IN_PROGRESS` 상태를 fallback으로 조회한다.
- 긴급정지 시 `robot_status=STOPPED`, `current_mission_id=active missionId`,
  `last_task_status=SAFETY_STOP`, `last_error_code=ESTOP_TRIGGERED`로 갱신한다.

### `request_runtime:{request_id}`

용도: 요청 처리 중 임시 상태 캐시

자료구조: Hash

TTL: 30분

필드:

- `request_id`
- `session_id`
- `patient_id`
- `request_status`
- `ai_status`
- `normalized_text`
- `intent_confidence`
- `mission_ids`
- `updated_at`

주의:

- `raw_text`는 Redis에 저장하지 않는다.
- 사용자 원문은 DB `chat_messages.user_text`가 담당한다.

### `nurse_call_state:{nurse_call_id}`

용도: 간호사 호출 진행 상태 임시 캐시

자료구조: Hash 또는 JSON

TTL: 처리 완료 후 10~30분 유지 권장

필드:

- `nurse_call_id`
- `mission_id`
- `patient_id`
- `bed_station_id`
- `priority`
- `nurse_call_status`
- `resolved_by`
- `created_at`
- `resolved_at`
- `updated_at`

### `patient_inquiry_state:{patient_inquiry_id}`

용도: 의료진 화면에서 환자 질문/불편 기록 상태를 빠르게 표시하기 위한 임시 캐시

자료구조: Hash 또는 JSON

TTL: 선택 사항. MVP에서는 DB 직접 조회만으로 충분하면 생략 가능

필드:

- `patient_inquiry_id`
- `mission_id`
- `patient_id`
- `content`
- `category`
- `inquiry_status`
- `resolved_by`
- `resolved_at`
- `updated_at`

주의:

- MVP 필수 Redis key는 아니다.
- 의료진 목록 조회 성능이 문제가 될 경우 도입한다.

## Persistence Boundary

PostgreSQL에 저장할 데이터:

- 기준 정보: 환자, 태블릿, 로봇, 의료진, 병상 스테이션, 금지 품목
- 사용자 요청 대표 상태
- Agent가 분해한 실행 단위 대표 상태
- 사용자 원문과 AI 응답
- 간호사 호출 이력
- 환자 문의/불편 기록
- 로봇 실행 결과 및 오류 로그

Redis에 저장할 데이터:

- 홈 화면 runtime state
- 미션 진행률/현재 단계/ETA/step list
- Control PC request ID와 mission ID 매핑
- 실시간 STT 부분 결과
- 정보 응답 임시 payload
- 최근 대화 UI 표시용 buffer
- 최근 로봇 상태 cache
- 요청 처리 중 임시 상태
- 간호사 호출 진행 상태 cache
- 선택적 환자 문의 상태 cache

절대 기준:

- Redis는 영구 저장소가 아니다.
- 사용자 원문은 `chat_messages.user_text`에 저장한다.
- 장기 보관, 로그, 증빙 데이터는 PostgreSQL에 저장한다.

## State Update Rules

### 작업 생성 시

1. DB에 `requests`, `missions`를 저장한다.
2. 필요 시 DB에 `chat_messages`를 저장한다.
3. `tablet_runtime:{tablet_id}`를 갱신한다.
4. `mission_state:{mission_id}`를 생성한다.
5. `DELIVER_OBJECT`, `RETURN_HOME` 제어 작업이면 Mission을 실행 준비 상태로 만든 뒤 Control PC 호출 직전에
   `IN_PROGRESS`로 변경한다.
6. 제어 작업이면 `control_request_map:{control_request_id}` 생성 후 gRPC를 호출한다.
7. `robot_status:{robot_id}.robot_status`를 작업 유형에 따라 `BUSY` 또는 `RETURNING_HOME`으로 변경하고
   `current_mission_id`를 기록한다.

### 긴급 정지 요청 시

1. 새 Mission을 만들지 않는다.
2. `robot_status:{robot_id}.current_mission_id` 또는 `tablet_runtime:{tablet_id}.mission_id`를 우선 조회한다.
3. Redis에 active mission ID가 없으면 DB `missions`에서 현재 `IN_PROGRESS` mission을 조회한다.
4. active mission ID를 찾지 못하면 Control PC 호출 없이 실패 처리한다.
5. active mission ID를 찾으면 `EmergencyStopCommand.missionId`로 사용해 Control PC를 호출한다.
6. Control PC 긴급정지 접수 성공 시 active Mission의 `mission_status`를 `CANCELED`로 변경한다.
7. active Mission의 `fail_reason`에 `EMERGENCY_STOP_REQUESTED`를 저장한다.
8. `mission_state:{mission_id}`는 `mission_status=CANCELED`, `task_status=SAFETY_STOP`,
   `error_code=ESTOP_TRIGGERED`, `fail_reason=EMERGENCY_STOP_REQUESTED`로 갱신한다.
9. `robot_status:{robot_id}`는 `robot_status=STOPPED`, `current_mission_id=active missionId`,
   `last_task_status=SAFETY_STOP`, `last_error_code=ESTOP_TRIGGERED`로 갱신한다.
10. `tablet_runtime:{tablet_id}`는 기존 missionId 기준 active/stopped mission 표시 정책을 유지한다.
11. 이후 `RETURN_HOME`이 완료되어 `robot_status=IDLE`이 되기 전까지 다음 로봇 미션을 제한한다.

### Control PC 이벤트 수신 시

1. `control_request_map:{control_request_id}`를 조회한다.
2. 대응되는 `mission_id`를 획득한다.
3. `mission_state:{mission_id}`의 `task_status`, `current_step`, `progress_percent`, `message`, `error_code`, `retry_count`를 갱신한다.
4. 필요 시 `tablet_runtime:{tablet_id}`의 `mission_id`, `has_active_mission`을 갱신한다.
5. 필요 시 `robot_status:{robot_id}`의 `robot_status`, `current_mission_id`, `last_task_status`, `last_error_code`,
   `last_seen_at`을 갱신한다.
6. `task_status=COMPLETED`이면 `robot_status=IDLE`, `current_mission_id=null`로 갱신한다.
7. `task_status=FAILED`, `CANCELED`, `HW_ERROR`이면 상황에 따라 `robot_status=STOPPED` 또는 `ERROR`로 갱신한다.
8. `task_status=SAFETY_STOP`이면 `robot_status=STOPPED`로 갱신하고 `current_mission_id`는 active missionId로 유지한다.

### 작업 완료/실패 시

1. DB `missions.mission_status`에 최종 상태를 반영한다.
2. DB `robot_action_logs`에 `robot_action_log_id` 기준 로그를 저장한다.
3. `mission_state:{mission_id}`에 최종 상태를 반영한다.
4. `tablet_runtime:{tablet_id}`에서 `has_active_mission=false`로 갱신한다.
5. `robot_status:{robot_id}.robot_status`를 다음 작업 가능 여부에 맞게 갱신한다. 정상 완료 또는 복귀 완료면
   `IDLE`로 둔다.
6. 정상 완료 또는 일반 실패면 `robot_status:{robot_id}.current_mission_id`를 비운다.
7. 긴급정지된 Mission은 복귀 제어와 화면 표시를 위해 `current_mission_id`를 유지할 수 있다.
8. `control_request_map:{control_request_id}`는 짧은 TTL로 전환한다.

### 간호사 호출 생성 시

1. DB `nurse_calls`에 `nurse_call_id` 기준 호출을 저장한다.
2. `tablet_runtime:{tablet_id}`에 `nurse_call_id`, `has_active_nurse_call=true`를 반영한다.
3. 필요 시 `nurse_call_state:{nurse_call_id}`를 생성한다.
4. 의료진 화면으로 WebSocket push를 발행한다.

### 간호사 호출 완료/취소 시

1. DB `nurse_calls.nurse_call_status`에 최종 상태를 반영한다.
2. `tablet_runtime:{tablet_id}`에서 `has_active_nurse_call=false`로 갱신한다.
3. 필요 시 `nurse_call_state:{nurse_call_id}`에 최종 상태 반영 후 TTL을 부여한다.

### 환자 문의/불편 저장 시

1. DB `patient_inquiries`에 `patient_inquiry_id` 기준 기록을 저장한다.
2. 필요 시 `patient_inquiry_state:{patient_inquiry_id}`를 생성한다.
3. 의료진 화면 목록/상세 조회는 기본적으로 DB를 기준으로 한다.
4. Redis cache는 목록 성능 개선이 필요할 때만 사용한다.

## Current Runtime Update Policy

- `tablet_runtime:{tablet_id}`는 현재 활성 상태만 표현한다.
- 요청 생성 시 `tablet_runtime:{tablet_id}.session_id`, `has_active_session=true`를 갱신한다.
- 미션 생성 시 `tablet_runtime:{tablet_id}.mission_id`, `has_active_mission=true`를 갱신하고 `mission_state:{mission_id}`를 생성/갱신한다.
- 미션 취소 시 `mission_state:{mission_id}.mission_status=CANCELED`, `tablet_runtime:{tablet_id}.mission_id=null`, `has_active_mission=false`를 갱신한다.
- 간호사 호출 생성 시 `tablet_runtime:{tablet_id}.nurse_call_id`, `has_active_nurse_call=true`를 갱신하고 `nurse_call_state:{nurse_call_id}`를 생성/갱신한다.
- 간호사 호출 상태가 terminal 상태(`RESOLVED`, `CANCELED`)가 되면 `tablet_runtime:{tablet_id}.nurse_call_id=null`, `has_active_nurse_call=false`로 갱신한다.
- 마지막 `nurse_call_id` 보존은 `tablet_runtime`에서 하지 않고 DB `nurse_calls`와 `nurse_call_state:{nurse_call_id}`에서 관리한다.
- Redis 갱신 실패는 DB 상태 변경과 핵심 API 흐름을 실패시키지 않고 warn 로그 후 무시한다.

## Migration Rules

- DB schema 변경은 migration 파일로 관리한다.
- 기존 migration 파일은 수정하지 않는다.
- 새 변경은 새 version 파일로 추가한다.
- PK 명칭은 최신 PK 명칭 표를 따른다.
- Enum/status/type 값은 `docs/aiden-docs/06-data-enum.md`를 확인한 뒤 반영한다.
- Entity 변경 시 DB schema, migration, repository/query, DTO/API 영향을 함께 확인한다.

## Excluded From MVP Redis Scope

이번 MVP Redis 명세에서는 아래를 제외한다.

- 로봇 실행 로그/증빙 저장
- snapshot/image path 영속 보관
- selected label/selected position 장기 저장
- 로그 분석용 key 설계
- 메시지 큐 대체 용도
- 환자 문의 목록 전체 caching
- 호출 목록 전체 caching

## Naming Changes

Redis 주요 명칭 변경 기준:

| 기존 필드 | 수정 필드 |
| --- | --- |
| `station_id` | `bed_station_id` |
| `call_id` | `nurse_call_id` |
| `message_id` | `chat_message_id` |
| `inquiry_id` | `patient_inquiry_id` |
| `action_log_id` | `robot_action_log_id` |
| `item_id` | `prohibited_item_id` |

## Do Not

- Redis를 영구 저장소처럼 사용하지 않는다.
- 기존 migration 파일을 수정하지 않는다.
- DB 컬럼, 테이블, Redis key를 문서 확인 없이 새로 만들지 않는다.
- 사용자 원문을 `requests`나 Redis에 저장하지 않는다.
- Control PC 또는 Agent가 DB/Redis를 직접 수정하는 구조를 만들지 않는다.
- `station_id`, `call_id` 같은 구 명칭을 새 코드에 사용하지 않는다.
