# Manus Reference Map

## 0. 목적

Manus 목업 코드를 기존 FE 프로젝트에 직접 복사하지 않고, 디자인 이식에 필요한 요소만 분류하기 위한 참고 문서다.

## 1. 범위

| 구분 | 경로 | 역할 |
| --- | --- | --- |
| 기존 FE | `fromtend/medical-dashboard-web` | source of truth |
| Manus 참고 코드 | `fromtend/_manus_reference` | design reference only |

## 2. 분류 기준

| 처리 방식 | 의미 | 예시 |
| --- | --- | --- |
| 복사 | 기존 FE에 리소스 또는 순수 스타일로 가져올 수 있음 | 이미지, 아이콘, 순수 CSS 일부 |
| 참고 | 구조와 스타일만 참고하고 기존 FE 계약에 맞게 재작성해야 함 | page, layout, card 구조 |
| 버림 | 기존 FE와 충돌하거나 mock/demo 전용이라 사용하지 않음 | mock API, mock data, router, store |

## 3. 전체 파일/폴더 분류표

| 파일/폴더 | 용도 | 처리 방식 | 이유 |
| --- | --- | --- | --- |
| `fromtend/_manus_reference/client/src/pages/Home.tsx` | Manus 목업 메인 화면, header/subbar/filter/card grid composition | 참고 | 기존 FE의 `App.tsx`, `Header.tsx`, `RequestQueuePage.tsx` 상태/API 계약에 맞게 재작성해야 함. 내부 `PATIENT_CARDS`, `useState`, `setInterval`, body background 조작은 직접 복사 금지 |
| `fromtend/_manus_reference/client/src/components/PatientCardGrid.tsx` | 3:4 환자 요청 카드 grid, card flip, memo back face | 참고 | 기존 FE의 `RequestCard`, `RequestDetail`, `MemoCard`, `MemoDetail`에 디자인 패턴만 이식 가능. `PatientCard` 타입과 `onSaveMemo` 로직은 mock 계약 |
| `fromtend/_manus_reference/client/src/index.css` | glassmorphism, flip card, glow, entrance animation, scrollbar, font utility | 참고 | Tailwind v4 문법 `@import "tailwindcss"`, `@theme inline`, `tw-animate-css`가 기존 FE Tailwind v3 구성과 다름. 필요한 CSS class만 변환 필요 |
| `fromtend/_manus_reference/client/src/lib/mockData.ts` | `PATIENT_CARDS`, mock type/label/helper | 버림 | 기존 FE API/service/mapper/type이 source of truth. 샘플 환자/요청/메모/상태 enum 직접 복사 금지 |
| `fromtend/_manus_reference/client/src/App.tsx` | `wouter` router, `ThemeProvider`, `TooltipProvider`, `Toaster`, `ErrorBoundary` bootstrap | 버림 | 기존 FE는 `main.tsx -> App.tsx` 직접 render와 인증 조건부 렌더링을 사용. router/provider 도입 금지 |
| `fromtend/_manus_reference/client/src/main.tsx` | Manus app bootstrap | 버림 | 기존 FE `src/main.tsx` 유지. bootstrap 직접 복사 금지 |
| `fromtend/_manus_reference/client/src/pages/NotFound.tsx` | `wouter` 기반 404 page | 버림 | 기존 FE에 route/page routing 없음. `useLocation`, `Card`, `Button` dependency 포함 |
| `fromtend/_manus_reference/client/src/components/ManusDialog.tsx` | Manus login dialog | 버림 | Manus login UX와 Radix dialog/button에 결합. 기존 FE auth/token/session과 충돌 가능 |
| `fromtend/_manus_reference/client/src/components/ErrorBoundary.tsx` | ErrorBoundary UI | 참고 | 시각 패턴은 참고 가능하지만 기존 FE bootstrap에 provider를 추가하는 것은 범위 밖 |
| `fromtend/_manus_reference/client/src/components/Map.tsx` | Google Maps dynamic script loader | 버림 | `VITE_FRONTEND_FORGE_API_KEY`, Forge proxy, Google Maps 타입/런타임 의존. 기존 FE 대시보드 디자인 이식 범위 아님 |
| `fromtend/_manus_reference/client/src/components/ui/*` | shadcn/Radix UI component set | 참고 | button/dialog/textarea/card 스타일 패턴은 참고 가능하나 직접 복사 시 Radix/utility dependency와 Tailwind v4 설정 필요 |
| `fromtend/_manus_reference/client/src/hooks/useClock.ts` | 1초 clock hook | 참고 | 기존 FE `Header.tsx`가 자체 `setInterval` clock을 이미 보유. hook 직접 복사 금지 |
| `fromtend/_manus_reference/client/src/hooks/usePersistFn.ts` | stable callback helper | 버림 | 기존 FE에 필요 없음. hook 복사 시 로직 확장 발생 |
| `fromtend/_manus_reference/client/src/hooks/useComposition.ts` | composition event helper | 버림 | 기존 FE 디자인 이식과 무관. 입력 로직 변경 위험 |
| `fromtend/_manus_reference/client/src/hooks/useMobile.tsx` | media query hook | 참고 | responsive 기준 참고 가능. 기존 FE에 신규 hook 추가는 별도 승인 필요 |
| `fromtend/_manus_reference/client/src/contexts/ThemeContext.tsx` | dark/light theme context, `localStorage` theme persistence | 버림 | 기존 FE global state/context/auth storage와 충돌 가능. state-management 파일 직접 복사 금지 |
| `fromtend/_manus_reference/client/src/lib/utils.ts` | `cn` helper using `clsx`, `tailwind-merge` | 참고 | class merge 방식은 참고 가능하나 dependency 추가 필요. 기존 FE에 직접 추가하지 않음 |
| `fromtend/_manus_reference/client/src/const.ts`, `fromtend/_manus_reference/shared/const.ts` | OAuth URL/cookie constants | 버림 | Manus auth/session 전용. 기존 FE auth 유지 필요 |
| `fromtend/_manus_reference/client/public/__manus__/*` | Manus debug collector runtime files | 버림 | 개발 플랫폼 전용. 기존 FE public에 복사 금지 |
| `fromtend/_manus_reference/client/public/.gitkeep` | 빈 public placeholder | 버림 | 이식할 asset 아님 |
| `fromtend/_manus_reference/package.json`, `pnpm-lock.yaml` | Manus dependency/script/lock | 참고 | dependency 비교용으로만 사용. 기존 FE `package.json` 수정 금지 |
| `fromtend/_manus_reference/vite.config.ts` | Manus Vite root/alias/debug/storage proxy config | 버림 | 기존 FE Vite 설정과 충돌. fetch proxy/debug plugin 포함 |
| `fromtend/_manus_reference/components.json` | shadcn config | 참고 | UI library 구성 파악용. 기존 FE 설정에 직접 반영 금지 |
| `fromtend/_manus_reference/server/index.ts` | Express static server and SPA fallback | 버림 | 기존 FE 배포/runtime과 무관 |
| `fromtend/_manus_reference/patches/wouter@3.7.1.patch` | wouter patch | 버림 | 기존 FE router 없음. patch 적용 금지 |
| `fromtend/_manus_reference/README.md`, `ideas.md`, `template.json`, `.project-config.json` | Manus project metadata/docs | 참고 | 설계 의도 확인용. 구현 파일 복사 대상 아님 |
| `fromtend/_manus_reference/.prettierrc`, `.prettierignore`, `.gitignore`, `.gitkeep`, `tsconfig*.json` | Manus tooling/config | 버림 | 기존 FE 설정 파일 수정 금지 |

