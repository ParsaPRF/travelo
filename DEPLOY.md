# Deploying travelo

The project is ready for production as is: `travelo/setting/prod.py` turns off
debug, refuses to boot without a secret key and a host list, and pulls whitenoise
in front of the static files. Everything it needs comes from environment
variables, which `travelo/settings.py` also reads out of a `.env` file in the
project root (handy on cPanel, where exporting variables is awkward).

Two entry points exist:

| Server | Entry point |
|---|---|
| cPanel "Setup Python App" (Passenger) | `passenger_wsgi.py`, callable `application` |
| gunicorn on a VPS | `travelo.wsgi:application` (see `Procfile`) |

The `deploy/` folder holds the pieces for the VPS route and was checked with
`systemd-analyze verify` and `nginx -t`: a systemd unit, an nginx server block
and a small update script.

Two things are deliberately not in git: `db.sqlite3` and `media/`. A fresh
server gets its data from `migrate` plus, if you want the demo content,
`manage.py seed_demo` (it copies the photos out of `statics/img/` itself).

## cPanel

Use a host that offers **Setup Python App** and Python **3.11 or newer**
(Django 5.2 needs 3.10+).

### 1. Create the application

cPanel - Software - Setup Python App - Create Application:

| Field | Value |
|---|---|
| Python version | 3.11, 3.12 or 3.13 |
| Application root | `travelo` |
| Application URL | `example.com` (the domain itself, not a subdirectory) |
| Application startup file | `passenger_wsgi.py` |
| Application entry point | `application` |

Keep the application root **outside** `public_html` (for example
`/home/USER/travelo`). `.env` and `db.sqlite3` then live behind Passenger instead
of in the document root, and nobody can download them.

### 2. Put the code there

```bash
cd /home/USER
git clone https://github.com/ParsaPRF/travelo.git travelo
```

Uploading a zip works too, but git makes the next update a `git pull` plus a
restart.

### 3. Install the packages

cPanel prints the exact activation line for your app; on a 3.11 app it looks
like this:

```bash
source /home/USER/virtualenv/travelo/3.11/bin/activate
cd /home/USER/travelo
pip install --upgrade pip
pip install -r requirements.txt
```

`django-debug-toolbar` is in the list but only `travelo/setting/dev.py` loads
it, production never imports it, so it is harmless there.

### 4. Write .env

```bash
cp .env.example .env
chmod 600 .env
python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
```

Then fill in at least:

| Variable | Value |
|---|---|
| `DJANGO_SECRET_KEY` | the key you just printed |
| `DJANGO_ALLOWED_HOSTS` | `example.com,www.example.com` |
| `SITE_DOMAIN` | `example.com` (used by `sitemap.xml`, `robots.txt`, the password reset link) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://example.com,https://www.example.com` |
| `DJANGO_HSTS_SECONDS` | `0` until the certificate works, then `31536000` |

Without a correct `DJANGO_CSRF_TRUSTED_ORIGINS` the login form answers with a
CSRF error on the https domain.

### 5. First run

```bash
python manage.py migrate
python manage.py collectstatic --noinput
mkdir -p media
python manage.py createsuperuser
```

`python manage.py seed_demo` adds the demo posts, comments and photos instead of
an empty site. Note that `django_site` gets its domain from `SITE_DOMAIN` during
the migration, so set that variable before `migrate`; it can be changed later in
the admin under Sites.

### 6. Reload and look at it

```bash
mkdir -p tmp && touch tmp/restart.txt
```

or press Restart in the Python App panel. Then:

```bash
curl -I https://example.com/
curl -o /dev/null -w '%{http_code}\n' https://example.com/contact/
curl -I https://example.com/static/css/style.css
```

All three should be 200. Also confirm the private files are not readable:

```bash
curl -o /dev/null -w '%{http_code}\n' https://example.com/.env        # want 403 or 404
curl -o /dev/null -w '%{http_code}\n' https://example.com/db.sqlite3  # want 403 or 404
```

If the host forces the document root to be the application root and those two
answer 200, drop this `.htaccess` in the application root (it does not affect
the app, only direct downloads):

```apache
RedirectMatch 404 /\.(?!well-known)
<FilesMatch "\.(sqlite3|env|log|py|md|yaml|yml)$">
  Require all denied
</FilesMatch>
```

### Optional: MySQL instead of sqlite

cPanel gives you MySQL for free and it avoids the "database is locked" that
sqlite can raise when Passenger runs more than one worker. Create a database and
a user in cPanel, then in `.env`:

```ini
DB_ENGINE=django.db.backends.mysql
DB_NAME=cpaneluser_travelo
DB_USER=cpaneluser_travelo
DB_PASSWORD=...
DB_HOST=localhost
```

Compiling `mysqlclient` on a shared host usually fails, so install the pure
python driver instead and tell the settings to use it:

```bash
pip install pymysql
```

```ini
DB_USE_PYMYSQL=True
```

