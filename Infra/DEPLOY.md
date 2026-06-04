# ARMI Dev 배포 문서

## 1. 문서 목적

이 문서는 ARMI dev 서버 배포 절차를 정리한다.

주요 목적은 다음과 같다.

- dev 서버 배포 기준 경로를 명확히 한다.
- `deploy-dev.sh`의 동작 방식을 설명한다.
- GitLab CI와 EC2 배포 스크립트의 역할 차이를 설명한다.
- 파일 변경 시 어떤 배포 절차가 수행되는지 정리한다.

전체 인프라 구조는 `Infra/README.md`를 기준으로 한다.

---

## 2. GitLab CI vs EC2 deploy-dev.sh 역할

현재 CI와 CD(배포)의 책임은 다음과 같이 분리되어 있다.

### GitLab CI
- **backend-test**: `dev` 또는 PR 브랜치에서 `Backend/**` 변경 시에만 실행된다.
- **backend-build**: `dev` 브랜치에서 `Backend/**` 변경 시에만 실행된다.
- **frontend-build**: `dev` 또는 PR 브랜치에서 `fromtend/medical-dashboard-web/**` 변경 시 React 빌드 성공 여부를 검증한다 (Docker 이미지 빌드 없음).
- **deploy-dev**: `dev` 브랜치 파이프라인에서 항상 실행되지만, 실제 배포 로직을 수행하지 않고 EC2 서버의 `deploy-dev.sh`를 원격 호출한다.
- 즉, CI는 빌드 검증을 통해 불필요한 장애를 막고, **실제 어떤 것을 배포할지는 스크립트가 판단**하는 구조다.

### EC2 deploy-dev.sh
- 마지막 처리 SHA를 기준으로 변경 파일을 판단하여 최적화된 배포를 수행한다.
- Frontend, Backend, Infra 중 변경된 부분만 빌드하거나 재기동을 수행한다.
- 문서나 로컬 앱(`patient_app`)만 변경된 경우 불필요한 배포 단계를 생략한다.

---

## 3. 배포 스크립 위치 및 변수

dev 배포 스크립트는 다음 위치에 있다.

```text
Infra/scripts/deploy-dev.sh
```

| 변수 | 값 |
|---|---|
| `ENV_FILE` | `.env.dev` |

---

## 4. 변경 감지 기준 (deploy-dev.sh)

스크립트는 마지막 처리 SHA를 기준으로 변경 파일을 비교한다.

| 변경 경로 | 배포 동작 |
|---|---|
| `Backend/` | Backend build + restart + Nginx reload + health check |
| `fromtend/medical-dashboard-web/` | React build + Nginx reload + health check |
| `Infra/` | Backend build + restart + Nginx reload + health check |
| `fromtend/patient_app/` | 실제 배포 작업 없음 |
| 문서만 변경 | 실제 배포 작업 없음 |

변경 내역에 배포 작업이 없는 경우 (예: `fromtend/patient_app/` 수정) Frontend build, Backend build, container restart, Nginx reload, health check 모두 생략된다.
| `fromtend/medical-dashboard-web/` | Frontend Docker build + restart + Nginx reload + health check |

---

## 5. 배포 전체 흐름

`deploy-dev.sh`는 다음 순서로 동작한다.

| 단계 | 내용 |
|---:|---|
| 1 | working tree 변경사항 확인 및 브랜치 동기화 (origin 기준 hard reset) |
| 2 | 이전 commit과 현재 배포 대상 commit 비교 |
| 3 | `fromtend/medical-dashboard-web/` 변경 시 Frontend Docker image build |
| 4 | `Backend/` 또는 `Infra/` 변경 시 Backend Docker image build |
| 5 | 변경된 컴포넌트 Docker Compose 재기동 |
| 6 | 배포된 내역이 있을 경우 Nginx reload |
| 7 | Backend/Frontend 라우팅 검증(Smoke check) 수행 |

---

## 6. Frontend 배포 흐름

`fromtend/medical-dashboard-web/` 변경이 감지되면 React 웹을 전용 Docker 이미지(`frontend-web`)로 빌드한다.

빌드 과정에서 `npm run build`가 수행되며, 생성된 `dist` 폴더가 컨테이너 내부 Nginx 경로로 복사된다. Gateway Nginx는 이 컨테이너로 요청을 프록시한다.

*참고: `fromtend/patient_app/` 변경은 모바일 앱이므로 서버 배포 로직이 수행되지 않는다.*

---

## 7. Backend 및 Infra 배포 흐름

`Backend/` 또는 `Infra/` 변경이 감지되면 Backend Docker image를 build하고 컨테이너를 재기동한다.

Nginx 설정, Compose 설정, env 파일 등이 변경될 수 있기 때문에 Infra 변경도 Backend 재기동과 동일하게 취급된다.

---

## 8. 배포 성공 기준

배포 성공 기준은 다음과 같다.

| 항목 | 기준 |
|---|---|
| Git sync | target branch가 origin 기준으로 동기화됨 |
| Frontend build | 조건 충족 시 `frontend-web` Docker 이미지 빌드 및 기동 성공 |
| Backend build | 조건 충족 시 `armi-backend` Docker 이미지 빌드 및 기동 성공 |
| 검증 | 배포가 수행되었을 경우 Docker health check 및 Smoke check 통과 |

---

## 9. 배포 시 주의사항

### 9.1 EC2에서 직접 코드 수정 금지

dev 서버는 배포 대상 서버다. 서버에서 직접 코드를 수정하면 `git reset --hard`에 의해 변경사항이 사라진다.

### 9.2 `.env.dev` 값 공유 금지

`.env.dev`는 실제 dev 환경 변수 파일이다. 예시 값은 `.env.example`에만 작성하며, 실제 secret이나 token은 문서에 절대 작성하지 않는다.

---

## 10. 관련 문서

| 문서 | 설명 |
|---|---|
| `Infra/README.md` | 전체 인프라 구조 |
| `Infra/RUNBOOK.md` | 운영 점검 명령어 |
| `Infra/REFACTORING.md` | 개선 후보 및 리팩토링 TODO |
## Monitoring Deployment Notes

Before merging monitoring changes to dev, check monitoring env key existence without printing values:

```bash
cd ~/armi-dev/app/Infra
grep -q '^GRAFANA_ADMIN_USER=' .env.dev || echo 'missing: GRAFANA_ADMIN_USER'
grep -q '^GRAFANA_ADMIN_PASSWORD=' .env.dev || echo 'missing: GRAFANA_ADMIN_PASSWORD'
grep -q '^GRAFANA_ROOT_URL=' .env.dev || echo 'missing: GRAFANA_ROOT_URL'
grep -q '^PROMETHEUS_RETENTION_TIME=' .env.dev || echo 'missing: PROMETHEUS_RETENTION_TIME'
grep -q '^LOKI_RETENTION_PERIOD=' .env.dev || echo 'missing: LOKI_RETENTION_PERIOD'
grep -q '^GRAFANA_MM_WEBHOOK_URL=' .env.dev || echo 'missing optional: GRAFANA_MM_WEBHOOK_URL'
```

Validate and start monitoring services:

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev config --no-interpolate
docker compose --env-file .env.dev up -d prometheus grafana loki alloy node-exporter cadvisor postgres-exporter redis-exporter
docker compose --env-file .env.dev exec nginx nginx -t
docker compose --env-file .env.dev restart nginx
```

Grafana is served at `/grafana/`. Do not add host `ports:` to Prometheus, Loki, Alloy, or exporters.
