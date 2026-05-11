# ARMI Dev 인프라 리팩토링 후보

## 1. 문서 목적

이 문서는 ARMI dev 인프라에서 개선이 필요한 후보를 모아 관리한다.

주요 목적은 다음과 같다.

- 현재 인프라 구조에서 개선 후보를 한 곳에 모은다.
- `README.md`, `DEPLOY.md`, `RUNBOOK.md`에 TODO가 흩어지는 것을 방지한다.
- 리팩토링 작업의 우선순위와 판단 기준을 정리한다.
- 실제 수정 전 확인해야 할 내용을 명확히 한다.

전체 인프라 구조는 `Infra/README.md`를 기준으로 한다.  
배포 절차는 `Infra/DEPLOY.md`를 기준으로 한다.  
운영 점검 명령어는 `Infra/RUNBOOK.md`를 기준으로 한다.

---

## 2. 현재 판단 요약

현재 dev 인프라는 큰 틀에서 정상 동작 중이다.

확인된 구조는 다음과 같다.

| 항목 | 현재 상태 |
|---|---|
| 외부 진입점 | Nginx |
| HTTPS 도메인 | `k14a208.p.ssafy.io` |
| React 웹 | `dist`를 Nginx가 정적 서빙 |
| Backend | Docker Compose `backend` service |
| DB | PostgreSQL container |
| Redis | Redis container |
| WebSocket | `/ws` → `backend:8080` |
| REST API | `/api/` → `backend:8080` |
| gRPC bridge | `/parametric_arm.control.v1.ControlBridgeService` → `backend:9090` |
| 배포 | `Infra/scripts/deploy-dev.sh` |
| env 기준 | `Infra/.env.dev` |

이번 리팩토링은 새로운 인프라 기능 추가보다 **노출 범위 정리, 설정 정합성 개선, 문서화, 운영 안정성 개선**에 초점을 둔다.

---

## 3. 리팩토링 우선순위

| 우선순위 | 대상 | 이유 |
|---:|---|---|
| P0 | Nginx 외부 노출 범위 정리 | 내부 API, actuator, Swagger 노출 정책 필요 |
| P0 | Backend gRPC 9090 외부 포트 노출 검토 | Nginx gRPC proxy와 직접 port 노출이 중복될 수 있음 |
| P1 | React env 변수명 정합성 정리 | `.env.production`과 코드에서 읽는 변수명이 다름 |
| P1 | `.env`, `.env.dev`, `.env.example` 역할 정리 | env 파일 혼동 방지 |
| P1 | Agent 실행 구조 확인 | Compose 실행 목록에 Agent container가 보이지 않음 |
| P2 | Compose 백업 파일 정리 | `.bak` 파일 관리 방식 정리 필요 |
| P2 | CORS 설정 정리 | dev 배포 도메인과 local origin 정책 확인 필요 |
| P2 | 배포 스크립트 후반부 검증 | health check, 실패 처리, frontend-only 배포 확인 |
| P3 | 문서 분리 및 링크 정리 | 유지보수성 개선 |

---

## 4. P0. Nginx 외부 노출 범위 정리

### 4.1 현재 상태

현재 Nginx는 다음 경로를 외부에서 접근 가능하게 proxy한다.

| 경로 | 내부 대상 | 용도 |
|---|---|---|
| `/api/` | `backend:8080` | 외부 REST API |
| `/ws` | `backend:8080` | WebSocket |
| `/internal/` | `backend:8080` | Spring internal API |
| `/swagger-ui/` | `backend:8080` | Swagger UI |
| `/v3/` | `backend:8080` | OpenAPI docs |
| `/actuator/` | `backend:8080` | Spring Actuator |
| `/parametric_arm.control.v1.ControlBridgeService` | `backend:9090` | gRPC bridge |

### 4.2 문제

`/api/`, `/ws`는 외부 클라이언트가 접근해야 하는 경로다.

반면 아래 경로는 외부 노출 정책을 별도로 정해야 한다.

| 경로 | 검토 이유 |
|---|---|
| `/internal/` | Agent/Spring 내부 API 성격 |
| `/actuator/` | health 외 endpoint 노출 가능성 |
| `/swagger-ui/` | API 명세 외부 노출 |
| `/v3/` | OpenAPI docs 외부 노출 |
| gRPC bridge | 외부에서 직접 접근이 필요한지 불명확 |