## 4. 이식 가능한 디자인 컴포넌트

| 파일/폴더 | 컴포넌트/역할 | 처리 방식 | 기존 FE 적용 기준 | 주의사항 |
| --- | --- | --- | --- | --- |
| `fromtend/_manus_reference/client/src/components/PatientCardGrid.tsx` | `PatientCardGrid`, `PatientCardItem`: 3:4 card grid, front/back flip, memo textarea back face | 참고 | 기존 FE `RequestCard.tsx` 또는 별도 visual-only card markup에 `aspectRatio: '3 / 4'`, `gridTemplateColumns: repeat(auto-fill, minmax(200px, 1fr))`, `card-scene`, `card-inner`, `card-face` 패턴을 기존 `RequestItem` props에 맞게 재작성 | `PatientCard`, `RiskLevel`, `RequestStatus`, `memo_text`, `onSaveMemo`는 기존 FE 타입과 다름. 직접 복사 금지 |
| `fromtend/_manus_reference/client/src/pages/Home.tsx` | compact glass header, summary badge bar, room filter chips, full-screen card grid layout | 참고 | 기존 `Header.tsx`의 API 상태/로그아웃/탭 handler와 `App.tsx`의 `activeTab`, polling 조건을 유지한 채 시각 구조만 참고 | `cards` local state, `riskFilter`, `statusFilter`, `roomFilter`는 mock demo state. 기존 FE filter/search/sort 상태와 병합 설계 필요 |
| `fromtend/_manus_reference/client/src/pages/Home.tsx` | `LiveClock` inline component | 참고 | 기존 `Header.tsx` clock 영역의 typography/style 참고 가능 | 기존 `Header.tsx`가 이미 1000ms interval 보유. hook/component 직접 교체 금지 |
| `fromtend/_manus_reference/client/src/pages/Home.tsx` | `SummaryBadge`, `FilterChip` | 참고 | 기존 `Header.tsx` summary cards, `FilterTabs.tsx`, `RequestList.tsx` room/patient filter UI에 visual pattern만 반영 | `onClick`이 Manus local filter state를 직접 바꿈. 기존 handler 계약 유지 필요 |
| `fromtend/_manus_reference/client/src/components/PatientCardGrid.tsx` | `NEUTRAL`, `RISK_BORDER`, `RISK_GLOW` visual constants | 참고 | 기존 `PriorityBadge.tsx`, `StatusBadge.tsx`, `RequestCard.tsx` tone class로 변환 가능 | Manus `HIGH/MEDIUM/LOW` risk enum은 기존 FE `Priority`/`RequestStatus`와 다름 |
| `fromtend/_manus_reference/client/src/components/PatientCardGrid.tsx` | icon usage: `AlertTriangle`, `ChevronLeft`, `Save`, `CheckCircle`, `Clock`, `User` from `lucide-react` | 참고 | 아이콘 컨셉만 참고. 기존 FE dependency에는 `lucide-react` 없음 | 아이콘을 실제로 쓰려면 dependency 추가 필요. 현재 작업에서는 추가 금지 |
| `fromtend/_manus_reference/client/src/pages/Home.tsx` | icon usage: `AlertTriangle`, `Activity` from `lucide-react` | 참고 | header logo/status visual idea로 참고 가능 | dependency 추가 전에는 기존 text/icon 대체 또는 inline SVG 검토 필요 |
| `fromtend/_manus_reference/client/src/components/ui/button.tsx`, `dialog.tsx`, `textarea.tsx`, `card.tsx`, `badge.tsx` | shadcn/Radix 기반 presentational building block | 참고 | className/token 구조만 참고하고 기존 FE native button/textarea/div에 맞게 재작성 | 직접 복사 시 Radix, `cn`, Tailwind v4 token, package 변경 필요 |
| `fromtend/_manus_reference/client/src/components/ErrorBoundary.tsx` | error fallback visual | 참고 | fallback visual만 참고 가능 | 기존 FE app bootstrap에 wrapping 추가는 라우팅/bootstrap 변경이므로 별도 승인 필요 |
| `fromtend/_manus_reference/client/src/components/ManusDialog.tsx` | rounded modal/glass dialog style | 참고 | modal 디자인이 필요할 때 className/spacing 참고 가능 | Manus login flow와 Radix dialog에 결합. 기존 auth에 직접 연결 금지 |

## 5. 직접 복사 금지 Page/App/Router 파일

| 파일/폴더 | 용도 | 처리 방식 | 이유 |
| --- | --- | --- | --- |
| `fromtend/_manus_reference/client/src/App.tsx` | `wouter` routes, `ThemeProvider`, `TooltipProvider`, `Toaster`, `ErrorBoundary` composition | 버림 | 기존 FE app root는 인증, API loading, polling, tab switching을 직접 소유. router/provider 직접 복사 시 기존 flow 파괴 |
| `fromtend/_manus_reference/client/src/main.tsx` | Manus root render | 버림 | 기존 FE `src/main.tsx` 유지 필요 |
| `fromtend/_manus_reference/client/src/pages/Home.tsx` | page-level dashboard with mock state | 참고 | 디자인 구조만 참고. `PATIENT_CARDS`, local filters, body style side effect 직접 복사 금지 |
| `fromtend/_manus_reference/client/src/pages/NotFound.tsx` | 404 route page using `wouter` | 버림 | 기존 FE router 없음. `useLocation('/')` navigation 직접 복사 금지 |
| `fromtend/_manus_reference/client/src/contexts/ThemeContext.tsx` | global theme provider/context | 버림 | 기존 FE에 global context/store 도입 금지. `localStorage` theme key가 기존 auth storage 정책과 별개로 추가됨 |
| `fromtend/_manus_reference/server/index.ts` | Express server fallback | 버림 | FE 디자인 이식 범위 아님 |
| `fromtend/_manus_reference/vite.config.ts` | Manus Vite plugins/root/alias/debug proxy | 버림 | 기존 FE vite/config/env 수정 금지. Manus debug/storage proxy는 기존 앱과 무관 |
| `fromtend/_manus_reference/patches/wouter@3.7.1.patch` | router package patch | 버림 | router 도입 금지, patch 적용 금지 |

## 6. CSS/Tailwind 참고 요소

