# ARMI Dev 운영 점검 Runbook

## 1. 문서 목적

이 문서는 ARMI dev 서버 운영 점검 명령어를 정리한다.

주요 목적은 다음과 같다.

- EC2 dev 서버 상태를 빠르게 확인한다.
- Docker Compose 서비스 상태를 점검한다.
- Nginx, Backend, PostgreSQL, Redis 상태를 확인한다.
- React build 산출물과 WebSocket/API 연결 상태를 확인한다.
- 로그를 짧고 안전하게 확인하는 기준을 제공한다.

전체 인프라 구조는 `Infra/README.md`를 기준으로 한다.  
배포 절차는 `Infra/DEPLOY.md`에서 관리한다.

---

## 2. EC2 접속

```bash
ssh ubuntu@k14a208.p.ssafy.io
cd ~/armi-dev/app
```

기준 경로는 다음과 같다.

| 항목 | 경로 |
|---|---|
| 애플리케이션 루트 | `~/armi-dev/app` |
| Infra 디렉터리 | `~/armi-dev/app/Infra` |
| Backend 디렉터리 | `~/armi-dev/app/Backend` |
| React 웹 디렉터리 | `~/armi-dev/app/fromtend/medical-dashboard-web` |

---

## 3. 전체 서비스 상태 확인

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev ps
```

기대 상태는 다음과 같다.

| 서비스 | 컨테이너 | 기대 상태 |
|---|---|---|
| `nginx` | `nginx` | `Up` |
| `backend` | `armi-backend` | `Up`, `healthy` |
| `postgres` | `armi-postgres` | `Up`, `healthy` |
| `redis` | `armi-redis` | `Up`, `healthy` |

---

## 4. Compose 최종 렌더링 확인

Compose config 출력은 길기 때문에 파일로 저장한 뒤 필요한 부분만 확인한다.

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev config > /tmp/armi-compose-config.yml
```

핵심 항목만 확인한다.

```bash
grep -nE "container_name|image:|build:|ports:|expose:|volumes:|depends_on|healthcheck|networks:|nginx:|backend:|postgres:|redis:" \
  /tmp/armi-compose-config.yml
```

확인 기준은 다음과 같다.

| 항목 | 정상 기준 |
|---|---|
| `nginx` | 외부 `80`, `443` 노출 |
| `backend` | 내부 `8080`, gRPC `9090` |
| `postgres` | 외부 `5432` 직접 노출 없음 |
| `redis` | 외부 `6379` 직접 노출 없음 |
| React dist | Nginx `/usr/share/nginx/html`로 mount |
| healthcheck | backend/postgres/redis healthcheck 존재 |

---

## 5. Nginx 라우팅 확인

```bash
cd ~/armi-dev/app/Infra

grep -nE "server_name|listen|ssl_certificate|ssl_certificate_key|location|proxy_pass|grpc_pass|Upgrade|Connection|try_files|root|actuator|ws|api" \
  nginx/conf.d/default.conf
```

확인 기준은 다음과 같다.

| 항목 | 정상 기준 |
|---|---|
| 도메인 | `k14a208.p.ssafy.io` |
| HTTPS | `listen 443 ssl http2` |
| 인증서 | `/etc/letsencrypt/live/k14a208.p.ssafy.io/` |
| React | `root /usr/share/nginx/html` |
| SPA fallback | `try_files $uri $uri/ /index.html` |
| API | `/api/` → `backend:8080` |
| WebSocket | `/ws` → `backend:8080` |
| WebSocket header | `Upgrade`, `Connection` 설정 |
| gRPC bridge | `grpc_pass grpc://backend:9090` |

---

## 6. Nginx 설정 문법 확인

Nginx 컨테이너 내부에서 설정 문법을 확인한다.

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev exec nginx nginx -t
```

정상 예시는 다음과 같다.

```text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
```

---

## 7. Nginx reload

Nginx 설정 또는 React 정적 파일 반영이 필요하면 reload한다.

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev exec nginx nginx -s reload
```

---

## 8. Backend health 확인

외부에서 Backend health를 확인한다.

```bash
curl -i https://k14a208.p.ssafy.io/actuator/health
```

정상 응답 예시는 다음과 같다.

