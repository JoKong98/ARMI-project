# ARMI Dev 배포 문서

## 1. 문서 목적

이 문서는 ARMI dev 서버 배포 절차를 정리한다.

주요 목적은 다음과 같다.

- dev 서버 배포 기준 경로를 명확히 한다.
- `deploy-dev.sh`의 동작 방식을 설명한다.
- Backend, Frontend, Infra 변경 시 어떤 배포 절차가 수행되는지 정리한다.
- 배포 후 health check 기준을 명확히 한다.
- 배포 실패 시 기본 확인 지점을 정리한다.

전체 인프라 구조는 `Infra/README.md`를 기준으로 한다.  
운영 점검 명령어는 `Infra/RUNBOOK.md`에서 관리한다.

---

## 2. 배포 기준 서버

dev 배포는 EC2 서버에서 수행한다.

| 항목 | 값 |
|---|---|
| 서버 | EC2 dev 서버 |
| SSH 사용자 | `ubuntu` |
| 애플리케이션 루트 | `~/armi-dev/app` |
| 인프라 디렉터리 | `~/armi-dev/app/Infra` |
| 배포 스크립트 | `~/armi-dev/app/Infra/scripts/deploy-dev.sh` |
| 기본 배포 브랜치 | `dev` |
| 기본 env 파일 | `Infra/.env.dev` |

---

## 3. 배포 스크립트 위치

dev 배포 스크립트는 다음 위치에 있다.

```text
Infra/scripts/deploy-dev.sh
```

스크립트 내부 주요 변수는 다음 기준으로 동작한다.

| 변수 | 값 | 설명 |
|---|---|---|
| `APP_DIR` | `$HOME/armi-dev/app` | 애플리케이션 루트 |
| `COMPOSE_DIR` | `$APP_DIR/Infra` | Docker Compose 실행 위치 |
| `FRONTEND_DIR` | `$APP_DIR/fromtend/medical-dashboard-web` | React 웹 디렉터리 |
| `TARGET_BRANCH` | `${1:-dev}` | 배포 대상 브랜치 |
| `ENV_FILE` | `.env.dev` | Compose env 파일 |
| `BACKEND_SERVICE` | `backend` | Backend Compose service |
| `HEALTH_URL` | `https://k14a208.p.ssafy.io/actuator/health` | 외부 health check URL |

---

## 4. 배포 전제 조건

배포 전 dev 서버에는 다음 조건이 충족되어 있어야 한다.

| 항목 | 기준 |
|---|---|
| Git repository | `~/armi-dev/app`에 clone되어 있어야 함 |
| Docker | 설치되어 있어야 함 |
| Docker Compose | `docker compose` 명령 사용 가능해야 함 |
| `.env.dev` | `Infra/.env.dev`에 존재해야 함 |
| Nginx certbot volume | 인증서 경로가 Nginx 설정과 일치해야 함 |
| Node/npm | React build를 위해 사용 가능해야 함 |
| Backend Dockerfile | `Backend/Dockerfile` 존재 |
| React package-lock | `npm ci` 실행 가능해야 함 |

---

## 5. 기본 배포 명령

EC2에 접속한 뒤 실행한다.

```bash
ssh ubuntu@k14a208.p.ssafy.io
cd ~/armi-dev/app/Infra
bash scripts/deploy-dev.sh dev
```

브랜치를 생략하면 기본값은 `dev`다.

```bash
bash scripts/deploy-dev.sh
```

특정 브랜치를 배포하려면 브랜치명을 인자로 전달한다.

```bash
bash scripts/deploy-dev.sh dev-be
```

---

## 6. 배포 전체 흐름

`deploy-dev.sh`는 다음 순서로 동작한다.

| 단계 | 내용 |
|---:|---|
| 1 | 애플리케이션 루트로 이동 |
| 2 | working tree 변경사항 확인 |
| 3 | target branch fetch |
| 4 | target branch switch |
| 5 | `origin/{target_branch}` 기준 hard reset |
| 6 | `git clean -fd`로 untracked 파일 정리 |
| 7 | 이전 commit과 현재 commit 비교 |
| 8 | 변경 파일 기준 Backend/Frontend 변경 여부 판단 |
| 9 | Frontend 변경 시 React build |
| 10 | Backend 또는 Infra 변경 시 Backend Docker image build |
| 11 | Backend/Infra 변경 시 Docker Compose 재기동 |
| 12 | Nginx reload |
| 13 | Backend Docker health 확인 |
| 14 | 외부 actuator health 확인 |

---

## 7. Working tree 확인

배포 스크립트는 배포 전 working tree에 변경사항이 있는지 확인한다.

변경사항이 있으면 배포를 중단한다.

```text
ERROR: working tree has uncommitted changes.
Please commit, stash, or restore changes before deployment.
```

이 정책은 EC2 서버의 로컬 변경사항이 배포 중 덮어써지는 것을 방지하기 위한 것이다.

배포 전에는 아래 상태가 되어야 한다.

```bash
git status --short
```

출력이 없어야 정상이다.

---

## 8. 브랜치 동기화 방식

배포 스크립트는 target branch를 origin 기준으로 강제 동기화한다.

