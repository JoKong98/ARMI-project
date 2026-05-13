# ARMI Dev 운영 점검 Runbook

## 1. 문서 목적

이 문서는 ARMI dev 서버 운영 점검 명령어를 정리한다.

주요 목적은 다음과 같다.
- EC2 dev 서버 상태를 빠르게 확인한다.
- Docker Compose 서비스, Nginx, Backend, PostgreSQL, Redis 상태를 점검한다.
- 각종 장애 및 연결 문제를 디버깅할 수 있는 단계별 확인 순서와 로그 필터링 명령어를 제공한다.
- 로그를 짧고 안전하게 확인하는 기준을 제공한다.

배포 정책 설명은 `Infra/DEPLOY.md`를 참고한다.

---

## 2. EC2 접속

```bash
ssh ubuntu@k14a208.p.ssafy.io
cd ~/armi-dev/app
```

---

## 3. 전체 서비스 상태 확인

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev ps
```

기대 상태는 다음과 같다.
- `nginx` : `Up`
- `frontend-web` : `Up`
- `armi-backend` : `Up`, `healthy`
- `armi-postgres` : `Up`, `healthy`
- `armi-redis` : `Up`, `healthy`
- `armi-pgadmin` : `Up`
- `armi-redisinsight` : `Up`

---

## 4. Compose 최종 렌더링 확인

Compose config 출력은 길기 때문에 파일로 저장한 뒤 핵심만 확인한다.

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev config --no-interpolate > /tmp/armi-compose-config.yml
grep -nE "container_name|image:|build:|ports:|expose:|volumes:|depends_on|healthcheck|networks:|nginx:|backend:|postgres:|redis:|pgadmin:|redisinsight:" /tmp/armi-compose-config.yml
```

PostgreSQL, Redis, pgAdmin, Redis Insight가 host port를 공개하지 않는지 확인한다.

```bash
grep -nA8 -E "^  (postgres|redis|pgadmin|redisinsight):" /tmp/armi-compose-config.yml
```

---

## 5. Nginx 라우팅 확인

```bash
cd ~/armi-dev/app/Infra
grep -nE "server_name|listen|ssl_certificate|ssl_certificate_key|location|proxy_pass|grpc_pass|Upgrade|Connection|try_files|root|actuator|ws|api|pgadmin|redisinsight|auth_basic" nginx/conf.d/default.conf
```

---

## 6. Nginx 설정 문법 확인 및 Reload

설정 문법 확인:
```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev exec nginx nginx -t
```

Nginx reload:
```bash
docker compose --env-file .env.dev exec nginx nginx -s reload
```

---

## 7. Backend health 확인

외부 health 확인:
```bash
curl -i https://k14a208.p.ssafy.io/actuator/health
```

컨테이너 내부 health 확인:
```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev exec backend sh -lc 'wget -qO- http://localhost:8080/actuator/health || curl -s http://localhost:8080/actuator/health'
```

---

## 8. Backend 설정 확인

```bash
cd ~/armi-dev/app/Backend
grep -RniE "datasource|redis|agent|grpc|control|cors|websocket|actuator|flyway|server.port" src/main/resources
```

---

## 9. React build 산출물 확인

```bash
cd ~/armi-dev/app/fromtend/medical-dashboard-web
ls -al dist
test -f dist/index.html && echo "React build output OK" || echo "React build output MISSING"
```

Nginx 컨테이너 내부 확인:
```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev exec nginx sh -lc 'ls -al /usr/share/nginx/html && test -f /usr/share/nginx/html/index.html && echo OK'
```

---

## 10. FE 환경 변수 확인

React 웹의 API/WS URL 설정을 확인한다. 로컬 개발(`npm run dev`) 시에는 `vite.config.ts`의 `server.proxy` 설정을 통해 `/api`, `/ws` 요청이 dev 서버로 전달될 수 있다.

```bash
cd ~/armi-dev/app
grep -RniE "VITE_API_BASE_URL|VITE_ARMI_API_BASE_URL|VITE_WS_URL|VITE_ARMI_WS_URL|DEFAULT_API_BASE_URL|DEFAULT_WS|wss://|ws://|/ws|proxy" \
  fromtend/medical-dashboard-web \
  --exclude-dir=node_modules \
  --exclude-dir=dist \
  2>/dev/null
```

---

## 11. PostgreSQL 상태 확인

상태 및 health 확인:
```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev ps postgres
docker inspect --format='{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' armi-postgres
```

