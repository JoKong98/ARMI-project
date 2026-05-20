# FE Design Migration Code Map

## 0. 목적

Manus 목업 디자인을 기존 FE 프로젝트에 적용하기 전, 기존 API, 인증, 라우팅, 상태관리, WebSocket 또는 polling 흐름을 보존하기 위한 화면별 코드맵이다.

## 1. 범위

| 구분 | 경로 | 역할 |
| --- | --- | --- |
| 기존 FE | `fromtend/medical-dashboard-web` | source of truth |
| Manus 참고 코드 | `fromtend/_manus_reference` | design reference only |
| Backend | `Backend` | API/WebSocket contract reference only. 이번 문서는 FE 코드에서 API 계약 확인이 가능하여 Backend는 읽지 않음 |

## 2. 절대 준수 규칙

| 규칙 | 설명 |
| --- | --- |
| API 로직 보존 | `src/api/client.ts`, `src/api/staff.ts`, `src/api/types.ts`, `src/api/index.ts`의 fetch, token refresh, mapper, endpoint 문자열을 변경하지 않는다. |
| 인증 로직 보존 | `localStorage` token key, refresh flow, `armi-unauthorized` event, `LoginPage` submit flow를 유지한다. |
| 라우팅 보존 | 현재 `react-router`가 없고 `src/main.tsx`가 `App`을 직접 render한다. `App.tsx`의 인증 조건부 렌더링 및 `activeTab` 기반 화면 전환을 유지한다. |
| 상태관리 보존 | 전역 store 없이 `App.tsx`와 하위 컴포넌트 `useState`/`useMemo`/`useCallback`로 상태를 소유한다. props 이름, handler 연결, derived state를 유지한다. |
| WebSocket/Polling 보존 | WebSocket 구현은 확인되지 않음. `App.tsx`의 `activeTab === 'queue'` 조건과 5000ms polling을 유지한다. |
| 목업 코드 격리 | `_manus_reference`의 API, hook, router, state-management 코드는 직접 복사하지 않는다. 레이아웃, 시각 구조, className 아이디어만 기존 FE 계약에 맞게 변환한다. |

## 3. 앱 흐름 맵

| 계층 | 파일 경로 | 역할 | 비고 |
| --- | --- | --- | --- |
| App Root | `fromtend/medical-dashboard-web/src/App.tsx` | 인증 상태, 탭 전환, API 로딩, polling, 선택 상태, 액션 handler를 소유하는 실제 root component | route-level component를 겸함 |
| Main Entry | `fromtend/medical-dashboard-web/src/main.tsx` | `createRoot(document.getElementById('root')!).render(<App />)` | provider/router 없음 |
| Route/Page | `fromtend/medical-dashboard-web/src/features/auth/LoginPage.tsx` | 미인증 시 `App`에서 조건부 렌더링되는 로그인 화면 | 실제 URL route 아님 |
| Route/Page | `fromtend/medical-dashboard-web/src/features/request-queue/RequestQueuePage.tsx` | `activeTab === 'queue'`일 때 렌더링되는 요청 목록/상세 화면 | `App.tsx`에서 props 주입 |
| Route/Page | `fromtend/medical-dashboard-web/src/features/round-memo/RoundMemoPage.tsx` | `activeTab === 'memo'`일 때 렌더링되는 회진 메모 화면 | `App.tsx`에서 props 주입 |
| Tab/Page | `fromtend/medical-dashboard-web/src/components/Header.tsx` | 상단 요약 카드, 탭 버튼, API 상태, 로그아웃/인증 초기화, 현재 시각 표시 | `activeTab` 변경 handler 수신 |

## 4. 실제 화면 엔트리 파일 맵