| 파일/폴더 | 스타일 요소 | 처리 방식 | 기존 FE 적용 기준 | 주의사항 |
| --- | --- | --- | --- | --- |
| `fromtend/_manus_reference/client/src/index.css` | `.glass`, `.glass-strong`, `.glass-header` glassmorphism classes | 참고 | 기존 FE `index.css` 또는 component className으로 변환 가능. 우선 component-local className/inline style로 제한 검토 | 기존 FE Tailwind v3라 `@theme inline`, Tailwind v4 import 직접 복사 금지 |
| `fromtend/_manus_reference/client/src/index.css` | `.card-scene`, `.card-inner`, `.card-inner.flipped`, `.card-face`, `.card-face-back` | 참고 | 카드 flip을 구현할 경우 `RequestCard`/상세 분리 대신 별도 visual wrapper로 재작성 | flip interaction은 `useState` 추가가 필요하므로 디자인-only 범위를 넘을 수 있음. 별도 승인 필요 |
| `fromtend/_manus_reference/client/src/index.css` | `.glow-high` risk glow | 참고 | 기존 `priority === 'EMERGENCY'` 또는 `PriorityBadge` visual tone에 변환 가능 | Manus `HIGH` risk와 기존 `EMERGENCY/HIGH/NORMAL` priority 매핑 주의 |
| `fromtend/_manus_reference/client/src/index.css` | `.patient-card:hover`, `.card-enter`, `@keyframes cardEnter` | 참고 | 기존 `RequestCard` hover/entry animation에 className으로 변환 가능 | animation은 `prefers-reduced-motion` 처리 유지 권장 |
| `fromtend/_manus_reference/client/src/index.css` | `.font-mono-num` | 참고 | 기존 `Header.tsx` clock/count typography에 적용 가능 | font 파일은 없음. `JetBrains Mono`가 시스템에 없으면 fallback |
| `fromtend/_manus_reference/client/src/index.css` | scrollbar styling | 참고 | 기존 `scrollbar-thin`과 중복 가능. 필요한 부분만 통합 | global scrollbar 변경은 전체 화면에 영향 |
| `fromtend/_manus_reference/client/src/index.css` | `.textarea-glass` | 참고 | 기존 `RequestDetail.tsx`, `MemoDetail.tsx` textarea style 참고 가능 | text color가 dark/glass 배경 전제. 기존 light background에서 대비 확인 필요 |
| `fromtend/_manus_reference/client/src/pages/Home.tsx` | `background: rgba(255,255,255,0.92)`, `backdropFilter: blur(16px)`, warm neutral `#3d3028` | 참고 | 기존 `Header.tsx`, root shell, filter bar에 visual tone 참고 | inline style 직접 복사보다 Tailwind/className 변수화 권장 |
| `fromtend/_manus_reference/client/src/components/PatientCardGrid.tsx` | `aspectRatio: '3 / 4'`, `backdropFilter: blur(16px) saturate(130%)`, `rgba(255,255,255,0.72)` | 참고 | card/list redesign에서 시각 기준으로 사용 | 기존 FE는 좌우 list/detail 구조. single grid로 바꾸면 화면 구조 변경이므로 주의 |

## 7. Assets/Public 리소스

| 파일/폴더 | 리소스 유형 | 처리 방식 | 사용 후보 위치 | 주의사항 |
| --- | --- | --- | --- | --- |
| `fromtend/_manus_reference/client/public/.gitkeep` | placeholder | 버림 | 없음 | 실제 asset 아님 |
| `fromtend/_manus_reference/client/public/__manus__/debug-collector.js` | Manus debug runtime script | 버림 | 없음 | 기존 FE public에 복사 금지. Vite debug collector와 결합 |
| `fromtend/_manus_reference/client/public/__manus__/version.json` | Manus runtime metadata | 버림 | 없음 | 기존 FE와 무관 |
| `fromtend/_manus_reference/client/src/assets/*` | image/icon/font/etc | 버림 | 확인 필요 | 현재 파일 목록에서 `src/assets` 폴더 및 이미지/svg/font 파일은 확인되지 않음 |
| `fromtend/_manus_reference/client/src/components/PatientCardGrid.tsx`, `Home.tsx` | icon usage via `lucide-react` package | 참고 | 기존 FE `Header`, `RequestCard`, `MemoCard` 시각 개선 후보 | 파일 asset이 아니라 package icon. dependency 추가 필요 |
| `fromtend/_manus_reference/client/src/index.css` | font family reference: `Pretendard`, `Noto Sans KR`, `JetBrains Mono` | 참고 | 기존 FE global typography 후보 | font 파일은 포함되지 않음. 외부 font 로딩 방식 확인 필요 |

## 8. 외부 라이브러리 의존성

| 패키지 | 용도 | 기존 FE 존재 여부 | 처리 방식 | 주의사항 |
| --- | --- | --- | --- | --- |
| `react`, `react-dom` | React runtime | 있음 | 불필요 | 기존 FE 버전 유지 |
| `lucide-react` | `Activity`, `AlertTriangle`, `Save`, `Clock`, `User` 등 icon | 없음 | 추가 후보 | 디자인 이식에서 아이콘을 그대로 쓰려면 dependency 추가 필요. 현재 작업에서는 설치 금지 |
| `clsx`, `tailwind-merge` | `cn` class utility | 없음 | 추가 후보 | `lib/utils.ts` 직접 복사 시 필요. 기존 FE는 template string className 사용 중 |
| `@radix-ui/react-*` | shadcn UI primitives | 없음 | 확인 필요 | `components/ui/*` 직접 복사 시 다수 dependency 필요. 디자인-only 이식에서는 되도록 피함 |
| `class-variance-authority` | shadcn variant helper | 없음 | 확인 필요 | `button.tsx`, `badge.tsx` 등 일부 UI component가 필요로 할 수 있음 |
| `sonner` | toast/toaster | 없음 | 불필요 | 기존 FE는 toast 기반 UX 없음. Manus `App.tsx`, `ManusDialog` 관련 |
| `wouter` | routing | 없음 | 불필요 | 기존 FE routing 보존. 추가 금지 |
| `next-themes` | theme helper | 없음 | 불필요 | 현재 `ThemeContext.tsx`는 자체 context 사용. 기존 FE에 theme store 추가 금지 |
| `framer-motion` | animation library | 없음 | 확인 필요 | 현재 핵심 `Home.tsx`/`PatientCardGrid.tsx`에서는 직접 import 확인되지 않음. CSS animation으로 충분할 가능성 있음 |
| `recharts` | chart library | 없음 | 불필요 | 현재 핵심 dashboard card grid에 chart 없음 |
| `react-hook-form`, `@hookform/resolvers`, `zod` | form/schema | 없음 | 불필요 | 기존 FE login/detail textarea는 local state 사용. mock design 이식에 불필요 |
| `axios` | HTTP client | 없음 | 불필요 | 기존 FE `fetch` wrapper 유지. API client 교체 금지 |
| `tailwindcss` v4, `@tailwindcss/vite`, `tw-animate-css`, `tailwindcss-animate` | Tailwind v4 and animation setup | 기존 FE는 Tailwind v3 있음 | 확인 필요 | 설정 변경 금지. CSS는 기존 Tailwind v3/postcss 기준으로 변환해야 함 |
| `vite-plugin-manus-runtime`, `@builder.io/vite-plugin-jsx-loc` | Manus runtime/debug instrumentation | 없음 | 불필요 | 기존 FE vite config에 추가 금지 |
| `express`, `esbuild`, `tsx`, `vitest`, `pnpm` | Manus server/build/test tooling | 없음 또는 버전 다름 | 불필요 | 디자인 이식과 무관 |
| `@types/google.maps` | `Map.tsx` type support | 없음 | 불필요 | Map feature는 기존 FE 디자인 이식 범위 아님 |
| `react-day-picker`, `cmdk`, `embla-carousel-react`, `input-otp`, `react-resizable-panels`, `vaul`, `streamdown`, `nanoid` | shadcn/demo components support | 없음 | 불필요 또는 확인 필요 | 현재 핵심 card grid 이식에는 필요 없음. `components/ui/*` 대량 복사 금지 |