동작 방식은 다음과 같다.

| 단계 | 설명 |
|---|---|
| `git fetch origin {target_branch}` | 원격 브랜치 최신화 |
| `git switch {target_branch}` | 로컬 브랜치 이동 |
| 브랜치가 없으면 `git switch -c` | 원격 브랜치 tracking 생성 |
| `git reset --hard origin/{target_branch}` | 원격 기준으로 강제 동기화 |
| `git clean -fd` | untracked 파일 정리 |

주의 사항:

- EC2에서 직접 수정한 파일은 배포 시 삭제되거나 되돌아갈 수 있다.
- dev 서버에서 직접 코드 수정하지 않는다.
- 변경은 GitLab MR을 통해 반영한다.

---

## 9. 변경 감지 기준

배포 스크립트는 이전 commit과 배포 대상 commit의 변경 파일을 비교한다.

| 변경 경로 | 처리 |
|---|---|
| `Backend/` | Backend build/restart 대상 |
| `fromtend/` | Frontend build 대상 |
| `Infra/` | Backend build/restart 대상 |
| 최초 배포 또는 commit 동일 | Backend/Frontend 모두 build |

변경 감지 결과는 다음 변수로 관리된다.

| 변수 | 의미 |
|---|---|
| `BACKEND_CHANGED=true` | Backend Docker image build 및 container restart 필요 |
| `FRONTEND_CHANGED=true` | React build 필요 |

---

## 10. Frontend 배포 흐름

Frontend 변경이 감지되면 React 웹을 build한다.

대상 디렉터리는 다음과 같다.

```text
~/armi-dev/app/fromtend/medical-dashboard-web
```

실행 흐름은 다음과 같다.

```bash
npm ci --prefer-offline
npm run build
```

역할은 다음과 같다.

| 명령 | 설명 |
|---|---|
| `npm ci --prefer-offline` | lockfile 기준 의존성 설치 |
| `npm run build` | TypeScript build + Vite production build |
| `dist` | Nginx가 서빙하는 정적 파일 산출물 |

React 웹은 별도 Docker 이미지로 실행하지 않는다.  
`dist` 디렉터리를 Nginx 컨테이너가 정적 파일로 서빙한다.

---

## 11. Backend 배포 흐름

Backend 또는 Infra 변경이 감지되면 Backend Docker image를 build하고 컨테이너를 재기동한다.

실행 흐름은 다음과 같다.

```bash
docker compose --env-file .env.dev build backend
docker compose --env-file .env.dev up -d --remove-orphans
```

역할은 다음과 같다.

| 명령 | 설명 |
|---|---|
| `docker compose build backend` | Backend Docker image build |
| `docker compose up -d --remove-orphans` | 서비스 재기동 및 orphan container 정리 |

---

## 12. Infra 변경 시 동작

`Infra/` 변경이 감지되면 `BACKEND_CHANGED=true`로 처리한다.

따라서 다음 작업이 수행된다.

| 작업 | 수행 여부 |
|---|---|
| Backend Docker image build | 수행 |
| Docker Compose 재기동 | 수행 |
| Nginx reload | 수행 |
| Health check | 수행 |

Infra 변경은 Compose, Nginx, env 예시, 배포 스크립트 등에 영향을 줄 수 있으므로 Backend/Compose 재기동 대상으로 본다.

---

## 13. Nginx reload

배포 스크립트는 배포 후 Nginx reload를 수행한다.

```bash
docker compose --env-file .env.dev exec nginx nginx -s reload
```

Nginx reload가 필요한 이유는 다음과 같다.

| 상황 | 이유 |
|---|---|
| React build 산출물 갱신 | 정적 파일 변경 반영 |
| Nginx 설정 변경 | 설정 reload 필요 |
| Backend 재기동 | proxy 대상 상태 갱신 |

---

## 14. Backend Docker health check

배포 후 Backend 컨테이너의 Docker health 상태를 확인한다.

확인 대상 서비스는 다음과 같다.

```text
backend
```

정상 상태는 다음과 같다.

```text
healthy
```

비정상 상태는 다음과 같다.

| 상태 | 처리 |
|---|---|
| `unhealthy` | 배포 실패 처리 |
| `none` | healthcheck 없음으로 보고 배포 실패 처리 |
| 일정 횟수 내 healthy 미도달 | 배포 실패 처리 |

기본 재시도 기준은 다음과 같다.

| 변수 | 기본값 |
|---|---:|
| `HEALTH_CHECK_RETRIES` | `20` |
| `HEALTH_CHECK_INTERVAL_SECONDS` | `5` |

---

## 15. 외부 health check

Docker health check 이후 외부 actuator health를 확인한다.

대상 URL은 다음과 같다.

```text
https://k14a208.p.ssafy.io/actuator/health
```

정상 기준은 응답 본문에 다음 값이 포함되는 것이다.

```json
{
  "status": "UP"
}
```

외부 health check는 Nginx → Backend 경로까지 정상인지 확인하기 위한 절차다.

---

## 16. 배포 성공 기준

배포 성공 기준은 다음과 같다.

