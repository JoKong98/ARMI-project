#!/usr/bin/env bash
set -e

docker compose -f docker-compose.local.yml logs -f local-postgres local-redis