## 9. Mock Data 포함 파일

| 파일/폴더 | Mock 내용 | 처리 방식 | 이유 |
| --- | --- | --- | --- |
| `fromtend/_manus_reference/client/src/lib/mockData.ts` | `PATIENT_CARDS`, `PatientCard`, `RiskLevel`, `RequestStatus`, `RequestType`, label maps, `formatElapsed`, `formatTime` | 버림 | 기존 FE `src/api/staff.ts`, `src/types/request.ts`, `src/types/roundMemo.ts`, `src/mock/*`가 기준. Manus enum과 필드가 다름 |
| `fromtend/_manus_reference/client/src/pages/Home.tsx` | `useState<PatientCard[]>(PATIENT_CARDS)`, local `riskFilter`, `statusFilter`, `roomFilter`, derived counts | 참고 | dashboard layout/filter UI 참고만 가능. 실제 데이터/상태는 기존 FE `App.tsx` 유지 |
| `fromtend/_manus_reference/client/src/components/PatientCardGrid.tsx` | `card.memo_text`, local `memoText`, save/complete demo behavior | 참고 | flip card interaction 참고 가능. 기존 FE의 `onComplete`, `onSaveNote`, `updateStaffNurseCallStatus`, `updateStaffInquiryStatus`와 직접 연결 금지 |
| `fromtend/_manus_reference/client/src/pages/Home.tsx` | summary count calculation from mock cards | 버림 | 기존 FE `nurseCallCounts`, `Header.tsx` derived counts 사용 필요 |

## 10. 기존 FE 로직과 충돌 가능 파일

| 파일/폴더 | 충돌 영역 | 처리 방식 | 충돌 이유 |
| --- | --- | --- | --- |
| `fromtend/_manus_reference/client/src/App.tsx` | Router/Store/Provider/App bootstrap | 버림 | `wouter`, `ThemeProvider`, `TooltipProvider`, `Toaster`를 추가하면 기존 인증 조건부 렌더링과 polling flow 변경 |
| `fromtend/_manus_reference/client/src/pages/Home.tsx` | State/Polling-like timer/App layout | 참고 | `PATIENT_CARDS` local state, `LiveClock` interval, body background side effect, filter state가 기존 `App.tsx` state와 충돌 |
| `fromtend/_manus_reference/client/src/components/PatientCardGrid.tsx` | State/Business action | 참고 | flip state는 visual 가능성이 있으나 `onSaveMemo`, `memo_text`, `COMPLETED` 처리 로직은 기존 FE request/memo status action과 다름 |
| `fromtend/_manus_reference/client/src/lib/mockData.ts` | Mock data/Type/Mapper | 버림 | 기존 FE API response mapper와 enum 불일치. `COMPLETED` vs 기존 `RESOLVED`, risk `HIGH/MEDIUM/LOW` vs priority `EMERGENCY/HIGH/NORMAL` |
| `fromtend/_manus_reference/client/src/contexts/ThemeContext.tsx` | Store/Context/localStorage | 버림 | global context와 `localStorage.setItem("theme")` 추가는 기존 상태관리 범위 밖 |
| `fromtend/_manus_reference/client/src/const.ts`, `shared/const.ts` | Auth/Session/Env | 버림 | OAuth portal, cookie constants는 기존 staff auth/token/session과 무관하고 충돌 가능 |
| `fromtend/_manus_reference/client/src/components/ManusDialog.tsx` | Auth/UI/Modal | 버림 | Manus login dialog. 기존 `LoginPage.tsx`, `loginStaff`, token storage 보존 필요 |
| `fromtend/_manus_reference/client/src/components/Map.tsx` | Env/API/script injection | 버림 | `VITE_FRONTEND_FORGE_API_KEY`, Google Maps script 동적 삽입, Forge proxy endpoint 사용. 기존 FE API/env 범위와 충돌 |
| `fromtend/_manus_reference/vite.config.ts` | Config/API proxy/debug | 버림 | Vite root, alias, Manus debug collector, storage proxy, Forge fetch 포함. 기존 FE config 수정 금지 |
| `fromtend/_manus_reference/server/index.ts` | Runtime/server routing | 버림 | Express SPA fallback은 기존 FE deployment와 무관 |
| `fromtend/_manus_reference/client/src/components/ui/*` | UI library/provider/context | 참고 | 직접 복사 시 Radix context/provider, `cn`, Tailwind v4 token, dependency 추가 필요 |
| `fromtend/_manus_reference/client/public/__manus__/*` | Runtime/debug | 버림 | Manus platform debug files. 기존 FE와 무관 |
| `fromtend/_manus_reference/patches/wouter@3.7.1.patch` | Router package patch | 버림 | 기존 FE router 없음. patch 적용 금지 |

## 11. 최종 요약

### 11-1. 복사 후보

- 현재 새 `_manus_reference`에서 기존 FE에 그대로 복사할 이미지/svg/font asset은 확인되지 않음.
- `fromtend/_manus_reference/client/src/index.css`의 순수 CSS 아이디어 중 `.card-scene`, `.card-inner`, `.card-face`, `.glow-high`, `.card-enter`, `.font-mono-num`은 기존 FE Tailwind v3 환경에 맞게 변환한 뒤 일부 복사 후보가 될 수 있음.
- `fromtend/_manus_reference/client/src/components/PatientCardGrid.tsx`의 static visual constants(`NEUTRAL`, `RISK_BORDER`, 일부 inline style 값)는 기존 FE enum에 맞게 재작성할 경우 복사 후보가 될 수 있음.

### 11-2. 참고 후보

- `fromtend/_manus_reference/client/src/pages/Home.tsx`: compact header, summary badge, room filter chip, full-screen grid composition.
- `fromtend/_manus_reference/client/src/components/PatientCardGrid.tsx`: 3:4 glass card, high-risk glow, front/back card flip, memo back face layout.
- `fromtend/_manus_reference/client/src/index.css`: glassmorphism, card flip, card enter animation, scrollbar, monospace number utility.
- `fromtend/_manus_reference/client/src/components/ui/button.tsx`, `dialog.tsx`, `textarea.tsx`, `badge.tsx`, `card.tsx`: shadcn style structure 참고.
- `fromtend/_manus_reference/client/src/components/ErrorBoundary.tsx`: fallback visual 참고.

### 11-3. 버림 후보