### 4.3 권장 방향

| 경로 | 권장 |
|---|---|
| `/api/` | 유지 |
| `/ws` | 유지 |
| `/internal/` | 외부 차단 또는 내부망 제한 |
| `/actuator/` | `/actuator/health`만 허용 |
| `/swagger-ui/` | dev 서버에서만 유지하거나 인증 적용 |
| `/v3/` | dev 서버에서만 유지하거나 인증 적용 |
| gRPC bridge | 실제 사용 경로 확인 후 유지/차단 결정 |

### 4.4 완료 기준

- [ ] 외부 노출이 필요한 경로와 내부 전용 경로를 구분했다.
- [ ] `/internal/` 외부 노출 필요 여부를 결정했다.
- [ ] `/actuator/`는 health만 필요한지 확인했다.
- [ ] Swagger/OpenAPI 외부 노출 정책을 결정했다.
- [ ] gRPC bridge 외부 접근 필요 여부를 HW/Control PC 팀과 확인했다.
- [ ] 변경 후 Nginx reload 및 API/WebSocket 동작을 확인했다.

---

## 5. P0. Backend gRPC 9090 외부 포트 노출 검토

### 5.1 현재 상태

현재 Backend 컨테이너는 `9090` 포트를 외부에 직접 노출한다.

```text
0.0.0.0:9090->9090/tcp
```

동시에 Nginx도 gRPC bridge를 제공한다.

| 경로 | 내부 대상 |
|---|---|
| `/parametric_arm.control.v1.ControlBridgeService` | `grpc://backend:9090` |

### 5.2 문제

Backend gRPC port가 직접 외부 노출되고, Nginx gRPC proxy도 동시에 존재한다.

이 경우 접근 경로가 두 개가 된다.

```text
외부 → EC2:9090 → backend:9090
외부 → Nginx:443 → backend:9090
```

### 5.3 확인할 것

| 확인 항목 | 이유 |
|---|---|
| HW/Control PC 팀이 어떤 주소로 접속하는지 | 직접 9090인지, Nginx 443 gRPC인지 확인 |
| EC2 보안그룹에서 9090이 열려 있는지 | 실제 외부 접근 가능 여부 확인 |
| UFW에서 9090이 열려 있는지 | 서버 레벨 방화벽 확인 |
| gRPC client가 TLS를 사용하는지 | Nginx 경유 여부 판단 |
| Nginx gRPC proxy가 실제 동작하는지 | 유지 가능성 판단 |

### 5.4 권장 방향

| 상황 | 권장 |
|---|---|
| 외부에서 gRPC 직접 접속이 필요 없음 | `9090` 외부 port mapping 제거 |
| Nginx gRPC proxy만 사용 | `443` 경유로 통일 |
| HW 팀이 직접 9090 테스트 중 | 당장은 유지하고 문서화 |
| 내부 Docker network에서만 필요 | `expose` 또는 내부 통신으로 제한 |

### 5.5 완료 기준

- [ ] 9090 직접 외부 노출 필요 여부를 확인했다.
- [ ] Nginx gRPC proxy 사용 여부를 확인했다.
- [ ] HW/Control PC 팀 접속 경로를 문서화했다.
- [ ] 불필요한 노출이면 Compose에서 `9090:9090` 제거를 검토했다.
- [ ] 변경 후 gRPC 테스트를 수행했다.

---

## 6. P1. React env 변수명 정합성 정리

### 6.1 현재 상태

현재 production env는 다음 변수를 사용한다.

| 파일 | 변수 |
|---|---|
| `fromtend/medical-dashboard-web/.env.production` | `VITE_API_BASE_URL` |
| `fromtend/medical-dashboard-web/.env.production` | `VITE_WS_URL` |

현재 확인된 API client는 다음 변수를 읽는다.

| 파일 | 변수 |
|---|---|
| `src/api/client.ts` | `VITE_ARMI_API_BASE_URL` |

### 6.2 문제

`.env.production`과 코드에서 읽는 환경 변수명이 다르다.

현재는 코드에 기본값이 있어 운영 URL이 적용될 수 있지만, 환경 변수 설정이 의도대로 동작하지 않을 수 있다.

