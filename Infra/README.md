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
| `nginx` | `nginx` | HTTPS 진입점, React 정적 파일 서빙, Backend reverse proxy |
| `armi-backend` | `backend` | Spring Boot API 서버 |
| `armi-postgres` | `postgres` | PostgreSQL 데이터베이스 |
| `armi-redis` | `redis` | Redis runtime/cache 저장소 |

전체 요청 흐름은 다음과 같다.

```text
[Client]
  ├─ React Web
  └─ Flutter Patient App

        ↓ HTTPS / WSS

[Nginx]
  ├─ React 정적 파일 서빙
  ├─ REST API proxy
  ├─ WebSocket proxy
  ├─ Swagger/OpenAPI proxy
  ├─ Actuator proxy
  ├─ Internal API proxy
  └─ gRPC bridge proxy

        ↓ Docker internal network

[Spring Backend]
  ├─ PostgreSQL
  ├─ Redis
  ├─ AI Agent API
  └─ Control PC / gRPC
```

핵심 원칙은 다음과 같다.

- 외부 HTTP/HTTPS 진입점은 Nginx다.
- Spring Backend는 API, 인증, 상태 관리, WebSocket, DB/Redis 접근을 담당한다.
- PostgreSQL과 Redis는 외부에 직접 노출하지 않는 구조다.
- React 웹은 별도 Docker 이미지가 아니라, build 산출물인 `dist`를 Nginx가 정적 서빙한다.
- Flutter 앱은 EC2에서 서빙하지 않고, 앱이 직접 dev 서버의 HTTPS/WSS 주소로 접근한다.

---

## 4. 주요 디렉터리 구조

```text
S14P31A208
├─ Backend
│  ├─ Dockerfile
│  └─ src/main/resources
│     ├─ application.yml
│     ├─ application-dev.yml
│     ├─ application-prod.yml
│     ├─ application-local.yml
│     ├─ application-local.example.yml
│     └─ application-test.yml
│
├─ Infra
│  ├─ .env
│  ├─ .env.dev
│  ├─ .env.example
│  ├─ docker-compose.yml
│  ├─ docker-compose.local.yml
│  ├─ certbot
│  ├─ nginx
│  │  └─ conf.d
│  │     └─ default.conf
│  ├─ postgres
│  │  └─ init
│  ├─ redis
│  └─ scripts
│     ├─ deploy-dev.sh
│     ├─ local-db-up.sh
│     ├─ local-db-down.sh
│     ├─ local-db-logs.sh
│     └─ local-db-reset.sh
│
├─ fromtend
│  ├─ medical-dashboard-web
│  │  ├─ .env.production
│  │  ├─ package.json
│  │  ├─ dist
│  │  └─ src
│  └─ patient_app
│     └─ lib
│
└─ src
   └─ parametric_arm_control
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

현재 확인된 포트 구조는 다음과 같다.

| 서비스 | 외부 포트 | 내부 포트 | 용도 |
|---|---:|---:|---|
| `nginx` | `80` | `80` | HTTP, Certbot challenge, HTTPS redirect |
| `nginx` | `443` | `443` | HTTPS/WSS |
| `backend` | `9090` | `9090` | Backend gRPC server |
| `backend` | 미노출 | `8080` | HTTP API, Nginx 내부 proxy |
| `postgres` | 미노출 | `5432` | PostgreSQL |
| `redis` | 미노출 | `6379` | Redis |

PostgreSQL과 Redis는 현재 dev 서버 기준으로 외부 포트에 직접 노출되지 않는다.

실제 Compose 설정 원본은 `Infra/docker-compose.yml`을 기준으로 한다.

---

## 6. Nginx 역할

Nginx 설정 파일 위치는 다음과 같다.

| 항목 | 경로 |
|---|---|
| Nginx 설정 원본 | `Infra/nginx/conf.d/default.conf` |

Nginx는 다음 역할을 담당한다.

| 역할 | 설명 |
|---|---|
| HTTP redirect | 80 포트 요청을 HTTPS로 redirect |
| Certbot challenge | Let's Encrypt 인증서 발급/갱신 challenge 처리 |
| HTTPS termination | `k14a208.p.ssafy.io` TLS 인증서 처리 |
| React 정적 파일 서빙 | React build 결과물인 `dist`를 정적 파일로 제공 |
| REST API proxy | `/api/` 요청을 Spring Backend로 전달 |
| WebSocket proxy | `/ws` 요청을 Spring Backend로 전달 |
| gRPC bridge proxy | ControlBridgeService 요청을 Backend gRPC port로 전달 |
| Swagger/OpenAPI proxy | Swagger UI와 OpenAPI docs 요청 전달 |
| Actuator proxy | Spring health check 요청 전달 |
| Internal API proxy | `/internal/` 요청을 Spring Backend로 전달 |

---

## 7. Nginx 라우팅 요약

현재 Nginx 라우팅은 다음과 같다.

| 외부 경로 | 내부 대상 | 용도 |
|---|---|---|
| `/` | `/usr/share/nginx/html` | React 웹 정적 파일 |
| `/api/` | `backend:8080` | Spring REST API |
| `/ws` | `backend:8080` | Spring WebSocket |
| `/swagger-ui/` | `backend:8080` | Swagger UI |
| `/v3/` | `backend:8080` | OpenAPI docs |
| `/actuator/` | `backend:8080` | Spring Actuator |
| `/internal/` | `backend:8080` | Spring internal API |
| `/parametric_arm.control.v1.ControlBridgeService` | `backend:9090` | gRPC bridge |
| `/.well-known/acme-challenge/` | `/var/www/certbot` | Certbot challenge |

실제 Nginx 설정 원본은 `Infra/nginx/conf.d/default.conf`를 기준으로 한다.

---

## 8. HTTPS / TLS 구조

dev 서버 도메인은 다음과 같다.

| 항목 | 값 |
|---|---|
| 도메인 | `k14a208.p.ssafy.io` |
| HTTP port | `80` |
| HTTPS port | `443` |
| 인증서 | Let's Encrypt |
| 인증서 mount 위치 | `/etc/letsencrypt/live/k14a208.p.ssafy.io/` |

Certbot 관련 파일은 `Infra/certbot` 아래에서 관리된다.

| 경로 | 설명 |
|---|---|
| `Infra/certbot/conf` | 인증서 설정 및 발급 결과 |
| `Infra/certbot/logs` | Certbot 로그 |
| `Infra/certbot/www` | HTTP challenge webroot |

일반 ubuntu 사용자로 `find` 실행 시 Certbot 일부 디렉터리에 `Permission denied`가 발생할 수 있다.  
이는 인증서 디렉터리가 root 권한으로 생성되기 때문에 발생하는 일반적인 현상이다.

---

## 9. React 웹 배포 구조

React 웹은 별도 Docker 이미지로 실행하지 않는다.

현재 구조는 다음과 같다.

```text
fromtend/medical-dashboard-web
  ↓ npm ci
  ↓ npm run build

