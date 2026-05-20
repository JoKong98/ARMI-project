# FE Design Migration Plan

## 0. 목적

Manus 목업 디자인을 기존 FE 프로젝트에 적용하기 위한 실제 이식 계획이다. 이 문서는 코드 수정 전 계획 문서이며, 기존 API/auth/router/state-management/polling 흐름을 보존하는 것을 전제로 한다.

---

## 1. 현재 판단

| 항목 | 판단 | 이유 |
| --- | --- | --- |
| 1차 적용 대상 | 요청 목록 탭 | `_manus_reference`의 핵심 디자인 reference가 `client/src/pages/Home.tsx`, `client/src/components/PatientCardGrid.tsx` 기반 요청 카드 grid와 요약/필터 UI에 집중되어 있음 |
| 회진 메모 탭 처리 | 이번 단계에서 직접 이식 대상으로 확정하지 않음 | 회진 메모 탭 전용 Manus 디자인 reference가 없음. 다만 token, typography, primitive는 확장 가능하게 설계 |
| 목업 코드 처리 원칙 | design reference only | `mockData.ts`, `App.tsx`, router, theme context, shadcn UI, server/config는 기존 FE 계약과 충돌 가능 |
| 기존 FE 로직 처리 원칙 | source of truth 유지 | `src/App.tsx`의 API 호출, polling, auth, tab state, handler, mapper/type 변환을 유지하고 View에는 props만 전달 |
| 디자인 시스템 적용 여부 | 적용 | 카드 radius, 색상, emergency tone, typography, spacing, shadow, glass effect를 화면별 하드코딩하지 않기 위해 token/primitive 중심으로 계획 |

---

## 2. 적용 전략

| 전략 | 내용 | 채택 여부 | 이유 |
| --- | --- | --- | --- |
| 요청 목록 탭 먼저 적용 | `RequestQueuePage`, `RequestList`, `RequestCard`, `RequestDetail`, `FilterTabs`의 View 영역을 Manus 카드/요약/필터 디자인으로 재구성 | 채택 | reference가 요청 목록 중심이며 기존 FE polling/API/status handler를 유지하면서 효과 확인 가능 |
| 요청 목록 + 회진 메모 동시 적용 | 요청 목록과 회진 메모 탭을 동시에 Manus 스타일로 변경 | 미채택 | 회진 메모 전용 reference가 없어 과도한 추정이 필요하고 회귀 범위가 커짐 |
| 공통 디자인 컨셉만 먼저 정의 | color, typography, radius, spacing, glass, shadow token을 먼저 문서화하고 이후 View에 적용 | 채택 | 요청 목록 적용 후 회진 메모 탭으로 확장할 때 반복 하드코딩 방지 |
| 디자인 토큰/공통 컴포넌트 선정의 | `GlassPanel`, `GlassCard`, `StatusBadge`, `PriorityBadge`, `Text`, `Heading`, `ActionButton` 등 primitive 후보를 선정 | 채택 | View 컴포넌트가 API/auth/router/store를 알지 않도록 presentational boundary를 만들기 위함 |

---

## 3. 실제 복사 후보 Manus 파일

| Manus 파일/폴더 | 용도 | 복사 대상 경로 | 처리 방식 | 이유 |
| --- | --- | --- | --- | --- |
| `fromtend/_manus_reference/client/src/index.css` | glassmorphism, card flip, glow, motion, monospace number, scrollbar style | `fromtend/medical-dashboard-web/src/index.css` 또는 `fromtend/medical-dashboard-web/src/styles/design-tokens.css` 후보 | 참고 | Tailwind v4 문법과 `tw-animate-css` import가 기존 Tailwind v3 프로젝트와 다름. 필요한 CSS class만 변환 필요 |
| `fromtend/_manus_reference/client/src/components/PatientCardGrid.tsx` | 요청 카드 grid, 3:4 card, glass card, high glow, front/back 구조 | `fromtend/medical-dashboard-web/src/features/request-queue/views/RequestCardGridView.tsx` 후보 | 참고 | `PatientCard`, `RiskLevel`, `RequestStatus`, `onSaveMemo`가 mock 계약이라 직접 복사 금지. JSX 구조와 시각 값만 재작성 |
| `fromtend/_manus_reference/client/src/pages/Home.tsx` | compact header, summary badge, filter chip, card grid composition | `fromtend/medical-dashboard-web/src/features/request-queue/views/RequestQueueView.tsx` 후보 | 참고 | `PATIENT_CARDS`, local filter state, body style side effect가 포함되어 직접 복사 위험 |
| `fromtend/_manus_reference/client/src/components/ui/badge.tsx` | badge variant 구조 참고 | `fromtend/medical-dashboard-web/src/components/primitives/StatusBadge.tsx` 또는 기존 `src/components/StatusBadge.tsx` 개선 후보 | 참고 | Radix/shadcn dependency와 `cn()` 전제가 있어 직접 복사 금지 |
| `fromtend/_manus_reference/client/src/components/ui/button.tsx` | button variant 구조 참고 | `fromtend/medical-dashboard-web/src/components/primitives/ActionButton.tsx` 후보 | 참고 | `@radix-ui/react-slot`, `class-variance-authority`, `cn()` dependency 필요 |
| `fromtend/_manus_reference/client/src/components/ui/card.tsx` | card primitive 구조 참고 | `fromtend/medical-dashboard-web/src/components/primitives/GlassCard.tsx` 후보 | 참고 | 기존 FE에는 UI library 체계가 없으므로 경량 presentational component로 재작성 필요 |
| `fromtend/_manus_reference/client/src/components/ui/textarea.tsx` | textarea glass style 참고 | `fromtend/medical-dashboard-web/src/components/primitives/Textarea.tsx` 후보 | 참고 | 1차 범위에서는 의료진 호출 메모 입력을 제거하므로 요청 목록 탭에는 직접 적용하지 않음. 추후 회진 메모 탭 확장 시 참고 |
| `fromtend/_manus_reference/client/public/*` | public resource | 확인 필요 | 버림 | 현재 이식 가능한 image/svg/font asset은 확인되지 않음. `__manus__` debug 파일은 복사 금지 |
| `fromtend/_manus_reference/client/src/assets/*` | image/svg/font asset | 확인 필요 | 버림 | 현재 파일 목록에서 `src/assets` 폴더와 실제 asset 파일은 확인되지 않음 |

---

## 4. 복사하지 않고 참고만 할 파일

| Manus 파일/폴더 | 용도 | 처리 방식 | 참고할 내용 | 직접 복사 금지 이유 |
| --- | --- | --- | --- | --- |
| `fromtend/_manus_reference/client/src/App.tsx` | `wouter` router, provider, toaster, error boundary bootstrap | 버림 | 없음 | 기존 FE `src/App.tsx`가 auth/API/polling/tab state를 소유. router/provider 도입 금지 |
| `fromtend/_manus_reference/client/src/main.tsx` | Manus root render | 버림 | 없음 | 기존 FE `src/main.tsx` 유지 필요 |
| `fromtend/_manus_reference/client/src/pages/Home.tsx` | page-level dashboard | 참고 | header/subbar/filter/card grid 레이아웃 | mock state, local filters, `document.body.style.background`, `PATIENT_CARDS` 직접 사용 |
| `fromtend/_manus_reference/client/src/components/PatientCardGrid.tsx` | page-level card grid + card item | 참고 | 3:4 card, glass, glow, front/back, empty state | mock type과 memo save demo state가 기존 FE API/status handler와 다름 |
| `fromtend/_manus_reference/client/src/lib/mockData.ts` | mock patients/calls/status labels/helpers | 버림 | label naming 참고 정도 | 기존 FE `src/api/staff.ts`, `src/types/request.ts`가 type/source of truth. `COMPLETED`와 `RESOLVED` 불일치 |
| `fromtend/_manus_reference/client/src/contexts/ThemeContext.tsx` | theme context/localStorage | 버림 | 없음 | 기존 FE 상태관리 방식과 충돌. 전역 Context/store 추가 금지 |
| `fromtend/_manus_reference/client/src/lib/utils.ts` | `cn()` helper | 참고 | variant class 조합 방식 | `clsx`, `tailwind-merge` dependency가 기존 FE에 없음. package 수정 금지 |
| `fromtend/_manus_reference/client/src/components/Map.tsx` | Google Maps/Forge script loader | 버림 | 없음 | 요청 목록 디자인 이식 범위 밖이며 env/API/script injection 포함 |
| `fromtend/_manus_reference/client/src/components/ManusDialog.tsx` | Manus auth dialog | 버림 | modal visual 일부만 추후 참고 가능 | 기존 staff auth/token/session과 충돌 |
| `fromtend/_manus_reference/client/src/pages/NotFound.tsx` | route page | 버림 | 없음 | 기존 FE에는 URL router 없음 |
| `fromtend/_manus_reference/client/src/components/ui/*` | shadcn/Radix UI kit | 참고 | primitive naming, variant 구조, spacing | 직접 복사 시 dependency/config/provider 변경 필요 |
| `fromtend/_manus_reference/vite.config.ts` | Vite config, Manus runtime plugin | 버림 | 없음 | 기존 Vite/Tailwind/config 수정 금지 |
| `fromtend/_manus_reference/package.json`, `pnpm-lock.yaml` | dependency 비교 | 참고 | 추가 의존성 후보 파악 | package 수정 및 install 금지 |