### 6.3 선택지

| 선택지 | 설명 |
|---|---|
| env를 코드에 맞춤 | `.env.production`을 `VITE_ARMI_API_BASE_URL`로 변경 |
| 코드를 env에 맞춤 | 코드에서 `VITE_API_BASE_URL`을 읽도록 변경 |

### 6.4 권장 방향

현재 `.env.production`이 이미 아래처럼 작성되어 있으므로, 코드가 이 변수명을 읽도록 맞추는 방향이 직관적이다.

| 변수 | 값 |
|---|---|
| `VITE_API_BASE_URL` | `https://k14a208.p.ssafy.io` |
| `VITE_WS_URL` | `wss://k14a208.p.ssafy.io/ws` |

### 6.5 완료 기준

- [ ] React API base URL 변수명이 통일되었다.
- [ ] React WebSocket URL 변수명이 통일되었다.
- [ ] `npm run build`가 성공한다.
- [ ] 배포 후 웹에서 API 요청이 정상 동작한다.
- [ ] 배포 후 웹에서 WebSocket 연결이 정상 동작한다.

---

## 7. P1. `.env`, `.env.dev`, `.env.example` 역할 정리

### 7.1 현재 상태

`Infra` 디렉터리에 env 파일이 3개 있다.

| 파일 | 현재 의미 |
|---|---|
| `.env` | 용도 확인 필요 |
| `.env.dev` | EC2 dev 배포용 실제 env |
| `.env.example` | 예시 env |

### 7.2 문제

`.env`와 `.env.dev`가 함께 있으면 어떤 파일이 실제 기준인지 혼동될 수 있다.

현재 배포 스크립트는 `.env.dev`를 기준으로 한다.

```text
ENV_FILE=".env.dev"
```

### 7.3 권장 방향

| 파일 | 권장 역할 |
|---|---|
| `.env.dev` | EC2 dev 실제 환경 변수 |
| `.env.example` | 공유 가능한 key 목록 |
| `.env` | 제거하거나 local 전용으로 명확히 정의 |

### 7.4 완료 기준

- [ ] `.env`의 실제 사용 여부를 확인했다.
- [ ] 배포 기준 env 파일이 `.env.dev`임을 문서화했다.
- [ ] `.env.example`이 `.env.dev`의 key 목록을 따라간다.
- [ ] `.env.example`에 실제 secret이 없다.
- [ ] 사용하지 않는 `.env`는 제거 또는 역할 명시를 결정했다.

---

## 8. P1. Agent 실행 구조 확인

### 8.1 현재 상태

현재 `docker compose ps` 출력 기준으로 별도 Agent 컨테이너가 보이지 않는다.

확인된 실행 컨테이너는 다음과 같다.

| 컨테이너 |
|---|
| `nginx` |
| `armi-backend` |
| `armi-postgres` |
| `armi-redis` |

하지만 Backend 설정에는 Agent 연결 설정이 존재한다.

| 설정 | 설명 |
|---|---|
| `AGENT_BASE_URL` | Spring이 Agent를 호출할 URL |
| `AGENT_OUTBOUND_TOKEN` | Spring → Agent token |
| `AGENT_INBOUND_TOKEN` | Agent → Spring token |

### 8.2 확인할 것

| 확인 항목 | 이유 |
|---|---|
| Agent가 별도 서버에서 실행되는지 | Compose에 없을 수 있음 |
| Agent가 EC2에서 별도 프로세스로 실행되는지 | systemd/process 확인 필요 |
| `.env.dev`의 `AGENT_BASE_URL` 값 | 실제 연결 대상 확인 |
| Agent health endpoint 존재 여부 | 배포 검증 포함 가능성 |
| Backend가 Agent 연결 실패 시 어떻게 동작하는지 | 장애 대응 기준 필요 |

### 8.3 권장 방향

| 상황 | 권장 |
|---|---|
| Agent가 같은 EC2에서 Docker로 떠야 함 | Compose service 추가 검토 |
| Agent가 별도 서버에 있음 | `.env.dev`와 문서에 외부 의존성으로 명시 |
| Agent가 현재 MVP에서 비활성 | dev profile에서 fake/mock 정책 명시 |
| Agent health가 있음 | 배포 health check에 포함 검토 |