```json
{
  "status": "UP"
}
```

컨테이너 내부 health도 확인할 수 있다.

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev exec backend sh -lc \
  'wget -qO- http://localhost:8080/actuator/health || curl -s http://localhost:8080/actuator/health'
```

---

## 9. Backend 설정 확인

Backend 설정 파일 목록을 확인한다.

```bash
cd ~/armi-dev/app/Backend

find src/main/resources -maxdepth 2 -type f | sort
```

주요 설정 키워드를 확인한다.

```bash
grep -RniE "datasource|redis|agent|grpc|control|cors|websocket|actuator|flyway|server.port" \
  src/main/resources
```

확인 기준은 다음과 같다.

| 항목 | 정상 기준 |
|---|---|
| DB host | dev 기준 `postgres` |
| Redis host | dev 기준 `redis` |
| Backend HTTP port | `8080` |
| Backend gRPC port | `9090` |
| Flyway | dev 기준 enabled |
| Actuator exposure | health 중심 |
| Agent URL | `.env.dev`의 `AGENT_BASE_URL` 기준 |
| Control PC | `.env.dev`의 `CONTROL_PC_ADDRESS` 기준 |

---

## 10. React build 산출물 확인

```bash
cd ~/armi-dev/app/fromtend/medical-dashboard-web

ls -al dist
test -f dist/index.html && echo "React build output OK" || echo "React build output MISSING"
```

정상 기준은 다음과 같다.

```text
React build output OK
```

Nginx 컨테이너 내부에서도 확인한다.

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev exec nginx sh -lc \
  'ls -al /usr/share/nginx/html && test -f /usr/share/nginx/html/index.html && echo OK'
```

정상 기준은 다음과 같다.

```text
OK
```

---

## 11. FE 환경 변수 확인

React 웹의 API/WS URL 설정을 확인한다.

```bash
cd ~/armi-dev/app

grep -RniE "VITE_API_BASE_URL|VITE_ARMI_API_BASE_URL|VITE_WS_URL|VITE_ARMI_WS_URL|DEFAULT_API_BASE_URL|DEFAULT_WS|wss://|ws://|/ws" \
  fromtend/medical-dashboard-web \
  --exclude-dir=node_modules \
  --exclude-dir=dist \
  2>/dev/null
```

확인 기준은 다음과 같다.

| 항목 | 정상 기준 |
|---|---|
| API URL | `https://k14a208.p.ssafy.io` |
| WebSocket URL | `wss://k14a208.p.ssafy.io/ws` |
| HTTPS 환경 | `ws://` 대신 `wss://` 사용 |

---

## 12. PostgreSQL 상태 확인

컨테이너 상태를 확인한다.

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev ps postgres
```

PostgreSQL health가 `healthy`인지 확인한다.

```bash
docker inspect --format='{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' armi-postgres
```

컨테이너 내부에서 DB 접속을 확인한다.

```bash
docker compose --env-file .env.dev exec postgres sh -lc \
  'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

테이블 목록 확인이 필요하면 다음을 사용한다.

```bash
docker compose --env-file .env.dev exec postgres sh -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\dt"'
```

주의:

- DB 데이터 조회 시 개인정보나 민감 데이터가 포함될 수 있다.
- 캡처 공유 시 환자명, 토큰, 비밀번호, 개인정보를 가린다.

---

## 13. Redis 상태 확인

컨테이너 상태를 확인한다.

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev ps redis
```

Redis health가 `healthy`인지 확인한다.

```bash
docker inspect --format='{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' armi-redis
```

Redis ping을 확인한다.

```bash
docker compose --env-file .env.dev exec redis sh -lc \
  'redis-cli -a "$REDIS_PASSWORD" ping'
```

정상 응답은 다음과 같다.

```text
PONG
```

키 목록 확인은 필요한 경우에만 제한적으로 수행한다.

```bash
docker compose --env-file .env.dev exec redis sh -lc \
  'redis-cli -a "$REDIS_PASSWORD" --scan --pattern "mission_state:*" | head'
