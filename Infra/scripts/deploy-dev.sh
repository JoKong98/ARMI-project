#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$HOME/armi-dev/app"
COMPOSE_DIR="$APP_DIR/Infra"
TARGET_BRANCH="dev-infra"
ENV_FILE=".env.dev"
BACKEND_SERVICE="backend"
HEALTH_URL="https://k14a208.p.ssafy.io/actuator/health"

echo "========================================"
echo " ARMI dev deploy start"
echo "========================================"

echo "[1/7] Move to repository"
cd "$APP_DIR"

echo "[2/7] Check current branch"
git branch --show-current

echo "[3/7] Pull latest code"
git pull origin "$TARGET_BRANCH"

echo "[4/7] Move to compose directory"
cd "$COMPOSE_DIR"

echo "[5/7] Build Docker images"
docker compose --env-file "$ENV_FILE" build

echo "[6/7] Restart containers"
docker compose --env-file "$ENV_FILE" up -d

echo "[7/7] Check container status"
docker compose --env-file "$ENV_FILE" ps

echo "========================================"
echo " Backend logs"
echo "========================================"
docker compose --env-file "$ENV_FILE" logs --tail=100 "$BACKEND_SERVICE"

echo "========================================"
echo " Health check"
echo "========================================"
curl -fsS "$HEALTH_URL"
echo

echo "========================================"
echo " ARMI dev deploy completed"
echo "========================================"
