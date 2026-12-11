#!/usr/bin/env bash
#
# Update a running deployment: pull, install, migrate, collect static, restart.
# Install once with:
#   sudo install -m 755 deploy/deploy.sh /usr/local/bin/travelo-deploy
# and let the app user restart the service without a password:
#   echo 'travelo ALL=(ALL) NOPASSWD: /bin/systemctl restart travelo' \
#     | sudo tee /etc/sudoers.d/travelo
set -euo pipefail

APP_DIR=${APP_DIR:-/srv/travelo}
SERVICE=${SERVICE:-travelo}

cd "$APP_DIR"

echo '==> git pull'
git pull --ff-only

echo '==> python packages'
.venv/bin/pip install -q -r requirements.txt

echo '==> migrations'
.venv/bin/python manage.py migrate --noinput

echo '==> static files'
.venv/bin/python manage.py collectstatic --noinput

echo '==> restart'
sudo systemctl restart "$SERVICE"
sleep 2
systemctl --no-pager --lines=3 status "$SERVICE" | head -6

echo '==> check'
# nginx binds the public address only, so http://127.0.0.1/ has never answered
# and this check used to fail after every good deploy. Ask the site through
# nginx and the app; set HEALTH_URL when it is served under another name.
HEALTH_URL=${HEALTH_URL:-https://theparsafatholahi.ir/}
curl -fsS -o /dev/null -w 'http status: %{http_code}\n' --max-time 20 "$HEALTH_URL" || \
    echo 'the site did not answer, check: journalctl -u travelo -n 50'