---

## 5. 새로 만들 View 컴포넌트 목록

| View 컴포넌트 | 생성 후보 경로 | 역할 | 입력 Props | 금지 사항 |
| --- | --- | --- | --- | --- |
| `RequestQueueView` | `fromtend/medical-dashboard-web/src/features/request-queue/views/RequestQueueView.tsx` | 요청 목록 탭 전체 presentational shell. header summary, filter 영역, card grid, detail panel 배치 | `requests`, `selectedRequest`, `counts`, `activeFilter`, `selectedId`, `sortMode`, `patients`, `patientSearch`, `selectedPatientId`, `roomFilter`, `roomCounts`, `isPatientsLoading`, handlers | API/auth/router/store 직접 접근 금지 |
| `RequestSummaryBarView` | `fromtend/medical-dashboard-web/src/features/request-queue/views/RequestSummaryBarView.tsx` | Manus `SummaryBadge` 스타일의 요청 count bar | `counts`, `activeFilter`, `onFilterChange` | API/auth/router/store 직접 접근 금지 |
| `RequestFilterBarView` | `fromtend/medical-dashboard-web/src/features/request-queue/views/RequestFilterBarView.tsx` | 환자 검색, 환자 select, sort, filter chip, room chip UI | `patients`, `patientSearch`, `selectedPatientId`, `sortMode`, `roomFilter`, `roomCounts`, `isPatientsLoading`, handlers | API/auth/router/store 직접 접근 금지 |
| `RequestCardGridView` | `fromtend/medical-dashboard-web/src/features/request-queue/views/RequestCardGridView.tsx` | Manus `PatientCardGrid`를 기존 `RequestItem` 기반 grid로 재작성 | `requests`, `selectedId`, `onSelect`, `onRespond`, `updatingRequestIds`, `emptyMessage` | API/auth/router/store 직접 접근 금지 |
| `RequestGlassCardView` | `fromtend/medical-dashboard-web/src/features/request-queue/views/RequestGlassCardView.tsx` | 단일 요청 카드. room/bed/patient/status/priority/request text/time/action 표시 | `item`, `isSelected`, `isUpdating`, `onSelect`, `onRespond` | API/auth/router/store 직접 접근 금지 |
| `RequestDetailPanelView` | `fromtend/medical-dashboard-web/src/features/request-queue/views/RequestDetailPanelView.tsx` | 선택 요청 상세 presentational panel. 사용자 요청 내용을 크게 보여주는 read-only 중심 패널 | `item`, `isCancelingMission`, `isUpdatingStatus`, action handlers | API/auth/router/store 직접 접근 금지 |
| `RequestEmptyStateView` | `fromtend/medical-dashboard-web/src/features/request-queue/views/RequestEmptyStateView.tsx` | 필터 결과 없음/선택 없음 표시 | `title`, `description`, `tone` | API/auth/router/store 직접 접근 금지 |
| `GlassPanel` | `fromtend/medical-dashboard-web/src/components/primitives/GlassPanel.tsx` 후보 | glass container primitive | `children`, `variant`, `className` | API/auth/router/store 직접 접근 금지 |
| `GlassCard` | `fromtend/medical-dashboard-web/src/components/primitives/GlassCard.tsx` 후보 | card surface primitive | `children`, `surface`, `priority`, `selected`, `interactive`, `className` | API/auth/router/store 직접 접근 금지 |
| `Text` | `fromtend/medical-dashboard-web/src/components/primitives/Text.tsx` 후보 | 역할 기반 typography primitive | `variant`, `tone`, `numeric`, `children`, `className` | API/auth/router/store 직접 접근 금지 |
| `Heading` | `fromtend/medical-dashboard-web/src/components/primitives/Heading.tsx` 후보 | heading typography primitive | `level`, `variant`, `children`, `className` | API/auth/router/store 직접 접근 금지 |
| `ActionButton` | `fromtend/medical-dashboard-web/src/components/primitives/ActionButton.tsx` 후보 | button radius/typography/tone 중앙화 | `tone`, `size`, `disabled`, `onClick`, `type`, `children` | API/auth/router/store 직접 접근 금지 |

---

## 6. 기존 Page/Container에서 유지할 로직

| 기존 파일 | 유지할 로직 | View로 넘길 것 | 수정 가능 범위 | 수정 금지 범위 |
| --- | --- | --- | --- | --- |
| `fromtend/medical-dashboard-web/src/App.tsx` | API 호출, auth/session, `activeTab`, polling 5000ms, 환자 debounce, status update, cancel mission, emergency stop, memo load, filter state, roomFilter state | `RequestQueuePage` 또는 신규 Container props | View 연결부와 `roomFilter` 상태/필터 계산 추가만 최소 변경 | API/auth/router/store/polling/state transition/mapper/type 변환 |
| `fromtend/medical-dashboard-web/src/features/request-queue/RequestQueuePage.tsx` | 좌우 패널 연결, props pass-through, selected request 계산 수신 | `RequestQueueView` props | presentational View 연결 | handler 이름/전달, selected request 계약 |
| `fromtend/medical-dashboard-web/src/features/request-queue/RequestList.tsx` | 환자 검색/select/sort/filter handler 연결 | `RequestFilterBarView`, `RequestCardGridView` props | JSX를 View로 분리 | select value number/null 변환, `onPatientSearchChange`, `onPatientChange`, `onSortModeChange`, `onRoomFilterChange` |
| `fromtend/medical-dashboard-web/src/features/request-queue/FilterTabs.tsx` | `FilterType` key, counts 계산 표시 | `RequestSummaryBarView` props | button markup/style | `FilterType` enum key, `onChange(key)` |
| `fromtend/medical-dashboard-web/src/features/request-queue/RequestCard.tsx` | `onSelect`, `onRespond`, `event.stopPropagation`, status/priority display | `RequestGlassCardView` props | card markup/style | click/response event flow, `RequestItem` field consumption |
| `fromtend/medical-dashboard-web/src/features/request-queue/RequestDetail.tsx` | `handleComplete`, `handleCancelMission`, `window.confirm`, canCancel/canStop guard | `RequestDetailPanelView` props | sections/card/button style, 요청 내용 강조 UI | complete/cancel/emergency stop handler flow, disabled state, confirm guard. 메모 입력 UI는 제거 대상 |
| `fromtend/medical-dashboard-web/src/components/Header.tsx` | tab navigation, auth buttons, staff user, clock interval, API status, summary counts | `Header` 내부 visual props 또는 추후 `DashboardHeaderView` props | className/markup만 | `onTabChange`, `onLogout`, `onResetAuth`, `getStoredStaffUser`, 1000ms interval |
| `fromtend/medical-dashboard-web/src/components/PriorityBadge.tsx` | priority enum to visual label/tone | `PriorityBadge` props | token 기반 색상 정리 | enum 값 `EMERGENCY/HIGH/NORMAL` |
| `fromtend/medical-dashboard-web/src/components/StatusBadge.tsx` | status enum to visual label/tone | `StatusBadge` props | token 기반 색상 정리 | enum 값 `PENDING/IN_PROGRESS/RESOLVED/CANCELED` |

---

## 7. Props 연결 계획

