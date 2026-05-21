# ARMI Monitoring Runbook

## Required Env Keys

Before running compose config, confirm key existence without printing values:

```bash
cd ~/armi-dev/app/Infra
grep -q '^GRAFANA_ADMIN_USER=' .env.dev || echo 'missing: GRAFANA_ADMIN_USER'
grep -q '^GRAFANA_ADMIN_PASSWORD=' .env.dev || echo 'missing: GRAFANA_ADMIN_PASSWORD'
grep -q '^GRAFANA_ROOT_URL=' .env.dev || echo 'missing: GRAFANA_ROOT_URL'
grep -q '^PROMETHEUS_RETENTION_TIME=' .env.dev || echo 'missing: PROMETHEUS_RETENTION_TIME'
grep -q '^LOKI_RETENTION_PERIOD=' .env.dev || echo 'missing: LOKI_RETENTION_PERIOD'
grep -q '^GRAFANA_MM_WEBHOOK_URL=' .env.dev || echo 'missing optional: GRAFANA_MM_WEBHOOK_URL'
```

Do not print `.env.dev` values.

## Config Validation

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev config --no-interpolate
docker compose --env-file .env.dev exec nginx nginx -t
```

## Start Monitoring Services

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev up -d prometheus grafana loki alloy node-exporter cadvisor postgres-exporter redis-exporter
docker compose --env-file .env.dev restart nginx
```

Do not expose Prometheus, Loki, Alloy, or exporters with host `ports:`.

## Access

- Grafana: `https://k14a208.p.ssafy.io/grafana/`
- Prometheus: Docker internal only, `http://prometheus:9090`
- Loki: Docker internal only, `http://loki:3100`

Grafana uses its own login. Nginx Basic Auth is not applied to `/grafana/`.

## Health Checks

```bash
cd ~/armi-dev/app/Infra
docker compose --env-file .env.dev ps prometheus grafana loki alloy node-exporter cadvisor postgres-exporter redis-exporter
curl -i https://k14a208.p.ssafy.io/actuator/health
curl -I https://k14a208.p.ssafy.io/grafana/
```

Backend Prometheus endpoint is internal:

```bash
docker compose --env-file .env.dev exec prometheus wget -qO- http://backend:8080/actuator/prometheus | grep '^armi_'
```

## Grafana Checks

1. Login at `/grafana/` with `GRAFANA_ADMIN_USER` and `GRAFANA_ADMIN_PASSWORD`.
2. Confirm datasources: Prometheus and Loki.
3. Confirm folder `ARMI` contains all 9 dashboards.
4. Open `ARMI Logs` and run:

```logql
{env="dev", app=~"backend|nginx|postgres|redis|grafana"}
```

## Alert Checks

Prometheus rules are loaded from `Infra/monitoring/prometheus/rules/alerts.yml`.

Grafana Mattermost contact point is provisioned with `GRAFANA_MM_WEBHOOK_URL`. Use a real value in `.env.dev` before alert delivery testing.

Alert triage order:

1. Open ARMI Overview.
2. Check service `up` panels.
3. Check Docker container dashboard for missing or restarting containers.
4. Check ARMI Logs for the affected `app` label.
5. For Backend/Agent issues, check `ARMI Spring Backend` and `ARMI AI Agent Integration`.
6. For Control PC issues, check `ARMI Control PC Integration` and backend logs containing `grpc` or `Control PC`.

## Docker Socket Risk

Alloy reads Docker logs through `/var/run/docker.sock:ro`. This is still security-sensitive because Docker socket access can reveal container metadata and logs. Keep Alloy internal, do not expose an Alloy port, and restrict host access to deployment operators.

## Follow-Up

- Add exact Control PC heartbeat metric when the protocol supports heartbeat events.
- Tune alert thresholds after observing real traffic.
- Add Grafana notification policy routing if multiple contact points are needed.
