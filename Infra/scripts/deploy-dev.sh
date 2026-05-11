#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$HOME/armi-dev/app"
COMPOSE_DIR="$APP_DIR/Infra"
FRONTEND_DIR="$APP_DIR/fromtend/medical-dashboard-web"

TARGET_BRANCH="${1:-dev}"
ENV_FILE="${ENV_FILE:-.env.dev}"
BACKEND_SERVICE="backend"

HEALTH_URL="https://k14a208.p.ssafy.io/actuator/health"
HEALTH_CHECK_RETRIES="${HEALTH_CHECK_RETRIES:-20}"
HEALTH_CHECK_INTERVAL_SECONDS="${HEALTH_CHECK_INTERVAL_SECONDS:-5}"

DEPLOY_STATE_DIR="${DEPLOY_STATE_DIR:-$HOME/armi-dev/.deploy-state}"
DEPLOY_STATE_FILE="$DEPLOY_STATE_DIR/${TARGET_BRANCH}.last-processed-sha"

echo "========================================"
echo " ARMI dev deploy start"
echo " Target branch: $TARGET_BRANCH"
echo " Env file: $ENV_FILE"
echo "========================================"

echo "[1/8] Move to repository"
cd "$APP_DIR"

echo "[2/8] Check working tree"
if [ -n "$(git status --porcelain)" ]; then
  echo "ERROR: working tree has uncommitted changes."
  echo "Please commit, stash, or restore changes before deployment."
  git status --short
  exit 1
fi

echo "[3/8] Sync branch: $TARGET_BRANCH"
GIT_TERMINAL_PROMPT=0 git fetch origin "$TARGET_BRANCH"

if git show-ref --verify --quiet "refs/heads/$TARGET_BRANCH"; then
  git switch "$TARGET_BRANCH"
else
  git switch -c "$TARGET_BRANCH" --track "origin/$TARGET_BRANCH"
fi

git reset --hard "origin/$TARGET_BRANCH"
git clean -fd

DEPLOY_SHA="$(git rev-parse HEAD)"
DEPLOY_SHORT_SHA="$(git rev-parse --short HEAD)"

echo "DEPLOY_SHA=$DEPLOY_SHA"
echo "DEPLOY_SHORT_SHA=$DEPLOY_SHORT_SHA"

mkdir -p "$DEPLOY_STATE_DIR"

LAST_PROCESSED_SHA=""
if [ -f "$DEPLOY_STATE_FILE" ]; then
  LAST_PROCESSED_SHA="$(cat "$DEPLOY_STATE_FILE" 2>/dev/null || true)"
fi

echo "LAST_PROCESSED_SHA=${LAST_PROCESSED_SHA:-none}"

BACKEND_CHANGED=false
FRONTEND_CHANGED=false

echo "[4/8] Detect deployable changes"

if [ -z "$LAST_PROCESSED_SHA" ]; then
  echo "No previous deploy state found — building all deployable components."
  BACKEND_CHANGED=true
  FRONTEND_CHANGED=true
elif ! git cat-file -e "$LAST_PROCESSED_SHA^{commit}" 2>/dev/null; then
  echo "Previous deploy state commit is not available — building all deployable components."
  BACKEND_CHANGED=true
  FRONTEND_CHANGED=true
elif [ "$LAST_PROCESSED_SHA" = "$DEPLOY_SHA" ]; then
  echo "No new commits since last processed deploy."
else
  CHANGED="$(git diff --name-only "$LAST_PROCESSED_SHA" "$DEPLOY_SHA")"

  echo "Changed files:"
  echo "$CHANGED"

  echo "$CHANGED" | grep -q "^Backend/" && BACKEND_CHANGED=true || true
  echo "$CHANGED" | grep -q "^fromtend/medical-dashboard-web/" && FRONTEND_CHANGED=true || true
  echo "$CHANGED" | grep -q "^Infra/" && BACKEND_CHANGED=true || true
fi

echo "BACKEND_CHANGED=$BACKEND_CHANGED"
echo "FRONTEND_CHANGED=$FRONTEND_CHANGED"

if [ "$BACKEND_CHANGED" != "true" ] && [ "$FRONTEND_CHANGED" != "true" ]; then
  echo "No deployable changes detected."
  echo "Skip frontend build, backend build, container restart, nginx reload, and health check."

  echo "$DEPLOY_SHA" > "$DEPLOY_STATE_FILE"

  echo "========================================"
  echo " ARMI dev deploy completed - no deployable changes"
  echo " Processed SHA: $DEPLOY_SHORT_SHA"
  echo "========================================"
  exit 0
fi

echo "[5/8] Move to compose directory"
cd "$COMPOSE_DIR"

if [ "$FRONTEND_CHANGED" = "true" ]; then
  echo "[5.5/8] Build frontend web"
  cd "$FRONTEND_DIR"

  npm ci --prefer-offline
  npm run build

  cd "$COMPOSE_DIR"
else
  echo "[5.5/8] Skip frontend web build"
fi

if [ "$BACKEND_CHANGED" = "true" ]; then
  echo "[6/8] Build backend Docker image"
  docker compose --env-file "$ENV_FILE" build "$BACKEND_SERVICE"

  echo "[6.5/8] Restart containers"
  docker compose --env-file "$ENV_FILE" up -d --remove-orphans
else
  echo "[6/8] Skip backend Docker image build"
  echo "[6.5/8] Skip container restart"
fi

echo "[7/8] Reload nginx"
docker compose --env-file "$ENV_FILE" exec nginx nginx -s reload

echo "[8/8] Check backend health"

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
  docker compose --env-file "$ENV_FILE" logs --tail=200 "$BACKEND_SERVICE" \
    | grep -E 'APPLICATION FAILED TO START|FlywayException|PSQLException|RedisConnectionFailureException' || true
  echo
  echo "===== docker compose ps ====="
  docker compose --env-file "$ENV_FILE" ps
  echo
  echo "===== backend logs tail ====="
  docker compose --env-file "$ENV_FILE" logs --tail=200 "$BACKEND_SERVICE"
  exit 1
fi

echo "Backend health check passed."

echo "$DEPLOY_SHA" > "$DEPLOY_STATE_FILE"

echo "========================================"
echo " ARMI dev deploy completed"
echo " Processed SHA: $DEPLOY_SHORT_SHA"
echo "========================================"