```

주의:

- Redis 전체 key scan은 부하가 될 수 있다.
- 운영 중에는 패턴을 제한하고 `head`를 사용한다.

---

## 14. Backend gRPC 포트 확인

현재 Backend gRPC port는 `9090`이다.

외부 포트 매핑 확인:

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev ps backend
```

서버에서 포트 리슨 상태 확인:

```bash
ss -lntp | grep 9090 || true
```

Nginx gRPC bridge 설정 확인:

```bash
grep -nE "parametric_arm.control.v1.ControlBridgeService|grpc_pass|9090" \
  ~/armi-dev/app/Infra/nginx/conf.d/default.conf
```

---

## 15. Certbot / 인증서 확인

Certbot renewal 설정 확인:

```bash
cd ~/armi-dev/app/Infra

ls -al certbot/conf/renewal
```

도메인 인증서 설정 확인:

```bash
ls -al certbot/conf/renewal/k14a208.p.ssafy.io.conf
```

Certbot 로그 확인:

```bash
ls -al certbot/logs
tail -n 100 certbot/logs/letsencrypt.log
```

주의:

- `certbot/conf/live`, `certbot/conf/archive`, `certbot/conf/accounts`는 권한 문제로 일반 ubuntu 사용자에게 `Permission denied`가 발생할 수 있다.
- 인증서 private key 내용을 출력하거나 공유하지 않는다.

---
## 16. 환경 변수 key 확인

값은 출력하지 않고 key만 확인한다.

```bash
cd ~/armi-dev/app/Infra

echo "=== .env.dev keys ==="
cut -d= -f1 .env.dev | sort

echo "=== .env.example keys ==="
cut -d= -f1 .env.example | sort
```

두 파일의 key 차이를 확인하려면 다음을 사용한다.

```bash
cd ~/armi-dev/app/Infra

echo "=== only in .env.dev ==="
comm -23 <(cut -d= -f1 .env.dev | sort) <(cut -d= -f1 .env.example | sort)

echo "=== only in .env.example ==="
comm -13 <(cut -d= -f1 .env.dev | sort) <(cut -d= -f1 .env.example | sort)
```

주의:

- `.env.dev` 값은 공유하지 않는다.
- 문서/MR/Mattermost에는 key 이름만 공유한다.
- secret, token, password, private key 값은 절대 붙여넣지 않는다.
- `.env.example`에는 실제 값이 아니라 placeholder만 작성한다.
---

## 17. 로그 확인 원칙

로그는 전체 출력하지 않고 필요한 만큼만 확인한다.

권장 방식:

| 방식 | 용도 |
|---|---|
| `--tail=100` | 최근 일부 로그만 확인 |
| `--since=10m` | 최근 시간 기준 확인 |
| `grep -iE` | 에러 키워드 필터링 |

비권장 방식:

```bash
docker compose --env-file .env.dev logs backend
docker compose --env-file .env.dev config
```

위 명령은 출력이 너무 길어질 수 있다.

---

## 18. 서비스별 최근 로그 확인

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev logs --tail=100 backend
docker compose --env-file .env.dev logs --tail=100 nginx
docker compose --env-file .env.dev logs --tail=100 postgres
docker compose --env-file .env.dev logs --tail=100 redis
```

최근 10분 로그만 확인:

```bash
docker compose --env-file .env.dev logs --since=10m backend
docker compose --env-file .env.dev logs --since=10m nginx
```

---

## 19. Backend 에러 로그 필터링

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev logs --tail=300 backend \
  | grep -iE "error|exception|failed|timeout|refused|denied|unauthorized|jwt|redis|postgres|agent|grpc"
```

Nginx 에러 로그 필터링:

```bash
docker compose --env-file .env.dev logs --tail=300 nginx \
  | grep -iE "error|emerg|crit|alert|failed|refused|timeout|upstream"
```

---

## 20. 배포 직후 점검 순서

배포 직후에는 아래 순서로 확인한다.

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev ps
curl -i https://k14a208.p.ssafy.io/actuator/health