| View 컴포넌트 | Props 이름 | 타입/형태 | 전달 출처 | 용도 | 확인 상태 |
| --- | --- | --- | --- | --- | --- |
| `RequestQueueView` | `requests` | `RequestItem[]` | `App.tsx`의 `displayedNurseCalls` -> `RequestQueuePage` | 카드 grid/list 렌더링 | 확인 |
| `RequestQueueView` | `selectedRequest` | `RequestItem | null` | `App.tsx`의 `selectedRequest` | 상세 패널 표시 | 확인 |
| `RequestQueueView` | `counts` | `{ all; emergency; pending; inProgress; resolved }` | `App.tsx`의 `nurseCallCounts` | summary/filter count | 확인 |
| `RequestQueueView` | `activeFilter` | `FilterType` | `App.tsx` local state | filter active 표시 | 확인 |
| `RequestQueueView` | `selectedId` | `string | null` | `App.tsx` local state | 선택 카드 표시 | 확인 |
| `RequestQueueView` | `sortMode` | `'latest' | 'oldest' | 'priority'` | `App.tsx` local state | sort select 표시 | 확인 |
| `RequestQueueView` | `patients` | `PatientItem[]` | `App.tsx`의 `patients` | 환자 필터 options | 확인 |
| `RequestQueueView` | `patientSearch` | `string` | `App.tsx` local state | 환자 검색 input value | 확인 |
| `RequestQueueView` | `selectedPatientId` | `number | null` | `App.tsx` local state | 환자 select value | 확인 |
| `RequestQueueView` | `roomFilter` | `RoomFilter` | `App.tsx` local state | 병실 chip 선택 상태 | 확인 |
| `RequestQueueView` | `roomCounts` | `Record<RoomFilter, number>` 또는 유사 객체 | `App.tsx`에서 현재 로딩된 요청 목록 기준 계산 | 병실 chip count 표시 | 확인 |
| `RequestQueueView` | `isPatientsLoading` | `boolean` | `patientsLoadState === 'loading'` | 필터 로딩 표시 | 확인 |
| `RequestQueueView` | `onFilterChange` | `(f: FilterType) => void` | `App.tsx`의 `setActiveFilter` | summary/filter chip 클릭 | 확인 |
| `RequestQueueView` | `onSortModeChange` | `(mode: 'latest' | 'oldest' | 'priority') => void` | `App.tsx`의 `setSortMode` | 정렬 변경 | 확인 |
| `RequestQueueView` | `onPatientSearchChange` | `(value: string) => void` | `App.tsx`의 `setPatientSearch` | 검색어 변경 | 확인 |
| `RequestQueueView` | `onPatientChange` | `(patientId: number | null) => void` | `App.tsx`의 `setSelectedPatientId` | 환자 필터 변경 | 확인 |
| `RequestQueueView` | `onRoomFilterChange` | `(room: RoomFilter) => void` | `App.tsx`의 `setRoomFilter` | 병실 chip 필터 변경 | 확인 |
| `RequestQueueView` | `onSelect` | `(id: string) => void` | `App.tsx`의 `setSelectedRequestId` | 카드 선택 | 확인 |
| `RequestQueueView` | `onRespond` | `(id: string) => void` | `App.tsx`의 `handleRespond` | `PENDING -> IN_PROGRESS` | 확인 |
| `RequestQueueView` | `onComplete` | `(id: string, notes: string) => void` | `App.tsx`의 `handleComplete` | `IN_PROGRESS -> RESOLVED`. 메모 입력 제거 후에는 `onComplete(item.id, '')` 호출 | 확인 |
| `RequestQueueView` | `onEmergencyStopRobot` | `(robotId?: string) => void` | `App.tsx`의 `handleEmergencyStopRobot` | 로봇 긴급 정지 | 확인 |
| `RequestQueueView` | `onCancelMission` | `(requestId: RequestItem['id']) => void | Promise<void>` | `App.tsx`의 `handleCancelMission` | 미션 취소 | 확인 |
| `RequestQueueView` | `cancelingRequestIds` | `Set<RequestItem['id']>` | `App.tsx` local state | cancel button disabled/loading | 확인 |
| `RequestQueueView` | `updatingRequestIds` | `Set<RequestItem['id']>` | `App.tsx` local state | status button disabled/loading | 확인 |
| `RequestQueueView` | `onRefresh` | `() => void | Promise<void>` | 기존 FE에는 public handler 없음 | 수동 새로고침 버튼이 필요할 경우 | 확인 필요 |
| `RequestFilterBarView` | `roomFilter` | `RoomFilter` | `RequestQueueView`에서 전달 | 병실 chip 선택 상태 | 확인 |
| `RequestFilterBarView` | `roomCounts` | `Record<RoomFilter, number>` 또는 유사 객체 | `RequestQueueView`에서 전달 | 병실 chip count 표시 | 확인 |
| `RequestFilterBarView` | `onRoomFilterChange` | `(room: RoomFilter) => void` | `RequestQueueView`에서 전달 | 병실 chip 필터 변경 | 확인 |
| `RequestGlassCardView` | `elapsedLabel` | `string` | 현재 `RequestCard.tsx` 내부 `elapsed` | 경과 시간 표시 | 확인 |

---

## 8. Mock Data 제거 계획

| Manus 파일/폴더 | Mock Data 내용 | 실제 FE 대체 데이터 | 처리 방식 | 주의사항 |
| --- | --- | --- | --- | --- |
| `fromtend/_manus_reference/client/src/lib/mockData.ts` | `PATIENT_CARDS`, `PatientCard`, `RiskLevel`, `RequestStatus`, `RequestType`, label maps | 기존 API 응답 -> `src/api/staff.ts` mapper -> `RequestItem` | 제거 | `COMPLETED`를 기존 `RESOLVED`로 임의 치환하지 말고 기존 enum만 사용 |
| `fromtend/_manus_reference/client/src/pages/Home.tsx` | `useState<PatientCard[]>(PATIENT_CARDS)`, local filters, derived counts | `App.tsx`의 `allNurseCalls`, `displayedNurseCalls`, `nurseCallCounts`, filter state | 제거/참고 | filter UX만 참고. 기존 `FilterType`, patient search/select/sort 유지 |
| `fromtend/_manus_reference/client/src/components/PatientCardGrid.tsx` | `card.memo_text`, `onSaveMemo`, `memoText`, `saved`, demo complete behavior | 기존 `onComplete`, `onRespond`, `onCancelMission`, `onEmergencyStopRobot` handler | 버림/참고 | 카드 flip back face와 memo save는 1차 범위에서 제거. 처리 action handler만 기존 FE 계약으로 유지 |
| `fromtend/medical-dashboard-web/src/mock/requests.ts` | 기존 FE API 실패 fallback | 기존 FE fallback state | 유지 | Manus mock으로 교체 금지. fallback 사용 여부는 별도 API 안정화 과제 |
| `fromtend/medical-dashboard-web/src/mock/roundMemos.ts` | 기존 FE API 실패 fallback | 기존 FE fallback state | 유지 | 이번 계획에서 회진 메모 탭 직접 이식 대상 아님 |

---

## 9. 외부 의존성 처리 계획

| 패키지 | Manus 사용 용도 | 기존 FE 존재 여부 | 처리 | 주의사항 |
| --- | --- | --- | --- | --- |
| `react`, `react-dom` | React runtime | 있음 | 유지 | 기존 FE 버전 유지 |
| `lucide-react` | `Activity`, `AlertTriangle`, `Save`, `Clock`, `User` 등 icon | 없음 | 1차 불필요 | 외부 dependency 추가 없이 텍스트, CSS shape, inline SVG 또는 기존 표시로 대체. `package.json` 수정 없음 |
| `clsx`, `tailwind-merge` | `cn()` helper | 없음 | 추가 후보 | variant class가 많아지면 유용하지만 package 수정 필요. 초기 단계는 dependency 없는 local class map 권장 |
| `class-variance-authority` | shadcn variant | 없음 | 불필요 | 기존 FE 규모에서는 과함. package 수정 없이 primitive prop 분기 권장 |
| `@radix-ui/react-*` | shadcn UI primitives | 없음 | 불필요 | 직접 복사하면 dependency/config 범위가 커짐 |
| `wouter` | router | 없음 | 불필요 | 기존 FE는 tab state 기반. router 도입 금지 |
| `axios` | HTTP client | 없음 | 불필요 | 기존 `fetch` wrapper 유지 |
| `sonner` | toast | 없음 | 불필요 | 기존 UX에 toast flow 없음 |
| `framer-motion` | animation | 없음 | 불필요 | Manus 핵심 motion은 CSS transition/keyframes로 대체 가능 |
| `tailwindcss` v4, `@tailwindcss/vite`, `tw-animate-css` | Tailwind v4 pipeline/custom animation | 기존 FE Tailwind v3 있음 | 불필요 | 기존 Tailwind config 수정 금지. 필요한 CSS만 v3-compatible로 변환 |
| `next-themes` | theme | 없음 | 불필요 | ThemeContext 도입 금지 |
| `recharts`, `react-hook-form`, `zod`, `cmdk`, `vaul`, `embla-carousel-react` 등 | Manus UI kit/demo 지원 | 없음 | 불필요 | 요청 목록 디자인 이식에 필요 없음 |

---

## 10. 디자인 시스템 적용 계획