| 항목 | 기준 |
|---|---|
| Git sync | target branch가 origin 기준으로 동기화됨 |
| Frontend build | Frontend 변경 시 `npm run build` 성공 |
| Backend build | Backend/Infra 변경 시 Docker image build 성공 |
| Container restart | `docker compose up -d` 성공 |
| Nginx reload | `nginx -s reload` 성공 |
| Docker health | Backend container가 `healthy` |
| External health | `/actuator/health`가 `UP` |

---

## 17. 배포 실패 시 자동 출력

Backend health check 실패 시 스크립트는 다음 정보를 출력한다.

| 출력 | 목적 |
|---|---|
| `docker compose ps` | 컨테이너 상태 확인 |
| `backend logs --tail=200` | Backend 최근 로그 확인 |

실패 시 우선 확인할 대상은 다음과 같다.

| 증상 | 우선 확인 |
|---|---|
| Backend unhealthy | Backend logs |
| DB 연결 실패 | `.env.dev`, PostgreSQL 상태 |
| Redis 연결 실패 | `.env.dev`, Redis 상태 |
| Nginx reload 실패 | Nginx config 문법 |
| 외부 health 실패 | Nginx proxy, Backend health, TLS |
| Frontend build 실패 | npm install/build 로그 |

---

## 18. 배포 후 기본 확인

배포 후에는 다음 상태를 확인한다.

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev ps
```

확인 기준은 다음과 같다.

| 서비스 | 기대 상태 |
|---|---|
| `backend` | `Up`, `healthy` |
| `postgres` | `Up`, `healthy` |
| `redis` | `Up`, `healthy` |
| `nginx` | `Up` |

외부 health 확인:

```bash
curl -i https://k14a208.p.ssafy.io/actuator/health
```

React 정적 파일 확인:

```bash
docker compose --env-file .env.dev exec nginx sh -lc \
  'test -f /usr/share/nginx/html/index.html && echo OK'
```

---

## 19. Frontend only 변경 시 참고

Frontend만 변경된 경우 배포 스크립트는 다음을 수행한다.

| 작업 | 수행 여부 |
|---|---|
| React build | 수행 |
| Backend Docker build | 생략 |
| Container restart | 생략 |
| Nginx reload | 수행 |
| Health check | 수행 |

React 웹은 Nginx 정적 서빙 방식이므로, Frontend 변경만 있으면 Backend image rebuild가 필요하지 않다.

---

## 20. Backend only 변경 시 참고

Backend만 변경된 경우 배포 스크립트는 다음을 수행한다.

| 작업 | 수행 여부 |
|---|---|
| React build | 생략 |
| Backend Docker build | 수행 |
| Container restart | 수행 |
| Nginx reload | 수행 |
| Health check | 수행 |

Backend 변경은 Docker image build와 container restart가 필요하다.

---

## 21. Infra 변경 시 참고

Infra 변경이 있는 경우 배포 스크립트는 Backend 변경으로 취급한다.

| 작업 | 수행 여부 |
|---|---|
| React build | Frontend 변경이 있을 때만 수행 |
| Backend Docker build | 수행 |
| Container restart | 수행 |
| Nginx reload | 수행 |
| Health check | 수행 |

Nginx 설정, Compose 설정, env 예시 등이 변경될 수 있기 때문에 재기동 대상이 된다.

---

## 22. 배포 시 주의사항

### 22.1 EC2에서 직접 코드 수정 금지

dev 서버는 배포 대상 서버다.  
서버에서 직접 코드 수정 후 배포하면 `git reset --hard`와 `git clean -fd`에 의해 변경사항이 사라질 수 있다.

변경은 로컬 브랜치에서 작업한 뒤 MR을 통해 반영한다.

---

### 22.2 `.env.dev` 값 공유 금지

`Infra/.env.dev`는 실제 dev 환경 변수 파일이다.

주의 사항:

- 실제 secret을 문서에 작성하지 않는다.
- Mattermost, Notion, MR description에 값을 공유하지 않는다.
- 필요한 경우 key 이름만 공유한다.
- 예시 값은 `.env.example`에만 작성한다.

---

### 22.3 배포 전 working tree 정리

배포 전 EC2 repository에 변경사항이 없어야 한다.

```bash
cd ~/armi-dev/app
git status --short
```

출력이 있으면 배포 스크립트가 중단된다.

---

### 22.4 로그는 필요한 만큼만 확인

로그가 길 수 있으므로 전체 로그를 그대로 확인하지 않는다.

자세한 로그 확인 방법은 `Infra/RUNBOOK.md`에서 관리한다.

---

## 23. 관련 문서

| 문서 | 설명 |
|---|---|
| `Infra/README.md` | 전체 인프라 구조 |
| `Infra/RUNBOOK.md` | 운영 점검 명령어 |
| `Infra/REFACTORING.md` | 개선 후보 및 리팩토링 TODO |
| `Infra/scripts/deploy-dev.sh` | 실제 dev 배포 스크립트 |
| `Infra/docker-compose.yml` | dev Docker Compose 설정 |
| `Infra/nginx/conf.d/default.conf` | Nginx 라우팅 설정 |