- `fromtend/_manus_reference/client/src/lib/mockData.ts`: mock data/type/label/helper 전체.
- `fromtend/_manus_reference/client/src/App.tsx`, `main.tsx`, `pages/NotFound.tsx`: app/router/bootstrap.
- `fromtend/_manus_reference/client/src/contexts/ThemeContext.tsx`: global theme context/localStorage.
- `fromtend/_manus_reference/client/src/const.ts`, `shared/const.ts`, `components/ManusDialog.tsx`: Manus auth/session/login.
- `fromtend/_manus_reference/client/src/components/Map.tsx`: Forge/Google Maps/env integration.
- `fromtend/_manus_reference/vite.config.ts`, `server/index.ts`, `patches/wouter@3.7.1.patch`, `client/public/__manus__/*`: runtime/config/debug/router patch.

### 11-4. 추가 의존성 후보

- `lucide-react`: Manus icon을 그대로 쓸 경우 필요. 현재 기존 FE에는 없음.
- `clsx`, `tailwind-merge`: `cn` helper를 도입할 경우 필요. 기존 FE는 현재 template string 중심이라 필수 아님.
- `@radix-ui/react-*`, `class-variance-authority`: `components/ui/*`를 직접 쓰려면 필요하지만, 직접 복사는 권장하지 않음.
- `tailwindcss` v4, `@tailwindcss/vite`, `tw-animate-css`: Manus CSS를 원형 유지하려면 필요하지만 기존 FE Tailwind v3/config 보존 원칙과 충돌.
- `sonner`: Manus toast를 사용할 경우 필요하지만 기존 FE UX에는 불필요.

### 11-5. 이식 시 주의사항

- 기존 FE API/service 유지
- 기존 FE auth 유지
- 기존 FE routing 유지
- 기존 FE state-management 유지
- 기존 FE polling/WebSocket 흐름 유지
- mock data 제거
- 목업 App/Page/Router 직접 복사 금지
- Manus `COMPLETED`는 기존 FE `RESOLVED`와 다르므로 직접 enum 복사 금지
- Manus `RiskLevel`은 기존 FE `Priority`와 다르므로 `EMERGENCY/HIGH/NORMAL` 기준으로 재매핑 필요
- 기존 FE는 요청 목록/상세 2-pane 구조와 회진 메모 탭 구조를 갖고 있으므로 Manus single grid 구조로 전환하려면 별도 UX/로직 승인 필요
- card flip은 `useState`와 textarea back face를 포함하므로 단순 className 교체를 넘어서는 변경이다. 디자인-only 범위를 유지하려면 card face 스타일만 우선 이식하는 것이 안전함

## 12. 레퍼런스 디자인 값 상세

이 섹션은 `_manus_reference`의 색상, 폰트, 폰트 크기, glass effect, radius, spacing 값을 구현자가 기존 FE 디자인 토큰으로 변환할 때 참고하기 위한 원본 값 목록이다. 기존 FE에 그대로 복사하지 말고, `FE_DESIGN_MIGRATION_PLAN.md`의 token/primitive 계획에 맞춰 변환한다.

### 12-1. 색상 토큰 후보

| 분류 | 원본 값 | 출처 | 사용 위치 | 기존 FE 적용 기준 | 주의사항 |
| --- | --- | --- | --- | --- | --- |
| Text Primary | `#3d3028` | `PatientCardGrid.tsx` `NEUTRAL.text`, `Home.tsx` inline style, `index.css body` | 카드 텍스트, 헤더 로고, 필터 active text, icon color | `--color-text-primary` 후보 | Manus warm brown 기준. 기존 FE 색상과 대비 확인 필요 |
| Text Mid | `rgba(61,48,40,0.65)` | `PatientCardGrid.tsx` `NEUTRAL.textMid` | 보조 본문, 완료 버튼 text | `--color-text-secondary` 후보 | opacity 기반이라 배경색 변경 시 대비 확인 필요 |
| Text Sub | `rgba(61,48,40,0.42)` | `PatientCardGrid.tsx` `NEUTRAL.textSub` | 침상/뒤로가기/보조 정보 | `--color-text-tertiary` 후보 | 작은 글자에는 대비 부족 가능 |
| Text Faint | `rgba(61,48,40,0.28)` | `PatientCardGrid.tsx` `NEUTRAL.textFaint` | label, timestamp, divider-adjacent text | `--color-text-muted` 후보 | `text-[10px]`와 함께 쓰면 접근성 확인 필요 |
| Request Text | `#000000` | `PatientCardGrid.tsx` request content inline style | 요청 내용 강조 | 요청 본문 강조 token 후보 | 사용자 요청 내용 크게 표시 정책과 맞음 |
| Light Page Background | `#ffffff` | `Home.tsx` root/body background | 전체 화면 배경 | `--color-page-bg` 후보 | 문서상 1차 적용 기준은 이 light warm glass 방향으로 보는 것이 안전 |
| Header Surface | `rgba(255,255,255,0.92)` | `Home.tsx` header style | 상단 header | `--surface-header-bg` 후보 | `backdropFilter: blur(16px)`와 세트 |
| Summary Surface | `rgba(255,255,255,0.85)` | `Home.tsx` summary bar style | summary badge bar | `--surface-subbar-bg` 후보 | header와 투명도 차이 유지 |
| Card Front Surface | `rgba(255,255,255,0.72)` | `PatientCardGrid.tsx` `NEUTRAL.cardBg` | 카드 앞면, footer blur | `--surface-card-bg` 후보 | glass blur와 함께 적용 |
| Card Back Surface | `rgba(255,255,255,0.88)` | `PatientCardGrid.tsx` `NEUTRAL.cardBackBg` | 카드 뒷면 | 1차 범위 제외 또는 추후 memo UI 후보 | 현재 메모 입력 제거 정책상 직접 구현 대상 아님 |
| Badge Background | `rgba(61,48,40,0.06)` | `PatientCardGrid.tsx` `NEUTRAL.badgeBg` | 병실 badge, status badge | `--surface-badge-bg` 후보 | active/inactive chip과 구분 필요 |
| Badge Border | `rgba(61,48,40,0.12)` | `PatientCardGrid.tsx` `NEUTRAL.badgeBorder` | badge/button border | `--border-badge` 후보 | 카드 border와 분리 |
| Divider | `rgba(61,48,40,0.07)` | `PatientCardGrid.tsx` `NEUTRAL.divider`, `Home.tsx` borderBottom | 구분선, subbar border | `--border-subtle` 후보 | 얇은 구분선 전용 |
| Header Border | `rgba(61,48,40,0.09)` | `Home.tsx` header borderBottom | header 하단 border | `--border-header` 후보 | light shell 전용 |
| Active Filter Background | `rgba(61,48,40,0.13)` | `Home.tsx` `FilterChip` active | active filter chip | `--filter-active-bg` 후보 | active count bg와 분리 |
| Active Filter Border | `rgba(61,48,40,0.30)` | `Home.tsx` `FilterChip` active | active filter chip border | `--filter-active-border` 후보 | 선택 상태 강조 |
| Inactive Filter Background | `rgba(61,48,40,0.04)` | `Home.tsx` `FilterChip` inactive | inactive filter chip | `--filter-bg` 후보 | hover 상태는 별도 정의 필요 |
| Inactive Filter Border | `rgba(61,48,40,0.10)` | `Home.tsx` `FilterChip` inactive | inactive filter chip border | `--filter-border` 후보 | count badge와 함께 적용 |
| Count Badge Active Background | `rgba(61,48,40,0.16)` | `Home.tsx` filter count badge active | filter count badge | `--count-active-bg` 후보 | 작은 badge 전용 |
| Count Badge Inactive Background | `rgba(61,48,40,0.07)` | `Home.tsx` filter count badge inactive | filter count badge | `--count-bg` 후보 | `min-w-[16px] h-[16px]`와 세트 |
| Emergency Primary | `#c0524a` | `Home.tsx`, `PatientCardGrid.tsx` high risk label/icon | 긴급 summary/icon/text | 기존 `EMERGENCY` semantic color 후보 | `index.css`의 `#E17C72`와 값이 다름. 1차 light UI에서는 `#c0524a` 우선 후보 |
| Emergency Border | `rgba(192,82,74,0.45)` | `Home.tsx` urgent active border | 긴급 summary active | `--color-emergency-border-active` 후보 | summary badge 전용 |
| Emergency Border Soft | `rgba(192,82,74,0.22)` | `Home.tsx` urgent inactive border | 긴급 summary inactive | `--color-emergency-border-soft` 후보 | 긴급 count가 있을 때만 사용 |
| Risk High Border | `rgba(192, 82, 74, 0.75)` | `PatientCardGrid.tsx` `RISK_BORDER.HIGH` | high risk card border | 기존 `priority === 'EMERGENCY'` card border 후보 | 기존 FE `Priority`와 매핑 필요 |
| Risk Medium/Low Border | `rgba(61,48,40,0.14)` | `PatientCardGrid.tsx` `RISK_BORDER.MEDIUM/LOW` | 일반 card border | `--border-card-default` 후보 | `HIGH` 외 동일 처리 |
| Dark Background | `#0F1713`, `oklch(0.13 0.015 155)` | `index.css` 주석, `--background` | dark atmospheric theme | 이번 1차 light UI에는 참고만 | 실제 `Home.tsx`는 `#ffffff` 배경 사용. 적용 기준 혼재 주의 |
| Dark Foreground | `#F5F7F2`, `oklch(0.97 0.005 100)` | `index.css` 주석, `--foreground`, `.textarea-glass` | dark glass text | 이번 1차 light UI에는 참고만 | textarea glass는 dark 배경 전제 |
| Risk High Token | `#E17C72`, `rgba(225, 124, 114, 0.45)` | `index.css` `--risk-high-color`, `--risk-high-glow` | dark theme high risk | 참고 | light UI의 `#c0524a`와 통합 필요 |
| Risk Medium Token | `#D6B96C`, `rgba(214, 185, 108, 0.3)` | `index.css` `--risk-medium-color`, `--risk-medium-glow` | dark theme medium risk | 참고 | 현재 카드 구현에서는 MEDIUM glow 미사용 |
| Risk Low Token | `#9CCFA8` | `index.css` `--risk-low-color` | dark theme low risk | 참고 | 현재 카드 구현에서는 LOW glow 미사용 |