내부 DB 접속 확인:
```bash
docker compose --env-file .env.dev exec postgres sh -lc 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
docker compose --env-file .env.dev exec postgres sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\dt"'
```
**주의**: DB 데이터 조회 시 개인정보나 민감 데이터가 포함될 수 있으므로, 캡처 및 공유 시 개인정보를 가린다.

---

## 12. Redis 상태 확인

상태 및 health 확인:
```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev ps redis
docker inspect --format='{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' armi-redis
```

Redis ping 확인:
```bash
docker compose --env-file .env.dev exec redis sh -lc 'redis-cli -a "$REDIS_PASSWORD" ping'
```

---

## 13. Backend gRPC 포트 확인

현재 Backend gRPC port는 `9090`이다.
서버 포트 리슨 상태 확인:
```bash
ss -lntp | grep 9090 || true
```

---

## 14. Certbot / 인증서 확인

Certbot renewal 설정 및 로그 확인:
```bash
cd ~/armi-dev/app/Infra
ls -al certbot/conf/renewal
ls -al certbot/conf/renewal/k14a208.p.ssafy.io.conf
tail -n 100 certbot/logs/letsencrypt.log
```

---

## 15. 환경 변수 key 확인

값은 출력하지 않고 key만 비교하여 누락이 없는지 확인한다.

```bash
cd ~/armi-dev/app/Infra

echo "=== only in .env.dev ==="
comm -23 <(cut -d= -f1 .env.dev | sort) <(cut -d= -f1 .env.example | sort)

echo "=== only in .env.example ==="
comm -13 <(cut -d= -f1 .env.dev | sort) <(cut -d= -f1 .env.example | sort)
```

**주의사항**:
- `.env.dev` 값은 절대 공유하지 않는다.
- 문서/MR/Mattermost에는 key 이름만 공유한다.
- secret, token, password, private key 값은 절대 출력/붙여넣지 않는다.
- `.env.example`에는 실제 값이 아니라 placeholder만 작성한다.

---

## 16. 로그 확인 원칙

로그는 전체 출력하지 않고 필요한 만큼만 필터링하여 확인한다.
- `--tail=100` : 최근 일부 로그만 확인
- `--since=10m` : 최근 시간 기준 확인
- `grep -iE` : 에러 키워드 필터링

---

## 17. 서비스별 최근 로그 확인

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev logs --tail=100 backend
docker compose --env-file .env.dev logs --tail=100 nginx
docker compose --env-file .env.dev logs --tail=100 postgres
docker compose --env-file .env.dev logs --tail=100 redis
docker compose --env-file .env.dev logs --tail=100 pgadmin
docker compose --env-file .env.dev logs --tail=100 redisinsight
```

---

## 18. 에러 로그 필터링 확인

Backend 에러 로그 필터링:
```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev logs --tail=300 backend | grep -iE "error|exception|failed|timeout|refused|denied|unauthorized|jwt|redis|postgres|agent|grpc"
```

Nginx 에러 로그 필터링:
```bash
docker compose --env-file .env.dev logs --tail=300 nginx | grep -iE "error|emerg|crit|alert|failed|refused|timeout|upstream"
```

---

## 19. 배포 직후 기본 점검 세트

배포 직후에는 아래 순서로 상태를 확인한다.

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev ps
curl -i https://k14a208.p.ssafy.io/actuator/health

docker compose --env-file .env.dev logs --tail=100 backend
docker compose --env-file .env.dev logs --tail=100 nginx
```

---

## 20. React 웹 접속 문제 확인 순서

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev exec nginx sh -lc 'test -f /usr/share/nginx/html/index.html && echo OK'
docker compose --env-file .env.dev logs --tail=100 nginx
```

---

## 21. API 접속 문제 확인 순서

```bash
cd ~/armi-dev/app/Infra
curl -i https://k14a208.p.ssafy.io/actuator/health
docker compose --env-file .env.dev logs --tail=200 backend
docker compose --env-file .env.dev logs --tail=300 nginx | grep -iE "upstream|refused|timeout|502|503|504"
```

---

## 22. WebSocket 접속 문제 확인 순서

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev logs --tail=200 backend | grep -iE "websocket|stomp|unauthorized|forbidden|subscribe|disconnect|error"
docker compose --env-file .env.dev logs --tail=200 nginx | grep -iE "ws|upgrade|websocket|upstream|error"
```

---

## 23. DB 연결 문제 확인 순서

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev logs --tail=300 backend | grep -iE "postgres|jdbc|datasource|hikari|connection|flyway|database"
```

---

## 24. Redis 연결 문제 확인 순서

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev logs --tail=300 backend | grep -iE "redis|lettuce|connection|timeout|auth|NOAUTH|WRONGPASS"
```