| 항목 | 적용 여부 | 적용 방식 | 이유 |
| --- | --- | --- | --- |
| Design Token | 적용 | CSS variable 후보를 `src/index.css` 또는 `src/styles/design-tokens.css` 후보에 정의 | 색상, radius, spacing, shadow, typography를 전역 통제 |
| Semantic Color Token | 적용 | `--color-status-*`, `--color-priority-*`, `--color-surface-*` 후보 | 기존 enum과 visual tone을 분리하여 상태/우선순위 변경에 대응 |
| Typography Token | 적용 | `--text-*`, `--leading-*`, `--font-weight-*`, `--tracking-*` 후보 | 글자 크기/line-height/font-weight 하드코딩 방지 |
| UI Primitive | 적용 | `GlassPanel`, `GlassCard`, `Text`, `Heading`, `ActionButton`, `StatusBadge`, `PriorityBadge` 후보 | View 컴포넌트의 visual contract를 중앙화 |
| Component Variant | 적용 | `status`, `priority`, `surface`, `size`, `tone` naming 규칙 사용 | enum/status별 class 분기 중복 감소 |
| View Component | 적용 | `RequestQueueView` 계층을 presentational component로 분리 | Page/Container의 API/state/handler 보존 |
| Mock Data 제거 | 적용 | Manus mock import 금지, 기존 `RequestItem`/API state만 사용 | 실제 FE source of truth 유지 |

---

## 11. Design Token 후보

| Token 분류 | Token 이름 후보 | 제어 대상 | 적용 컴포넌트 | 비고 |
| --- | --- | --- | --- | --- |
| Color | `--armi-color-bg`, `--armi-color-fg`, `--armi-color-neutral-900`, `--armi-color-neutral-600`, `--armi-color-neutral-400` | page background/text | `RequestQueueView`, `Text`, `Heading`, `Header` | Manus warm neutral `#3d3028` 기반. 추정 |
| Color | `--armi-color-surface`, `--armi-color-surface-muted`, `--armi-color-surface-glass` | card/panel background | `GlassPanel`, `GlassCard`, `RequestDetailPanelView` | `rgba(255,255,255,0.72~0.92)` 후보. 추정 |
| Semantic Color | `--armi-color-emergency`, `--armi-color-emergency-bg`, `--armi-color-emergency-border`, `--armi-color-emergency-glow` | emergency/warning/success/muted | `PriorityBadge`, `RequestGlassCardView`, `StatusBadge` | 기존 `EMERGENCY`를 Manus high risk와 매핑 |
| Semantic Color | `--armi-color-status-pending`, `--armi-color-status-in-progress`, `--armi-color-status-resolved`, `--armi-color-status-canceled`, `--armi-color-status-failed` | status badge/card tone | `StatusBadge`, `RequestSummaryBarView` | `failed`는 기존 RequestStatus에 없음. future/error state용 후보 |
| Typography | `--armi-text-display`, `--armi-text-page-title`, `--armi-text-card-title`, `--armi-text-body`, `--armi-text-caption`, `--armi-text-badge` | font-size/line-height/font-weight | `Text`, `Heading`, `RequestGlassCardView` | Typography section 기준으로 세분화 |
| Radius | `--armi-radius-card`, `--armi-radius-panel`, `--armi-radius-button`, `--armi-radius-badge`, `--armi-radius-input` | card/panel/button radius | `GlassCard`, `ActionButton`, `FilterChip`, `StatusBadge` | 카드 8px~24px 사이 후보. 최종 값 확인 필요 |
| Spacing | `--armi-space-page-x`, `--armi-space-page-y`, `--armi-space-card`, `--armi-space-section`, `--armi-space-list-gap`, `--armi-space-control-gap` | page/card/section gap | `RequestQueueView`, `RequestFilterBarView`, `RequestCardGridView` | Manus grid gap `16px` 기반. 추정 |
| Shadow | `--armi-shadow-card`, `--armi-shadow-card-hover`, `--armi-shadow-panel`, `--armi-shadow-emergency-glow` | card/panel shadow | `GlassCard`, `GlassPanel` | emergency glow는 별도 token으로 분리 |
| Border | `--armi-border-subtle`, `--armi-border-strong`, `--armi-border-glass`, `--armi-border-emergency` | border color/width | `GlassPanel`, `GlassCard`, `FilterChip` | `rgba(61,48,40,0.07~0.30)` 후보. 추정 |
| Glass | `--armi-glass-bg`, `--armi-glass-bg-strong`, `--armi-glass-blur`, `--armi-glass-saturate`, `--armi-glass-border`, `--armi-glass-opacity` | blur/background/border/opacity | `GlassPanel`, `GlassCard`, header/subbar | Tailwind v3에서 CSS variable + arbitrary value 조합 후보 |
| Motion | `--armi-motion-fast`, `--armi-motion-base`, `--armi-motion-ease`, `--armi-motion-card-enter`, `--armi-motion-hover-y` | duration/easing/hover | `RequestGlassCardView`, `FilterChip`, `ActionButton` | reduced-motion 대응 필요 |
| Z-index | `--armi-z-header`, `--armi-z-filter`, `--armi-z-overlay`, `--armi-z-toast` | stacking order | Header/filter/detail overlay 후보 | toast는 현재 없음. 확인 필요 |
| Breakpoint | `--armi-breakpoint-card-sm`, `--armi-breakpoint-card-md`, `--armi-breakpoint-panel` | responsive layout | `RequestCardGridView`, `RequestQueueView` | CSS var보다 Tailwind breakpoint/`minmax()` 조합 후보 |

---

## 12. Typography 규격

| Typography 역할 | 용도 | font-size | line-height | font-weight | letter-spacing | 적용 대상 | 전역 통제 방식 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| display | 큰 숫자/대시보드 핵심 count | `32px` 또는 `2rem` 추정 | `1` | `700` | `-0.02em` | summary count, emergency count | `--armi-text-display-*`, `Text variant="display"` |
| pageTitle | 화면/브랜드 title | `20px` 또는 `1.25rem` 추정 | `1.2` | `700` | `-0.02em` | Header title, request page title | `--armi-text-page-title-*`, `Heading variant="pageTitle"` |
| sectionTitle | 섹션 제목 | `14px` 또는 `0.875rem` 추정 | `1.35` | `700` | `0.08em` | detail section label, filter group title | `--armi-text-section-title-*`, `Heading variant="sectionTitle"` |
| cardTitle | 카드 내 환자명/room 주요 텍스트 | `22px` 또는 `1.375rem` 추정 | `1.15` | `700` | `-0.02em` | `RequestGlassCardView` patientName, room | `--armi-text-card-title-*`, `Heading variant="cardTitle"` |
| body | 주요 본문/요청 내용 | `14px` 또는 `0.875rem` 추정 | `1.55` | `500` | `-0.01em` | requestedText, memo content, detail value | `--armi-text-body-*`, `Text variant="body"` |
| bodySmall | 보조 본문 | `13px` 또는 `0.8125rem` 추정 | `1.5` | `500` | `0` | patient metadata, helper row | `--armi-text-body-small-*`, `Text variant="bodySmall"` |
| caption | 설명/보조 라벨 | `11px` 또는 `0.6875rem` 추정 | `1.35` | `500` | `0` | sub label, filter result count | `--armi-text-caption-*`, `Text variant="caption"` |
| label | form/field label | `12px` 또는 `0.75rem` 추정 | `1.35` | `600` | `0.04em` | filter label, textarea label | `--armi-text-label-*`, `Text variant="label"` |
| badge | badge/chip text | `11px` 또는 `0.6875rem` 추정 | `1` | `700` | `0` | `StatusBadge`, `PriorityBadge`, `FilterChip` | `--armi-text-badge-*`, `Text variant="badge"` |
| button | action button text | `14px` 또는 `0.875rem` 추정 | `1.2` | `700` | `0` | `ActionButton`, filter buttons | `--armi-text-button-*`, `Text variant="button"` |
| numeric | count/time number | `18px` 또는 context별 token | `1` | `700` | `0.02em` | summary count, elapsed, clock | `--armi-text-numeric-*`, `font-variant-numeric: tabular-nums` |
| timestamp | time/elapsed label | `11px` 또는 `0.6875rem` 추정 | `1.2` | `500` | `0.02em` | `elapsedLabel`, createdAt, clock sub text | `--armi-text-timestamp-*`, `Text variant="timestamp"` |
| helperText | empty/loading/filter helper | `12px` 또는 `0.75rem` 추정 | `1.45` | `500` | `0` | EmptyState, LoadingState, form helper | `--armi-text-helper-*`, `Text variant="helperText"` |
| errorText | error/fallback message | `12px` 또는 `0.75rem` 추정 | `1.45` | `600` | `0` | API fallback banner, error state | `--armi-text-error-*`, `Text variant="errorText"` |

