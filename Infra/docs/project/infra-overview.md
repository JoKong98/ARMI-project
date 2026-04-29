# Infrastructure Overview

This document is a compact context file for Infra work in this repository.

## Repository Services
- `Backend/`: Spring Boot application
- `ai-agent/`: FastAPI and LangGraph based agent service
- `Infra/`: Docker Compose and Nginx based environment configuration

## Current Dev Deployment Shape
- External traffic enters through Nginx on ports `80` and `443`.
- HTTPS traffic is terminated at Nginx.
- Nginx proxies application traffic to the Spring Boot backend container on internal port `8080`.
- Spring Boot connects to PostgreSQL and Redis over the internal Docker network.

## Current Dev Compose Services
- `nginx`
- `backend`
- `postgres`
- `redis`
- `certbot` via profile

Source file:
- `Infra/docker-compose.yml`

## Spring Boot Dev Runtime Assumptions
- Active profile for container deployment: `dev`
- Dev profile file: `Backend/src/main/resources/application-dev.yml`
- Database host expectation: `postgres`
- Redis host expectation: `redis`
- Health endpoint used for container verification: `/actuator/health`

## Nginx Dev Entry Point
- Config file: `Infra/nginx/conf.d/default.conf`
- HTTP requests redirect to HTTPS.
- HTTPS requests are proxied to `backend:8080`.
- Forwarded headers currently set:
  - `Host`
  - `X-Real-IP`
  - `X-Forwarded-For`
  - `X-Forwarded-Proto`

## Local Development Notes
- Local PostgreSQL and Redis compose file:
  - `Infra/docker-compose.local.yml`
- Local helper scripts:
  - `Infra/scripts/local-db-up.sh`
  - `Infra/scripts/local-db-down.sh`
  - `Infra/scripts/local-db-reset.sh`
  - `Infra/scripts/local-db-logs.sh`
- Backend local example config:
  - `Backend/src/main/resources/application-local.example.yml`

## Documentation Security Rules
- Do not store secrets, private keys, real passwords, or live environment values here.
- Avoid server-specific sensitive identifiers unless they are already intentionally public.
- Prefer placeholders and structural explanations over operationally sensitive detail.

## Deployment Status Guidance
- `configuration added` means files and runtime wiring are prepared in the repository.
- `deployment verified` means the target environment actually completed:
  - `docker compose up -d --build`
  - container health checks
  - backend startup log review
  - external or internal health endpoint verification

Do not use `deployment complete` for dev infrastructure work unless runtime verification was performed on the target server.

## Open Questions To Keep Updated
- Whether `ai-agent` is included in the shared dev deployment path or managed separately.
- Exact branch and MR policy for Infra changes.
- Expected rollback procedure for dev deployment failures.
