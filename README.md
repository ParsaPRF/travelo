# Travelo

Travelo is a Django 5.2 blog for sharing trip reports. A reader can browse
stories by country, follow a writer and see that writer’s latest posts on the
homepage. Writers use the dashboard to schedule posts and answer comments.

The design comes from [Colorlib’s Travelo template](https://colorlib.com/wp/template/travelo/).

## Run locally

These commands use Git and Python 3.12. The development server uses SQLite.

```bash
git clone https://github.com/ParsaPRF/travelo.git
cd travelo
python -m venv .venv
```

Activate the environment on macOS or Linux with `source .venv/bin/activate`.
On Windows, run `.\.venv\Scripts\Activate.ps1` in PowerShell or
`.\.venv\Scripts\activate.bat` in Command Prompt.

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py make_image_variants
python manage.py runserver
```

Open [the local homepage](http://127.0.0.1:8000/). To use
[Django admin](http://127.0.0.1:8000/admin/), run
`python manage.py createsuperuser` in another activated terminal. Choose a
unique username. This step is optional for browsing the site.

## Try the site

[Sign up](http://127.0.0.1:8000/accounts/signup/) with a unique username and
email. Travelo creates an active account and a profile, then signs you in.
Open the [dashboard](http://127.0.0.1:8000/dashboard/) to edit your profile.
After signing out you can use either your username or email to sign in.

Registration works without a mail server. To require a six-digit signup code,
set `ACCOUNT_EMAIL_VERIFICATION=True` in `.env` and restart Django. Test mail
delivery first. The default development backend prints mail, including
password reset links, in the terminal running Django.

Visit [/missing/](http://127.0.0.1:8000/missing/) to see the custom 404 page.

## Local data and demo commands

The repository includes a SQLite snapshot (`db.sqlite3`) and sample files
under `media/`. You can explore the included content immediately. The snapshot
may differ from the live site. Git tracks the database, so check `git status`
before committing and stage source files explicitly.

> [!WARNING]
> Use the seed commands only with a disposable development database.
> `seed_demo` resets passwords and roles for `admin`, `mamad` and `sara`,
> including existing accounts with those names. The `--reset` option deletes
> **all posts and comments** before reseeding.

| Optional command | What it does |
| --- | --- |
| `python manage.py seed_demo` | Creates or updates sample authors, categories, posts and comments. |
| `python manage.py seed_community` | Adds sample profiles, stories, follows and reactions. Run after the base demo. |
| `python manage.py make_image_variants` | Generates smaller covers and avatars for responsive images. Add `--force` to rebuild existing copies. |

## Explore the site

| Area | Features |
| --- | --- |
| `/blog/` | Search titles and content, browse tags and explore categories. A parent category also includes stories in its child categories. |
| `/blog/author/<username>/` | View a writer’s bio, public stories and follower counts. Signed-in readers can follow other authors. |
| `/blog/following/` | Read a personalized feed. The homepage also shows the latest stories from followed writers. |
| `/accounts/signup/`, `/accounts/login/` | Sign up, sign in and request a password reset. |
| `/dashboard/` | Edit a profile, manage drafts, schedule posts, set visibility, moderate comments and reply to readers. |
| `/contact/` | Send a message through a CAPTCHA-protected form. |

Guest comments require email confirmation. Authors review comments before
publication. Signed-in readers can like a post and leave a one-to-five-star
review. A new rating updates the reader’s previous review. Authors cannot
review their own stories.

## Search and sharing

- The XML sitemap at `/sitemap.xml` includes core
  pages, public articles and their categories. Drafts, scheduled articles
  awaiting publication, private posts and members-only posts are excluded.
- Canonical URLs omit tracking parameters. Paginated blog and author archives
  keep the page number from page two onward. For example,
  `/blog/?page=2&utm_source=mail` points to `/blog/?page=2`.
- Article pages include `BlogPosting` and `BreadcrumbList` structured data.
  Author profiles use `ProfilePage` and `Person`. Open Graph and Twitter
  metadata provide link previews.
- The RSS feed is available at `/blog/rss/feed/` and crawler directives at
  `/robots.txt`. Set `GOOGLE_ANALYTICS_ID` to enable Google Analytics.

## Development and deployment

Run the system checks and test suite from the repository root.

```bash
python manage.py check
python manage.py test
```

Shared settings live in [travelo/settings.py](travelo/settings.py).
By default, `manage.py` loads [development settings](travelo/setting/dev.py)
and the WSGI entry point loads [production settings](travelo/setting/prod.py).

For production settings, backups and host-specific instructions, see the
[deployment guide](deploy/README.md).

## Image credits

- [Cover photo sources and licenses](statics/img/blog/CREDITS.json) list the
  Wikimedia Commons attribution for individual images.
- Sample profile photos come from [Pravatar](https://pravatar.cc/).