| 화면/기능 | 엔트리 파일 | 하위 컴포넌트 | 라우트/렌더링 출처 | 비고 |
| --- | --- | --- | --- | --- |
| 앱 부트스트랩 | `fromtend/medical-dashboard-web/src/main.tsx` | `App` | `index.html`의 `#root`에 render | provider/router 없음 |
| 인증 분기 및 대시보드 Shell | `fromtend/medical-dashboard-web/src/App.tsx` | `LoginPage`, `Header`, `RequestQueuePage`, `RoundMemoPage` | `main.tsx` | source of truth. API/polling/state handler가 집중됨 |
| 로그인 | `fromtend/medical-dashboard-web/src/features/auth/LoginPage.tsx` | 없음 | `App.tsx`의 `!isAuthenticated` 조건 | `loginStaff` 직접 호출, form state 소유 |
| 헤더/탭/요약 | `fromtend/medical-dashboard-web/src/components/Header.tsx` | 내부 `SummaryCard` | `App.tsx`에서 항상 렌더링 | 현재 시각 interval 1000ms, 직원 정보 localStorage read |
| 요청 목록 탭 | `fromtend/medical-dashboard-web/src/features/request-queue/RequestQueuePage.tsx` | `RequestList`, `RequestDetail` | `App.tsx`의 `activeTab === 'queue'` | layout split 56/44 소유 |
| 요청 목록 좌측 패널 | `fromtend/medical-dashboard-web/src/features/request-queue/RequestList.tsx` | `FilterTabs`, `RequestCard` | `RequestQueuePage.tsx` | 환자 검색/선택/정렬 UI는 props handler 사용 |
| 요청 필터 탭 | `fromtend/medical-dashboard-web/src/features/request-queue/FilterTabs.tsx` | 없음 | `RequestList.tsx` | `FilterType`과 counts 계약 유지 필요 |
| 요청 카드 | `fromtend/medical-dashboard-web/src/features/request-queue/RequestCard.tsx` | `PriorityBadge`, `StatusBadge` | `RequestList.tsx` | `onSelect`, `onRespond` 이벤트 흐름 유지 필요 |
| 요청 상세 우측 패널 | `fromtend/medical-dashboard-web/src/features/request-queue/RequestDetail.tsx` | 내부 `InfoRow` | `RequestQueuePage.tsx` | 완료 메모 form state, 취소 confirm, 로봇 정지 버튼 로직 포함 |
| 회진 메모 탭 | `fromtend/medical-dashboard-web/src/features/round-memo/RoundMemoPage.tsx` | `MemoList`, `MemoDetail` | `App.tsx`의 `activeTab === 'memo'` | layout split 56/44 소유 |
| 회진 메모 목록 | `fromtend/medical-dashboard-web/src/features/round-memo/MemoList.tsx` | `MemoCard` | `RoundMemoPage.tsx` | 내부 filter state 소유 |
| 회진 메모 카드 | `fromtend/medical-dashboard-web/src/features/round-memo/MemoCard.tsx` | 없음 | `MemoList.tsx` | visual 변경 가능하나 `memo` 필드 소비 유지 필요 |
| 회진 메모 상세 | `fromtend/medical-dashboard-web/src/features/round-memo/MemoDetail.tsx` | 내부 `PainBar`, `EmptyState`, `MemoDetailContent` | `RoundMemoPage.tsx` | memo note form state와 saved timeout 포함 |
| 공통 배지 | `fromtend/medical-dashboard-web/src/components/PriorityBadge.tsx`, `fromtend/medical-dashboard-web/src/components/StatusBadge.tsx` | 없음 | `RequestCard`, `RequestDetail` | 표시 전용에 가깝지만 enum 시각 매핑 유지 필요 |

## 5. API 의존성 맵

