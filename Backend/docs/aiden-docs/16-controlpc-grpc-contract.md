# Control PC gRPC Contract

## 목적

이 문서는 **Spring 서버 팀**과 **제어 PC 팀**이 동시에 개발할 수 있도록, 현재 gRPC 인터페이스와 제어 PC 책임 범위를 기준으로 **입력/출력 데이터**, **호출 흐름**, **상태/오류 처리 기준**을 정리한 문서다.

- Spring 서버는 이 문서를 기준으로 제어 PC에 작업 요청을 생성하고, 상태 이벤트/최종 결과를 해석한다.
- 제어 PC는 이 문서를 기준으로 요청 검증, 작업 수행, 상태 보고, 오류 반환을 구현한다.

## 1. 시스템 역할 분리

### Spring 서버 책임

- 사용자 요청/세션 관리
- 자연어 이해, 의도 분류, 정책 판단
- 허용 물품/금지 물품 판단
- 제어 PC로 작업 요청 생성
- 제어 PC 상태 이벤트 수신 및 사용자/상위 시스템 반영

### 제어 PC 책임

- 작업 요청 검증
- 비전 입력 처리(RGB/Depth)
- 물체 탐지 및 위치 추정
- grasp 후보 생성/선택
- 로봇팔 경로 생성 및 실행
- 실행 중 상태 추적
- 최종 성공/실패/예외 결과 반환

제어 PC는 “정해진 작업을 실제 환경에서 안전하게 수행하는 실행 노드”로 본다.

## 2. 외부 인터페이스 개요

gRPC 서비스명:

- `parametric_arm.control.v1.ControlTaskService`

제공 메서드:

1. `SubmitTask`
2. `StreamTaskEvents`
3. `Health`

### 현재 Spring 구현 상태 (2026-05-06)

이 문서는 최종 Control PC gRPC 목표 계약으로 유지한다. 다만 현재 Spring 구현은 아직 real gRPC가 아니다.

현재 내부 구현:

```java
ControlHealthResult health();
ControlSubmitResult submitTask(ControlTaskCommand command);
ControlSubmitResult emergencyStop(EmergencyStopCommand command);
```

현재 상태:

- `ControlPcClient` interface와 `FakeControlPcClient`가 존재한다.
- `FakeControlPcClient`는 local/dev/test profile에서 사용된다.
- proto 파일, generated stub, real gRPC client가 존재한다.
- Gradle protobuf/gRPC plugin과 dependency가 추가되어 있다.
- 일반 로봇 작업은 `controlPcClient.submitTask(ControlTaskCommand)`로 호출한다.
- 현재 `submitTask(ControlTaskCommand)` 경로에서 처리하는 task type은 `PICK_AND_DELIVER`, `RETURN_OBJECT_TO_ORIGIN`, `RETURN_HOME`이다.
- 현재 `ControlTaskType`에는 `PICK_AND_DELIVER`, `RETURN_OBJECT_TO_ORIGIN`, `RETURN_HOME`, `EMERGENCY_STOP`이 있다.
- Spring 내부에서는 Emergency Stop을 `controlPcClient.emergencyStop(EmergencyStopCommand)`로 분리해 호출한다.
- real gRPC adapter는 별도 RPC가 아니라 `SubmitTask.task_type=EMERGENCY_STOP`으로 전송한다.
- `StreamTaskEvents` 수신 루프가 구현되어 있고, 수신 이벤트는 Spring이 Mission runtime/WebSocket/DB 상태로 반영한다.

현재 구현과 목표 gRPC 계약 사이에는 adapter mapping이 필요하다. real gRPC client는 내부 `ControlPcClient` contract 뒤에 구현하고, Agent executor나 facade가 generated stub에 직접 의존하지 않게 유지한다.

## 3. API별 역할

### 3.1 SubmitTask

Spring 서버가 제어 PC에 **단건 작업 요청**을 보낸다.

대표 용도:

- 물품 집기 및 전달
- 홈 복귀
- 긴급 정지

현재 Spring 내부 구현에서는 긴급 정지를 별도 `emergencyStop(...)` command로 분리한다.
real gRPC adapter는 Control PC proto에 별도 emergency stop RPC가 없으므로 `SubmitTask.task_type=EMERGENCY_STOP`으로 전송한다.

### 3.2 StreamTaskEvents

Spring 서버가 제어 PC의 **작업 진행 상태 이벤트를 스트리밍**으로 구독한다.