### 12-2. Typography 값 후보

| 역할 | 원본 class/style | font-size | line-height | font-weight | letter-spacing | 출처 | 적용 후보 | 주의사항 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| App Brand | `text-sm font-bold leading-none`, `letterSpacing: '-0.02em'` | `14px` | `1` | `700` | `-0.02em` | `Home.tsx` ARMI logo | header brand | 기존 FE logo/header에만 적용 후보 |
| App Subtitle | `text-[9px] mt-0.5` | `9px` | Tailwind 기본 | 확인 필요 | 확인 필요 | `Home.tsx` subtitle/NURSE | header subtitle | 9px는 작으므로 접근성 확인 필요 |
| Clock Time | `font-mono-num text-base font-semibold leading-none`, `letterSpacing: '0.03em'` | `16px` | `1` | `600` | `0.03em` | `Home.tsx` `LiveClock` | header clock | `JetBrains Mono` fallback 필요 |
| Clock Date | `text-[10px] mt-0.5` | `10px` | Tailwind 기본 | `400` 추정 | 확인 필요 | `Home.tsx` `LiveClock` | header date | 추정: class에 weight 없음 |
| Summary Count | `font-mono-num text-lg font-bold leading-none` | `18px` | `1` | `700` | `.font-mono-num` `0.02em` | `Home.tsx` `SummaryBadge` | summary count | 숫자 전용 token 후보 |
| Summary Label | `text-[11px] font-medium` | `11px` | Tailwind 기본 | `500` | 확인 필요 | `Home.tsx` `SummaryBadge` | summary label | 작은 글자 대비 확인 |
| Filter Chip Label | `text-xs font-semibold` | `12px` | Tailwind 기본 | `600` | 확인 필요 | `Home.tsx` `FilterChip` | room/status filter chip | active/inactive 색상만 변경 |
| Filter Count | `text-[10px] font-bold` | `10px` | Tailwind 기본 | `700` | 확인 필요 | `Home.tsx` count badge | chip count badge | `min-w-[16px] h-[16px]`와 세트 |
| Section Label | `text-[10px] font-semibold uppercase tracking-wider` | `10px` | Tailwind 기본 | `600` | Tailwind `tracking-wider` | `Home.tsx`, `PatientCardGrid.tsx` | hidden risk/status label, card section label | 일부 `display: none`이라 1차 적용 여부 확인 필요 |
| Room Badge | `text-xs font-semibold` | `12px` | Tailwind 기본 | `600` | 확인 필요 | `PatientCardGrid.tsx` room badge | card room badge | badge background와 세트 |
| Bed Badge | `text-xs` | `12px` | Tailwind 기본 | `400` 추정 | 확인 필요 | `PatientCardGrid.tsx` bed badge | card bed badge | 추정: class에 weight 없음 |
| Status Badge | `text-[10px] font-semibold` | `10px` | Tailwind 기본 | `600` | 확인 필요 | `PatientCardGrid.tsx` status badge | card status badge | 기존 `StatusBadge` token으로 변환 |
| Patient Name | `text-[22px] font-bold leading-tight`, `letterSpacing: '-0.02em'` | `22px` | Tailwind `1.25` 추정 | `700` | `-0.02em` | `PatientCardGrid.tsx` patient name | request card title 또는 patient name | 기존 API에 환자명 표시 가능할 때만 적용 |
| Request Content | `text-[13px] leading-relaxed`, inline `fontWeight: '700'`, `letterSpacing: '-0.01em'` | `13px` | Tailwind `1.625` 추정 | `700` | `-0.01em` | `PatientCardGrid.tsx` request content | 사용자 요청 내용 강조 | 사용자 결정상 요청 내용 크게 표시. 필요 시 14~16px로 조정 가능 |
| Memo Label | `text-[10px] font-semibold` | `10px` | Tailwind 기본 | `600` | 확인 필요 | `PatientCardGrid.tsx` memo label | 1차 범위 제외 | 메모 입력 제거 정책상 직접 적용 금지 |
| Memo Preview | `text-[12px] leading-relaxed` | `12px` | Tailwind `1.625` 추정 | `400` 추정 | 확인 필요 | `PatientCardGrid.tsx` memo preview | 1차 범위 제외 | 메모 UI 제외 |
| Timestamp/Elapsed | `text-[11px] font-mono-num`, `text-[10px] font-mono-num` | `11px` 또는 `10px` | Tailwind 기본 | `400` 추정 | `.font-mono-num` `0.02em` | `PatientCardGrid.tsx` footer/back timestamp | elapsed/timestamp | 숫자 전용 typography token 후보 |
| Button Text | `text-xs font-semibold` | `12px` | Tailwind 기본 | `600` | 확인 필요 | `PatientCardGrid.tsx` save/complete button | action button | 버튼 로직은 기존 handler 유지 |
| Empty Text | `text-sm` | `14px` | Tailwind 기본 | `400` 추정 | 확인 필요 | `PatientCardGrid.tsx` empty state | empty state | 색상 `rgba(61,48,40,0.45)` |
| Textarea | `.textarea-glass`, `text-[12px]` | `12px` 또는 `13px` | `1.55` 또는 Tailwind 기본 | `400` 추정 | 확인 필요 | `index.css`, `PatientCardGrid.tsx` | 1차 범위 제외 | 메모 입력 제거 정책상 직접 적용 금지 |