Then rerun `python manage.py migrate` and, if you want the demo content,
`python manage.py seed_demo`. The sqlite file is simply ignored from then on.

## Email

Password reset and the contact form use SMTP. Without credentials Django prints
the mails in the log instead of sending them. Either use the mailbox that came
with the cPanel account:

```ini
EMAIL_HOST=mail.example.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=no-reply@example.com
EMAIL_HOST_PASSWORD=...
DEFAULT_FROM_EMAIL=travelo <no-reply@example.com>
```

or Gmail with an app password. If a Gmail app password was ever committed to the
repository, revoke it in the Google account and generate a new one, it stays
readable in the git history forever.

### When the host blocks the smtp ports

Password reset looks like it works and then no mail arrives, because the host
filters the outgoing 25, 465 and 587. Gmail only listens on 465 and 587, so an
app password cannot help there either. Check it before blaming Django:

```bash
python3 - <<'PY'
import socket
for port in (25, 465, 587):
    try:
        socket.create_connection(('smtp.gmail.com', port), timeout=8).close()
        print(port, 'open')
    except OSError:
        print(port, 'blocked')
PY
```

Two ways out:

- another provider that accepts **port 2525** (SMTP2GO, Brevo, SendGrid and
  Postmark all do), which is the same settings block as above with
  `EMAIL_PORT=2525`;
- or the **Gmail API**, which goes over https and is what `travelo/email_backend.py`
  implements. It switches on by itself as soon as `GOOGLE_REFRESH_TOKEN` is in the
  environment, no `EMAIL_BACKEND` needed:

```ini
GOOGLE_CLIENT_ID=....apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=...
GOOGLE_REFRESH_TOKEN=...
GMAIL_SENDER=no-reply@theparsafatholahi.ir   # optional, defaults to the account
DEFAULT_FROM_EMAIL=travelo <no-reply@theparsafatholahi.ir>
```

Get the refresh token once, on your own machine, with
`python3 deploy/gmail_oauth.py CLIENT_ID CLIENT_SECRET`; the docstring in that
file lists the four clicks in the Google Cloud console. It asks for the
`gmail.send` scope only.

Running your own mail server on the VPS is not a way out. Receiving works, but
sending needs outbound port 25 (blocked), and a fresh VPS IP with no reverse DNS
plus a domain with no SPF or DKIM lands in spam even when the port is open.

## Backups

A daily cron entry in cPanel is enough for this site:

```bash
cd /home/USER/travelo && tar czf ~/backups/travelo-$(date +\%F).tar.gz db.sqlite3 media .env
```

With MySQL, use `mysqldump` for the database and tar only `media` and `.env`.

## When something is wrong

| Symptom | Cause |
|---|---|
| 500 on every page | a real Django traceback is in `stderr.log` in the application root, `DEBUG` is off on purpose |
| `ImproperlyConfigured: DJANGO_SECRET_KEY is not set` | `.env` missing, unreadable, or the file is not in the project root |
| static files 404 | `collectstatic` was not run, or `DEBUG=True` is being used (whitenoise only exists in prod settings) |
| 502 / nothing at all | Passenger cannot import the app, check the interpreter path and `passenger_wsgi.py` |
| CSRF verification failed | `DJANGO_CSRF_TRUSTED_ORIGINS` does not match the scheme + domain in the browser |
| `ERR_TOO_MANY_REDIRECTS` | the https redirect is on while the proxy does not report https: set `DJANGO_SECURE_SSL_REDIRECT=False` in `.env` and turn on "Force HTTPS Redirect" for the domain in cPanel instead |
| uploads in the admin fail | `media/` does not exist or is not writable |
| `database is locked` | switch to MySQL, see above |
| captcha image does not show | `captcha/` was removed from `travelo/urls.py`, or Pillow is missing from the virtualenv |

After any code or `.env` change, `touch tmp/restart.txt`; the settings module is
only read when the process starts.

To see what is still recommended for a real deployment:

```bash
DJANGO_SECRET_KEY=x DJANGO_ALLOWED_HOSTS=example.com \
  python manage.py check --deploy --settings=travelo.setting.prod
```

With a real key only the `X_FRAME_OPTIONS` and `SECURE_HSTS_PRELOAD` notes
remain, both deliberate (`SAMEORIGIN` is there for the admin editor).

## A VPS with a free panel

cPanel is licensed per account, so on a server of your own the free panels are
the usual choice. They cover the part of cPanel people actually use: add a
domain, install a certificate, create a database, run cron, manage files.

| Panel | Mail | Django | Notes |
|---|---|---|---|
| **CloudPanel** | no | Python site type, or reverse proxy | modern and light, 1 GB is enough |
| **HestiaCP** | yes | manual (systemd + reverse proxy) | the closest thing to cPanel, give it 2 GB with mail |
| **aaPanel** | add-on | Python project manager | simple, some features are paid |
| **Dokploy / Coolify** | no | git push and docker | app oriented, not a hosting panel |

