# ARMI Dev 인프라 리팩토링 후보

## 1. 문서 목적

이 문서는 ARMI dev 인프라에서 개선이 필요한 후보를 모아 관리한다.

주요 목적은 다음과 같다.
- 개선 후보와 리팩토링 TODO를 한 곳에 모은다.
- 완료된 항목과 진행 중인 항목의 상태를 추적한다.

---

## 2. 최근 완료된 개선 사항

| 우선순위 | 대상 | 상태 | 설명 |
|---:|---|---|---|
| P1 | `.env`, `.env.dev`, `.env.example` 역할 정리 | **완료** | 배포 기준을 `.env.dev`로 단일화하고 `.env.example`과 키를 일치시킴. |
| P2 | deploy script 변경 감지 분리 | **완료** | `patient_app` 및 문서 수정 시 불필요한 빌드 및 재기동 단계를 완전히 분리 및 생략. |
| P2 | CI/CD 변경 감지 정교화 | **완료** | Backend 변경 시에만 Backend test/build CI가 수행되도록 조건 축소 반영 완료. |
| P3 | 문서 분리 및 역할 정리 | **완료** | `README`, `DEPLOY`, `RUNBOOK`, `REFACTORING` 간의 역할과 모순점 해결. |

---

## 3. 리팩토링 진행/대기 후보

### P0. Nginx 외부 노출 범위 정리
- **문제**: `/internal/`, `/actuator/`, `/swagger-ui/`, `/v3/` 등의 내부용 경로가 외부에 노출될 가능성이 있음.
- **할 일**: 노출 정책 결정 후 `default.conf` 수정 및 확인.

### P0. Backend gRPC 9090 외부 포트 노출 검토
- **문제**: Backend `9090` 포트가 외부에 직접 노출되어 있으며 Nginx gRPC proxy와 중복.
- **할 일**: HW/Control PC 팀 통신 방식을 파악하여 `9090:9090` 포트 맵핑의 제거 또는 유지 여부 결정.

### P1. React env 변수명 정합성 정리
- **문제**: `.env.production`의 `VITE_API_BASE_URL`과 React 코드의 `VITE_ARMI_API_BASE_URL`이 불일치.
- **할 일**: 변수명을 통일하고 반영.

### P1. Agent 실행 구조 확인
- **문제**: Agent 실행이 동일 Compose 내에 묶여있는지, 분리된 서버인지에 대한 구조 정립.
- **할 일**: `AGENT_BASE_URL` 연결 정책과 장애 시 Fallback 등 문서화.

### P2. Frontend 전용 CI build/test 추가
- **문제**: 현재 Frontend는 배포 스크립트에서만 build 됨. 사전에 CI 단계에서 검증되지 않음.
- **할 일**: GitLab CI에 Node.js 환경의 lint/test/build job 구성 추가.

### P2. Infra Validate Job 추가
- **문제**: Nginx config나 Docker Compose 문법을 사전에 확인하는 CI Job이 없음.
- **할 일**: Compose config check나 Nginx config test 자동화 검토.

### P2. Flutter 앱 CI 추가
- **문제**: `patient_app` (Flutter) 빌드 및 검증 자동화 부재.
- **할 일**: Flutter test / build 자동화 여부 논의.

---

## 4. 관련 문서

| 문서 | 설명 |
|---|---|
| `Infra/README.md` | 전체 인프라 구조 |
| `Infra/DEPLOY.md` | dev 배포 절차 |
| `Infra/RUNBOOK.md` | 운영 점검 명령어 |