fromtend/medical-dashboard-web/dist
  ↓ Docker volume mount

nginx:/usr/share/nginx/html
  ↓

Nginx 정적 파일 서빙
```

관련 파일은 다음과 같다.

| 파일 | 역할 |
|---|---|
| `fromtend/medical-dashboard-web/package.json` | React build script |
| `fromtend/medical-dashboard-web/.env.production` | Vite production env |
| `Infra/docker-compose.yml` | React `dist` mount |
| `Infra/nginx/conf.d/default.conf` | Nginx 정적 파일 서빙 |
| `Infra/scripts/deploy-dev.sh` | 배포 중 frontend build 수행 |

현재 production env는 다음 값을 사용한다.

| 변수 | 값 |
|---|---|
| `VITE_API_BASE_URL` | `https://k14a208.p.ssafy.io` |
| `VITE_WS_URL` | `wss://k14a208.p.ssafy.io/ws` |

---

## 10. Flutter 환자 앱 연결 구조

Flutter 환자 앱은 EC2에서 정적 서빙하지 않는다.

앱은 빌드된 클라이언트로 동작하며, dev 서버의 API와 WebSocket에 직접 접근한다.

| 대상 | 연결 방식 |
|---|---|
| REST API | `https://k14a208.p.ssafy.io/api/...` |
| WebSocket | `wss://k14a208.p.ssafy.io/ws` |

앱 관련 확인 대상은 다음과 같다.

| 경로 | 확인 내용 |
|---|---|
| `fromtend/patient_app/lib/constants` | API/WS base URL |
| `fromtend/patient_app/lib/features/api` | REST API 호출 |
| `fromtend/patient_app/lib/features/realtime` | WebSocket/STOMP 연결 |
| `fromtend/patient_app/lib/features/voice` | 음성 인식 관련 기능 |

---

## 11. Backend 설정 구조

Backend 설정 파일은 다음과 같이 분리되어 있다.

| 파일 | 역할 |
|---|---|
| `Backend/src/main/resources/application.yml` | 공통 설정 |
| `Backend/src/main/resources/application-dev.yml` | EC2 dev 배포 설정 |
| `Backend/src/main/resources/application-prod.yml` | 운영 profile 설정 |
| `Backend/src/main/resources/application-local.yml` | 로컬 개인 개발 설정 |
| `Backend/src/main/resources/application-local.example.yml` | 로컬 설정 예시 |
| `Backend/src/main/resources/application-test.yml` | 테스트 설정 |