| 화면/기능 | API Hook/Service | 파일 경로 | 함수 | Endpoint | Mapper/Type | 소비 필드 | 리스크 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 로그인 | service | `fromtend/medical-dashboard-web/src/api/staff.ts` | `loginStaff` | `POST /api/v1/staff/auth/login` | `StaffLoginRequest`, `StaffLoginResponse`, `StaffInfo` | `accessToken`, `refreshToken`, `staff` | form 디자인 변경 시 `onSubmit`, `loginId`, `password`, `isSubmitting`, `errorMessage` 흐름을 깨면 인증 불가 |
| 인증 refresh | api client | `fromtend/medical-dashboard-web/src/api/client.ts` | `refreshAccessToken`, `apiRequest` | `POST /api/v1/staff/auth/refresh` | `RefreshTokenResponse`, `ApiError`, `ApiRequestOptions` | `accessToken`, `refreshToken`, 401 failure fields | 수정 금지. silent refresh와 unauthorized dispatch가 모든 API에 영향 |
| 요청 목록 초기 로딩/수동 갱신/polling | service | `fromtend/medical-dashboard-web/src/api/staff.ts` | `getStaffNurseCalls` | `GET /api/v1/staff/nurse-calls`, query: `status`, `priority`, `patientId` | `StaffNurseCallListResponse`, `StaffNurseCallDto`, `StaffNurseCallListResult`, `mapStaffNurseCallToRequest` | `nurseCallId`, `robotId`, `missionId`, `missionStatus`, `patientId`, `patientName`, `roomCode`, `bedNumber`, `priority`, `nurseCallStatus`, `createdAt`, `requestText` | 디자인 작업 중 list item key/id/status/priority 필드를 바꾸면 polling 결과와 선택 상태가 깨짐 |
| 환자 검색/필터 | service | `fromtend/medical-dashboard-web/src/api/staff.ts` | `getAdmittedPatients` | `GET /api/v1/staff/patients`, query: `name` | `StaffPatientListResponse`, `PatientItem` | `patientId`, `name`, `patientStatus`, `roomCode`, `bedNumber` | `patientId`는 select value와 필터에 사용됨. visual select 교체 시 number/null 변환 유지 필요 |
| 회진 메모 목록 | service | `fromtend/medical-dashboard-web/src/api/staff.ts` | `getStaffInquiries` | `GET /api/v1/staff/inquiries`, query: `status` | `StaffInquiryListResponse`, `StaffInquiryDto`, `mapStaffInquiryToRoundMemo`, `RoundMemo` | `patientInquiryId`, `inquiryId`, `missionId`, `patientId`, `patientName`, `roomCode`, `bedNumber`, `content`, `requestText`, `category`, `inquiryStatus`, `createdAt`, `resolvedAt`, `checkedAt`, `memoText`, `staffMemo` | `RoundMemo.id`는 status update id로 재사용됨. key/id 변경 금지 |
| 요청 상태 변경 | service | `fromtend/medical-dashboard-web/src/api/staff.ts` | `updateStaffNurseCallStatus` | `PATCH /api/v1/staff/nurse-calls/{nurseCallId}/status` | `NurseCallStatus`, `StaffNurseCallDto`, `mapRequestStatusToNurseCallStatus` in `App.tsx` | request `status`, `assignedStaff`, `responseStartedAt`, `resolvedAt`, `notes` | 버튼 UI 변경 시 `PENDING -> IN_PROGRESS`, `IN_PROGRESS -> RESOLVED/CANCELED` guard 유지 필요 |
| 회진 문의 확인 | service | `fromtend/medical-dashboard-web/src/api/staff.ts` | `updateStaffInquiryStatus` | `PATCH /api/v1/staff/inquiries/{patientInquiryId}/status` | `StaffInquiryStatus`, `mapRoundMemoStatusToStaffInquiryStatus` in `App.tsx` | `inquiryStatus`, `resolvedAt` | 현재 FE에서 `CHECKED`만 서버 업데이트. `RESOLVED` 처리 추가는 디자인 범위 아님 |
| 미션 취소 | service | `fromtend/medical-dashboard-web/src/api/staff.ts` | `cancelMission` | `POST /api/v1/missions/{missionId}/cancel` | `CancelMissionRequest`, `CancelMissionResponse`, `canCancelRequest` in `App.tsx` and `RequestDetail.tsx` | `missionId`, `missionStatus`, `canceledAt`, `requestId`, `sessionId`, `tabletId` | cancel button markup 변경 시 `window.confirm`, `isCancelingMission`, cancelable status guard 유지 필요 |
| 로봇 긴급 정지 | service | `fromtend/medical-dashboard-web/src/api/staff.ts` | `emergencyStopRobot` | `POST /api/v1/robots/{robotId}/emergency-stop` | `RequestItem.robotId` | `robotId`, `status === IN_PROGRESS` | visual-only 변경 중 robotId 전달 누락 시 운영 버튼이 무효화됨 |
| 요청/메모 mock fallback | mock data | `fromtend/medical-dashboard-web/src/mock/requests.ts`, `fromtend/medical-dashboard-web/src/mock/roundMemos.ts` | 없음 | 없음 | `RequestItem`, `RoundMemo` | 화면 전체 표시 필드 | API 실패 fallback 유지 필요. 목업 디자인의 mock data로 대체 금지 |

