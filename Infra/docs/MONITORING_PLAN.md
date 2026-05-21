# ARMI Monitoring MVP Plan

## Scope

This MVP uses Grafana as the single operations dashboard entry point.

- External dashboard path: `/grafana/`
- Grafana auth: Grafana login only
- Grafana anonymous access: disabled
- Grafana sign-up: disabled
- Nginx Basic Auth: not applied to `/grafana/`
- Prometheus, Loki, Alloy, node-exporter, cAdvisor, postgres-exporter, redis-exporter: no external `ports:`
- Prometheus and Loki access: Docker internal network only
- Prometheus metric retention: `PROMETHEUS_RETENTION_TIME`, default `15d`
- Loki log retention: `LOKI_RETENTION_PERIOD`, default `15d`
- Alert channel: Mattermost webhook placeholder via `GRAFANA_MM_WEBHOOK_URL`
- SAFETY_STOP: kept in metrics, logs, and dashboard panels; excluded from Critical Alert policy

Out of scope for this MVP:

- Control PC internal ROS, camera, motor, or custom robot exporters
- OpenTelemetry tracing
- Automatic recovery actions
- Exact heartbeat-based Control PC liveness

## Compose Services

| Service | Container | External port | Purpose |
| --- | --- | --- | --- |
| `prometheus` | `armi-prometheus` | none | Scrapes backend and exporters |
| `grafana` | `armi-grafana` | none | Dashboards and Grafana login |
| `loki` | `armi-loki` | none | Log storage |
| `alloy` | `armi-alloy` | none | Docker log collection |
| `node-exporter` | `armi-node-exporter` | none | Host metrics |
| `cadvisor` | `armi-cadvisor` | none | Container metrics |
| `postgres-exporter` | `armi-postgres-exporter` | none | PostgreSQL metrics |
| `redis-exporter` | `armi-redis-exporter` | none | Redis metrics |

All monitoring services join `armi-dev-network`.

## Scrape Targets

Prometheus scrapes:

- `backend:8080/actuator/prometheus`
- `node-exporter:9100`
- `cadvisor:8080`
- `postgres-exporter:9187`
- `redis-exporter:9121`

Nginx still exposes only `/actuator/health` externally. `/actuator/prometheus` is for Docker internal scrape only.

## Dashboards

Provisioned dashboards:

1. ARMI Overview
2. ARMI Infra Host
3. ARMI Docker Containers
4. ARMI Spring Backend
5. ARMI AI Agent Integration
6. ARMI Control PC Integration
7. ARMI PostgreSQL
8. ARMI Redis
9. ARMI Logs

## Alerts

Prometheus rules are in `Infra/monitoring/prometheus/rules/alerts.yml`.

Critical targets:

- backend down
- postgres exporter down
- redis exporter down
- nginx container missing from cAdvisor
- disk usage over 85%
- backend API 5xx spike
- Agent timeout spike
- Control PC `last_seen` delay

SAFETY_STOP is intentionally not a Critical Alert. It is exposed through `armi_robot_safety_stop_total`, Loki logs, and the Control PC dashboard.

## Control PC Monitoring Basis

Current proto/code does not define `StreamTaskEvents`.

The implemented monitoring path is:

```text
GrpcControlBridgeService.openControlChannel
  -> ControlPcTaskEventProcessor.process(ControlPcTaskEvent)
```

`armi_controlpc_last_seen_timestamp` means the last ControlTaskEvent receive time or the last stream connection update time. It is not an exact heartbeat. Heartbeat-based liveness is a follow-up task.
