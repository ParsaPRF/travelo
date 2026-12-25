# Travelo on HestiaCP

HestiaCP manages the domain and TLS certificate. Nginx forwards requests
to Gunicorn over a Unix socket.

## Templates and service

| File | Goes to |
|---|---|
| `travelo.tpl` | `/usr/local/hestia/data/templates/web/nginx/php-fpm/travelo.tpl` |
| `travelo.stpl` | `/usr/local/hestia/data/templates/web/nginx/php-fpm/travelo.stpl` |
| `travelo.service` | `/etc/systemd/system/travelo.service` |

Edit the templates before rebuilding the domain. Hestia overwrites the
generated Nginx configuration on each rebuild.

## 1. Packages

```bash
apt install -y python3-venv python3-dev build-essential libjpeg-dev zlib1g-dev libwebp-dev
```

Ubuntu 26.04 ships Python 3.14, the same version the project is developed on.

## 2. Code and virtualenv

```bash
git clone https://github.com/ParsaPRF/travelo.git /home/parsa/travelo
cd /home/parsa/travelo
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt pymysql
```

`pymysql` is only needed because the database is MariaDB and `mysqlclient` wants
to compile against the client headers.

## 3. Database

```bash
v-add-database parsa travelo travelo 'the-password' mysql
```

That creates `parsa_travelo` and the matching user, and `.env` points at it with
`DB_ENGINE=django.db.backends.mysql` and `DB_USE_PYMYSQL=True`.

## 4. .env

Copy `.env.example`, fill it in, `chmod 600`. Apart from the usual secret key and
host list, these settings matter here:

```ini
DJANGO_SECURE_SSL_REDIRECT=False   # Hestia already redirects http to https

# 0 while the certificate is not issued yet. Hestia's own HSTS include stays
# empty unless the panel is told otherwise, so the app sends the header: once
# every subdomain answers https, put half a year here.
DJANGO_HSTS_SECONDS=15552000
DJANGO_HSTS_INCLUDE_SUBDOMAINS=True
```

Leaving Django's own redirect on while Hestia also redirects is how you get a
redirect loop. The proxy sets `X-Forwarded-Proto`, so `SECURE_PROXY_SSL_HEADER`
sees https and the HSTS header only goes out over https, as it should.

## 5. First run

```bash
.venv/bin/python manage.py migrate --settings=travelo.setting.prod
mkdir -p media
.venv/bin/python manage.py collectstatic --noinput --settings=travelo.setting.prod
.venv/bin/python manage.py createsuperuser --settings=travelo.setting.prod
```

## 6. Install the template and the service

```bash
install -m 644 travelo.tpl travelo.stpl /usr/local/hestia/data/templates/web/nginx/php-fpm/
install -m 644 travelo.service /etc/systemd/system/
systemctl daemon-reload
v-add-web-domain parsa example.com
v-add-web-domain-alias parsa example.com www.example.com no
v-change-web-domain-tpl parsa example.com travelo
systemctl enable --now travelo
```

## 7. Certificate

```bash
v-add-letsencrypt-domain parsa example.com www.example.com
v-add-web-domain-ssl-force parsa example.com
```

Two things about this step:

- The template must **not** define its own `/.well-known/acme-challenge/`
  location. Hestia answers the challenge from a generated
  `nginx.conf_letsencrypt` include with a regex location, and a `^~` prefix
  location in the template wins over it, which turns the validation into a 404
  and the certificate request into a 400.
- Renewal is already scheduled: `v-update-letsencrypt-ssl` runs from the
  Hestia crontab every day.

## 8. Updates

`deploy/deploy.sh` works here too, point it at the app and restart the service:

```bash
APP_DIR=/home/parsa/travelo SERVICE=travelo deploy.sh
```

Ubuntu's `unattended-upgrades` is enabled and `apt-daily` installs the
`-security` and `-updates` pockets on its own, so a CVE in a library does not
wait for the next time anyone looks at the server. When `/var/run/reboot-required`
shows up (usually a kernel or `dbus`), reboot at a quiet moment and check that
the site comes back; it is a few seconds of downtime and nothing needs doing
after it, the service is `enabled`.

