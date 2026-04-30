#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$HOME/armi-dev/app"
COMPOSE_DIR="$APP_DIR/Infra"
TARGET_BRANCH="${1:-dev}"
ENV_FILE=".env.dev"
BACKEND_SERVICE="backend"
HEALTH_URL="https://k14a208.p.ssafy.io/actuator/health"

echo "========================================"
echo " ARMI dev deploy start"
echo " target branch: $TARGET_BRANCH"
echo "========================================"

echo "[1/7] Move to repository"
cd "$APP_DIR"

echo "[2/7] Check working tree"
if [[ -n "$(git status --porcelain)" ]]; then
  echo "ERROR: Working tree is not clean."
  echo "Commit, stash, or discard local changes before deploy."
  git status --short
  exit 1
fi

echo "[3/7] Sync target branch"
git fetch origin "$TARGET_BRANCH"

if git show-ref --verify --quiet "refs/heads/$TARGET_BRANCH"; then
  git switch "$TARGET_BRANCH"
else
  git switch -c "$TARGET_BRANCH" --track "origin/$TARGET_BRANCH"
fi

git pull --ff-only origin "$TARGET_BRANCH"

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