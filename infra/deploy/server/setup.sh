#!/usr/bin/env bash
# Purpose: prepare the workshop server once. After this, every push to the workshop branch goes live by itself.
# Inputs:  this git copy in /opt/trade-lc/app; DNS of the domain already pointing at this server.
# Output:  Docker, .env.production with new secrets, the nginx site, the HTTPS certificate, the deploy timer.
# Errors:  stops at the first problem; safe to run again. It never overwrites .env.production.
# Scope:   adds one nginx site of its own. It does not touch the other sites, databases or ports.
# Run:     sudo bash /opt/trade-lc/app/infra/deploy/server/setup.sh
set -euo pipefail

APP_DIR=/opt/trade-lc/app
DOMAIN=trade2lc.iksulalive.com
HERE="$APP_DIR/infra/deploy/server"
SITE=/etc/nginx/sites-available/trade2lc
ENV_FILE="$APP_DIR/.env.production"

# Install Docker from Ubuntu. needrestart only lists: it must not restart the other projects.
install_docker() {
  if docker compose version > /dev/null 2>&1; then return 0; fi
  export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l
  apt-get update -q
  apt-get install -y -q --no-upgrade docker.io docker-compose-v2 docker-buildx
  systemctl enable --now docker
}

# Set one value in the settings file. $1 name, $2 value.
set_env() {
  sed -i "s|^$1=.*|$1=$2|" "$ENV_FILE"
}

# Make the settings file with new random secrets. They stay on this server.
make_env() {
  local db_password
  if [ -f "$ENV_FILE" ]; then return 0; fi
  db_password="$(openssl rand -hex 32)"
  install -m 600 "$APP_DIR/.env.production.example" "$ENV_FILE"
  set_env APP_DOMAIN "$DOMAIN"
  set_env DJANGO_ALLOWED_HOSTS "$DOMAIN"
  set_env DJANGO_CSRF_TRUSTED_ORIGINS "https://$DOMAIN"
  set_env DJANGO_SECRET_KEY "$(openssl rand -hex 32)"
  set_env POSTGRES_PASSWORD "$db_password"
  set_env DATABASE_URL "postgres://trade_lc:$db_password@db:5432/trade_lc"
  set_env WEB_CONCURRENCY 2
  # Workshop only: user name and password sign-in, until Microsoft sign-in is set up.
  set_env DEMO_SIGN_IN true
}

# Put our nginx site in place. A faulty site is taken out again, so the other sites keep working. $1 file.
use_site() {
  install -m 644 "$HERE/$1" "$SITE"
  ln -sfn "$SITE" /etc/nginx/sites-enabled/trade2lc
  if ! nginx -t; then
    rm -f /etc/nginx/sites-enabled/trade2lc
    echo "nginx refused our site. It is switched off again and nothing was reloaded."
    exit 1
  fi
  systemctl reload nginx
}

# Get the HTTPS certificate for this name only; renewals reload nginx by themselves.
get_certificate() {
  mkdir -p /var/www/trade2lc
  if [ ! -f "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" ]; then
    use_site site-http.conf
    certbot certonly --webroot -w /var/www/trade2lc -d "$DOMAIN" \
      --non-interactive --deploy-hook "systemctl reload nginx"
  fi
  use_site site-https.conf
}

# Switch on the check that runs every minute.
start_timer() {
  install -m 644 "$HERE/trade-lc-deploy.service" "$HERE/trade-lc-deploy.timer" /etc/systemd/system/
  systemctl daemon-reload
  systemctl enable --now trade-lc-deploy.timer
}

main() {
  if [ "$(id -u)" -ne 0 ]; then echo "Run this with sudo."; exit 1; fi
  install_docker
  make_env
  get_certificate
  start_timer
  systemctl start --no-block trade-lc-deploy.service
  echo "Ready. The first build takes about 10 minutes. Result: https://$DOMAIN/deploy-status.txt"
}

main "$@"