대표 용도:

- 진행률 표시
- 현재 단계 표시
- 실패 직전/안전 정지/대기 상태 감지
- 디버깅 및 로그 수집

### 3.3 Health

Spring 서버가 제어 PC의 **준비 상태**를 확인한다.

대표 용도:

- 서버 기동 시 readiness 체크
- 작업 요청 전 사전 점검
- 장애 상황 확인

## 4. SubmitTask 요청 데이터

Spring -> Control PC

| 이름 | 타입 | 필수 여부 | 용도 | 가능한 값 / 예시 |
| --- | --- | --- | --- | --- |
| `mission_id` | string | Y | 작업 요청 식별자 | UUID, `req-20260422-001` |
| `task_type` | string | Y | 작업 유형 | `PICK_AND_DELIVER`, `RETURN_OBJECT_TO_ORIGIN`, `RETURN_HOME`, `EMERGENCY_STOP` |
| `target_item` | string | N* | 요청 물품명 | `물컵`, `휴대폰`, `리모컨`, `bottle` |
| `delivery_zone` | string | N* | 전달 목표 영역 이름 | `patient_hand_zone`, `bed_left_side` |
| `delivery_position` | Point | N | 전달 목표 좌표 | `{x, y, z}` |
| `delivery_z_is_surface` | bool | N | z값 해석 기준 | `true`: 표면 높이, `false`: 정확한 목표점 높이 |
| `max_retries` | int32 | N | 재시도 허용 횟수 | `0`, `1`, `2` |
| `execute` | bool | N | 실제 실행 여부 | `false`: planning-only 검증 요청 |

현재 proto 기준 실제 `SubmitTaskRequest` 필드는 아래를 추가로 포함한다.

- `mission_id: int64`
- `request_id: int64`
- `session_id: int64`
- `tablet_id: string`
- `patient_id: int64`
- `bed_station_id: int64`
- `robot_id: string`
- `timeout_sec: int32`
- `plan_only: bool`
- `plan_mode: string`

주의:

- 위 표의 `execute`는 현재 proto 필드명이 아니다. 구현은 `plan_only=false`, `plan_mode="execute"` 조합을 사용한다.
- 버튼 기반 Return Home dispatch는 `task_type=RETURN_HOME`, `timeout_sec=60`, `max_retries=0`, `plan_only=false`, `plan_mode=execute`로 고정 전송한다.
- Quick put-back dispatch는 Control PC `server.send_task("RETURN_OBJECT_TO_ORIGIN", target_item=..., timeout_sec=..., max_retries=..., plan_only=..., selected_robot_id=...)` 형태를 매핑한다. Spring proto에는 `selected_robot_id`가 없으므로 `robot_id`를 사용하며, `delivery_zone`과 `plan_mode`는 보내지 않는다.

### Point 타입

| 이름 | 타입 | 용도 |
| --- | --- | --- |
| `x` | double | 좌표 x |
| `y` | double | 좌표 y |
| `z` | double | 좌표 z |

### 요청 유효성 기본 규칙

- `mission_id`, `task_type`는 필수
- `task_type = PICK_AND_DELIVER`인 경우 `target_item`, `delivery_zone` 필수
- `delivery_zone`과 `delivery_position`은 함께 쓰거나, 최소 하나는 제공하는 것을 권장
- `execute = false`이면 planning-only 검증 요청으로 사용 가능

## 5. SubmitTask 응답 데이터

Control PC -> Spring

| 이름 | 타입 | 용도 | 가능한 값 / 예시 |
| --- | --- | --- | --- |
| `success` | bool | 요청 성공 여부 | `true`, `false` |
| `result` | string | 최종 결과 요약 | `SUCCESS`, `FAIL` |
| `task_status` | string | 최종 작업 상태 | `COMPLETED`, `FAILED`, `CANCELED`, `SAFETY_STOP` 등 |
| `error_code` | string | 오류 코드 | `SERVICE_UNAVAILABLE`, `CONTROL_TIMEOUT`, `ROS_ERROR` 등 |
| `message` | string | 설명 메시지 | 자유 문자열 |
| `selected_label` | string | 선택된 대상 라벨 | `cup`, `bottle` |
| `selected_score` | float | 선택 대상 점수 | 예: `0.92` |
| `selected_position` | Point | 선택된 대상 위치 | `{x, y, z}` |
| `snapshot_path` | string | 스냅샷/증빙 이미지 경로 | `/logs/snapshot_001.png` |
| `retry_count` | int32 | 실제 재시도 횟수 | `0`, `1`, `2` |
| `execution_time_ms` | int64 | 실행 시간(ms) | `1250` |