### 8.4 완료 기준

- [ ] Agent 실행 위치를 확인했다.
- [ ] `AGENT_BASE_URL` 기준 연결 방식을 문서화했다.
- [ ] Agent 장애 시 Backend 동작을 확인했다.
- [ ] 필요한 경우 Agent health check를 배포/운영 문서에 추가했다.

---

## 9. P2. Compose 백업 파일 정리

### 9.1 현재 상태

`Infra`에 Compose 백업 파일이 존재한다.

| 파일 |
|---|
| `docker-compose.yml.bak` |
| `docker-compose.yml.before-db-redis.bak` |

### 9.2 문제

백업 파일이 repository에 남아 있으면 실제 기준 파일이 무엇인지 헷갈릴 수 있다.

Git으로 변경 이력이 관리되므로 `.bak` 파일은 장기적으로 불필요할 가능성이 높다.

### 9.3 권장 방향

| 선택지 | 설명 |
|---|---|
| 제거 | Git history로 대체 |
| 보관 | 명확한 사유가 있을 때만 유지 |
| `.gitignore` 추가 | 향후 `.bak` 파일 재발 방지 |

### 9.4 완료 기준

- [ ] 백업 파일의 필요 여부를 확인했다.
- [ ] 불필요하면 삭제했다.
- [ ] 필요한 내용은 문서 또는 Git commit history로 대체했다.
- [ ] 필요 시 `*.bak`을 `.gitignore`에 추가했다.

---

## 10. P2. CORS 설정 정리

### 10.1 현재 상태

`application-dev.yml`의 CORS allowed origins는 localhost 개발 서버를 포함한다.

| Origin | 용도 |
|---|---|
| `http://localhost:5173` | React local dev |
| `http://localhost:5174` | React local dev 대체 포트 |

### 10.2 확인할 것

| 확인 항목 | 이유 |
|---|---|
| 배포된 React가 same-origin `/api` 호출을 하는지 | CORS 필요 여부 판단 |
| React가 absolute URL로 API 호출하는지 | CORS 정책 영향 |
| Flutter 앱 요청에 CORS가 필요한지 | 일반적으로 앱은 브라우저 CORS와 다름 |
| Swagger에서 직접 API 호출하는지 | 브라우저 origin 영향 가능 |

### 10.3 권장 방향

| 상황 | 권장 |
|---|---|
| 배포 React가 same-origin 호출 | dev 도메인 CORS 추가 불필요 가능 |
| 배포 React가 absolute URL 호출 | `https://k14a208.p.ssafy.io` 허용 검토 |
| 로컬 FE가 EC2 Backend 호출 | localhost origin 유지 필요 |
| Swagger UI 외부 사용 | Swagger origin 정책 확인 필요 |

### 10.4 완료 기준

- [ ] React API 호출 방식이 확인되었다.
- [ ] dev CORS allowed origins가 실제 사용 방식과 일치한다.
- [ ] 불필요한 origin은 제거하거나 유지 사유를 문서화했다.
- [ ] FE 연동 테스트가 통과했다.

---

## 11. P2. 배포 스크립트 후반부 검증

### 11.1 현재 상태

`deploy-dev.sh`는 다음 기능을 포함한다.

| 기능 | 포함 여부 |
|---|---|
| working tree 변경 확인 | 포함 |
| branch sync | 포함 |
| 변경 파일 기준 FE/BE build 판단 | 포함 |
| React build | 포함 |
| Backend Docker build | 포함 |
| Compose restart | 포함 |
| Nginx reload | 포함 |
| Docker health check | 포함 |
| 외부 actuator health check | 포함 |

### 11.2 확인할 것

| 확인 항목 | 이유 |
|---|---|
| health check 실패 시 최종 exit 처리 | 실패 배포 방지 |
| 성공 시 최종 메시지 | 운영 확인 편의 |
| frontend-only 변경 시 health check 대상 | Backend 변경 없어도 health check가 필요한지 |
| Nginx reload 실패 시 처리 | frontend 반영 실패 감지 |
| Agent/DB/Redis health 포함 여부 | 통합 배포 검증 수준 결정 |

### 11.3 권장 방향

