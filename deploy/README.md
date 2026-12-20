# Deploying Travelo

## Choose a host

- **HestiaCP** — Follow the [Hestia setup](hestia/README.md). Hestia rebuilds
  domain configuration from templates, so make persistent changes there.
- **VPS** — Adapt [travelo.service](travelo.service) and [nginx.conf](nginx.conf)
  to your domain, service account and project directory. Check that Gunicorn
  and Nginx use the same socket. Run `nginx -t` before reloading Nginx.
- **cPanel** — Keep the project outside `public_html`. In Setup Python App,
  select [passenger_wsgi.py](../passenger_wsgi.py) as the startup file and
  `application` as the entry point.

## First deployment

Create a virtual environment and activate it. Run the commands below from the
project root as the application user.

Use [.env.example](../.env.example) to configure a private `.env` file.
Set `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` and `SITE_DOMAIN` before the
first migration. For an existing installation, also check the domain under
**Sites** in Django admin.

Git tracks the sample SQLite database and some images. Configure a separate
production database and persistent storage for `media/`. Back up existing
data before updating. Running `seed_demo` resets passwords and roles on
matching accounts.

```bash
export DJANGO_SETTINGS_MODULE=travelo.setting.prod
python -m pip install -r requirements.txt
python manage.py check --deploy
python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py make_image_variants
```

Serve `static/` at `/static/` and user uploads from `media/` at `/media/`.
Configure HTTPS and verify that the proxy forwards the original host and
scheme. Start the application, then check the homepage, an uploaded image
and `/sitemap.xml`. Test signup and password reset with a mailbox you control.

## Updates

The [VPS update script](deploy.sh) expects a fast-forward Git checkout,
a virtual environment at `.venv/` and permission to restart the service.
Check local changes and back up the database and uploads first. Set
`APP_DIR`, `SERVICE` and `HEALTH_URL` for your installation before running it.

The script skips image generation. Run `python manage.py make_image_variants`
after adding new images. If the health check fails, inspect the service logs
and the Nginx error log before retrying.