---

## 13. Typography 구현 계획

| 구현 방식 | 적용 여부 | 이유 | 주의사항 |
| --- | --- | --- | --- |
| CSS variable 기반 typography token | 추천 | 기존 Tailwind v3 설정 수정 없이 `src/index.css`에서 전역 통제 가능 | 실제 구현 단계에서 CSS 파일 수정은 별도 작업. token naming 확정 필요 |
| Tailwind utility 조합 | 보조 적용 | layout/spacing과 일부 typography에 빠르게 적용 가능 | `text-[13px]`, `leading-[1.55]` 반복 하드코딩은 지양하고 token/class로 묶어야 함 |
| `Text` primitive component | 추천 | `body`, `caption`, `badge`, `timestamp`, `errorText` 역할을 props로 통제 가능 | API/data fetch 금지. className override 범위 제한 필요 |
| `Heading` primitive component | 추천 | `pageTitle`, `sectionTitle`, `cardTitle`, `display`를 역할 기반으로 통제 | 실제 heading level과 시각 variant를 분리해야 함 |
| `cn()` 기반 variant class | 보류 | variant 조합이 많아질 때 유용 | 기존 FE에 `clsx`, `tailwind-merge` 없음. package 수정 없이 simple helper 또는 배열 join으로 시작 권장 |

---

## 14. UI Primitive 컴포넌트 후보

| 컴포넌트 | 역할 | 적용 화면 | variant/size 후보 | 금지 사항 |
| --- | --- | --- | --- | --- |
| GlassPanel | header/subbar/detail panel용 glass container | 요청 목록, 추후 회진 메모 | `surface: default/glass/elevated`, `size: sm/md/lg` | API 접근 금지 |
| SurfaceCard 또는 GlassCard | 요청 카드와 detail section surface | 요청 목록, 추후 회진 메모 | `surface: default/elevated/glass/emergency`, `size: sm/md/lg`, `selected` | API 접근 금지 |
| StatusBadge | 요청 상태 표시 | 요청 목록, detail, 추후 memo status | `status: pending/inProgress/resolved/canceled/failed`, `size: sm/md/lg` | 상태 변경 로직 금지 |
| PriorityBadge | 우선순위 표시 | 요청 목록, detail | `priority: normal/high/emergency`, `size: sm/md/lg` | 상태 변경 로직 금지 |
| SectionHeader | 섹션 제목/보조 설명 | detail panel, filter bar | `tone: neutral/muted/danger`, `size: sm/md/lg` | 라우팅 로직 금지 |
| TabNav | 기존 queue/memo tab visual | Header | `size: sm/md`, `tone: neutral/primary` | 라우터 교체 금지 |
| Text | 역할 기반 typography | 전체 | `variant: body/bodySmall/caption/label/badge/button/numeric/timestamp/helperText/errorText`, `tone` | 데이터 fetch 금지 |
| Heading | title typography | Header, card, detail | `variant: display/pageTitle/sectionTitle/cardTitle` | 데이터 fetch 금지 |
| ActionButton | 처리 시작/완료/취소/정지 버튼 | 요청 detail/card | `tone: primary/danger/neutral/muted`, `size: sm/md/lg` | 직접 API 호출 금지 |
| IconButton | 뒤로가기/닫기/refresh 후보 | 요청 detail, header 후보 | `tone: neutral/danger/muted`, `size: sm/md` | 직접 API 호출 금지 |
| EmptyState | 데이터 없음/선택 없음 | 요청 목록, detail, 추후 memo | `tone: neutral/success/muted` | 비즈니스 분기 금지 |
| LoadingState | patients loading/API loading 표시 | filter/header 후보 | `size: sm/md` | 비즈니스 분기 금지 |
| ErrorState | fallback/error 표시 | header/filter/detail 후보 | `tone: danger/muted` | 비즈니스 분기 금지 |

---

## 15. Variant Naming 규칙

| Variant 분류 | 값 후보 | 적용 대상 | 제어 대상 |
| --- | --- | --- | --- |
| status | pending/inProgress/resolved/canceled/failed | StatusBadge/Card | 색상/아이콘/라벨 |
| priority | normal/high/emergency | PriorityBadge/Card | 색상/테두리/강조 |
| intent/category | nurseCall/inquiry/memo | Badge/SectionHeader/Card | 아이콘/라벨/보조 tone |
| surface | default/elevated/glass/emergency | Card/Panel | 배경/테두리/shadow |
| size | sm/md/lg | Text/Button/Badge/Card | padding/font-size |
| tone | neutral/primary/danger/muted | Button/Text/Badge | 색상/강조 |

---

## 16. 전역 통제 값 목록

| 값 | 전역 통제 필요 여부 | 이유 | 변경 시 함께 바뀌어야 하는 대상 |
| --- | --- | --- | --- |
| 카드 radius | 필요 | Manus 카드와 기존 FE 카드의 인상 통일 | `GlassCard`, `RequestGlassCardView`, memo card 확장 후보 |
| 패널 radius | 필요 | detail/filter/header panel 일관성 | `GlassPanel`, detail section, filter bar |
| 버튼 radius | 필요 | action/filter/tab button 일관성 | `ActionButton`, `TabNav`, `FilterChip` |
| 카드 padding | 필요 | 카드 density를 한 번에 조정 | request card front/back, detail card |
| 섹션 간격 | 필요 | header/filter/grid/detail rhythm 통제 | `RequestQueueView`, detail sections, memo tab 확장 |
| 리스트 gap | 필요 | card grid/list 간격 통제 | `RequestCardGridView`, memo list 확장 |
| page padding | 필요 | request queue와 memo tab shell 일관성 | page shell, header/subbar/main |
| emergency 색상 | 필요 | 긴급 요청 강조를 모든 컴포넌트에서 동일하게 표시 | `PriorityBadge`, card border/glow, summary badge, action warning |
| pending/resolved 상태 색상 | 필요 | 상태별 badge/card/filter tone 일관성 | `StatusBadge`, `RequestSummaryBarView`, `RequestGlassCardView` |
| 카드 border | 필요 | glass card subtle border와 emergency border 분리 | `GlassCard`, `FilterChip`, detail section |
| glass blur | 필요 | blur 강도를 화면별 하드코딩하지 않기 위함 | `GlassPanel`, `GlassCard`, header/subbar |
| shadow | 필요 | hover/elevation/emergency glow 일관성 | card, panel, active chip |
| 제목 글자 크기 | 필요 | title hierarchy 유지 | `Heading pageTitle/sectionTitle/cardTitle` |
| 본문 글자 크기 | 필요 | 요청 내용/메모 가독성 유지 | `Text body/bodySmall` |
| badge 글자 크기 | 필요 | 작은 UI 요소 밀도 통일 | `StatusBadge`, `PriorityBadge`, `FilterChip` |
| timestamp 글자 크기 | 필요 | clock/elapsed/readability 통일 | `Text timestamp`, numeric time |
| button 글자 크기 | 필요 | action affordance 통일 | `ActionButton`, `TabNav`, filter chip |

---

## 17. 1차 적용 대상 화면 추천

| 추천 화면 | 이유 | 기대 효과 | 리스크 | 선행 조건 |
| --- | --- | --- | --- | --- |
| 요청 목록 탭 | `_manus_reference`가 요청 목록 카드 grid, summary badge, filter chip 디자인만 명확히 제공함 | 긴급/미응답 요청의 시각적 우선순위가 높아지고, glass card/typography/token 체계를 먼저 검증 가능 | 기존 2-pane list/detail 구조를 Manus single grid로 과도하게 바꾸면 선택/응답/완료/취소/긴급정지 flow가 깨질 수 있음 | 기존 `App.tsx` API/polling/state/handler 보존, `RequestItem` 기반 props 설계, mock data 제거, token/primitive 명세 확정 |

---

## 18. 회진 메모 탭 처리 방침

| 항목 | 방침 | 이유 |
| --- | --- | --- |
| 이번 단계 적용 여부 | 직접 이식 대상 아님 | 회진 메모 탭 전용 Manus reference가 없음 |
| 적용 가능한 공통 요소 | `GlassPanel`, `GlassCard`, `Text`, `Heading`, `StatusBadge`, `SectionHeader`, `EmptyState`, `LoadingState`, `ErrorState`, radius/spacing/typography token | 요청 목록에서 검증한 공통 shell/card/typography 규칙은 memo list/detail에도 재사용 가능 |
| 추후 필요한 reference | 회진 메모 list/detail, memo status, memo editor, related request 표시 방식 | 현재 reference 없이 구체 UI를 만들면 추정이 과해짐 |
| 지금 하지 말아야 할 것 | memo tab layout을 Manus grid로 임의 변경, memo API/state handler 변경, mock memo data 복사, 새로운 memo status invent | 기존 `RoundMemoPage`, `MemoList`, `MemoDetail`의 state/handler 계약 보존 필요 |

