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

## Appendix: a VPS instead

```bash
sudo apt install python3-venv nginx
cd /srv && git clone https://github.com/ParsaPRF/travelo.git && cd travelo
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env && chmod 600 .env   # same variables as above
.venv/bin/python manage.py migrate
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 3 travelo.wsgi:application
```

Put that gunicorn line in a systemd unit, proxy nginx to `127.0.0.1:8000`, and
let nginx serve `/static/` and `/media/` straight from disk for speed. The rest
of the cPanel section, `.env`, migrate and collectstatic, is the same.
