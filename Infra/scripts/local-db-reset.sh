#!/usr/bin/env bash
set -e

docker compose -f docker-compose.local.yml down -v
docker compose -f docker-compose.local.yml up -d
docker compose -f docker-compose.local.yml ps
