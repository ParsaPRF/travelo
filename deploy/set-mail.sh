#!/usr/bin/env bash
#
# Write the outgoing mail settings into the app's .env and restart the service.
# Run it on the server, so the smtp password never has to be pasted anywhere:
#
#   sudo bash set-mail.sh HOST PORT USER 'PASSWORD' 'FROM ADDRESS'
#
# for example:
#
#   sudo bash set-mail.sh mail.smtp2go.com 2525 smtp-user 'the-password' \
#       'travelo <no-reply@theparsafatholahi.ir>'
#
# Then check it really sends:
#
#   su -s /bin/bash parsa -c "cd /home/parsa/travelo && \
#     .venv/bin/python manage.py sendtestemail you@example.com --settings=travelo.setting.prod"
set -euo pipefail

APP_DIR=${APP_DIR:-/home/parsa/travelo}
SERVICE=${SERVICE:-travelo}
ENV_FILE="$APP_DIR/.env"

if [ "$#" -ne 5 ]; then
    sed -n '2,16p' "$0"
    exit 1
fi

HOST=$1
PORT=$2
USER=$3
PASSWORD=$4
FROM=$5

if [ ! -f "$ENV_FILE" ]; then
    echo "no $ENV_FILE, is APP_DIR right?" >&2
    exit 1
fi

cp -a "$ENV_FILE" "$ENV_FILE.bak-$(date +%F-%H%M)"

# drop whatever mail settings were there before
sed -i -E '/^(EMAIL_HOST|EMAIL_PORT|EMAIL_HOST_USER|EMAIL_HOST_PASSWORD|EMAIL_USE_TLS|EMAIL_USE_SSL|DEFAULT_FROM_EMAIL|GOOGLE_CLIENT_ID|GOOGLE_CLIENT_SECRET|GOOGLE_REFRESH_TOKEN|GMAIL_SENDER)=/d' "$ENV_FILE"

{
    echo ''
    echo '# outgoing mail'
    echo "EMAIL_HOST=$HOST"
    echo "EMAIL_PORT=$PORT"
    echo "EMAIL_USE_TLS=True"
    echo "EMAIL_HOST_USER=$USER"
    echo "EMAIL_HOST_PASSWORD=$PASSWORD"
    echo "DEFAULT_FROM_EMAIL=$FROM"
} >> "$ENV_FILE"

chown parsa:parsa "$ENV_FILE"
chmod 600 "$ENV_FILE"

systemctl restart "$SERVICE"
sleep 2
systemctl is-active "$SERVICE"

echo
echo "settings written, now try:"
echo "  su -s /bin/bash parsa -c 'cd $APP_DIR && .venv/bin/python manage.py sendtestemail YOUR@ADDRESS --settings=travelo.setting.prod'"