### 응답 해석 가이드

- `success = true`라도 `result`와 `task_status`를 함께 확인하는 것을 권장
- `success = false`이면 `error_code`, `message`, `retry_count`를 반드시 함께 기록
- `selected_*` 계열은 탐지/선택된 물체 메타데이터로 활용 가능
- `snapshot_path`는 디버깅, QA, 로그 저장에 활용 가능

## 6. StreamTaskEvents 구독 필터

| 이름 | 타입 | 필수 여부 | 용도 | 가능한 값 / 예시 |
| --- | --- | --- | --- | --- |
| `mission_id` | string | N | 특정 요청의 이벤트만 구독 | 특정 요청 ID 또는 빈 문자열 |

### 필터 규칙

- `mission_id`만 넣으면 특정 요청만 추적 가능

## 7. StreamTaskEvents 이벤트 데이터

| 이름 | 타입 | 용도 | 가능한 값 / 예시 |
| --- | --- | --- | --- |
| `timestamp_unix_ms` | int64 | 이벤트 발생 시각(ms) | Unix epoch milliseconds |
| `mission_id` | string | 요청 식별자 | 요청 ID 문자열 |
| `task_type` | string | 작업 유형 | `PICK_AND_DELIVER`, `RETURN_OBJECT_TO_ORIGIN`, `RETURN_HOME`, `EMERGENCY_STOP` |
| `task_status` | string | 현재 작업 상태 | 아래 상태값 표 참고 |
| `current_step` | string | 현재 세부 단계 | `pregrasp`, `grasp`, `lift`, `release`, `return_home` 등 |
| `progress_percent` | float | 진행률 | `0.0 ~ 100.0` 권장 |
| `message` | string | 상태 설명 메시지 | 자유 문자열 |
| `error_code` | string | 현재 오류 코드 | 오류 발생 시 코드 값 |
| `selected_label` | string | 선택 대상 라벨 | `cup`, `bottle` |
| `selected_score` | float | 선택 대상 점수 | confidence 또는 selection score |
| `selected_position` | Point | 선택된 대상 위치 | `{x, y, z}` |
| `snapshot_path` | string | 스냅샷 경로 | 파일 경로 |
| `retry_count` | int32 | 누적 재시도 횟수 | `0`, `1`, `2` |

## 8. 권장 상태값 목록

현재 제어 PC 설계 기준으로 아래 상태값을 권장한다.

| 상태값 | 의미 | Spring 서버 처리 가이드 |
| --- | --- | --- |
| `READY` | 작업 가능 상태 | 요청 가능 |
| `RECEIVED` | 요청 수신 완료 | 접수 상태 표시 |
| `VALIDATED` | 요청 검증 완료 | 정상 진행 상태 |
| `DETECTING` | 대상 탐지 중 | 탐지 중 UI 표시 |
| `PENDING` | 추가 판단 대기 | 내부 선택 대기 또는 추가 입력 대기 |
| `TARGET_SELECTED` | 대상 선택 완료 | 선택 대상 표시 가능 |
| `PLANNING` | 경로 생성 중 | 작업 준비 중 UI 표시 |
| `EXECUTING` | 로봇 동작 실행 중 | 실행 중 상태 표시 |
| `PICKED` | 물체 집기 완료 | 전달 단계 진입 가능 |
| `DELIVERING` | 전달 중 | 전달 중 상태 표시 |
| `COMPLETED` | 작업 완료 | 완료 처리 |
| `FAILED` | 작업 실패 | 실패 사유 표시 |
| `CANCELED` | 작업 취소 | 취소 상태 표시 |
| `HW_ERROR` | 하드웨어 이상 | 관리자/복구 플로우 분기 |
| `SAFETY_STOP` | 안전 정지 | 즉시 경고 및 관리자 개입 |
| `WAITING_CONFIRMATION` | 사용자 확인 필요 | 상위 시스템에서 추가 확인 필요 |

현재 코드상 `task_status`는 string 자유값이므로, Spring/제어 PC 양쪽에서 **공통 enum 또는 상수 목록**으로 맞추는 것을 권장한다.