---

## 19. 작업 순서

| 순서 | 작업 | 대상 | 산출물 | 검증 |
| --- | --- | --- | --- | --- |
| 1 | 코드 수정 전 검증 | `git status --short`, 기존 docs, `src/App.tsx`, request queue files | 현재 변경 기준선 | 문서 외 변경 없음 확인 |
| 2 | 디자인 토큰 정의 | `src/index.css` 또는 `src/styles/design-tokens.css` 후보 | color/typography/radius/spacing/shadow/glass/motion token | 반복 hardcoding 최소화 grep |
| 3 | 공통 UI primitive 정의 | `src/components/primitives/*` 후보 | `Text`, `Heading`, `GlassPanel`, `GlassCard`, `ActionButton`, `EmptyState` 등 | primitive가 API/auth/router/store를 import하지 않는지 확인 |
| 4 | 요청 목록 View 컴포넌트 생성 | `src/features/request-queue/views/*` 후보 | `RequestQueueView`, `RequestSummaryBarView`, `RequestFilterBarView`, `RequestCardGridView`, `RequestGlassCardView`, `RequestDetailPanelView` | props-only component인지 확인 |
| 5 | Container 연결 | `RequestQueuePage.tsx`, 필요 시 `RequestList.tsx`, `RequestCard.tsx`, `RequestDetail.tsx` | 기존 handler/state를 View props로 연결 | API endpoint, polling interval, status transition 변경 없음 확인 |
| 6 | mock data 제거 | Manus import 금지, 기존 FE `RequestItem` 사용 | Manus `mockData.ts` 미사용 | `rg "PATIENT_CARDS|mockData|PatientCard" src` 확인 |
| 7 | 스타일 적용 | token/primitive/View class 적용 | 요청 목록 탭 visual update | emergency/status/selected/loading/empty 상태 수동 확인 |
| 8 | 회귀 검증 | login, request fetch, polling, status update, cancel, emergency stop | 검증 로그/체크리스트 | browser network/manual test |
| 9 | build/lint/manual test | `npm run build`, `npm run lint`, 브라우저 수동 테스트 | 검증 결과 | 성공 또는 실패 원인 기록 |

---

## 20. 검증 체크리스트

| 검증 항목 | 방법 | 기대 결과 |
| --- | --- | --- |
| Git 변경 확인 | `git status --short` | 계획 문서 외 구현 코드 변경 없음 |
| API 유지 확인 | browser network/manual | endpoint 변경 없음 |
| Auth 유지 확인 | login/manual | 기존 로그인 흐름 유지 |
| Router 유지 확인 | tab navigation/manual | 기존 화면 전환 유지 |
| State 유지 확인 | manual | 기존 상태 갱신 유지 |
| Mock data 제거 확인 | grep/manual | mock data 미사용 |
| Design Token 적용 확인 | grep/manual | 반복 하드코딩 최소화 |
| Typography 적용 확인 | grep/manual | 글자 크기/line-height/font-weight 중앙화 |
| Build | `npm run build` | 성공 |
| Lint | `npm run lint` | 성공 |

---

## 21. 최종 결론

- 1차 적용 대상: 요청 목록 탭
- 이번 단계에서 실제로 할 일: 기존 FE `App.tsx`의 API/auth/polling/state/handler를 유지한 채, 요청 목록 탭의 presentational View 설계와 design token/typography/primitive 체계를 기준으로 UI 이식 준비
- 이번 단계에서 하지 않을 일: 회진 메모 탭 직접 redesign 확정, Manus mock data/API/router/store/auth/config 복사, package install, 기존 API/auth/router/store/polling 변경
- 다음 단계: token/primitive를 먼저 구현한 뒤 `RequestQueuePage` 계층에서 props-only View를 연결하고 build/lint/manual regression을 수행

---

## 22. Manus 요소별 구현 가능 여부 최종 결정

| Manus 요소 | 기존 계획 판단 | 최종 결정 | 구현 방식 | 추가 API 필요 여부 |
| --- | --- | --- | --- | --- |
| 환자명 | 즉시 구현 가능 | 유지 | `RequestItem.patientName` 표시 | 불필요 |
| 병실 | 즉시 구현 가능 | 유지 | `RequestItem.roomCode` 표시 | 불필요 |
| 침상 | 즉시 구현 가능 | 유지 | `RequestItem.bedNumber` 표시 | 불필요 |
| 요청 내용 | 즉시 구현 가능 | 강화 | 카드 클릭/선택 시 사용자 요청 내용을 크게 표시 | 불필요 |
| 요청 상태 badge | 즉시 구현 가능 | 유지 | 기존 `RequestItem.status` 기준 `StatusBadge` 표시 | 불필요 |
| 우선순위 badge/glow | 구현 가능 | 유지 | 기존 `RequestItem.priority` 기준 `PriorityBadge`, emergency/high 강조 | 불필요 |
| 긴급 glow | 구현 가능 | 유지 | 우선 `EMERGENCY` 중심으로 적용, `HIGH` 강조는 token variant로 조정 가능 | 불필요 |
| 상태별 summary | 즉시 구현 가능 | 유지 | 기존 `nurseCallCounts` 사용 | 불필요 |
| 전체 요청 수 표시 | 즉시 구현 가능 | 유지 | `requests.length`, `allNurseCalls.length` 사용 | 불필요 |
| 생성 시각/경과 시간 | 즉시 구현 가능 | 유지 | 기존 `createdAt`, elapsed helper 유지 | 불필요 |
| 선택 카드 강조 | 즉시 구현 가능 | 유지 | `selectedId` 기준 selected variant 적용 | 불필요 |
| 처리 시작/완료/취소/긴급정지 action | 기존 handler 존재 | 유지 | 기존 Container handler를 View props로 전달 | 불필요 |
| 카드 뒷면 메모 입력 | 기존에는 1차 제외 | 제거 확정 | 카드 클릭 시 메모 입력창을 만들지 않음. 사용자 요청 내용을 크게 보여주는 방향으로 변경 | 불필요 |
| 요청 처리 메모 저장 | 추가 API 후보였음 | 제거 | 의료진 호출 화면에서 메모 입력 기능을 제거하므로 서버 저장 API도 필요 없음 | 불필요 |
| 카드 footer/detail 처리 이력 | 추가 API 후보였음 | 제거 | 담당자, 응답 시작 시각, 완료 시각, 취소 시각 표시하지 않음 | 불필요 |
| 환자 프로필 확장 | 추가 API 후보였음 | 제거 | 나이, 성별, 입원일수 표시하지 않음 | 불필요 |
| 임상/간호 flag | 추가 API 후보였음 | 제거 | 낙상 주의, 보조 필요, 통증 점수 chip 표시하지 않음 | 불필요 |
| 요청 유형 badge | 추가 API 후보였음 | 제거 | `requestType`/category badge 표시하지 않음 | 불필요 |
| 취소 가능 여부 | 추가 API 후보였음 | 제거 | `cancelEnabled` field 추가하지 않음. 기존 FE의 미션 상태 기반 처리 유지 | 불필요 |
| 전체 병실 목록 | 추가 API 후보였음 | FE 상수로 처리 | `301~308` 병실 chip/filter를 FE 상수로 정의 | 불필요 |
| WebSocket 실시간화 | 추후 후보였음 | 추후 검토 | 이번 디자인 리팩토링에서는 기존 polling 유지 | 이번 범위 불필요 |
| 아이콘 | 추가 dependency 후보였음 | 1차 제외 또는 inline 대체 | package 추가 없이 텍스트/기존 UI/inline SVG로 처리 | 불필요 |

---

## 23. 신규 API 또는 Backend 계약 후보 최종 정리

이번 디자인 리팩토링 1차 범위에서는 신규 Backend API를 추가하지 않는다.