## 6. WebSocket 또는 Polling 의존성 맵

| 화면/기능 | 방식 | 파일 경로 | Topic/Endpoint | Trigger | 갱신 대상 | 반드시 보존할 것 | 리스크 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 요청 목록 | Polling | `fromtend/medical-dashboard-web/src/App.tsx` | `GET /api/v1/staff/nurse-calls` | `isAuthenticated && activeTab === 'queue'`, `window.setInterval(..., 5000)` | `allNurseCalls`, `nurseCallsLoadState`, `selectedRequestId` | 5000ms interval, cleanup `clearInterval`, `loadNurseCalls({ silent: true })` | 디자인 교체 중 탭 조건이나 polling 호출 제거 시 요청 목록 실시간성 저하 |
| 요청 목록 최초 로딩 | Polling 아님, one-shot fetch | `fromtend/medical-dashboard-web/src/App.tsx` | `GET /api/v1/staff/nurse-calls` | 로그인 후 `useEffect`, `setTimeout(..., 0)` | `allNurseCalls` | `AbortController` cleanup | mount 로딩 제거 시 첫 화면이 mock에 머무를 수 있음 |
| 환자 검색 | Debounced fetch | `fromtend/medical-dashboard-web/src/App.tsx` | `GET /api/v1/staff/patients?name={debouncedPatientSearch}` | `patientSearch` 변경 후 300ms debounce | `patients`, `patientsLoadState` | debounce timeout, `AbortController`, ADMITTED filter | 검색 UI 교체 시 `onPatientSearchChange`와 string trim/debounce 유지 필요 |
| 회진 메모 | one-shot fetch | `fromtend/medical-dashboard-web/src/App.tsx` | `GET /api/v1/staff/inquiries` | 로그인 후 `useEffect` | `memos`, `inquiriesLoadState`, `memoLoadError` | fallback to `MOCK_ROUND_MEMOS` | 현재 polling 없음. 자동 갱신으로 추정해 추가하면 계약 변경 |
| WebSocket 전체 | 없음 | 확인된 FE 파일 없음 | 확인 필요 | 확인된 `stomp`, `SockJS`, `WebSocket`, `EventSource` import 없음 | 없음 | WebSocket 로직을 새로 추가하지 않는다 | Backend WebSocket 계약은 이번 디자인 이식 범위 밖. 필요 시 별도 계약 확인 필요 |
| Header 현재 시각 | Timer | `fromtend/medical-dashboard-web/src/components/Header.tsx` | 없음 | `setInterval(..., 1000)` | `now` | cleanup `clearInterval` | 디자인 변경 중 interval cleanup 누락 시 leak |

## 7. 상태관리 맵