## 9. Mail

Password resets and guest comment confirmations use email. Signup only
requires an email confirmation when ACCOUNT_EMAIL_VERIFICATION is enabled.
This deployment uses the Gmail API over HTTPS because outbound SMTP is blocked.

### Renew an expired grant

If the mail backend reports `invalid_grant`, check Google Auth Platform →
Audience. For an external app in Testing, Gmail refresh tokens usually expire
after seven days. Move the app to production if appropriate, follow Google's
verification requirements, then authorize again. Grants can still be revoked.

From the operator's computer, use a private SSH tunnel to the server.

```bash
ssh -o ExitOnForwardFailure=yes -L 127.0.0.1:8765:127.0.0.1:8765 root@YOUR_SERVER
```

In that SSH session, run the following as the owner of the existing .env.

```bash
cd /home/parsa/travelo
sudo -u parsa .venv/bin/python deploy/gmail_oauth.py --renew
```

Open the generated URL on the computer running the tunnel. Sign in as the
configured sender and approve only Gmail send access. The callback checks
state and uses PKCE. Renewal replaces the refresh token in the private .env
without displaying it. Restart Travelo only after successful renewal. Test a
reset with an active account and check the inbox and spam folder.

### First setup

Get the credentials once, on your own machine, because the flow needs a browser:

```bash
python3 deploy/gmail_oauth.py CLIENT_ID CLIENT_SECRET
```

Before that, in <https://console.cloud.google.com>: enable the Gmail API, create
an OAuth client of type *Desktop app*, and add your own address as a test user
on the consent screen. The script prints the three lines to paste into `.env` on
the server:

```ini
GOOGLE_CLIENT_ID=...apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=...
GOOGLE_REFRESH_TOKEN=1//...
```

Then restart and check that it really sends:

```bash
systemctl restart travelo
su -s /bin/bash parsa -c "cd /home/parsa/travelo && \
  .venv/bin/python manage.py sendtestemail you@example.com --settings=travelo.setting.prod"
```

- `GOOGLE_REFRESH_TOKEN` is the switch: when it is set, `settings.py` picks the
  Gmail API backend and the SMTP settings are ignored.
- The token only asks for the `gmail.send` scope, so it can send as the account
  and nothing else. That also means the API cannot list the mailbox, so a 403
  from `users/me/messages` is expected and says nothing about delivery.
- `deploy/set-mail.sh` only makes sense on hosts where SMTP works; it is not
  used here.

## 10. Hardening

Pieces that cost nothing at runtime: no new dependency, no extra request, and
the site answers exactly as before for a person.

```bash
# per IP limit on POSTs, the zone lives in the http block
install -m 644 deploy/hestia/nginx-security.conf /etc/nginx/conf.d/travelo-security.conf
install -m 644 deploy/hestia/travelo.tpl deploy/hestia/travelo.stpl \
    /usr/local/hestia/data/templates/web/nginx/php-fpm/
v-rebuild-web-domain parsa theparsafatholahi.ir
nginx -t && systemctl reload nginx

# log walkers
install -m 644 deploy/hestia/fail2ban/filter.d/travelo-http.conf /etc/fail2ban/filter.d/
install -m 644 deploy/hestia/fail2ban/jail.d/travelo-http.conf /etc/fail2ban/jail.d/
fail2ban-client reload
```

- **Throttle.** `limit_req` on `location /` in both templates counts only POSTs
  (the map in `nginx-security.conf` gives GETs an empty key, nginx skips those
  before the accounting): 20 a minute per IP on average, burst of 10, and the
  answer is 429, not nginx's default 503. Login, signup, the contact form and
  the reset mail are the expensive ones, hashing a password or sending through
  the Gmail API; a script spraying passwords gets three a minute.
- **Headers.** The templates add `Permissions-Policy` and
  `X-Permitted-Cross-Domain-Policies` because Django has no setting for those.
  Everything else (HSTS, nosniff, referrer policy, frame options, COOP) is
  already sent by the app.