docker compose --env-file .env.dev logs --tail=100 backend
docker compose --env-file .env.dev logs --tail=100 nginx
```

확인 기준:

| 항목 | 정상 기준 |
|---|---|
| backend | `Up`, `healthy` |
| postgres | `Up`, `healthy` |
| redis | `Up`, `healthy` |
| nginx | `Up` |
| actuator health | `UP` |
| backend logs | startup error 없음 |
| nginx logs | upstream error 없음 |

---

## 21. React 웹 접속 문제 확인 순서

React 웹 접속에 문제가 있으면 다음 순서로 확인한다.

### 21.1 dist 존재 확인

```bash
cd ~/armi-dev/app/fromtend/medical-dashboard-web

test -f dist/index.html && echo "React build output OK" || echo "React build output MISSING"
```

### 21.2 Nginx 내부 mount 확인

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev exec nginx sh -lc \
  'test -f /usr/share/nginx/html/index.html && echo OK'
```

### 21.3 Nginx 라우팅 확인

```bash
curl -I https://k14a208.p.ssafy.io
```

### 21.4 Nginx 로그 확인

```bash
docker compose --env-file .env.dev logs --tail=100 nginx
```

---

## 22. API 접속 문제 확인 순서

API 접속에 문제가 있으면 다음 순서로 확인한다.

### 22.1 외부 health 확인

```bash
curl -i https://k14a208.p.ssafy.io/actuator/health
```

### 22.2 Backend 컨테이너 health 확인

```bash
cd ~/armi-dev/app/Infra

docker inspect --format='{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' armi-backend
```

### 22.3 Backend 로그 확인

```bash
docker compose --env-file .env.dev logs --tail=200 backend
```

### 22.4 Nginx upstream 에러 확인

```bash
docker compose --env-file .env.dev logs --tail=300 nginx \
  | grep -iE "upstream|refused|timeout|502|503|504"
```

---

## 23. WebSocket 접속 문제 확인 순서

WebSocket 접속 문제가 있으면 다음을 확인한다.

### 23.1 Nginx `/ws` 설정 확인

```bash
cd ~/armi-dev/app/Infra

grep -nE "location /ws|Upgrade|Connection|proxy_read_timeout|proxy_send_timeout|proxy_buffering" \
  nginx/conf.d/default.conf
```

### 23.2 FE WebSocket URL 확인

```bash
cd ~/armi-dev/app

grep -RniE "VITE_WS_URL|VITE_ARMI_WS_URL|wss://|ws://|/ws" \
  fromtend/medical-dashboard-web fromtend/patient_app/lib \
  --exclude-dir=node_modules \
  --exclude-dir=dist \
  2>/dev/null
```

### 23.3 로그 확인

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev logs --tail=200 backend \
  | grep -iE "websocket|stomp|unauthorized|forbidden|subscribe|disconnect|error"

docker compose --env-file .env.dev logs --tail=200 nginx \
  | grep -iE "ws|upgrade|websocket|upstream|error"
```

확인 기준:

| 항목 | 정상 기준 |
|---|---|
| HTTPS 환경 | `wss://` 사용 |
| Nginx | Upgrade/Connection header 설정 |
| Spring | `/ws`, `/ws/**` handshake 허용 |
| FE/App | WebSocket URL이 `/ws`로 연결 |

---

## 24. DB 연결 문제 확인 순서

Backend에서 DB 연결 오류가 발생하면 다음을 확인한다.

### 24.1 PostgreSQL 컨테이너 상태

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev ps postgres
```

### 24.2 PostgreSQL health

```bash
docker inspect --format='{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' armi-postgres
```

### 24.3 Backend datasource 설정

```bash
cd ~/armi-dev/app/Backend

grep -RniE "datasource|DB_HOST|DB_PORT|DB_NAME|DB_USERNAME" src/main/resources
```

### 24.4 Backend DB 에러 로그

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev logs --tail=300 backend \
  | grep -iE "postgres|jdbc|datasource|hikari|connection|flyway|database"
```

---

## 25. Redis 연결 문제 확인 순서

Backend에서 Redis 연결 오류가 발생하면 다음을 확인한다.

### 25.1 Redis 컨테이너 상태

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev ps redis
```

### 25.2 Redis ping

```bash
docker compose --env-file .env.dev exec redis sh -lc \
  'redis-cli -a "$REDIS_PASSWORD" ping'
```

### 25.3 Backend Redis 설정

```bash
cd ~/armi-dev/app/Backend