| 화면/기능 | 상태 소유 위치 | 상태관리 방식 | 상태 필드 | 갱신 트리거 | 반드시 보존할 것 | 리스크 |
| --- | --- | --- | --- | --- | --- | --- |
| 인증 | `fromtend/medical-dashboard-web/src/App.tsx`, `fromtend/medical-dashboard-web/src/api/client.ts` | `useState`, `localStorage`, browser event | `isAuthenticated`, access token, refresh token, staff user | login success, logout, 401 `armi-unauthorized` | token key, `handleLoginSuccess`, `handleLogout`, `dispatchAuthFailureIfNeeded` | login 화면 redesign 시 callback 누락 가능 |
| active tab | `fromtend/medical-dashboard-web/src/App.tsx`, `Header.tsx` | `useState`, `sessionStorage` | `activeTab: 'queue' | 'memo'` | Header tab click, resetDashboardState | `ACTIVE_TAB_STORAGE_KEY`, `onTabChange` | router로 바꾸면 기존 session persistence와 polling 조건 변경 |
| 요청 목록 데이터 | `fromtend/medical-dashboard-web/src/App.tsx` | `useState`, `useMemo`, `useCallback` | `allNurseCalls`, `displayedNurseCalls`, `nurseCallCounts`, `selectedRequest`, `requestLoadError`, `nurseCallsLoadState` | API load, polling, filter/search/sort, status action | `RequestItem.id` string, status/priority mapping, selected id 유지 로직 | visual component가 data shape를 임의 변경하면 mapper와 action id가 깨짐 |
| 요청 필터/검색/정렬 | `fromtend/medical-dashboard-web/src/App.tsx`, `RequestList.tsx`, `FilterTabs.tsx` | `useState`, derived state | `activeFilter`, `patientSearch`, `debouncedPatientSearch`, `selectedPatientId`, `sortMode` | filter tab click, input change, select change, debounce | `FilterType`, number/null conversion, `sortNurseCalls`, `filterNurseCalls` | custom select 도입 시 `Number(event.target.value)` 계약 유지 필요 |
| 요청 액션 pending set | `fromtend/medical-dashboard-web/src/App.tsx` | `useState<Set<string>>` | `cancelingRequestIds`, `updatingRequestIds` | status update start/finally, cancel start/finally | Set add/delete immutable update | 버튼 disabled 상태 누락 시 중복 요청 가능 |
| 요청 상세 form | `fromtend/medical-dashboard-web/src/features/request-queue/RequestDetail.tsx` | local `useState` | `noteInput` | textarea change, complete click | `onComplete(item.id, noteInput)`, reset to empty | textarea를 제거하면 완료 메모 저장 흐름 변경 |
| 회진 메모 데이터 | `fromtend/medical-dashboard-web/src/App.tsx` | `useState` | `memos`, `selectedMemoId`, `memoLoadError`, `inquiriesLoadState` | inquiries API load, memo check, memo save note | `RoundMemo.id`, `mapStaffInquiryToRoundMemo` output | 디자인 변경 중 selected id/key 변경 금지 |
| 회진 메모 목록 필터 | `fromtend/medical-dashboard-web/src/features/round-memo/MemoList.tsx` | local `useState` | `filter: 'all' | InquiryStatus` | filter button click | counts and filter by `memo.inquiryStatus` | Manus tab component 복사 시 enum mismatch 가능 |
| 회진 메모 상세 form | `fromtend/medical-dashboard-web/src/features/round-memo/MemoDetail.tsx` | local `useState`, timeout | `noteInput`, `saved` | textarea change, save click, `setTimeout` 2000ms | `onSaveNote(memo.id, noteInput)`, `key={memo.id}` reset behavior | key 제거 시 선택 전환 후 textarea stale 가능 |
| Header derived summary | `fromtend/medical-dashboard-web/src/components/Header.tsx` | local `useState`, derived filter counts | `now`, `staffUser`, emergency/unconfirmed/responding/completed counts | timer 1000ms, props requests change | `getStoredStaffUser`, count conditions | summary card 디자인 변경 가능하나 count logic 유지 필요 |
| Context/Zustand/Redux/React Query | 없음 | 없음 | 확인된 dependency/import 없음 | 없음 | 새 전역 상태 도입 금지 | 목업의 `ThemeContext`, hook/state 구조 직접 복사 금지 |

## 8. 디자인 교체 가능 영역