### 12-3. 폰트 패밀리와 숫자 표시

| 항목 | 원본 값 | 출처 | 적용 후보 | 주의사항 |
| --- | --- | --- | --- | --- |
| 기본 한글 폰트 | `'Pretendard', 'Noto Sans KR', system-ui, sans-serif` | `index.css body` | 기존 FE global font-family 후보 | font 파일은 `_manus_reference`에 없음. 외부 font 로딩 없이 시스템/브라우저 fallback 가능 여부 확인 필요 |
| 숫자/시간 폰트 | `'JetBrains Mono', monospace` | `.font-mono-num` | clock, count, timestamp | font 파일 없음. `JetBrains Mono` 미설치 환경에서는 `monospace` fallback |
| 숫자 폭 | `font-variant-numeric: tabular-nums` | `.font-mono-num` | clock/count/timestamp | 숫자 흔들림 방지에 유용 |
| 숫자 자간 | `letter-spacing: 0.02em` | `.font-mono-num` | count/timestamp | `LiveClock`은 inline `0.03em`으로 override |

### 12-4. Surface/Glass/Border/Shadow 값 후보

| 역할 | 원본 값 | 출처 | 적용 후보 | 주의사항 |
| --- | --- | --- | --- | --- |
| Header Glass | `background: rgba(255,255,255,0.92)`, `backdropFilter: blur(16px)`, `borderBottom: 1px solid rgba(61,48,40,0.09)` | `Home.tsx` header | compact header | light UI 기준 |
| Summary Bar | `background: rgba(255,255,255,0.85)`, `borderBottom: 1px solid rgba(61,48,40,0.07)` | `Home.tsx` summary bar | summary badge container | header보다 낮은 opacity |
| Card Front Glass | `background: rgba(255,255,255,0.72)`, `backdropFilter: blur(16px) saturate(130%)`, `border: 1px solid {riskBorder}` | `PatientCardGrid.tsx` card front | request card | `HIGH`만 red border/glow 적용 |
| Card Back Glass | `background: rgba(255,255,255,0.88)`, `backdropFilter: blur(20px) saturate(140%)` | `PatientCardGrid.tsx` card back | 1차 제외 | 메모 입력 제거 정책상 구현 금지 |
| Dark Glass | `background: rgba(255,255,255,0.10)`, `blur(18px) saturate(120%)`, `border: rgba(255,255,255,0.22)` | `index.css` `.glass` | 참고 | 실제 Home은 light shell이므로 우선순위 낮음 |
| Dark Glass Strong | `background: rgba(12,20,17,0.44)`, `blur(24px) saturate(130%)`, `border: rgba(255,255,255,0.24)` | `index.css` `.glass-strong` | 참고 | dark atmospheric theme 전용 |
| Dark Glass Header | `background: rgba(8,14,12,0.72)`, `blur(20px) saturate(130%)`, `border-bottom: rgba(255,255,255,0.14)` | `index.css` `.glass-header` | 참고 | light header와 충돌하므로 혼용 금지 |
| High Risk Glow | `0 0 0 1.5px rgba(192,82,74,0.75)`, `0 0 18px rgba(192,82,74,0.22)`, `0 0 40px rgba(192,82,74,0.10)` | `index.css` `.glow-high` | emergency card emphasis | 기존 `priority === 'EMERGENCY'`에 매핑 후보 |
| Card Radius | `border-radius: 8px`, Tailwind `rounded-md`, `rounded-lg`, `rounded-full` | `index.css`, `Home.tsx`, `PatientCardGrid.tsx` | card/badge/button radius tokens | `--radius: 0.5rem`와 일치. 카드 기본 `8px` 후보 |
| Textarea Radius | `border-radius: 6px` | `index.css` `.textarea-glass` | 1차 제외 | 메모 입력 제거 정책상 직접 적용 금지 |
| Scrollbar | width/height `4px`, thumb `rgba(61,48,40,0.18)`, hover `rgba(61,48,40,0.32)`, radius `2px` | `index.css` scrollbar | optional global scrollbar | 전역 영향이 크므로 별도 검토 |

### 12-5. Spacing/Layout 값 후보

| 영역 | 원본 값 | 출처 | 적용 후보 | 주의사항 |
| --- | --- | --- | --- | --- |
| App Shell | `h-screen flex flex-col overflow-hidden`, background `#ffffff` | `Home.tsx` root | dashboard shell | 기존 FE root/layout 구조 보존 필요 |
| Header Height | `h-[52px]`, `px-6` | `Home.tsx` header inner | compact header | 기존 Header 기능 유지 |
| Header Gap | `gap-2.5`, user area `gap-4` | `Home.tsx` | header layout | 기존 logout/API status 영역과 병합 필요 |
| Summary Bar Padding | `px-6 py-2.5`, `gap-3` | `Home.tsx` summary bar | summary/count bar | 기존 summary cards와 교체 후보 |
| Filter Bar Padding | `px-6 py-2`, `gap-4`, inner `gap-1.5` | `Home.tsx` filter bar | room filter chips | risk/status filter는 1차 제외 가능 |
| Main Padding | `px-6 py-5` | `Home.tsx` main | request grid/list area | 기존 2-pane 유지 시 조정 필요 |
| Grid Columns | `repeat(auto-fill, minmax(200px, 1fr))` | `PatientCardGrid.tsx` grid | request card grid 후보 | 기존 요청 목록/상세 구조와 충돌 가능. 1차 적용 범위 확인 필요 |
| Grid Gap | `16px` | `PatientCardGrid.tsx` grid | card grid gap | token `--space-card-gap` 후보 |
| Card Aspect Ratio | `aspectRatio: '3 / 4'` | `PatientCardGrid.tsx` card scene | request card visual 후보 | 기존 정보량과 responsive 확인 필요 |
| Card Header Padding | `p-4 pb-0` | `PatientCardGrid.tsx` card header | card top section | card padding token 후보 |
| Card Body Padding | `px-4 pt-3`, `px-4 pt-1.5` | `PatientCardGrid.tsx` | card content | 요청 내용 강조 정책에 맞게 조정 |
| Card Footer Padding | `px-4 py-3` | `PatientCardGrid.tsx` footer | timestamp/action area | footer 고정 시 overlap 확인 |
| Badge Padding | `px-2 py-0.5`, `px-1.5 py-0.5` | `PatientCardGrid.tsx` | room/status/bed badge | badge size token 후보 |
| Summary Badge Padding | `px-4 py-2` | `Home.tsx` `SummaryBadge` | summary badge | active scale과 같이 사용 |
| Filter Chip Padding | `px-3 py-1` | `Home.tsx` `FilterChip` | room filter chip | count badge 포함 |
| Count Badge Size | `min-w-[16px] h-[16px] px-1` | `Home.tsx` count badge | filter count badge | 숫자 2자리 이상 대응 확인 |
| Icon Container | `w-7 h-7`, `w-5 h-5`, empty `w-16 h-16` | `Home.tsx`, `PatientCardGrid.tsx` | header icon/avatar/empty icon | `lucide-react` 미사용 시 CSS/inline SVG 대체 |

