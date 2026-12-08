# travelo

A travel blog made with Django. Posts with categories and tags, comments that
wait for admin approval, a contact form with a captcha, a newsletter box, and an
accounts area with signup, login and password reset by email.

## Running it

```bash
git clone <this repo>
cd travelo

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Then open <http://127.0.0.1:8000/>. The admin is at `/admin/`.

`manage.py` uses `travelo.setting.dev` (DEBUG on, debug toolbar on, sqlite in the
project folder). Nothing secret is needed for local work.

## Demo data

The site looks empty after a fresh `migrate`, so there is a command that fills it
with a few users, nine posts with real photos, categories and comments:

```bash
python manage.py seed_demo          # safe to run more than once
python manage.py seed_demo --reset  # wipe the blog posts first
```

Accounts it creates (all with the same demo password, this is not a real site):

| user    | password | what it is            |
|---------|----------|-----------------------|
| `admin` | `1234`   | superuser, can reach `/admin/` |
| `mamad` | `1234`   | normal author         |
| `sara`  | `1234`   | normal author         |

The cover photos are copied from `statics/img/blog/` into `media/blog/` by the
command. Those files come from Wikimedia Commons, the source page and the licence
of each one is listed in `statics/img/blog/CREDITS.json`.

## Settings layout

- `travelo/settings.py`: everything shared
- `travelo/setting/dev.py`: local development, imported by `manage.py`
- `travelo/setting/prod.py`: the server, used by `wsgi.py` and `asgi.py`

`prod.py` refuses to start without `DJANGO_SECRET_KEY` and
`DJANGO_ALLOWED_HOSTS`, see `.env.example`. Other things it changes: HTTPS
redirect, HSTS, secure cookies, whitenoise for static files and real SMTP when
the mail variables are set.

## Deploying (Render / Railway / any VPS)

```bash
python manage.py migrate
python manage.py collectstatic --noinput
gunicorn travelo.wsgi:application
```

Set the variables from `.env.example` in the dashboard. The domain used in
`sitemap.xml`, `robots.txt` and the password reset mail comes from the
`django_site` table; the migration fills it from `SITE_DOMAIN`, and you can
change it later in the admin under "Sites".

## Notes

- The captcha on the contact form needs `captcha/` to stay in the urls, the
  images are served from there.
- Comments are not visible until someone ticks "approved" in the admin (there is
  a bulk action for that).
- Password reset sends a signed link that works once and expires in 24 hours.
  Without SMTP settings the mail is printed in the terminal instead.
- `db.sqlite3` is git-ignored, the uploaded images live in `media/`.
- Tests: `python manage.py test`