| 화면/기능 | 파일 경로 | 교체 가능 영역 | 안전한 변경 유형 | 유지해야 할 계약 | 리스크 |
| --- | --- | --- | --- | --- | --- |
| App shell | `fromtend/medical-dashboard-web/src/App.tsx` | root wrapper `div`, `main` layout className | visual only | `LoginPage` 조건부 렌더링, `Header`, `RequestQueuePage`, `RoundMemoPage` props/state/handler/API flow | `App.tsx`는 business logic이 섞여 있어 최소 변경 권장 |
| 로그인 | `fromtend/medical-dashboard-web/src/features/auth/LoginPage.tsx` | form layout, labels, button/card className | JSX/className visual only | `handleSubmit`, `loginStaff`, `onLoginSuccess`, input `value/onChange`, `type`, `autoComplete` | button type/submit flow 훼손 가능 |
| Header | `fromtend/medical-dashboard-web/src/components/Header.tsx` | summary card markup, nav className, status badge area | presentational layout, Tailwind class, visual constants | `onTabChange`, `onLogout`, `onResetAuth`, active tab button handlers, counts | tab button handler 누락 시 화면 전환 불가 |
| 요청 탭 layout | `fromtend/medical-dashboard-web/src/features/request-queue/RequestQueuePage.tsx` | 좌우 패널 비율/spacing/className | JSX layout visual only | `RequestList`/`RequestDetail` props 전체 | props omission 시 하위 액션 중단 |
| 요청 목록 | `fromtend/medical-dashboard-web/src/features/request-queue/RequestList.tsx` | filter/search/select/list wrapper className, empty state markup | card/list markup, className | `onPatientSearchChange`, `onPatientChange`, `onSortModeChange`, `onSelect`, `onRespond`, `patients.map` key/value | custom UI 도입 시 select value number conversion 유지 필요 |
| 요청 필터 탭 | `fromtend/medical-dashboard-web/src/features/request-queue/FilterTabs.tsx` | `TABS` 표시 순서 제외한 button style, count badge style | visual-only constants/className | `FilterType` key, `countFor`, `onChange(key)` | key/enum 변경 시 filter 불일치 |
| 요청 카드 | `fromtend/medical-dashboard-web/src/features/request-queue/RequestCard.tsx` | card tone, badges 위치, text/card markup | card markup, className, icon/assets | `onClick={onSelect}`, respond button `event.stopPropagation`, `onRespond`, consumed `RequestItem` fields | event propagation 변경 시 카드 선택/처리 버튼 충돌 |
| 요청 상세 | `fromtend/medical-dashboard-web/src/features/request-queue/RequestDetail.tsx` | sections/card/modal-like markup, badges, textarea style | JSX/className visual only | `noteInput`, `handleComplete`, `handleCancelMission`, `onEmergencyStopRobot`, disabled flags, `canCancelRequest` | confirm/disabled/guard 제거 시 중복 또는 잘못된 운영 액션 발생 |
| 회진 메모 탭 layout | `fromtend/medical-dashboard-web/src/features/round-memo/RoundMemoPage.tsx` | 좌우 패널 비율/spacing/className | JSX layout visual only | `MemoList`, `MemoDetail` props | selected memo 계산 유지 |
| 회진 메모 목록 | `fromtend/medical-dashboard-web/src/features/round-memo/MemoList.tsx` | filter button style, list wrapper, empty state | presentational visual only | `filter`, counts by `inquiryStatus`, `onSelect(memo.id)` | enum label만 변경 가능. key 변경 금지 |
| 회진 메모 카드 | `fromtend/medical-dashboard-web/src/features/round-memo/MemoCard.tsx` | card markup, status pill, metadata layout | card/list markup, className | `memo`, `isSelected`, `onSelect`, consumed `RoundMemo` fields | click target 변경 시 선택 불가 |
| 회진 메모 상세 | `fromtend/medical-dashboard-web/src/features/round-memo/MemoDetail.tsx` | detail sections, `PainBar` style, textarea/button className | JSX/className visual only | `noteInput`, `saved`, `onSaveNote`, `onCheck`, `key={memo.id}` | local form reset/saved feedback 깨질 수 있음 |
| 공통 배지 | `fromtend/medical-dashboard-web/src/components/PriorityBadge.tsx`, `fromtend/medical-dashboard-web/src/components/StatusBadge.tsx` | color, size class, dot/icon | visual constants/className | accepted enum values and `size` prop | enum label/logic 변경 시 status 표현 오류 |
| 전역 CSS | `fromtend/medical-dashboard-web/src/index.css` | 제한적으로 background/scrollbar/font class 조정 가능 | visual only | Tailwind directives, global sizing | 현재 작업에서는 수정 금지. 별도 UI patch 단계에서만 검토 |

## 9. 절대 수정 금지 파일 목록