| 기존 후보 | 최종 처리 | 이유 | 비고 |
| --- | --- | --- | --- |
| 요청 처리 메모 저장 API | 제거 | 의료진 호출 화면에서 메모 입력 기능을 제거하기로 결정했으므로 서버 저장 API가 필요 없음 | 카드 클릭 시 메모 입력창 대신 사용자 요청 내용을 크게 표시 |
| 처리 담당자/응답 시작/완료/취소 시각 필드 | 제거 | 카드 footer/detail에서 실제 처리 이력을 표시하지 않기로 결정 | `assignedStaffName`, `responseStartedAt`, `resolvedAt`, `canceledAt` 추가하지 않음 |
| 환자 프로필 확장 필드 | 제거 | 나이, 성별, 입원일수 표시하지 않기로 결정 | `age`, `gender`, `admissionDay`, `admittedAt` 추가하지 않음 |
| 임상/간호 flag 필드 | 제거 | 낙상 주의, 보조 필요, 통증 점수 chip 표시하지 않기로 결정 | `fallRisk`, `assistanceRequired`, `painScore` 추가하지 않음 |
| 요청 유형 필드 | 제거 | 요청 유형 badge를 표시하지 않기로 결정 | `requestType`, `category` 추가하지 않음 |
| 취소 가능 여부 필드 | 제거 | `cancelEnabled`를 신규 반영하지 않음. 기존 FE 상태 기반 처리 유지 | 기존 `missionStatus` 기반 cancel guard 유지 |
| 전체 병실 목록 API | 제거 | 301~308 병실 목록을 FE 상수로 관리하기로 결정 | Backend room list API 만들지 않음 |
| WebSocket 요청 갱신 | 추후 검토 | 이번 디자인 리팩토링 범위에서는 기존 polling 유지 | 별도 실시간화 작업에서 재검토 |

### 최종 결론

- 이번 1차 디자인 리팩토링에 필요한 신규 Backend API는 없다.
- 기존 API 응답과 기존 FE 상태/handler만 사용한다.
- API에 없는 Manus 요소는 표시하지 않는다.
- 병실 필터는 Backend API 없이 FE 상수 `301~308`을 사용한다.
- WebSocket 실시간화는 이번 범위에서 제외하고 추후 검토한다.

---

## 24. 현재 API 기준 1차 구현 범위 최종 조정

| 범위 | 포함 여부 | 최종 결정 | 구현 방식 |
| --- | --- | --- | --- |
| Glass 카드 grid/list | 포함 | 기존 요청 목록을 glass card 스타일로 변경 | `RequestCardGridView`가 `RequestItem[]` props를 받아 렌더링 |
| compact summary bar | 포함 | 기존 count 기반 summary 유지 | `RequestSummaryBarView`에 `counts`, `activeFilter`, `onFilterChange` 전달 |
| room chip filter | 포함 | FE 상수 `301~308` 기준으로 구현 | `ROOM_FILTER_OPTIONS` 같은 상수 사용 |
| status/priority badge | 포함 | 기존 enum 기준으로 구현 | `StatusBadge`, `PriorityBadge` token variant화 |
| createdAt elapsed/time | 포함 | 기존 `createdAt` 기반 표시 유지 | 기존 elapsed/format helper 유지 또는 pure helper로 분리 |
| card selected state | 포함 | 기존 선택 상태 유지 | `selectedId` 기준 selected variant 적용 |
| 처리 시작/완료/취소/긴급정지 action | 포함 | 기존 handler 유지 | handler는 Container에서 전달하고 View는 `onClick`만 호출 |
| 사용자 요청 내용 강조 | 포함 | 카드 클릭 또는 선택 시 요청 내용을 크게 표시 | 선택된 요청 영역 또는 카드 확장 영역에서 `requestedText`를 크게 표시 |
| 카드 뒷면 메모 입력 | 제외 | 메모 입력 기능 제거 | flip/back-face memo UI 구현하지 않음 |
| 요청 처리 메모 저장 | 제외 | 메모 입력 기능 제거로 저장 API 불필요 | `notes` 저장 로직 추가하지 않음 |
| requestType badge | 제외 | 요청 유형 표시하지 않음 | API field 추가하지 않음 |
| age/gender/admissionDay | 제외 | 환자 프로필 확장 표시하지 않음 | API field 추가하지 않음 |
| fallRisk/assistanceRequired/painScore chip | 제외 | 임상/간호 flag 표시하지 않음 | API field 추가하지 않음 |
| assignedStaff/responseStartedAt/resolvedAt | 제외 | 처리 이력 표시하지 않음 | API field 추가하지 않음 |
| cancelEnabled | 제외 | 취소 가능 여부 field 반영하지 않음 | 기존 `missionStatus` 기반 guard 유지 |
| lucide icon | 제외 또는 inline 대체 | 외부 dependency 추가하지 않음 | 텍스트, CSS, inline SVG, 기존 표시로 대체 |
| WebSocket 실시간화 | 제외 | 추후 검토 | 기존 5000ms polling 유지 |

---

## 25. 사용자 결정 사항 반영

| 항목 | 최종 결정 | 계획 반영 |
| --- | --- | --- |
| 요청 카드 layout | 기존 요청 목록/상세 구조는 유지하고, 요청 목록 카드와 요약/필터 영역을 Manus glass style로 변경 | 1차 범위는 요청 목록 탭 중심 |
| card flip 도입 여부 | 도입하지 않음 | 카드 뒷면 메모 입력 제거 |
| 메모 입력 기능 | 의료진 호출 화면에서 제거 | 카드 클릭 시 메모 입력창 대신 사용자 요청 내용을 크게 표시 |
| 처리 메모 저장 정책 | 제거 | 신규 메모 저장 API 필요 없음 |
| 카드 footer/detail 처리 이력 | 표시하지 않음 | 담당자/응답시각/완료시각/취소시각 API 추가 없음 |
| 환자 개인정보 표시 | 표시하지 않음 | age/gender/admissionDay API 추가 없음 |
| 임상 flag 표시 | 표시하지 않음 | fallRisk/assistanceRequired/painScore API 추가 없음 |
| 요청 유형 badge | 표시하지 않음 | requestType/category API 추가 없음 |
| 취소 가능 여부 | 별도 field 추가하지 않음 | 기존 FE의 미션 상태 기반 취소 가능 판단 유지 |
| room filter 기준 | FE 자체 상수 `301~308` 사용 | Backend room list API 필요 없음 |
| WebSocket 실시간화 | 추후 검토 | 이번 범위에서는 기존 polling 유지 |
| 외부 아이콘 dependency | 1차에서는 추가하지 않음 | package.json 수정 없음 |
| 회진 메모 확장 시점 | 요청 목록 token/primitive 안정화 후 별도 적용 | 이번 단계 직접 redesign 제외 |

---

## 26. View/Props 계획 수정

메모 입력 기능 제거에 따라 기존 계획의 `RequestDetailPanelView`와 관련 props를 아래처럼 수정한다.

| View 컴포넌트 | 기존 계획 | 최종 계획 | 비고 |
| --- | --- | --- | --- |
| `RequestDetailPanelView` | `noteInput`, `onNoteInputChange`, `relatedMemos` 등 포함 가능성 | 메모 입력 UI 제거. 선택된 요청의 `requestedText`를 크게 표시하는 read-only 중심 패널로 변경 | 완료/취소/긴급정지 action은 기존 handler로 유지 |
| `RequestGlassCardView` | card back face memo 후보 존재 | back face memo 제거. 카드 클릭 시 selected state만 변경 | flip interaction 제거 |
| `RequestQueueView` | 요청 목록 + 상세 패널 배치 | 유지 | 상세 패널은 요청 내용 강조 중심 |
| `ActionButton` | 처리 시작/완료/취소/긴급정지 버튼 | 유지 | 직접 API 호출 금지, 기존 handler만 호출 |

### 제거할 Props

| Props | 제거 이유 |
| --- | --- |
| `noteInput` | 의료진 호출 화면 메모 입력 제거 |
| `onNoteInputChange` | 메모 입력 제거 |
| `relatedMemos` | 요청 상세에서 회진 메모/처리 메모를 강조하지 않음. 관련 회진 메모 UI는 이번 1차 범위에서 제외 |
| `icons` | 외부 icon dependency 추가하지 않음 |

### 유지할 Props

| Props | 유지 이유 |
| --- | --- |
| `requests` | 요청 카드 목록 렌더링 |
| `selectedRequest` | 선택된 요청 상세 표시 |
| `counts` | summary bar 표시 |
| `activeFilter` | 필터 상태 표시 |
| `selectedId` | 선택 카드 강조 |
| `sortMode` | 정렬 UI 유지 |
| `patients` | 기존 환자 필터 유지 |
| `patientSearch` | 기존 환자 검색 유지 |
| `selectedPatientId` | 기존 환자 필터 유지 |
| `roomFilter` | 301~308 병실 chip 필터 표시 |
| `roomCounts` | 병실 chip count 표시 |
| `onRoomFilterChange` | 병실 chip 필터 변경 |
| `onFilterChange` | 기존 필터 변경 handler 유지 |
| `onSortModeChange` | 기존 정렬 handler 유지 |
| `onPatientSearchChange` | 기존 검색 handler 유지 |
| `onPatientChange` | 기존 환자 선택 handler 유지 |
| `onSelect` | 카드 선택 |
| `onRespond` | 처리 시작 |
| `onComplete` | 완료 처리. 메모 입력 제거 후에도 기존 handler 호출 계약은 유지 |
| `onEmergencyStopRobot` | 긴급 정지 |
| `onCancelMission` | 미션 취소 |
| `cancelingRequestIds` | 취소 loading/disabled |
| `updatingRequestIds` | 상태 변경 loading/disabled |

