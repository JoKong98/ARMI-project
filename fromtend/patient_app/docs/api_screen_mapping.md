# ARMI 화면-API 매핑

이 문서는 현재 Flutter 태블릿 앱 화면 구조와 노션 API 명세를 연결하기 위한 초안이다.

제외 범위:
- Agent 내부 API
- 로봇 긴급 종료 버튼 상세 처리

## 1. 홈 화면

화면:
- `ArmiHomeScreen`
- `ArmiTopBar`
- `ArmiHeroSection`
- `ArmiQuickDock`

대상 API:
- `GET /api/v1/tablets/{tabletId}/home`

주요 응답 필드:
- `patientId`
- `bedStationId`
- `tabletId`
- `robotId`
- `robotAvailable`
- `hasActiveSession`
- `hasActiveMission`
- `hasActiveNurseCall`
- `voiceState`
- `quickActions[]`

프론트 매핑:
- 병상/환자 컨텍스트 표시
- 로봇 연결 가능 상태 표시
- 빠른 요청 버튼 동적 구성
- 홈 진입 시 진행 중 화면으로 복구할지 판단

## 2. 음성 요청 / 직접 입력 / 빠른 버튼 요청 접수

화면:
- `ArmiVoicePage`
- 홈의 빠른 요청 버튼
- 직접 입력 화면

대상 API:
- `POST /api/v1/tablets/{tabletId}/requests`

요청 필드:
- `inputType`: `VOICE | TEXT | QUICK_BUTTON`
- `utterance`
- `quickActionCode`

주요 응답 필드:
- `requestId`
- `sessionId`
- `chatMessageId`
- `requestStatus`
- `acceptedAt`

프론트 매핑:
- 음성 STT 결과를 `VOICE`로 전송
- 직접 입력 내용을 `TEXT`로 전송
- 빠른 요청은 `QUICK_BUTTON` + `quickActionCode`로 전송
- 응답으로 받은 `requestId`, `sessionId`를 이후 복구 키로 저장

## 3. 요청 상태 복구

화면:
- 요청 직후 복구
- 앱 재진입 후 현재 요청 복구
- 대화/진행 화면 분기

대상 API:
- `GET /api/v1/requests/{requestId}`

주요 응답 필드:
- `requestStatus`
- `latestUserText`
- `latestResponseText`
- `derivedMissions[]`
- `nurseCallId`
- `nurseCallStatus`
- `patientInquiryId`
- `inquiryStatus`
- `errorCode`
- `failReason`

프론트 매핑:
- 대화 유지 여부 판단
- 진행 화면 이동에 필요한 `missionId` 확보
- 간호사 호출 상태 표시
- 문의 저장 결과 복구
- 실패/정책 차단 문구 표시

## 4. 진행 화면 상태 복구

화면:
- `ArmiFlowScreen.progress`
- `ArmiProgressStepper`

대상 API:
- `GET /api/v1/missions/{missionId}/state`

주요 응답 필드:
- `missionId`
- `requestId`
- `sessionId`
- `patientId`
- `tabletId`
- `bedStationId`
- `robotId`
- `taskType`
- `intent`
- `missionStatus`
- `taskStatus`
- `requestedTarget`
- `currentStep`
- `progressPercent`
- `etaSeconds`
- `stepList[]`
- `message`
- `failReason`
- `errorCode`
- `retryCount`
- `robotAvailable`
- `nurseCallEnabled`

프론트 매핑:
- 진행 카드 타이틀과 설명
- 현재 단계, 진행률, ETA 표시
- 요청 대상 표시
- 실패/재시도 상태 표시
- 간호사 호출 버튼 활성화 여부 표시

## 5. 대화 내역 복구

화면:
- `ArmiFlowScreen.directInput`
- 직접 입력 대화 미리보기
- 추후 전체 대화 화면

대상 API:
- `GET /api/v1/sessions/{sessionId}/messages`

주요 응답 필드:
- `sessionId`
- `chatMessages[]`
  - `chatMessageId`
  - `requestId`
  - `speaker`
  - `text`
  - `createdAt`

프론트 매핑:
- 사용자 메시지는 우측
- AI 메시지는 좌측
- `createdAt` 기준 시간순 정렬
- 하나의 `chatMessageId`에서 USER/AI 두 말풍선이 파생될 수 있음

## 6. 음성 등록 완료

화면:
- 온보딩 마지막 단계

대상 API:
- `PATCH /api/v1/tablets/{tabletId}/voice-registration`

요청 필드:
- `voiceRegistered`

주요 응답 필드:
- `tabletId`
- `patientId`
- `voiceRegistered`
- `voiceState`

프론트 매핑:
- 음성 등록 완료 후 홈 진입 조건 갱신
- 음성 기능 사용 가능 여부 저장

## 7. 간호사 호출 생성

화면:
- 상단 호출 버튼

대상 API:
- `POST /api/v1/tablets/{tabletId}/nurse-calls`

요청 필드:
- `missionId`
- `priority`
- `requestText`

주요 응답 필드:
- `nurseCallId`
- `missionId`
- `requestId`
- `sessionId`
- `nurseCallStatus`
- `priority`
- `createdAt`
- `cancelEnabled`

프론트 매핑:
- 호출 생성 완료 UI 표시
- 호출 취소 가능 여부 반영
- 필요 시 `requestId`, `missionId`를 후속 복구 키로 저장

## 권장 연결 순서

1. 홈 초기 조회
2. 요청 생성
3. 요청 상태 복구
4. 대화 내역 복구
5. 미션 상태 복구
6. 음성 등록 완료
7. 간호사 호출 생성