Backend HTTP API port는 `8080`이다.  
Backend gRPC server port는 dev 기준 `9090`이다.

---

## 12. Backend 공통 설정 요약

`application.yml`의 주요 설정은 다음과 같다.

| 설정 | 값 | 설명 |
|---|---|---|
| `server.port` | `8080` | Spring HTTP API 포트 |
| `spring.jpa.hibernate.ddl-auto` | `none` | Hibernate 자동 DDL 비활성화 |
| `spring.jpa.open-in-view` | `false` | Open Session In View 비활성화 |
| `server.forward-headers-strategy` | `framework` | Nginx reverse proxy header 반영 |
| `app.grpc.server-port` | `${GRPC_SERVER_PORT:9090}` | Backend gRPC server port |

---

## 13. Backend dev DB / Redis 설정 요약

`application-dev.yml` 기준 DB/Redis 설정은 다음과 같다.

| 설정 | dev 기본값 | 설명 |
|---|---|---|
| `DB_HOST` | `postgres` | Compose 내부 PostgreSQL service name |
| `DB_PORT` | `5432` | PostgreSQL 내부 포트 |
| `DB_NAME` | `armi_dev` | dev DB 이름 |
| `DB_USERNAME` | `armi` | DB 사용자 |
| `REDIS_HOST` | `redis` | Compose 내부 Redis service name |
| `REDIS_PORT` | `6379` | Redis 내부 포트 |
| `REDIS_PASSWORD` | `change-me` | Redis 비밀번호 기본값 |
| `flyway.enabled` | `true` | Flyway migration 활성화 |
| `flyway.locations` | `classpath:db/migration` | Flyway migration 위치 |

---

## 14. Backend CORS / 공개 경로 요약

dev CORS allowed origins는 현재 localhost 개발 서버를 포함한다.

| Origin | 용도 |
|---|---|
| `http://localhost:5173` | React local dev server |
| `http://localhost:5174` | React local dev server 대체 포트 |

Spring Security 공개 경로는 다음 성격의 path를 포함한다.

| 경로 | 용도 |
|---|---|
| `/actuator/health` | 헬스체크 |
| `/swagger-ui/**` | Swagger UI |
| `/v3/api-docs/**` | OpenAPI docs |
| `/ws/**` | WebSocket handshake |
| `/api/v1/tablets/auth/setup` | 태블릿 초기 setup |
| `/api/v1/staff/auth/login` | 의료진 로그인 |
| `/api/v1/staff/auth/refresh` | 의료진 토큰 갱신 |

---

## 15. Backend Agent 연결 구조

Spring Backend는 AI Agent를 내부 HTTP API로 호출한다.

| 설정 | 설명 |
|---|---|
| `AGENT_BASE_URL` | Spring이 Agent를 호출할 base URL |
| `AGENT_OUTBOUND_TOKEN` | Spring → Agent 호출 시 사용하는 내부 토큰 |
| `AGENT_INBOUND_TOKEN` | Agent → Spring internal API 호출 시 사용하는 내부 토큰 |
| `AGENT_CONNECT_TIMEOUT` | Agent 연결 timeout |
| `AGENT_READ_TIMEOUT` | Agent 응답 read timeout |

현재 `docker compose ps` 출력 기준으로는 별도 Agent 컨테이너가 실행 목록에 보이지 않는다.  
dev 환경의 Agent 연결 방식은 `.env.dev`의 `AGENT_BASE_URL` 값을 기준으로 확인한다.

---

## 16. Backend Control PC / gRPC 연결 구조

Spring Backend는 Control PC와 gRPC로 연동한다.

| 설정 | 설명 |
|---|---|
| `CONTROL_PC_ADDRESS` | Spring이 연결할 Control PC 주소 |
| `CONTROL_PC_CONNECT_TIMEOUT` | Control PC 연결 timeout |
| `CONTROL_PC_ROBOT_ID` | 기본 robot id |
| `GRPC_SERVER_PORT` | Backend가 제공하는 gRPC server port |
| `app.grpc.server-port` | dev 기준 `9090` |

현재 Nginx는 `/parametric_arm.control.v1.ControlBridgeService`를 `backend:9090`으로 gRPC proxy한다.

---

## 17. PostgreSQL 구성

PostgreSQL은 영속 데이터 저장소다.

| 항목 | 값 |
|---|---|
| Compose service | `postgres` |
| Container | `armi-postgres` |
| Image | `postgres:16-alpine` |
| 내부 포트 | `5432` |
| 외부 포트 | 현재 dev 기준 미노출 |

Backend dev datasource는 Compose 내부 service name인 `postgres`를 기준으로 연결된다.

현재 `Infra/postgres/init`에는 `.gitkeep`만 확인된다.  
DB schema 관리는 Backend의 Flyway migration을 기준으로 한다.

---