### `relatedMemos` 제거 범위

`relatedMemos` 제거는 요청 목록 탭의 요청 상세 패널에 한정한다.

- 요청 목록 탭의 상세 패널에서는 관련 회진 메모/처리 메모 UI를 표시하지 않는다.
- 회진 메모 탭의 기존 목록/상세/API/state 로직은 제거하거나 변경하지 않는다.
- 회진 메모 탭 redesign은 이번 1차 범위에 포함하지 않는다.

---

## 27. 완료 처리 계약 보존 계획

| 항목 | 결정 | 이유 | 구현 주의사항 |
| --- | --- | --- | --- |
| `onComplete` 함수 시그니처 | `(id: string, notes: string) => void` 유지 | `App.tsx`와 `RequestQueuePage.tsx`의 기존 handler 계약을 바꾸지 않기 위함 | View 또는 adapter에서 `onComplete(item.id, '')` 호출 |
| `handleUpdateRequestStatus` notes 인자 | 유지 | 내부 local state 업데이트에서 `notes`를 optional로 이미 처리함 | 신규 API body에 `notes`를 추가하지 않음 |
| 완료 버튼 위치 | 유지 | 요청 처리 flow 보존 | 메모 textarea 없이 완료 버튼만 노출 |
| 메모 저장 UI | 제거 | 사용자 결정 반영 | textarea, saved feedback, card back face 구현 금지 |

---

## 28. Room Filter 최종 정책

| 항목 | 정책 |
| --- | --- |
| 병실 목록 | FE 상수로 `301~308` 고정 |
| Backend API | 추가하지 않음 |
| DB 정합성 | 실제 DB도 301~308 기준으로 쌓일 예정 |
| 상태 소유 위치 | `App.tsx` |
| 필터 동작 | 요청의 `roomCode`가 선택된 병실과 일치하는 항목만 표시 |
| count 표시 | 각 room chip count는 현재 로딩된 요청 목록 기준으로 계산 |
| 요청 없는 병실 | chip은 표시하되 count 0으로 표시 가능 |
| 전체 보기 | `전체` 또는 `ALL` chip 유지 |
| 주의사항 | 전체 병동 API가 있는 것처럼 구현하지 않는다. FE 상수 기반 필터임을 코드/문서에 명확히 남긴다. |

### 후보 상수

```ts
const ROOM_FILTER_OPTIONS = ['301', '302', '303', '304', '305', '306', '307', '308'] as const;
type RoomFilter = 'ALL' | (typeof ROOM_FILTER_OPTIONS)[number];
```

---

## 29. 최종 신규 기능/API 필요 목록

### 29-1. 이번 1차 범위에서 필요한 신규 FE 기능

| 기능 | 필요 여부 | API 필요 여부 | 비고 |
| --- | --- | --- | --- |
| 디자인 토큰 | 필요 | 불필요 | 색상/radius/typography/spacing 중앙화 |
| Typography primitive | 필요 | 불필요 | `Text`, `Heading` |
| Glass surface primitive | 필요 | 불필요 | `GlassPanel`, `GlassCard` |
| Status/Priority badge token화 | 필요 | 불필요 | 기존 enum 사용 |
| 요청 목록 View 분리 | 필요 | 불필요 | props-only View |
| 요청 내용 강조 UI | 필요 | 불필요 | `requestedText` 크게 표시 |
| Room filter 상수화 | 필요 | 불필요 | `301~308` FE 상수 |
| Empty/Loading/Error state | 권장 | 불필요 | 기존 상태 기반 표시 |
| 완료 처리 adapter | 필요 | 불필요 | 메모 입력 제거 후에도 기존 `onComplete(id, notes)` 계약 보존 |

### 29-2. 이번 1차 범위에서 필요 없는 API

| API/계약 | 처리 |
| --- | --- |
| 요청 처리 메모 저장 API | 필요 없음 |
| 담당자/응답시각/완료시각 필드 | 필요 없음 |
| 환자 나이/성별/입원일수 필드 | 필요 없음 |
| 낙상/보조필요/통증점수 필드 | 필요 없음 |
| 요청 유형 field | 필요 없음 |
| cancelEnabled field | 필요 없음 |
| 전체 병실 목록 API | 필요 없음 |
| WebSocket 실시간화 | 추후 검토 |

---

## 30. 구현 전 체크포인트

| 체크포인트 | 확인 방법 | 누락 시 리스크 |
| --- | --- | --- |
| Markdown 구조 | 코드블록과 heading 렌더링 확인 | 계획 문서 후반부가 코드블록으로 렌더링될 수 있음 |
| 기존 handler 계약 | `RequestQueuePage`, `RequestDetail`, `App.tsx` props 확인 | 완료/취소/긴급정지 flow 회귀 |
| 메모 입력 제거 범위 | 요청 목록 탭에만 적용하는지 확인 | 회진 메모 탭 기능까지 제거하는 실수 |
| Room filter 상태 소유 위치 | `App.tsx`에서 소유하는지 확인 | polling/filter/selected request 동기화 혼선 |
| `relatedMemos` 제거 | 요청 상세에서 관련 회진 메모 UI만 제외하고 회진 메모 탭은 유지하는지 확인 | 회진 메모 탭 기능 손상 |
| 외부 dependency | `package.json` 변경 없음 확인 | 금지된 dependency drift |
| `onComplete` adapter | `onComplete(item.id, '')` 호출 유지 | 기존 handler 시그니처 변경으로 인한 회귀 |
| API 변경 여부 | `src/api/*` diff 확인 | 신규 Backend API 의존 발생 |
| Polling 유지 여부 | `App.tsx` polling 5000ms 유지 확인 | 실시간 갱신 흐름 변경 |

---

## 31. 최종 구현 범위 문장

1차 디자인 리팩토링은 기존 API/auth/router/state-management/polling 흐름을 유지한 상태에서 진행한다.

기존 요청 목록/상세 구조는 유지하되, 요청 목록 카드, summary, filter 영역을 Manus glass style로 리팩토링한다.

의료진 호출 화면의 메모 입력 기능은 제거하고, 카드 클릭 또는 선택 시 사용자 요청 내용이 크게 보이도록 한다.

처리 이력, 환자 프로필 확장, 임상 flag, 요청 유형 badge, cancelEnabled, 전체 병실 목록 API, WebSocket 실시간화는 이번 범위에서 제외한다.

병실 필터는 Backend API 없이 FE 상수 `301~308`로 구현한다.

---

## 32. 구현 확정 사항

| 항목 | 확정 내용 |
| --- | --- |
| 1차 적용 대상 | 요청 목록 탭 |
| 기존 레이아웃 방향 | 기존 요청 목록/상세 구조 유지 |
| 디자인 변경 범위 | 요청 목록 카드, summary, filter, 선택 요청 상세 패널의 시각 영역 |
| 기존 API/auth/router/state/polling | 유지 |
| 신규 Backend API | 추가하지 않음 |
| 외부 dependency | 추가하지 않음 |
| `package.json` | 수정하지 않음 |
| `roomFilter` 상태 소유 위치 | `App.tsx` |
| 병실 필터 목록 | FE 상수 `301~308` |
| 병실 필터 count | 현재 로딩된 요청 목록 기준 |
| 완료 처리 | 메모 입력 제거 후 `onComplete(item.id, '')` 호출 |
| 메모 입력 UI | 제거 |
| 카드 flip/back face | 구현하지 않음 |
| 사용자 요청 내용 | 카드 선택 또는 상세 패널에서 크게 표시 |
| `relatedMemos` 제거 범위 | 요청 목록 탭의 요청 상세 패널에만 적용 |
| 회진 메모 탭 | 기존 기능/API/state 유지 |
| 처리 이력 표시 | 표시하지 않음 |
| 환자 프로필 확장 | 표시하지 않음 |
| 임상/간호 flag | 표시하지 않음 |
| 요청 유형 badge | 표시하지 않음 |
| `cancelEnabled` field | 신규 반영하지 않음 |
| WebSocket 실시간화 | 이번 범위 제외, 추후 검토 |
| Mock data | Manus mock import 금지 |
| View 컴포넌트 | props-only 원칙 |
| Primitive 컴포넌트 | API/auth/router/store import 금지 |
| 검증 | `npm run build`, `npm run lint`, manual regression |