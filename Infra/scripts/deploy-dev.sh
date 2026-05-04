#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$HOME/armi-dev/app"
COMPOSE_DIR="$APP_DIR/Infra"
TARGET_BRANCH="${1:-dev}"
TARGET_BRANCH="${1:-dev}"
ENV_FILE=".env.dev"
BACKEND_SERVICE="backend"
HEALTH_URL="https://k14a208.p.ssafy.io/actuator/health"
HEALTH_CHECK_RETRIES="${HEALTH_CHECK_RETRIES:-20}"
HEALTH_CHECK_INTERVAL_SECONDS="${HEALTH_CHECK_INTERVAL_SECONDS:-5}"

echo "========================================"
echo " ARMI dev deploy start"
echo " Target branch: $TARGET_BRANCH"
echo "========================================"

echo "[1/7] Move to repository"
cd "$APP_DIR"

echo "[2/7] Check working tree"
if [ -n "$(git status --porcelain)" ]; then
  echo "ERROR: working tree has uncommitted changes."
  echo "Please commit, stash, or restore changes before deployment."
  git status --short
  exit 1
fi

echo "[3/7] Sync branch: $TARGET_BRANCH"
GIT_TERMINAL_PROMPT=0 git fetch origin "$TARGET_BRANCH"

if git show-ref --verify --quiet "refs/heads/$TARGET_BRANCH"; then
  git switch "$TARGET_BRANCH"
else
  git switch -c "$TARGET_BRANCH" --track "origin/$TARGET_BRANCH"
fi

git reset --hard "origin/$TARGET_BRANCH"

DEPLOY_SHA="$(git rev-parse HEAD)"
DEPLOY_SHORT_SHA="$(git rev-parse --short HEAD)"
echo "DEPLOY_SHA=$DEPLOY_SHA"
echo "DEPLOY_SHORT_SHA=$DEPLOY_SHORT_SHA"

echo "[4/7] Move to compose directory"
cd "$COMPOSE_DIR"

echo "[5/7] Build Docker images"
docker compose --env-file "$ENV_FILE" build

echo "[6/7] Restart containers"
docker compose --env-file "$ENV_FILE" up -d

echo "[7/7] Check backend health"

BACKEND_CONTAINER_ID="$(docker compose --env-file "$ENV_FILE" ps -q "$BACKEND_SERVICE")"
if [ -z "$BACKEND_CONTAINER_ID" ]; then
  echo "ERROR: backend container not found."
  docker compose --env-file "$ENV_FILE" ps
  exit 1
fi

for attempt in $(seq 1 "$HEALTH_CHECK_RETRIES"); do
  BACKEND_HEALTH_STATUS="$(docker inspect --format='{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$BACKEND_CONTAINER_ID")"
  echo "Docker health attempt ${attempt}/${HEALTH_CHECK_RETRIES}: $BACKEND_HEALTH_STATUS"

  case "$BACKEND_HEALTH_STATUS" in
    healthy)
      break
      ;;
    unhealthy)
      echo "ERROR: backend container is unhealthy."
      echo
      echo "===== docker compose ps ====="
      docker compose --env-file "$ENV_FILE" ps
      echo
      echo "===== backend logs tail ====="
      docker compose --env-file "$ENV_FILE" logs --tail=200 "$BACKEND_SERVICE"
      exit 1
      ;;
    none)
      echo "ERROR: backend container has no Docker healthcheck result."
      echo
      echo "===== docker compose ps ====="
      docker compose --env-file "$ENV_FILE" ps
      echo
      echo "===== backend logs tail ====="
      docker compose --env-file "$ENV_FILE" logs --tail=200 "$BACKEND_SERVICE"
      exit 1
      ;;
    *)
      if [ "$attempt" -eq "$HEALTH_CHECK_RETRIES" ]; then
        echo "ERROR: backend container health did not become healthy."
        echo
        echo "===== docker compose ps ====="
        docker compose --env-file "$ENV_FILE" ps
        echo
        echo "===== backend logs tail ====="
        docker compose --env-file "$ENV_FILE" logs --tail=200 "$BACKEND_SERVICE"
        exit 1
      fi
      sleep "$HEALTH_CHECK_INTERVAL_SECONDS"
      ;;
  esac
done

HEALTH_OK=false

for attempt in $(seq 1 "$HEALTH_CHECK_RETRIES"); do
  echo "Health check attempt ${attempt}/${HEALTH_CHECK_RETRIES}"

  if curl -fsS --max-time 5 "$HEALTH_URL" | grep -qE '"status"[[:space:]]*:[[:space:]]*"UP"'; then
    HEALTH_OK=true
    break
  fi

  sleep "$HEALTH_CHECK_INTERVAL_SECONDS"
done

if [ "$HEALTH_OK" != "true" ]; then
  echo "ERROR: Backend health check failed."
  echo "Health URL: $HEALTH_URL"
  echo
  echo "===== smoke failure patterns ====="
  docker compose --env-file "$ENV_FILE" logs --tail=200 "$BACKEND_SERVICE" | grep -E 'APPLICATION FAILED TO START|FlywayException|PSQLException|RedisConnectionFailureException' || true
  echo
  echo "===== docker compose ps ====="
  docker compose --env-file "$ENV_FILE" ps
  echo
  echo "===== backend logs tail ====="
  docker compose --env-file "$ENV_FILE" logs --tail=200 "$BACKEND_SERVICE"
  exit 1
fi

echo "Backend health check passed."

echo "========================================"
echo " ARMI dev deploy completed"
echo "========================================"