- **fail2ban.** 25 requests that end in 400, 403, 404 or 429 in ten minutes
  puts the IP in Hestia's WEB chain for an hour. A broken image is a 404 too,
  so the threshold is high enough for people and far below what a scanner does.
  Two details are easy to lose an hour to:
  - fail2ban removes the timestamp from the line before it runs the regex, so
    the date brackets arrive empty (`1.2.3.4 - - [] "GET ..."`). Writing
    `\[[^\]]+\]` in the filter matches nothing and fails silently.
  - The server's own probes come from its public address, which is in
    `ignoreip` in the jail; without it a deploy check or an uptime curl can
    ban the box from its own site for an hour.
  Check it with `fail2ban-regex /var/log/nginx/domains/DOMAIN.log travelo-http`
  (watch the `matched` number) and, live, by appending 30 `404` lines with a
  reserved address such as `203.0.113.9` and watching
  `fail2ban-client status travelo-http`.
- **robots.txt.** Migration `website/0004_disallow_private_paths` adds
  `/admin/`, `/accounts/`, `/summernote/` and `/captcha/` to the `User-agent: *`
  rule. This is a request to good crawlers, not a lock: the captcha on the
  admin, the throttle above and fail2ban are the actual protections.
- **Not done on purpose.** No CSP: the summernote editor and the Django admin
  build their pages inline and a strict policy would need nonces wired through
  every template for very little gain on a site with no user generated
  JavaScript. No 2FA either; that needs a dependency and a place to store the
  secret, the admin already has a captcha behind a login.

### SSH, keys only

With the password login open, `/var/log/auth.log` took about 3000 wrong
passwords a day. The server now accepts keys only:

```bash
# on your machine, once
ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519_vps -C "you@travelo-vps"
ssh-copy-id -i ~/.ssh/id_ed25519_vps.pub root@SERVER

# on the server, as root
install -m 644 deploy/hestia/sshd-hardening.conf \
    /etc/ssh/sshd_config.d/00-travelo-hardening.conf
sshd -t && systemctl restart ssh
```

Two things are easy to get wrong here:

- The file must sort **before** `50-cloud-init.conf`. sshd keeps the first
  value it reads and the cloud image drop-in turns password logins back on;
  `99-` does not win over `50-`, `00-` does.
- Keep a way in before restarting sshd: run

  ```bash
  systemd-run --on-active=600 --unit=ssh-rollback /root/ssh-rollback.sh
  ```

  where the script deletes the drop-in and restarts ssh, unless
  `/root/ssh-rollback.cancel` exists. Then test a fresh key login and a
  password login that must fail, and only then cancel the timer.

The Hestia panel on 8083 keeps its own password login, so a lost key is not a
lost server, the panel can add another one.

## Notes for this server

- The gunicorn socket is `/run/travelo/gunicorn.sock`, owned by `parsa:www-data`
  mode 0770, so nginx can connect to it.
- nginx serves `/static/` and `/media/` straight from the app directory, so
  whitenoise never runs.
- iptables opens 22, 80, 443 and 8083 only, and fail2ban watches ssh, the panel
  and the web ports.
- On Ubuntu 26.04 the MariaDB 11.8 AppArmor profile ships with `dac_override`,
  `dac_read_search`, `setuid` and `setgid` commented out, and `mariadbd` then
  fails to start with `Can't change dir to /var/lib/mysql` and
  `Cannot change uid/gid (errno: 1)`. Uncomment those four capabilities in
  `/etc/apparmor.d/mariadbd` and run `apparmor_parser -r
  /etc/apparmor.d/mariadbd`. The file is a dpkg conffile, so the change survives
  package upgrades.
- The `dlm.mariadb.com` apt repository that ships in the image answers 403 for
  Ubuntu 26.04 and breaks `apt update`; Ubuntu's own MariaDB 11.8 is used
  instead, the repo is disabled by renaming it to `mariadb.list.disabled`.