Install from the project's own page, the one liners change:

```bash
# CloudPanel, Ubuntu 24.04
curl -sS https://install.cloudpanel.io | sudo bash

# HestiaCP, answer the questions it asks
wget https://raw.githubusercontent.com/hestiacp/hestiacp/release/install/hst-install.sh
sudo bash hst-install.sh
```

Either way travelo runs the same way as in the next section: the code in
`/srv/travelo`, gunicorn under systemd, and the panel only points its reverse
proxy at the socket. In CloudPanel that is a "Python" or "Reverse Proxy" site
with `http://unix:/run/travelo/gunicorn.sock` as the target. Do not install two
panels on one server, and do not run a mail server unless the provider gives you
a reverse DNS record, otherwise everything you send lands in spam.

For Hestia specifically, `deploy/hestia/` holds the nginx web template for the
domain plus the systemd unit and the exact steps, including the two traps: never
add a `^~ /.well-known/acme-challenge/` location (it breaks Hestia's own
certificate validation) and keep Django's own https redirect and HSTS off
because Hestia does both.

## A VPS without a panel (nginx + gunicorn)

No license, nothing to install beyond the packages below. 1 vCPU / 1 GB is
enough for this site, 2 GB leaves room for a second site or a real database.

**1. server prep.** Ubuntu 24.04, an `A` record for the domain pointing at the
server, and swap as cheap insurance:

```bash
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

**2. packages, user and code:**

```bash
sudo apt update && sudo apt install -y python3-venv nginx git curl
sudo adduser --system --group --home /srv/travelo --shell /bin/bash travelo
sudo -u travelo git clone https://github.com/ParsaPRF/travelo.git /srv/travelo
cd /srv/travelo
sudo -u travelo python3 -m venv .venv
sudo -u travelo .venv/bin/pip install -q -r requirements.txt
```

**3. .env**, same variables as the cPanel section:

```bash
sudo -u travelo cp .env.example .env
sudo -u travelo chmod 600 .env
sudo -u travelo nano .env
```

**4. first run:**

```bash
cd /srv/travelo
sudo -u travelo .venv/bin/python manage.py migrate
sudo -u travelo .venv/bin/python manage.py collectstatic --noinput
sudo -u travelo mkdir -p media
sudo -u travelo .venv/bin/python manage.py createsuperuser
sudo -u travelo .venv/bin/python manage.py seed_demo   # optional demo content
```

**5. gunicorn under systemd:**

```bash
sudo install -m 644 deploy/travelo.service /etc/systemd/system/travelo.service
sudo systemctl daemon-reload
sudo systemctl enable --now travelo
systemctl status travelo --no-pager
```

The socket lives in `/run/travelo/`, the unit creates that directory itself.

**6. nginx:**

```bash
sudo install -m 644 deploy/nginx.conf /etc/nginx/sites-available/travelo
sudo sed -i 's/example\.com/YOUR_DOMAIN/g' /etc/nginx/sites-available/travelo
sudo ln -s /etc/nginx/sites-available/travelo /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
```

nginx serves `/static/` and `/media/` straight from disk, which is why whitenoise
is not doing anything in this setup; it stays for the cPanel deployment.

`nginx.conf` keeps `/static/` for 30 days, so `collectstatic` finger-prints every
file name (`css/blog.css` becomes `css/blog.<hash>.css`); a changed stylesheet is
therefore a new URL and reaches visitors who cached the old one. The collected
`static/` directory is a build product and is not in git - `collectstatic` has to
run on every deploy (`deploy/deploy.sh` does it).

**7. https:**

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d YOUR_DOMAIN -d www.YOUR_DOMAIN
```

**8. firewall:**

```bash
sudo ufw allow OpenSSH && sudo ufw allow 'Nginx Full' && sudo ufw enable
```

**9. updates.** `deploy/deploy.sh` pulls, installs, migrates, collects and
restarts:

```bash
sudo install -m 755 deploy/deploy.sh /usr/local/bin/travelo-deploy
echo 'travelo ALL=(ALL) NOPASSWD: /bin/systemctl restart travelo' \
  | sudo tee /etc/sudoers.d/travelo
sudo -u travelo travelo-deploy
```

**10. backups**, a nightly cron entry:

```bash
sudo -u travelo crontab -e
```

```cron
0 3 * * * cd /srv/travelo && tar czf /srv/backups/travelo-$(date +\%F).tar.gz db.sqlite3 media .env
```

Keep a copy somewhere else as well, a backup on the same disk is not a backup.

The troubleshooting table above applies here too, with three VPS specific ones:

| Symptom | Cause |
|---|---|
| 502 from nginx | the socket is not there: `systemctl status travelo`, and check that the unit and nginx point at the same path |
| static files 404 | the alias in `nginx.conf` does not match `STATIC_ROOT`, or `collectstatic` was never run |
| `PermissionError` on media | the uploaded files belong to root because a command was run without `sudo -u travelo` |
