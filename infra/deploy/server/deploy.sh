#!/usr/bin/env bash
# Purpose: put the newest version of the workshop branch live, and go back if it does not start.
# Inputs:  the git copy in APP_DIR, its .env.production, and the branch in DEPLOY_BRANCH.
# Output:  running containers, a database backup per deploy, and STATUS_FILE with the result.
# Errors:  a failed version is not tried again; push a new commit to try again.
# Security: runs as root, so only people who may push to the workshop branch can change the server.
# Run by hand: sudo systemctl start trade-lc-deploy     Log: journalctl -u trade-lc-deploy -n 100
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/trade-lc/app}"
STATE_DIR="${STATE_DIR:-/var/lib/trade-lc}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/trade-lc}"
STATUS_FILE="${STATUS_FILE:-/var/www/trade2lc/deploy-status.txt}"
DEPLOY_BRANCH="${DEPLOY_BRANCH:-workshop}"
DOMAIN="${DOMAIN:-trade2lc.iksulalive.com}"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:8090/api/health}"
HEALTH_TRIES="${HEALTH_TRIES:-60}"
HEALTH_WAIT="${HEALTH_WAIT:-5}"
IMAGES="trade-lc-backend trade-lc-frontend"

# Run docker compose with both settings files.
compose() {
  docker compose -f docker-compose.prod.yml -f docker-compose.nginx.yml "$@"
}

# Write one line to the log and to the public status file.
report() {
  echo "$1"
  echo "$(date '+%Y-%m-%d %H:%M:%S %Z') $1" > "$STATUS_FILE"
}

# True when the site answers through the frontend container, the same way the host nginx asks.
healthy() {
  local try
  for ((try = 1; try <= HEALTH_TRIES; try++)); do
    if curl -fs -m 5 -H "Host: $DOMAIN" -H "X-Forwarded-Proto: https" "$HEALTH_URL" > /dev/null; then
      return 0
    fi
    sleep "$HEALTH_WAIT"
  done
  return 1
}

# Save the database before its tables can change; keep the newest 10 files.
backup() {
  local file
  [ -n "$(compose ps -q db)" ] || return 0
  file="$BACKUP_DIR/trade-lc-$(date +%Y%m%d-%H%M%S).dump"
  if ! compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$file"; then
    rm -f "$file"
    return 1
  fi
  ls -1t "$BACKUP_DIR"/trade-lc-*.dump | tail -n +11 | xargs -r rm -f
}

# Give the images another tag, so the running version can be used again. $1 from tag, $2 to tag.
retag() {
  local image
  for image in $IMAGES; do
    docker image inspect "$image:$1" > /dev/null 2>&1 || return 1
    docker tag "$image:$1" "$image:$2"
  done
}

# Build and start the version that is checked out. One build at a time, to save memory.
release() {
  compose build web && compose build frontend && compose up -d --no-build --remove-orphans && healthy
}

# Check the database, worker, PDF service and file store of the live version, and add the lines to the
# status file. A failed check does not undo the deploy: the site is up, and the line says what to fix.
self_check() {
  local lines
  lines="$(compose exec -T web python manage.py self_check || true)"
  printf '%s\n' "$lines" | tee -a "$STATUS_FILE"
}

# Start the version that ran before. $1 is its commit. Database changes are not undone.
go_back() {
  git reset -q --hard "$1"
  retag previous latest && compose up -d --no-build --remove-orphans && healthy
}

# Compare GitHub with this server and deploy when there is something new.
main() {
  local old new live tried
  mkdir -p "$STATE_DIR" "$BACKUP_DIR" "$(dirname "$STATUS_FILE")"
  chmod 700 "$BACKUP_DIR"
  exec 9> "$STATE_DIR/lock"
  flock -n 9 || exit 0
  cd "$APP_DIR"
  git fetch -q origin "+refs/heads/$DEPLOY_BRANCH:refs/remotes/origin/$DEPLOY_BRANCH"
  new="$(git rev-parse "refs/remotes/origin/$DEPLOY_BRANCH")"
  live="$(cat "$STATE_DIR/live" 2> /dev/null || true)"
  tried="$(cat "$STATE_DIR/tried" 2> /dev/null || true)"
  if [ "$new" = "$live" ] || [ "$new" = "$tried" ]; then exit 0; fi

  report "DEPLOYING ${new:0:7}"
  if ! backup; then
    report "FAILED ${new:0:7}: no database backup, so nothing was changed. Trying again in one minute."
    exit 1
  fi
  echo "$new" > "$STATE_DIR/tried"
  old="${live:-$(git rev-parse HEAD)}"
  if [ -n "$live" ]; then retag latest previous; fi
  git reset -q --hard "$new"
  if release; then
    echo "$new" > "$STATE_DIR/live"
    docker image prune -f > /dev/null || true
    docker builder prune -f --filter until=72h > /dev/null || true
    report "LIVE ${new:0:7}"
    self_check
    exit 0
  fi
  compose logs --tail 60 web || true
  if [ -n "$live" ] && go_back "$old"; then
    report "FAILED ${new:0:7}: the version before it, ${old:0:7}, is live again."
  else
    report "FAILED ${new:0:7}: the site is not running. See journalctl -u trade-lc-deploy."
  fi
  exit 1
}

main "$@"
