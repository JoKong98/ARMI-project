# ARMI Dev 인프라 구조

## 1. 문서 목적

이 문서는 ARMI 프로젝트의 dev 서버 인프라 구조를 설명한다.

주요 목적은 다음과 같다.

- EC2 dev 서버에서 실행 중인 서비스 구조를 정리한다.
- Nginx, Spring Backend, PostgreSQL, Redis, React 웹의 연결 관계를 설명한다.
- 현재 dev 배포 구조의 기준선을 문서화한다.
- 신규 팀원이 dev 서버 구조를 빠르게 이해할 수 있도록 한다.

배포 절차, 운영 명령어, 리팩토링 후보는 별도 문서에서 관리한다.

| 문서 | 역할 |
|---|---|
| `Infra/README.md` | 전체 인프라 구조 설명 |
| `Infra/DEPLOY.md` | 배포 절차 |
| `Infra/RUNBOOK.md` | 운영 점검 명령어 |
| `Infra/REFACTORING.md` | 개선 후보 및 리팩토링 TODO |

---

## 2. dev 서버 기준 경로

EC2 dev 서버의 애플리케이션 기준 경로는 다음과 같다.

| 항목 | 경로 |
|---|---|
| 애플리케이션 루트 | `~/armi-dev/app` |
| 인프라 설정 | `~/armi-dev/app/Infra` |
| 백엔드 | `~/armi-dev/app/Backend` |
| React 웹 | `~/armi-dev/app/fromtend/medical-dashboard-web` |
| Flutter 앱 | `~/armi-dev/app/fromtend/patient_app` |
| 로봇팔 제어 코드 | `~/armi-dev/app/src/parametric_arm_control` |

---

## 3. 전체 인프라 요약

현재 dev 서버는 EC2 위에서 Docker Compose 기반으로 운영된다.

현재 확인된 주요 컨테이너는 다음과 같다.

| 컨테이너 | Compose 서비스 | 역할 |
|---|---|---|
| `nginx` | `nginx` | HTTPS 진입점, Backend 및 Frontend reverse proxy |
| `frontend-web` | `frontend-web` | React 정적 파일 서빙 (Nginx 기반 전용 컨테이너) |
| `armi-backend` | `backend` | Spring Boot API 서버 |
| `armi-postgres` | `postgres` | PostgreSQL 데이터베이스 |
| `armi-redis` | `redis` | Redis runtime/cache 저장소 |
| `armi-pgadmin` | `pgadmin` | PostgreSQL dev DB 관리 UI |
| `armi-redisinsight` | `redisinsight` | Redis dev 데이터 관리 UI |

전체 요청 흐름은 다음과 같다.

```text
[Client]
  ├─ React Web
  └─ Flutter Patient App

        ↓ HTTPS / WSS

[Nginx (Gateway)]
  ├─ React Web Proxy (to frontend-web)
  ├─ REST API proxy (to backend)
  ├─ WebSocket proxy (to backend)
  ├─ Swagger/OpenAPI proxy (to backend)
  ├─ Actuator proxy (to backend)
  ├─ Internal API proxy (to backend)
  └─ gRPC bridge proxy (to backend)

        ↓ Docker internal network

[Frontend-web]
  └─ React 정적 파일 서빙 (Port 80)

[Spring Backend]
  ├─ PostgreSQL
  ├─ Redis
  ├─ AI Agent API
  └─ Control PC / gRPC
```

핵심 원칙은 다음과 같다.

- 외부 HTTP/HTTPS 진입점은 Nginx(Gateway)다.
- Spring Backend는 API, 인증, 상태 관리, WebSocket, DB/Redis 접근을 담당한다.
- PostgreSQL과 Redis는 외부에 직접 노출하지 않는 구조다.
- React 웹은 전용 Docker 이미지(`frontend-web`)로 빌드되어 실행되며, Gateway Nginx가 이를 프록시한다.
- Flutter 앱은 EC2에서 서빙하지 않고, 앱이 직접 dev 서버의 HTTPS/WSS 주소로 접근한다.

---

## 4. 주요 디렉터리 구조

```text
S14P31A208
├─ Backend
│  ├─ Dockerfile
│  └─ src/main/resources
│     └─ application*.yml
│
├─ Infra
│  ├─ .env.dev
│  ├─ .env.example
│  ├─ docker-compose.yml
│  ├─ docker-compose.local.yml
│  ├─ certbot
│  ├─ nginx
│  │  └─ conf.d
│  ├─ postgres
│  ├─ redis
│  └─ scripts
│     └─ deploy-dev.sh
│
├─ fromtend
│  ├─ medical-dashboard-web
│  │  ├─ package.json
│  │  ├─ dist
│  │  └─ src
│  └─ patient_app
│     └─ lib
│
└─ src
```