grep -RniE "redis|REDIS_HOST|REDIS_PORT|REDIS_PASSWORD" src/main/resources
```

### 25.4 Backend Redis 에러 로그

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev logs --tail=300 backend \
  | grep -iE "redis|lettuce|connection|timeout|auth|NOAUTH|WRONGPASS"
```

---

## 26. Agent 연결 문제 확인 순서

Backend에서 Agent 연결 오류가 발생하면 다음을 확인한다.

### 26.1 Agent 설정 확인

값은 노출하지 않고 key 중심으로 확인한다.

```bash
cd ~/armi-dev/app/Infra

grep -nE "AGENT_BASE_URL|AGENT_OUTBOUND_TOKEN|AGENT_INBOUND_TOKEN|AGENT_CONNECT_TIMEOUT|AGENT_READ_TIMEOUT" \
  .env.example .env.dev
```

### 26.2 Backend Agent 설정 확인

```bash
cd ~/armi-dev/app/Backend

grep -RniE "agent|AGENT_BASE_URL|AGENT_OUTBOUND_TOKEN|AGENT_INBOUND_TOKEN" src/main/resources
```

### 26.3 Backend Agent 에러 로그

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev logs --tail=300 backend \
  | grep -iE "agent|timeout|connect|refused|unauthorized|internal-token|plan"
```

---

## 27. Control PC / gRPC 연결 문제 확인 순서

Control PC 또는 gRPC 연결 문제가 있으면 다음을 확인한다.

### 27.1 Backend gRPC 설정 확인

```bash
cd ~/armi-dev/app/Backend

grep -RniE "control-pc|CONTROL_PC|grpc|GRPC_SERVER_PORT" src/main/resources
```

### 27.2 Backend gRPC port 확인

```bash
ss -lntp | grep 9090 || true
```

### 27.3 Nginx gRPC bridge 확인

```bash
cd ~/armi-dev/app/Infra

grep -nE "parametric_arm.control.v1.ControlBridgeService|grpc_pass|9090" \
  nginx/conf.d/default.conf
```

### 27.4 Backend gRPC 로그 확인

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev logs --tail=300 backend \
  | grep -iE "grpc|control|control-pc|9090|deadline|unavailable|UNAVAILABLE"
```

---

## 28. 디스크 사용량 확인

Docker image, volume, log 누적으로 디스크가 찰 수 있다.

```bash
df -h
```

Docker 사용량 확인:

```bash
docker system df
```

큰 로그 파일 확인:

```bash
sudo du -h -d 2 /var/lib/docker 2>/dev/null | sort -h | tail -20
```

주의:

- `docker system prune`은 신중하게 사용한다.
- volume 삭제는 DB 데이터 유실 위험이 있다.
- `docker compose down -v`는 dev DB/Redis 데이터를 삭제할 수 있으므로 임의 실행하지 않는다.

---

## 29. 자주 쓰는 짧은 점검 세트

### 29.1 전체 상태 빠른 확인

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev ps
curl -s https://k14a208.p.ssafy.io/actuator/health
```

### 29.2 Backend 문제 빠른 확인

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev ps backend
docker compose --env-file .env.dev logs --tail=100 backend
```

### 29.3 Nginx 문제 빠른 확인

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev ps nginx
docker compose --env-file .env.dev exec nginx nginx -t
docker compose --env-file .env.dev logs --tail=100 nginx
```

### 29.4 React 정적 파일 빠른 확인

```bash
cd ~/armi-dev/app/Infra

docker compose --env-file .env.dev exec nginx sh -lc \
  'test -f /usr/share/nginx/html/index.html && echo OK || echo MISSING'
```

---

## 30. 관련 문서

| 문서 | 설명 |
|---|---|
| `Infra/README.md` | 전체 인프라 구조 |
| `Infra/DEPLOY.md` | dev 배포 절차 |
| `Infra/REFACTORING.md` | 개선 후보 및 리팩토링 TODO |
| `Infra/docker-compose.yml` | dev Docker Compose 설정 |
| `Infra/nginx/conf.d/default.conf` | Nginx 라우팅 설정 |
| `Infra/scripts/deploy-dev.sh` | dev 배포 스크립트 |