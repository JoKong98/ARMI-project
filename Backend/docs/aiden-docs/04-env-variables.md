# Environment Variables

## Purpose

이 문서는 profile, 환경변수, secret, 설정 파일 관리 기준을 정리한다.

Codex, Gemini는 설정값, profile, `application.yml`, `.env` 계열 파일을 수정하기 전에 이 문서를 확인한다.

## Read When

- `application.yml`, `application-dev.yml`, `application-local.yml`을 수정할 때
- Docker env, `.env.*`, profile 설정을 수정할 때
- DB, Redis, Agent, Control PC 연결 설정을 추가하거나 바꿀 때
- secret, token, password, private key 관련 코드를 다룰 때

## Profiles

현재 profile 세부 명칭이 확정되지 않았다면 기존 코드의 `application*.yml` 구성을 우선한다.

권장 구분:

- `local`: 개인 개발 환경
- `dev`: 팀 개발/통합 환경
- `test`: 테스트 실행 환경
- `prod`: 운영 환경

profile 규칙:

- profile별 차이는 환경변수 또는 profile 전용 설정 파일로 분리한다.
- local-only 설정을 공용 dev/prod 설정에 섞지 않는다.
- 운영 설정은 repository에 실제 credential을 포함하지 않는다.
- 테스트가 외부 서비스에 의존하지 않도록 test profile 또는 mock 설정을 우선 검토한다.

## Environment Variable Rules

환경변수는 연결 정보와 secret을 코드에서 분리하기 위해 사용한다.

환경변수 대상:

- DB host, port, database name, username, password
- Redis host, port, password
- JWT secret 또는 token secret
- internal API token
- AI Agent base URL
- Control PC gRPC host, port
- CORS allowed origin
- 외부 API key

작성 규칙:

- 환경변수 이름은 대문자 snake case를 사용한다.
- 예: `DB_HOST`, `REDIS_HOST`, `JWT_SECRET`, `AGENT_BASE_URL`, `CONTROL_PC_GRPC_HOST`
- code에는 `${ENV_NAME}` 형태의 placeholder만 둔다.
- default 값은 local 개발에 안전한 값만 사용한다.
- 운영 credential에 해당하는 default 값을 문서나 yml에 넣지 않는다.
- 새 환경변수를 추가하면 사용 위치, 필요 profile, 예시 값을 함께 문서화한다.

## Agent Env

AI Agent와 Memory Worker는 별도 서비스로 배포될 수 있으므로 base URL을 분리한다.

- `AGENT_BASE_URL`: AI Agent plan/health 요청 base URL
  - 사용 위치: `app.agent.base-url`
  - 예시: `http://34.50.30.85:8000`
- `MEMORY_WORKER_BASE_URL`: session memory extraction 요청 base URL
  - 사용 위치: `app.agent.memory-base-url`
  - 예시: `http://34.50.30.85:8001`
  - 미설정 시 `AGENT_BASE_URL`로 fallback한다.

## Secret Rules

secret 관리 기준:

- 실제 secret, token, password, private key는 repository에 커밋하지 않는다.
- `.env` 등 secret이 들어갈 수 있는 파일은 git 추적 여부를 확인한다.
- 예시 파일이 필요하면 실제 값 대신 placeholder를 사용한다.
- 로그에 secret 값을 출력하지 않는다.
- 테스트 fixture에 실제 credential을 넣지 않는다.
- 운영 secret은 배포 환경의 secret manager, CI/CD secret, 서버 환경변수에서 주입한다.

placeholder 예시:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
```

## Do Not

- 실제 운영 credential을 코드, 문서, 로그에 남기지 않는다.
- local-only 값을 공용 설정으로 승격하지 않는다.
- secret 값을 테스트 편의를 이유로 하드코딩하지 않는다.
- 새 환경변수 이름을 기존 naming과 다르게 임의 생성하지 않는다.
- 운영 profile에 fallback secret을 두지 않는다.

## Monitoring / Observability Env

Backend monitoring 환경변수 기준:

- Backend는 Docker 내부 Prometheus scrape 용도로 `/actuator/prometheus`를 노출한다.
- Nginx 외부 actuator routing은 `/actuator/health`만 유지한다.
- `/actuator/prometheus`를 Nginx 외부 경로로 proxy하지 않는다.
- Monitoring stack 환경변수 key는 `Infra/.env.example`에 예시로 관리한다.
- 실제 값은 `Infra/.env.dev` 또는 배포 환경 secret으로만 관리한다.

필수 monitoring key:

- `GRAFANA_ADMIN_USER`
- `GRAFANA_ADMIN_PASSWORD`
- `GRAFANA_ROOT_URL`
- `PROMETHEUS_RETENTION_TIME`
- `LOKI_RETENTION_PERIOD`

선택 monitoring key:

- `GRAFANA_MM_WEBHOOK_URL`

주의:

- `.env.dev` 존재 여부나 key 존재 여부는 확인할 수 있다.
- `.env.dev`의 실제 값은 출력하지 않는다.

## Watch FCM Env

The nurse-call Galaxy Watch FCM integration uses environment variables only.
Do not commit Firebase service account JSON files or paste their contents into
code, tests, logs, Swagger examples, or documents.

Required production-style variables:

```env
FCM_ENABLED=true
FIREBASE_CREDENTIALS_PATH=/app/secrets/firebase-service-account.json
```

Variable behavior:

- `FCM_ENABLED=true`: enables real FCM sending in `dev` / `prod` profiles.
- `FCM_ENABLED=false`: disables FCM sending and uses `DisabledFcmClient`.
- `FIREBASE_CREDENTIALS_PATH`: container-internal path to the Firebase service account JSON file.
- The documented credentials path is an example path only. Mount or inject the actual file as a server/container secret.
- Local and test profiles must not call Firebase. They use fake or disabled FCM clients.
- Production profiles must not create `FakeFcmClient`.
- If FCM is enabled in `dev` / `prod` and the credentials path is blank, application startup fails fast.
- Do not log the credentials path, credentials file content, raw FCM token, JWT, access token, patient name, or request text.