---

## 5. Docker Compose 서비스 구성

현재 dev 서버의 Docker Compose 주요 서비스는 다음과 같다.

| 서비스 | 컨테이너명 | 역할 | 이미지/빌드 |
|---|---|---|---|
| `nginx` | `nginx` | HTTPS, reverse proxy, React 정적 파일 서빙 | `nginx:1.27-alpine` |
| `backend` | `armi-backend` | Spring Boot API 서버 | `infra-backend` |
| `postgres` | `armi-postgres` | PostgreSQL DB | `postgres:16-alpine` |
| `redis` | `armi-redis` | Redis runtime/cache 저장소 | `redis:7-alpine` |
| `pgadmin` | `armi-pgadmin` | PostgreSQL dev DB 관리 UI | `dpage/pgadmin4:latest` |
| `redisinsight` | `armi-redisinsight` | Redis dev 데이터 관리 UI | `redis/redisinsight:latest` |

---

## 6. Nginx 역할

Nginx는 다음 역할을 담당한다.

| 역할 | 설명 |
|---|---|
| HTTP redirect | 80 포트 요청을 HTTPS로 redirect |
| Certbot challenge | Let's Encrypt 인증서 발급/갱신 challenge 처리 |
| HTTPS termination | TLS 인증서 처리 |
| React 정적 파일 서빙 | React build 결과물인 `dist`를 정적 파일로 제공 |
| API/WS proxy | REST API, WebSocket 요청을 Spring Backend로 전달 |

실제 설정 원본은 `Infra/nginx/conf.d/default.conf`를 기준으로 한다.

---

## 7. React 웹 배포 구조

React 웹은 전용 Docker 이미지(`frontend-web`)로 빌드되어 실행된다.

현재 구조는 다음과 같다.

```text
fromtend/medical-dashboard-web
  ↓ (Docker build)
  ↓ npm ci && npm run build (in Build Stage)
  ↓ dist copy to nginx (in Production Stage)

Gateway Nginx Proxy
  ↓
frontend-web Container (Port 80)
```

---

## 8. Flutter 환자 앱 연결 구조

Flutter 환자 앱은 EC2에서 정적 서빙하지 않는다.
앱은 빌드된 클라이언트로 동작하며, dev 서버의 API와 WebSocket에 직접 접근한다.

---

## 9. Backend 설정 구조

Backend HTTP API 포트는 `8080`, gRPC 포트는 dev 기준 `9090`이다.
DB와 Redis는 Compose 내부 service name(`postgres`, `redis`)을 기준으로 연결된다.
실제 설정 원본은 `Backend/src/main/resources/application-dev.yml`을 참고한다.

---

## 10. 환경 변수 파일 구조

Infra 환경 변수 파일은 다음 2개를 기준으로 관리한다.

| 파일 | 역할 | Git 관리 |
|---|---|---|
| `Infra/.env.dev` | EC2 dev 배포용 실제 환경 변수 | 커밋 금지 |
| `Infra/.env.example` | 공유 가능한 예시 key 목록 | 커밋 가능 |

기준은 다음과 같다.

- dev 배포 시 모든 설정은 `Infra/.env.dev`를 사용한다.
- `.env.dev`의 실제 값(secret 등)은 문서나 저장소에 절대 공유하지 않으며, key와 역할만 설명한다.

---

## 11. 배포 구조 요약

현재 배포의 변경 감지 정책은 `deploy-dev.sh`에 의해 제어된다. 배포 대상 파일이 하나도 없을 때만 프로세스를 스킵하며, 대상이 하나라도 있으면 관련된 서비스를 갱신한다.

| 변경 경로 | 배포 동작 |
|---|---|
| `Backend/` | Backend build + up |
| `fromtend/medical-dashboard-web/` | Frontend Docker build + restart |
| `Infra/nginx/` | `nginx -t` 검증 후 restart |
| `Infra/docker-compose.yml`, `scripts/` | 전체 컨테이너 풀 빌드 및 재시작 |
| `ai-agent/` | EC2 compose 배포 대상 아님 (외부 서버 운영) |
| `fromtend/patient_app/` | 배포 작업 없음 |
| `.gitlab-ci.yml`, 문서 변경 | 배포 작업 없음 |

