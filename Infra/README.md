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

## 12. 관련 문서

| 문서 | 설명 |
|---|---|
| `Infra/DEPLOY.md` | dev 배포 절차 |
| `Infra/RUNBOOK.md` | 운영 점검 명령어 |
| `Infra/REFACTORING.md` | 개선 후보 및 리팩토링 TODO |