| 항목 | 권장 |
|---|---|
| Backend health | 유지 |
| 외부 actuator health | 유지 |
| Nginx reload | 유지 |
| frontend-only 배포 | React build + Nginx reload 중심 |
| 실패 로그 | tail 기반 유지 |
| Agent health | Agent 구조 확인 후 추가 여부 결정 |

### 11.4 완료 기준

- [ ] 배포 성공/실패 메시지가 명확하다.
- [ ] frontend-only 변경 시 정상 반영된다.
- [ ] backend 변경 시 health check가 정상 수행된다.
- [ ] 실패 시 확인 가능한 로그가 출력된다.
- [ ] 배포 문서와 실제 스크립트 흐름이 일치한다.

---

## 12. P3. 문서 분리 및 링크 정리

### 12.1 현재 문서 구조

권장 문서 구조는 다음과 같다.

| 문서 | 역할 |
|---|---|
| `Infra/README.md` | 전체 인프라 구조 |
| `Infra/DEPLOY.md` | 배포 절차 |
| `Infra/RUNBOOK.md` | 운영 점검 명령어 |
| `Infra/REFACTORING.md` | 개선 후보 및 리팩토링 TODO |

### 12.2 유지보수 원칙

| 원칙 | 설명 |
|---|---|
| 구조 설명은 README | 현재 구조와 역할 중심 |
| 실행 명령은 RUNBOOK | 점검/장애 확인 명령 중심 |
| 배포 절차는 DEPLOY | 배포 스크립트 흐름 중심 |
| 개선 후보는 REFACTORING | TODO를 한 곳에 모음 |
| 설정 원본은 실제 파일 | README에 설정 전체 복사 금지 |

### 12.3 완료 기준

- [ ] `README.md`에 전체 구조가 정리되어 있다.
- [ ] `DEPLOY.md`에 배포 절차가 정리되어 있다.
- [ ] `RUNBOOK.md`에 운영 명령어가 정리되어 있다.
- [ ] `REFACTORING.md`에 개선 후보가 정리되어 있다.
- [ ] 각 문서가 서로 링크되어 있다.

---

## 13. 작업 분리 추천

이번 리팩토링은 아래 commit 또는 Jira 단위로 나눌 수 있다.

| 순서 | 작업 | 타입 |
|---:|---|---|
| 1 | 인프라 문서 구조 분리 | Docs |
| 2 | Nginx 외부 노출 범위 정리 | Refactor/Fix |
| 3 | gRPC 9090 외부 노출 검토 및 정리 | Refactor |
| 4 | React env 변수명 정합성 수정 | Fix |
| 5 | env 파일 역할 정리 | Chore |
| 6 | Compose 백업 파일 정리 | Chore |
| 7 | 배포 스크립트 검증 보강 | CI/Build |
| 8 | Agent 실행 구조 문서화 | Docs/Chore |

---

## 14. 완료 기준

이번 인프라 리팩토링의 전체 완료 기준은 다음과 같다.

- [ ] 현재 dev 인프라 구조가 문서화되었다.
- [ ] 배포 절차가 문서화되었다.
- [ ] 운영 점검 명령어가 문서화되었다.
- [ ] 리팩토링 후보가 별도 문서로 분리되었다.
- [ ] Nginx 외부 노출 경로 정책이 정리되었다.
- [ ] Backend gRPC 외부 포트 노출 필요 여부가 확인되었다.
- [ ] React env 변수명이 정합화되었다.
- [ ] env 파일 역할이 정리되었다.
- [ ] 불필요한 백업 파일 관리 방식이 결정되었다.
- [ ] 배포 후 health check가 정상 동작한다.
- [ ] React 웹, Backend health, WebSocket 기본 연결이 정상 확인된다.

---

## 15. 관련 문서

| 문서 | 설명 |
|---|---|
| `Infra/README.md` | 전체 인프라 구조 |
| `Infra/DEPLOY.md` | dev 배포 절차 |
| `Infra/RUNBOOK.md` | 운영 점검 명령어 |
| `Infra/docker-compose.yml` | dev Docker Compose 설정 |
| `Infra/nginx/conf.d/default.conf` | Nginx 라우팅 설정 |
| `Infra/scripts/deploy-dev.sh` | dev 배포 스크립트 |