`mission_id`와 `control_request_id`가 모두 비어 있는 `HW_ERROR` event는 예외적으로 `robot_id` 기준 활성 로봇 작동 미션을 찾는다. 대상은 `ROBOT_ACTION` + `DELIVER_OBJECT`/`RETURN_OBJECT_TO_ORIGIN`/`RETURN_HOME` + `READY`/`IN_PROGRESS` 미션으로 제한하며, 찾은 미션은 `FAILED` 처리 후 `MISSION_FAILED`와 `ROBOT_STATUS_CHANGED`를 발행한다. Redis robot runtime은 `robotStatus=ERROR`, `lastTaskStatus=HW_ERROR`로 저장한다.

## 9. 권장 오류 코드 체계

현재 구현 코드에서 확인되는 값:

- `SERVICE_UNAVAILABLE`
- `CONTROL_TIMEOUT`
- `ROS_ERROR`

동시에 실제 운영을 위해 아래처럼 확장하는 것을 권장한다.

| 오류 코드 | 의미 | 재시도 가능 여부 |
| --- | --- | --- |
| `SERVICE_UNAVAILABLE` | 제어 서비스 미준비 | Y |
| `CONTROL_TIMEOUT` | 제어 응답 시간 초과 | Y |
| `ROS_ERROR` | ROS 내부 오류 | 조건부 |
| `TARGET_NOT_FOUND` | 대상 물체 미탐지 | Y |
| `MULTIPLE_TARGETS` | 동일 후보 다수로 모호 | 조건부 |
| `DEPTH_ESTIMATION_FAILED` | 깊이/좌표 계산 실패 | Y |
| `UNREACHABLE_TARGET` | 로봇 도달 불가 | N |
| `GRASP_FAILED` | 파지 실패 | Y |
| `COLLISION_RISK` | 충돌 위험 감지 | 조건부 |
| `DELIVERY_POSE_INVALID` | 전달 위치 확보 실패 | N |
| `HW_ERROR` | 하드웨어 이상 | N |
| `ESTOP_TRIGGERED` | 긴급 정지 발생 | N |
| `USER_CONFIRMATION_REQUIRED` | 사용자 확인 필요 | 상위 확인 필요 |

## 10. Health 인터페이스

### Health 요청

입력 필드 없음

### Health 응답

| 이름 | 타입 | 용도 | 가능한 값 / 예시 |
| --- | --- | --- | --- |
| `ready` | bool | 제어 PC 준비 여부 | `true`, `false` |
| `message` | string | 준비 상태 설명 | `ready: /control_task`, `waiting for ROS service: /control_task` |

### 사용 가이드

- Spring 서버는 제어 PC 상태 점검 시 `Health`를 우선 호출
- `ready = false`이면 `SubmitTask` 요청 전송 금지 권장
- 운영 대시보드/헬스체크에 연결 가능

## 11. Spring 서버 <-> 제어 PC 권장 호출 흐름

### 11.1 일반 작업 흐름

1. Spring 서버가 `Health`로 준비 상태 점검
2. 준비 상태면 `SubmitTask` 호출
3. 동시에 `StreamTaskEvents`로 해당 `mission_id` 이벤트 구독
4. Spring 서버는 이벤트를 기반으로 사용자 상태/UI 갱신
5. 최종 `SubmitTaskResponse` 또는 이벤트 종료 상태로 완료/실패 처리

### 11.2 planning-only 검증 흐름

1. Spring 서버가 `execute=false`로 `SubmitTask` 호출
2. 제어 PC는 실제 하드웨어 실행 없이 planning 결과만 반환
3. Spring 서버는 사전 검증, 데모, 테스트에 활용

### 11.3 긴급 정지 흐름

1. Spring 서버 또는 물리 버튼이 긴급 정지 발생
2. 제어 PC는 즉시 작업 중단
3. 이벤트 스트림에 `SAFETY_STOP` 또는 유사 상태 전송
4. 최종 응답에 긴급 정지 관련 오류 코드 반영

### 11.4 Spring 현재 Emergency Stop 기준

현재 Spring 구현 기준:

- Emergency Stop은 새 Mission을 생성하지 않는다.
- 기존 active Mission을 대상으로 한다.
- `ControlPcClient.emergencyStop(EmergencyStopCommand)`를 별도 호출한다.
- 성공 시 기존 Mission은 `CANCELED` 처리한다.
- 현재 구현 상수는 `missions.fail_reason=EMERGENCY_STOP_REQUESTED`, `error_code=ESTOP_TRIGGERED`다.
- 목표 계약/FE 표시명에서 `EMERGENCY_STOP`으로 단순화할지, 현재 구현 상수 `EMERGENCY_STOP_REQUESTED`를 유지할지 정리가 필요하다.
- WebSocket 이벤트는 `SAFETY_STOP`을 사용한다.
- `RobotActionLog`에는 `action_type=EMERGENCY_STOP`과 dispatch 요청/응답 결과를 저장한다.

TODO:
최종 gRPC 계약에서 Emergency Stop을 별도 RPC로 둘지,
`SubmitTask.task_type=EMERGENCY_STOP`으로 통합할지 Control PC 팀과 확정한다.

권장 방향은 별도 `EmergencyStop` RPC다. Emergency Stop은 새 작업 제출이 아니라 active mission을 즉시 중단하는 제어 명령이기 때문이다.

만약 `SubmitTask.task_type=EMERGENCY_STOP` 방식으로 통합할 경우 필요한 조건:

- 일반 작업 큐에 들어가지 않고 즉시 처리되어야 한다.
- Control PC가 BUSY 상태여도 거절하지 않아야 한다.
- 일반 작업과 timeout/retry/priority 정책을 분리해야 한다.
- 응답 의미가 “작업 접수”가 아니라 “정지 명령 수신/처리”임을 표현해야 한다.

## 12. 제어 PC 내부 처리 플로우

개발 기준:

1. 작업 요청 수신
2. 요청 검증
3. 작업 컨텍스트 생성
4. 환경 인식 및 객체 탐지
5. 위치 추정 및 좌표 변환
6. 대상 선택
7. 전달 위치 산출
8. grasp 후보 선택
9. 경로 계획
10. 실행 및 상태 모니터링
11. 예외 처리 및 재시도
12. 상태 이벤트 및 최종 결과 반환

## 13. 구현 시 주의사항

### Spring 서버 팀

- `task_type`, `task_status`, `error_code`는 문자열이지만 사실상 **표준값 집합**으로 관리해야 함
- `mission_id`는 반드시 고유하게 생성
- `timeout_sec`은 통신 timeout이 아니라 제어 PC 작업 응답 기준 시간으로 사용될 수 있으니 보수적으로 설정
- `execute=false` 모드를 활용하면 하드웨어 없이 병행 개발 가능
- `StreamTaskEvents`는 선택이 아니라 사실상 필수에 가깝다. 진행 상태 추적과 실패 원인 파악에 중요함

### 제어 PC 팀

- `SubmitTaskResponse`와 `StreamTaskEvents`의 상태/오류 코드 체계를 일관되게 유지해야 함
- `selected_label`, `selected_position`, `snapshot_path`는 디버깅에 매우 유용하므로 가능하면 채우는 것을 권장
- planning-only / simulation / real-hardware 모드를 내부적으로 구분하는 것이 좋음
- 물컵 등 자세 제약이 있는 물체는 orientation constraint 적용 여부를 상태/로그에 남기는 것을 권장

## 14. 권장 공통 합의 사항

Spring 서버와 제어 PC는 아래 항목을 별도 enum/상수 문서로 맞추는 것을 권장한다.

- `task_type`
- `task_status`
- `error_code`
- `delivery_zone`
- `current_step`

## 15. 향후 확장 포인트

- 사용자 확인 필요 상태(`WAITING_CONFIRMATION`)를 상위 시스템과 정식 연동
- 다중 후보 선택 이유(`selectionReason`) 별도 필드화
- `recoverable` 또는 `retryable` 필드 응답 추가
- 실행 증빙용 `execution_trace_id` 추가
- 감지 결과/스냅샷/로그의 저장 경로 규칙 표준화

## Monitoring MVP 기준

- 현재 MVP의 code/proto는 `ControlBridgeService/OpenControlChannel` bidirectional stream을 사용한다.
- Spring Boot는 `ControlPcMessage` 안의 `ControlTaskEvent`를 수신해 monitoring metric을 기록한다.
- 이 문서의 `StreamTaskEvents` 관련 내용은 이전 또는 후속 contract 방향을 설명한다.
- 현재 monitoring 구현 기준은 `GrpcControlBridgeService.openControlChannel`과 `ControlPcTaskEventProcessor.process`다.