### 12-6. Motion/Interaction 값 후보

| 항목 | 원본 값 | 출처 | 적용 후보 | 주의사항 |
| --- | --- | --- | --- | --- |
| Card Flip | `transform 320ms cubic-bezier(0.23, 1, 0.32, 1)`, `rotateY(180deg)`, `perspective: 1000px` | `index.css`, `PatientCardGrid.tsx` | 1차 제외 또는 별도 승인 | flip은 `useState`와 back face UI가 필요해 단순 디자인 교체를 넘음 |
| Card Hover | `transform 180ms cubic-bezier(0.23, 1, 0.32, 1)`, `translateY(-3px)` | `index.css` `.patient-card:hover` | request card hover | 접근성/터치 환경 확인 |
| Card Enter | `cardEnter 280ms cubic-bezier(0.23, 1, 0.32, 1) both`, delay `${index * 40}ms` | `index.css`, `PatientCardGrid.tsx` | card list entrance | 데이터 polling마다 재실행되지 않도록 주의 |
| Filter Transition | `background 150ms ease-out`, `border-color 150ms ease-out`, `color 150ms ease-out` | `index.css` `.filter-chip` | room/status chip | safe visual-only |
| Summary Active Scale | `transform: active ? 'scale(0.97)' : 'scale(1)'` | `Home.tsx` `SummaryBadge` | active summary badge | 버튼 상태 피드백 후보 |
| Completed Opacity | `opacity: card.status === 'COMPLETED' ? 0.4 : 1`, `transition: opacity 0.3s ease` | `PatientCardGrid.tsx` | resolved card visual | 기존 FE `RESOLVED`와 매핑 필요 |
| Reduced Motion | `@media (prefers-reduced-motion: reduce)` disables card transition/animation | `index.css` | global motion policy | 구현 시 반드시 보존 권장 |

### 12-7. 컴포넌트별 스타일 추출표

| Manus 컴포넌트/영역 | 핵심 스타일 값 | 기존 FE 적용 후보 | 직접 복사 여부 | 비고 |
| --- | --- | --- | --- | --- |
| `Home` root shell | `h-screen`, `flex-col`, `overflow-hidden`, `background: #ffffff` | dashboard shell | 참고 | body style side effect는 복사 금지 |
| `Home` header | `h-[52px]`, `px-6`, `rgba(255,255,255,0.92)`, `blur(16px)`, `borderBottom rgba(61,48,40,0.09)` | `Header.tsx` visual | 참고 | 기존 clock/logout/API status 유지 |
| `LiveClock` | `font-mono-num`, `text-base`, `font-semibold`, `letterSpacing 0.03em`, date `text-[10px]` | existing header clock | 참고 | 기존 interval logic 유지 |
| `SummaryBadge` | `px-4 py-2`, `rounded-lg`, count `text-lg font-bold`, label `text-[11px]`, urgent `#c0524a` | summary/status count chips | 참고 | local filter state 복사 금지 |
| `FilterChip` | `px-3 py-1`, `rounded-full`, `text-xs font-semibold`, active/inactive rgba tokens | room filter chips | 참고 | 1차 room filter는 FE 상수 `301~308` 기준 |
| `PatientCardGrid` grid | `repeat(auto-fill, minmax(200px, 1fr))`, `gap: 16px` | request card grid 후보 | 참고 | 기존 2-pane 유지 여부에 따라 조정 |
| `PatientCardItem` front | `aspectRatio 3/4`, `cardBg rgba(255,255,255,0.72)`, `blur(16px) saturate(130%)`, `border 1px riskBorder` | request card | 참고 | mock type/flip/onSaveMemo 복사 금지 |
| Card patient/title | `text-[22px] font-bold leading-tight`, `letterSpacing -0.02em` | patient/name title | 참고 | API에 표시할 환자명 필드가 있을 때만 사용 |
| Card request content | `text-[13px] leading-relaxed`, `fontWeight 700`, `letterSpacing -0.01em`, `#000000` | 요청 내용 강조 | 참고 | 사용자 결정상 핵심 적용 후보 |
| Card footer | `absolute bottom-0`, `px-4 py-3`, `background cardBg`, `blur(16px)`, timestamp `text-[11px] font-mono-num` | elapsed/status area | 참고 | footer 고정 시 본문 padding 필요 |
| Card back/memo | `cardBackBg rgba(255,255,255,0.88)`, `blur(20px)`, textarea/button | 1차 제외 | 버림/참고 | 메모 입력 제거 결정으로 직접 구현 금지 |
| Empty state | circle `w-16 h-16`, bg `rgba(61,48,40,0.07)`, border `rgba(61,48,40,0.14)`, text `text-sm` | EmptyState primitive | 참고 | icon은 dependency 없이 대체 필요 |

### 12-8. 적용 기준 메모

- 1차 요청 목록 탭 적용 기준은 `Home.tsx`/`PatientCardGrid.tsx`의 light warm glass palette로 본다.
- `index.css` 상단의 dark atmospheric token은 현재 실제 `Home.tsx` 화면 값과 다르므로, 이번 단계에서는 참고만 한다.
- `#3d3028` 계열 warm brown, `#ffffff` 배경, `rgba(255,255,255,0.72~0.92)` glass surface, `blur(16px)` 계열이 1차 기준이다.
- 긴급/emergency 계열은 `#c0524a`, `rgba(192,82,74,0.75)`, `.glow-high`를 기존 FE `EMERGENCY` priority에 매핑하는 후보로 둔다.
- 폰트 크기는 직접 하드코딩하지 말고 `FE_DESIGN_MIGRATION_PLAN.md`의 `Text`, `Heading`, `StatusBadge`, `PriorityBadge`, `GlassCard` primitive token으로 흡수한다.
- `lucide-react` 아이콘은 원본 레퍼런스의 visual cue로만 기록한다. 현재 결정상 외부 dependency 추가 없이 텍스트, CSS shape, inline SVG 또는 기존 표시로 대체한다.
- 카드 뒷면, 메모 textarea, 저장/완료 demo action은 현재 1차 구현 범위에서 제외한다.