## 18. Redis 구성

Redis는 런타임 상태와 세션성 데이터를 저장하는 인메모리 저장소다.

| 항목 | 값 |
|---|---|
| Compose service | `redis` |
| Container | `armi-redis` |
| Image | `redis:7-alpine` |
| 내부 포트 | `6379` |
| 외부 포트 | 현재 dev 기준 미노출 |

Backend dev Redis 설정은 Compose 내부 service name인 `redis`를 기준으로 연결된다.

Redis에는 다음 성격의 데이터가 저장된다.

| 데이터 | 예시 |
|---|---|
| 태블릿 런타임 상태 | `tablet_runtime:{tabletId}` |
| 미션 진행 상태 | `mission_state:{missionId}` |
| 간호사 호출 런타임 상태 | `nurse_call_state:{nurseCallId}` |
| 로봇 최근 상태 | `robot_status:{robotId}` |
| 최근 대화 버퍼 | `chat_buffer:{sessionId}` |

---

## 19. 환경 변수 파일 구조

Infra 환경 변수 파일은 다음 2개를 기준으로 관리한다.

| 파일 | 역할 | Git 관리 |
|---|---|---|
| `Infra/.env.dev` | EC2 dev 실제 환경 변수 | 커밋 금지 |
| `Infra/.env.example` | 공유 가능한 예시 key 목록 | 커밋 가능 |

기준은 다음과 같다.

- dev 배포는 `Infra/.env.dev`를 사용한다.
- `Infra/.env.dev`에는 실제 secret, password, token 값이 들어갈 수 있다.
- `Infra/.env.example`에는 실제 값이 아니라 예시 값 또는 placeholder만 작성한다.
- 새로운 환경 변수를 추가하면 `.env.dev`와 `.env.example`의 key를 함께 맞춘다.
- 문서, MR, Mattermost에는 `.env.dev`의 실제 값을 공유하지 않는다.

배포 스크립트는 다음 env 파일을 기준으로 실행된다.

| 항목 | 값 |
|---|---|
| env file | `.env.dev` |
| 사용 위치 | `Infra/scripts/deploy-dev.sh` |
| Compose 실행 위치 | `Infra/` |

환경 변수 key 정합성은 `Infra/RUNBOOK.md`의 환경 변수 확인 명령을 기준으로 점검한다.

---

## 20. 배포 구조 요약

배포 스크립트는 다음 위치에 있다.

| 항목 | 경로 |
|---|---|
| dev 배포 스크립트 | `Infra/scripts/deploy-dev.sh` |

현재 배포 스크립트의 핵심 흐름은 다음과 같다.

| 단계 | 내용 |
|---:|---|
| 1 | repository 이동 |
| 2 | working tree 변경사항 확인 |
| 3 | target branch fetch/switch/reset |
| 4 | 변경 파일 기준 Backend/Frontend 변경 여부 판단 |
| 5 | Frontend 변경 시 `npm ci` + `npm run build` |
| 6 | Backend 또는 Infra 변경 시 backend Docker image build |
| 7 | container restart |
| 8 | Nginx reload |
| 9 | Backend Docker health check |
| 10 | 외부 actuator health check |

상세 배포 절차는 `Infra/DEPLOY.md`에서 관리한다.

---

## 21. 현재 구조 요약

현재 dev 인프라는 다음 구조로 정리된다.

| 영역 | 현재 구조 |
|---|---|
| 외부 진입점 | Nginx |
| HTTPS 도메인 | `k14a208.p.ssafy.io` |
| React 웹 | EC2에서 build 후 Nginx 정적 서빙 |
| Backend | Docker Compose의 `backend` service |
| Backend HTTP port | `8080` |
| Backend gRPC port | `9090` |
| DB | PostgreSQL 16 alpine |
| Redis | Redis 7 alpine |
| DB/Redis 외부 노출 | 현재 dev 기준 미노출 |
| WebSocket | `/ws` → `backend:8080` |
| REST API | `/api/` → `backend:8080` |
| gRPC bridge | `/parametric_arm.control.v1.ControlBridgeService` → `backend:9090` |
| 배포 env | `Infra/.env.dev` |
| 배포 script | `Infra/scripts/deploy-dev.sh` |

---

## 22. 관련 문서

| 문서 | 설명 |
|---|---|
| `Infra/DEPLOY.md` | dev 배포 절차 |
| `Infra/RUNBOOK.md` | 운영 점검 명령어 |
| `Infra/REFACTORING.md` | 개선 후보 및 리팩토링 TODO |
| `Backend/src/main/resources/application-dev.yml` | Backend dev profile 설정 |
| `Infra/nginx/conf.d/default.conf` | Nginx 라우팅 설정 |
| `Infra/docker-compose.yml` | dev Docker Compose 설정 |