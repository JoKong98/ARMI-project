#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$HOME/armi-dev/app"
COMPOSE_DIR="$APP_DIR/Infra"
FRONTEND_DIR="$APP_DIR/fromtend/medical-dashboard-web"

TARGET_BRANCH="${1:-dev}"
ENV_FILE="${ENV_FILE:-.env.dev}"
BACKEND_SERVICE="backend"
FRONTEND_SERVICE="frontend-web"

HEALTH_URL="https://k14a208.p.ssafy.io/actuator/health"
FRONTEND_URL="https://k14a208.p.ssafy.io/"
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
NGINX_CHANGED=false
FULL_DEPLOY=false
DEPLOYABLE_CHANGES=false

echo "[4/8] Detect deployable changes"

if [ -z "$LAST_PROCESSED_SHA" ] || ! git cat-file -e "$LAST_PROCESSED_SHA^{commit}" 2>/dev/null; then
  echo "No previous deploy state found — building all deployable components."
  FULL_DEPLOY=true
  DEPLOYABLE_CHANGES=true
elif [ "$LAST_PROCESSED_SHA" = "$DEPLOY_SHA" ]; then
  echo "No new commits since last processed deploy."
else
  CHANGED="$(git diff --name-only "$LAST_PROCESSED_SHA" "$DEPLOY_SHA")"
  echo "Changed files:"
  echo "$CHANGED"

  while IFS= read -r file; do
    if [[ "$file" == Backend/* ]]; then
      BACKEND_CHANGED=true
      DEPLOYABLE_CHANGES=true
    elif [[ "$file" == fromtend/medical-dashboard-web/* ]]; then
      FRONTEND_CHANGED=true
      DEPLOYABLE_CHANGES=true
    elif [[ "$file" == Infra/nginx/* ]]; then
      NGINX_CHANGED=true
      DEPLOYABLE_CHANGES=true
    elif [[ "$file" == Infra/docker-compose.yml ]] || [[ "$file" == Infra/scripts/* ]]; then
      FULL_DEPLOY=true
      DEPLOYABLE_CHANGES=true
    elif [[ "$file" == ai-agent/* ]]; then
      echo "Notice: ai-agent deploy is external and must be handled separately."
    elif [[ "$file" == fromtend/patient_app/* ]] || [[ "$file" == docs/* ]] || [[ "$file" == *.md ]] || [[ "$file" == .gitlab-ci.yml ]]; then
      # Known skip targets, do nothing
      :
    else
      # Unknown path -> fail-safe full deploy
      FULL_DEPLOY=true
      DEPLOYABLE_CHANGES=true
    fi
  done <<< "$CHANGED"
fi

if [ "$DEPLOYABLE_CHANGES" != "true" ]; then
  echo "No deployable changes detected."
  echo "Skip frontend build, backend build, container restart, nginx reload, and smoke check."
  echo "$DEPLOY_SHA" > "$DEPLOY_STATE_FILE"
  echo "========================================"
  echo " ARMI dev deploy completed - no deployable changes"
  echo " Processed SHA: $DEPLOY_SHORT_SHA"
  echo "========================================"
  exit 0
fi

echo "[5/8] Move to compose directory"
cd "$COMPOSE_DIR"
docker compose --env-file "$ENV_FILE" config > /dev/null

if [ "$FULL_DEPLOY" = "true" ]; then
  echo "[6/8] Full deploy"
  docker compose --env-file "$ENV_FILE" build
  docker compose --env-file "$ENV_FILE" up -d
  docker compose --env-file "$ENV_FILE" exec nginx nginx -t
  docker compose --env-file "$ENV_FILE" restart nginx
else
  if [ "$FRONTEND_CHANGED" = "true" ]; then
    echo "[6/8] Build and up frontend-web Docker image"
    docker compose --env-file "$ENV_FILE" build "$FRONTEND_SERVICE"
    docker compose --env-file "$ENV_FILE" up -d "$FRONTEND_SERVICE"
    docker compose --env-file "$ENV_FILE" exec nginx nginx -t
    docker compose --env-file "$ENV_FILE" restart nginx
  fi

  if [ "$BACKEND_CHANGED" = "true" ]; then
    echo "[6/8] Build and up backend Docker image"
    docker compose --env-file "$ENV_FILE" build "$BACKEND_SERVICE"
    docker compose --env-file "$ENV_FILE" up -d "$BACKEND_SERVICE"

    BACKEND_CONTAINER_ID="$(docker compose --env-file "$ENV_FILE" ps -q "$BACKEND_SERVICE")"
    if [ -n "$BACKEND_CONTAINER_ID" ]; then
      for attempt in $(seq 1 "$HEALTH_CHECK_RETRIES"); do
        BACKEND_HEALTH_STATUS="$(docker inspect --format='{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$BACKEND_CONTAINER_ID")"
        echo "Docker health attempt ${attempt}/${HEALTH_CHECK_RETRIES}: $BACKEND_HEALTH_STATUS"
        if [ "$BACKEND_HEALTH_STATUS" = "healthy" ]; then
          break
        elif [ "$BACKEND_HEALTH_STATUS" = "unhealthy" ] || [ "$BACKEND_HEALTH_STATUS" = "none" ]; then
          echo "ERROR: backend container health failed."
          docker compose --env-file "$ENV_FILE" logs --tail=200 "$BACKEND_SERVICE"
          exit 1
        fi
        sleep "$HEALTH_CHECK_INTERVAL_SECONDS"
      done
    fi
  fi

  if [ "$NGINX_CHANGED" = "true" ] && [ "$FRONTEND_CHANGED" != "true" ] && [ "$FULL_DEPLOY" != "true" ]; then
    echo "[6/8] Nginx configuration changed"
    docker compose --env-file "$ENV_FILE" exec nginx nginx -t
    docker compose --env-file "$ENV_FILE" restart nginx
  fi
fi

echo "[7/8] Smoke check (라우팅 검증)"
sleep 3

echo "Check Frontend Route:"
if ! curl -fsSI "$FRONTEND_URL" | head -n 1; then
  echo "ERROR: frontend route smoke check failed."
  docker compose --env-file "$ENV_FILE" ps
  docker compose --env-file "$ENV_FILE" logs --tail=100 nginx || true
  docker compose --env-file "$ENV_FILE" logs --tail=100 "$FRONTEND_SERVICE" || true
  exit 1
fi

echo "Check Backend Health Route:"
HEALTH_OK=false
for attempt in $(seq 1 "$HEALTH_CHECK_RETRIES"); do
  if curl -fsS --max-time 5 "$HEALTH_URL" | grep -qE '"status"[[:space:]]*:[[:space:]]*"UP"'; then
    HEALTH_OK=true
    break
  fi
  sleep "$HEALTH_CHECK_INTERVAL_SECONDS"
done

if [ "$HEALTH_OK" != "true" ]; then
  echo "ERROR: 배포 직후 라우팅 검증(Smoke check) 실패."
  docker compose --env-file "$ENV_FILE" logs --tail=200 "$BACKEND_SERVICE" || true
  exit 1
fi
echo "Backend health check passed."

echo "[8/8] Update deploy state"
echo "$DEPLOY_SHA" > "$DEPLOY_STATE_FILE"

echo "========================================"
echo " ARMI dev deploy completed"
echo " Processed SHA: $DEPLOY_SHORT_SHA"
echo "========================================"