---

## 25. Agent 연결 문제 확인 순서

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev logs --tail=300 backend | grep -iE "agent|timeout|connect|refused|unauthorized|internal-token|plan"
```

---

## 26. Control PC / gRPC 연결 문제 확인 순서

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev logs --tail=300 backend | grep -iE "grpc|control|control-pc|9090|deadline|unavailable|UNAVAILABLE"
```

---

## 27. 디스크 사용량 확인

Docker image, volume, log 누적으로 디스크가 찰 수 있다.

```bash
df -h
docker system df
sudo du -h -d 2 /var/lib/docker 2>/dev/null | sort -h | tail -20
```

---

## 28. dev 관리 UI 확인

pgAdmin과 Redis Insight는 외부 host port를 열지 않고 Nginx HTTPS로만 접근한다.

| 도구 | URL | 내부 연결 |
|---|---|---|
| pgAdmin | `https://k14a208.p.ssafy.io/pgadmin/` | PostgreSQL `postgres:5432` |
| Redis Insight | `https://k14a208.p.ssafy.io/redisinsight/` | Redis `redis:6379` |

Basic Auth 파일 생성:

```bash
cd ~/armi-dev/app/Infra
mkdir -p nginx/auth
docker run --rm httpd:2.4-alpine htpasswd -nbB armi-admin 'change-this-password' > nginx/auth/.htpasswd
chmod 640 nginx/auth/.htpasswd
```

`.env.dev`에는 실제 pgAdmin 관리자 계정을 둔다.

```bash
PGADMIN_DEFAULT_EMAIL=팀_공용_관리자_이메일
PGADMIN_DEFAULT_PASSWORD=팀_공용_관리자_비밀번호
```

컨테이너 기동 및 상태 확인:

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev config --no-interpolate
docker compose --env-file .env.dev up -d
docker compose --env-file .env.dev ps
docker compose --env-file .env.dev exec nginx nginx -t
```

Basic Auth 동작 확인:

```bash
curl -I https://k14a208.p.ssafy.io/pgadmin/
curl -I https://k14a208.p.ssafy.io/redisinsight/
```

인증 정보를 주지 않으면 `401 Unauthorized`가 나와야 한다.

pgAdmin PostgreSQL 연결값:

| 항목 | 값 |
|---|---|
| Host name/address | `postgres` |
| Port | `5432` |
| Maintenance database | `.env.dev`의 `POSTGRES_DB` |
| Username | `.env.dev`의 `POSTGRES_USER` |
| Password | `.env.dev`의 `POSTGRES_PASSWORD` |

Redis Insight Redis 연결값:

| 항목 | 값 |
|---|---|
| Host | `redis` |
| Port | `6379` |
| Password | `.env.dev`의 `REDIS_PASSWORD` |

기존 라우팅 회귀 확인:

```bash
curl -i https://k14a208.p.ssafy.io/actuator/health
curl -I https://k14a208.p.ssafy.io/
```

주의사항:
- 두 관리 UI는 dev DB/Redis 데이터 조회, 수정, 삭제가 가능하다.
- 테이블 삭제, bulk update, Redis key 삭제/flush 작업은 실행 전 대상 환경과 key prefix를 다시 확인한다.
- 캡처나 로그 공유 시 개인정보와 민감 데이터를 가린다.

---

## 29. 관련 문서

| 문서 | 설명 |
|---|---|
| `Infra/README.md` | 전체 인프라 구조 |
| `Infra/DEPLOY.md` | dev 배포 절차 |
| `Infra/REFACTORING.md` | 개선 후보 및 리팩토링 TODO |
## Monitoring Quick Checks

Detailed monitoring procedures are in `Infra/docs/MONITORING_RUNBOOK.md`.

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev config --no-interpolate
docker compose --env-file .env.dev ps prometheus grafana loki alloy node-exporter cadvisor postgres-exporter redis-exporter
docker compose --env-file .env.dev exec nginx nginx -t
curl -I https://k14a208.p.ssafy.io/grafana/
```

Grafana must be reachable only through `/grafana/` and must use Grafana login. Nginx Basic Auth is not applied to Grafana.

Prometheus, Loki, Alloy, node-exporter, cAdvisor, postgres-exporter, and redis-exporter must not expose host ports. Use Grafana dashboards and Docker internal service URLs for inspection.

SAFETY_STOP is a metric/log/dashboard signal only. It is intentionally excluded from Critical Alert policy.