| 파일 경로 | 분류 | 수정 금지 이유 | 허용되는 사용 | 수정 시 리스크 |
| --- | --- | --- | --- | --- |
| `fromtend/medical-dashboard-web/src/api/client.ts` | API/Auth | base URL, token read/write, refresh, fetch wrapper, 401 dispatch를 소유 | read-only reference | 전체 인증/API 실패 |
| `fromtend/medical-dashboard-web/src/api/staff.ts` | API/Mapper/Type | endpoint, DTO, mapper, status/priority 변환, service 함수 소유 | read-only reference | FE-Backend 계약 불일치 |
| `fromtend/medical-dashboard-web/src/api/types.ts` | API/Type | `ApiError`, response type, request option 계약 | read-only reference | error handling 붕괴 |
| `fromtend/medical-dashboard-web/src/api/index.ts` | API | API export barrel | read-only reference | import 경로 깨짐 |
| `fromtend/medical-dashboard-web/src/types/request.ts` | Mapper/Type | `RequestItem`, `RequestStatus`, `Priority`, `FilterType` 화면 계약 | read-only reference | 화면/mapper/action 타입 불일치 |
| `fromtend/medical-dashboard-web/src/types/roundMemo.ts` | Mapper/Type | `RoundMemo`, `InquiryStatus`, `InquiryCategory` 화면 계약 | read-only reference | memo 화면/mapper/status 업데이트 불일치 |
| `fromtend/medical-dashboard-web/src/types/patient.ts` | Mapper/Type | `PatientItem`와 환자 필터 계약 | read-only reference | 환자 검색/select 필터 오류 |
| `fromtend/medical-dashboard-web/src/main.tsx` | Router/Render source | root render source. provider/router 없음이 현재 계약 | read-only reference | 앱 부트 실패 또는 라우팅 구조 변경 |
| `fromtend/medical-dashboard-web/src/App.tsx` | State/Router/Polling/API integration | 인증, 탭, API load, polling, 상태 변경 handler가 섞인 핵심 파일 | read-only reference 또는 매우 제한된 visual wrapper 변경만 별도 승인 후 | business flow regressions |
| `fromtend/medical-dashboard-web/src/features/auth/LoginPage.tsx` | Auth/UI mixed | login API 호출과 form state가 UI에 섞임 | visual reference. 구현 patch 시 handler 보존 필수 | 로그인 불가 |
| `fromtend/medical-dashboard-web/src/features/request-queue/RequestDetail.tsx` | Business logic mixed UI | status complete/cancel/emergency-stop handler, confirm, form state 포함 | visual reference. 구현 patch 시 logic 보존 필수 | 운영 액션 오작동 |
| `fromtend/medical-dashboard-web/src/features/request-queue/RequestCard.tsx` | Business logic mixed UI | card click과 respond button propagation 처리 포함 | visual reference. 구현 patch 시 event flow 보존 필수 | 선택/응답 이벤트 충돌 |
| `fromtend/medical-dashboard-web/src/features/request-queue/RequestList.tsx` | State integration UI | 환자 검색, patient select, sort select handler 연결 | visual reference. 구현 patch 시 value/onChange 보존 필수 | filter/search/sort 중단 |
| `fromtend/medical-dashboard-web/src/features/request-queue/FilterTabs.tsx` | State integration UI | `FilterType` key와 counts 매핑 | visual reference. 구현 patch 시 enum key 보존 필수 | 필터 오작동 |
| `fromtend/medical-dashboard-web/src/features/round-memo/MemoList.tsx` | State/UI | local filter state와 `InquiryStatus` 매핑 | visual reference. 구현 patch 시 filter key 보존 필수 | memo filter 오작동 |
| `fromtend/medical-dashboard-web/src/features/round-memo/MemoDetail.tsx` | State/UI | memo note local state, saved timeout, check/save handler | visual reference. 구현 patch 시 state/handler 보존 필수 | memo 저장/확인 오작동 |
| `fromtend/medical-dashboard-web/package.json` | Config | dependency/script 계약 | read-only reference | build/lint/runtime drift |
| `fromtend/medical-dashboard-web/package-lock.json` | Config | dependency lock | read-only reference | dependency drift |
| `fromtend/medical-dashboard-web/vite.config.ts` | Config | Vite build/server config | read-only reference | build/deploy drift |
| `fromtend/medical-dashboard-web/tailwind.config.js` | Config | Tailwind content/theme config | read-only reference | CSS generation drift |
| `fromtend/medical-dashboard-web/eslint.config.js` | Config | lint config | read-only reference | lint drift |
| `fromtend/medical-dashboard-web/postcss.config.js` | Config | PostCSS/Tailwind pipeline | read-only reference | CSS build failure |
| `fromtend/medical-dashboard-web/tsconfig.json`, `fromtend/medical-dashboard-web/tsconfig.app.json`, `fromtend/medical-dashboard-web/tsconfig.node.json` | Config | TypeScript project config | read-only reference | typecheck/build drift |
| `fromtend/medical-dashboard-web/.env.production` | Env/Config | API base 등 배포 환경값 가능성 | read-only reference. 값 출력 금지 | 환경/secret 노출 또는 배포 API 변경 |
| `fromtend/medical-dashboard-web/src/mock/requests.ts`, `fromtend/medical-dashboard-web/src/mock/roundMemos.ts` | Mock fallback | API 실패 fallback data | read-only reference | fallback 화면/개발 확인 흐름 변경 |
| `fromtend/_manus_reference/**` | Manus reference | design reference only. 기존 FE source of truth 아님 | read-only design reference | mock API/hook/router/state-management 오염 |