> **주의:** Nginx 설정 변경이나 Frontend 배포 시에도 백엔드 라우팅 침범을 방지하기 위해 배포 직후 `/actuator/health` 라우팅 검증(Smoke check)을 수행한다. 

배포에 대한 상세 절차와 정책은 `Infra/DEPLOY.md`에서 관리한다.

---

## 12. dev 관리 UI 구조

dev 서버는 PostgreSQL과 Redis를 브라우저에서 조회/수정/삭제할 수 있도록 관리 UI를 제공한다.

| 도구 | 외부 접근 경로 | 내부 연결 대상 | 권한 정책 |
|---|---|---|---|
| pgAdmin | `https://k14a208.p.ssafy.io/pgadmin/` | `postgres:5432` | 팀 공용 관리자 계정 |
| Redis Insight | `https://k14a208.p.ssafy.io/redisinsight/` | `redis:6379` | 팀 공용 접근 |

접근 원칙은 다음과 같다.

- PostgreSQL `5432`와 Redis `6379`는 외부 host port로 공개하지 않는다.
- pgAdmin과 Redis Insight도 host port를 공개하지 않는다.
- 외부 접근은 기존 Nginx HTTPS `443`을 통해서만 허용한다.
- Nginx의 `/pgadmin/`, `/redisinsight/` location에는 Basic Auth를 적용한다.
- Basic Auth 계정은 팀 공용 접근 제한용이며, 도구 내부의 DB/Redis 권한 분리는 별도로 하지 않는다.
- pgAdmin 관리자 계정의 실제 `PGADMIN_DEFAULT_EMAIL`, `PGADMIN_DEFAULT_PASSWORD` 값은 `Infra/.env.dev`에서만 관리한다.

Basic Auth 파일은 dev 서버에서 다음 방식으로 생성한다. 생성된 파일은 Git에 커밋하지 않는다.

```bash
cd ~/armi-dev/app/Infra
mkdir -p nginx/auth
docker run --rm httpd:2.4-alpine htpasswd -nbB armi-admin 'change-this-password' > nginx/auth/.htpasswd
chmod 640 nginx/auth/.htpasswd
```

pgAdmin에서 PostgreSQL 서버를 추가할 때는 다음 값을 사용한다.

| 항목 | 값 |
|---|---|
| Host name/address | `postgres` |
| Port | `5432` |
| Maintenance database | `.env.dev`의 `POSTGRES_DB` |
| Username | `.env.dev`의 `POSTGRES_USER` |
| Password | `.env.dev`의 `POSTGRES_PASSWORD` |

Redis Insight에서 Redis DB를 추가할 때는 다음 값을 사용한다.

| 항목 | 값 |
|---|---|
| Host | `redis` |
| Port | `6379` |
| Password | `.env.dev`의 `REDIS_PASSWORD` |

주의사항:

- pgAdmin과 Redis Insight는 dev 데이터에 대한 수정/삭제 권한을 제공한다.
- 삭제, bulk update, Redis key flush 작업은 복구가 어려울 수 있으므로 실행 전 대상 DB와 key prefix를 확인한다.
- 화면 캡처나 로그 공유 시 개인정보와 민감 데이터를 가린다.

---

## 13. 관련 문서

| 문서 | 설명 |
|---|---|
| `Infra/DEPLOY.md` | dev 배포 절차 |
| `Infra/RUNBOOK.md` | 운영 점검 명령어 |
| `Infra/REFACTORING.md` | 개선 후보 및 리팩토링 TODO |
## Monitoring MVP

Monitoring is implemented with Prometheus, Grafana, Loki, Grafana Alloy, node-exporter, cAdvisor, postgres-exporter, and redis-exporter.

- Grafana is exposed only through Nginx at `/grafana/`.
- Grafana uses Grafana login only. Anonymous access and sign-up are disabled.
- Nginx Basic Auth is not applied to `/grafana/`.
- Prometheus, Loki, Alloy, node-exporter, cAdvisor, postgres-exporter, and redis-exporter do not publish host ports.
- Prometheus scrapes `backend:8080/actuator/prometheus` through the Docker internal network.
- Nginx external actuator routing still exposes only `/actuator/health`.
- Prometheus and Loki retention are configured through `.env.dev` keys and default to 15 days.
- SAFETY_STOP is visible in metrics, logs, and dashboards, but is excluded from Critical Alert policy.

See `Infra/docs/MONITORING_PLAN.md` and `Infra/docs/MONITORING_RUNBOOK.md`.