## 10. Manus 참고 코드 사용 규칙

| 참고 영역 | 참고 가능 여부 | 직접 복사 가능 여부 | 기준 |
| --- | --- | --- | --- |
| Layout structure | 가능 | 부분 가능 | 기존 컴포넌트 계약에 맞게 변환 |
| Tailwind/className | 가능 | 부분 가능 | 기존 상태/handler 유지 |
| Mock API/hooks | 불가 | 불가 | 기존 FE API가 기준 |
| Mock routing | 불가 | 불가 | 기존 routing 유지 |
| Mock state/store | 불가 | 불가 | 기존 상태관리 유지 |
| `_manus_reference/client/src/components/DashboardHeader.tsx` | 가능 | 부분 가능 | `Header.tsx`의 props, counts, tab handler, auth buttons에 맞게 재구성 |
| `_manus_reference/client/src/components/RequestsTab.tsx` | 가능 | 부분 가능 | `RequestQueuePage`, `RequestList`, `RequestCard`, `RequestDetail`로 분해해서 visual 구조만 참고 |
| `_manus_reference/client/src/components/WardMemosTab.tsx` | 가능 | 부분 가능 | `RoundMemoPage`, `MemoList`, `MemoCard`, `MemoDetail` 계약에 맞게 변환 |
| `_manus_reference/client/src/components/Map.tsx` | 제한적 | 불가에 가까움 | 기존 FE에 map data/API 계약 없음. 도입은 확인 필요 |
| `_manus_reference/client/src/contexts/ThemeContext.tsx` | 불가 | 불가 | 기존 FE에는 Context 상태관리 없음. 전역 상태 추가 금지 |
| `_manus_reference/client/src/hooks/*` | 제한적 | 불가 | `useClock` 같은 순수 표시 hook도 기존 `Header.tsx` interval 계약과 충돌 가능. 별도 승인 필요 |
| `_manus_reference/client/src/lib/mockData.ts` | 불가 | 불가 | 기존 `src/mock/*` fallback과 실제 API mapper가 기준 |
| `_manus_reference/client/src/pages/Home.tsx`, `NotFound.tsx` | 제한적 | 불가 | 기존 FE에는 router/page routing 없음. 화면 구조 참고만 가능 |
| `_manus_reference/client/src/components/ui/*` | 제한적 | 불가에 가까움 | shadcn 계열 컴포넌트 직접 복사 시 dependency/config 변경 필요 가능성. 현재 범위에서는 금지 |

## 11. 디자인 이식 전략

| 순서 | 작업 | 산출물 | 주의사항 |
| --- | --- | --- | --- |
| 1 | 기존 FE 구조 분석 | Code Map | 로직 수정 금지 |
| 2 | Manus 목업 구조 분해 | Design Reference Map | 목업 로직 복사 금지 |
| 3 | 디자인 교체 가능 영역 매핑 | Migration Plan | props/state 유지 |
| 4 | presentational 영역만 교체 | UI Patch | API/auth/routing 유지 |
| 5 | 회귀 검증 | Verification | build/lint/manual test |

## 12. 검증 체크리스트

| 검증 항목 | 명령/방법 | 기대 결과 |
| --- | --- | --- |
| Git 변경 확인 | `git status --short` | 문서 파일 외 구현 코드 변경 없음 |
| Build | `npm run build` | 성공 |
| Lint | `npm run lint` | 성공 |
| Login flow | manual test | 기존과 동일 |
| API 호출 | browser network | endpoint 변경 없음 |
| Polling/WebSocket | browser network/log | 기존 갱신 흐름 유지. 현재 FE 기준 WebSocket 없음, 요청 목록은 polling 기반 |
| 화면 렌더링 | manual test | 주요 화면 정상 표시 |
