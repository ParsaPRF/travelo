# travelo

A travel blog made with Django. Posts with categories and tags, comments that
wait for admin approval, a contact form with a captcha, a newsletter box, an
accounts area with signup confirmed by a code from the mailbox, login and
password reset by email, and a dashboard where a logged in author writes and
manages their own posts and answers the comments on them.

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

The repository ships with `db.sqlite3` already filled: a few users, ten posts
with real photos, categories and comments, so a clone looks like the live site
from the first `runserver` and `migrate` has nothing left to do. The covers the
posts point at are committed too, in `media/blog/`.

If you want a different set later (or you removed the file), there is a command
that fills an empty database with the same demo:

```bash
python manage.py seed_demo          # safe to run more than once
python manage.py seed_demo --reset  # wipe the blog posts first
```

`db.sqlite3` is tracked, so the rows you add while trying the site make the
file show up as modified. If you would rather keep your local data out of
`git status`, run this once per clone:

```bash
git update-index --skip-worktree db.sqlite3
```

Accounts it creates (all with the same demo password, this is not a real site):

| user    | password | what it is            |
|---------|----------|-----------------------|
| `admin` | `1234`   | superuser, can reach `/admin/` |
| `mamad` | `1234`   | normal author         |
| `sara`  | `1234`   | normal author         |

A second command widens the cast without touching the first one: seven more
people (writers, readers, a couple of islands with no followers at all), nine
stories spread over the countries and themes, and a small follow graph between
them. It never deletes or rewrites a row, so it is safe to run on a live site
and safe to run twice:

```bash
python manage.py seed_community
```

It creates `neda`, `kian`, `omid`, `leila`, `arash`, `mina` and `sahar`, all
with password `1234`, a filled profile and a face. The faces ship in the
repository (`media/avatars/*.jpg`, portrait placeholders from
[pravatar.cc](https://pravatar.cc), which publishes them as CC0 - no permission
or attribution needed), so a clone and the live site show the same people; the
command also gives `mamad`, `sara` and `admin` one of them.

For anybody without a shipped photo the command draws the initials instead: two
colours taken from the username, a few soft circles, saved with Pillow into
`media/avatars/initials/`, so it is the same picture on every run. A picture
somebody uploaded by hand is never replaced. Some of them write (three stories for
`neda`, two for `kian`, one for `omid` and `sahar`, none for the readers),
`neda` has several followers, `arash` has none and follows nobody, and every
story is published, public and has a cover, a category and tags. A few carry
hearts and stars, one is deliberately quiet, which is what makes the lists look
real. It also makes `mamad` and `sara` followable, so their profile pages stop
looking like dead ends.

The cover photos are copied from `statics/img/blog/` into `media/blog/` by the
command. Those files come from Wikimedia Commons, the source page and the licence
of each one is listed in `statics/img/blog/CREDITS.json`.

## Comments

A signed in reader gets a YouTube style box: only the text and the stars, with
"Commenting as <name>" and the account picture - the name and the address come
from the account, never from a field. A visitor still types a name and an email,
and the comment is held back until the link in the confirmation mail is opened;
if that email belongs to an account the comment is attached to it and shows the
account's name (and its face) instead of the typed one.

Everybody rates the post while commenting: the stars sit next to the comment in
the list, and for an account they also count towards the post rating. Nothing
appears on the blog until the author approves it in the dashboard, which shows a
comment that still waits for its email with a "waits for the email" badge.

## Likes and stars

Every post has a heart and a 1-to-5 star rating, both stored per account: one
like per person, one review per person (rating again updates it, and an author
cannot review their own story). The post page shows the count, the average and
a star picker for a signed-in reader; the cards show the average as stars with
the number of reviews, laid out like the original template. Both actions need a
login and the login form brings the reader back to the post.

## Profiles and follows

`/blog/author/<username>/` is a public profile page, not just a list: the face
(or the initials), the display name and username, the bio, the place and the
website from the dashboard, the join month, and three numbers - public posts,
followers and following. Under that sits the grid of the person's published
stories, six to a page; drafts, scheduled posts and private posts never appear.

Any signed in reader can follow any other person with the button on that page:
a row in `accounts.Follow`, unique per pair, and the button reads "Following"
when it exists (a self follow is refused, a visitor is sent to the login page
first). The page also says "Follows you" when that person follows back.

The author name next to a story - the byline under a post title, the name on a
card and the name on the home page - opens that profile, and the account name
in the header opens your own.

### The following feed

A logged in reader also gets a "From People You Follow" block on the home page:
the newest three published stories by the accounts they follow, in the same card
as Popular Places, with a link to `/blog/following/` where the whole feed lives
(six to a page). Anonymous visitors see nothing of it, a reader who follows
nobody sees no empty block, and drafts, scheduled and private posts stay out -
the card only ever shows what `published_posts()` allows.

## Categories

A story is sorted by what it is about first and by place second. The top level
is the theme and the countries hang under "Destinations":

    Destinations      Italy, Brazil, America, Iran, ...
    Moving abroad     Visas & residency, Cost of living, First 90 days, ...
    Study & work      Study abroad, Work abroad, Remote work
    Travel styles     City breaks, Beach escapes, Mountain treks, ...

A theme page (`/blog/category/Destinations/`) also lists the posts of the
countries under it. The tree is edited in the admin, and the writer picks from
it, grouped the same way, in the dashboard.

## The dashboard

Every account has a `/dashboard/` area, linked from the user menu in the header:

- **Overview**: post counts (live and drafts), total visits, comments waiting
  for approval and the profile completion, plus the latest posts and feedback.
- **Profile**: first and last name, email, avatar (JPEG/PNG/WebP/GIF up to
  3 MB), a short bio, location and website. The same name, face and bio are what
  readers see on `/blog/author/<username>/` and next to a post byline.
- **Password**: the Django change form; the session stays logged in after the
  change.
- **Testimonial**: the one quote that shows in the home page carousel, signed
  with the account name and picture. A new or edited quote waits for an editor
  (Website > Testimonials in the admin) before it appears; the person can edit
  their own text at any time.
- **My posts**: live, scheduled, private and draft posts in separate tabs, a
  search over title and body, pagination, and create, edit, delete (with a
  confirmation page).
- **Writing a post**: a cover image by drag and drop (JPEG, PNG, WebP or GIF,
  up to 5 MB - checked again on the server, a renamed PDF is refused), the
  categories grouped by theme, and a tag box like the one on YouTube: type a
  tag, press Enter, and it becomes a chip with an x to drop it (Backspace on an
  empty field drops the last one, a pasted "Isfahan, food" arrives as two chips,
  and "Red Sea" twice in different case is one tag), and two switches on top of
  "Published":
  **Private** keeps the post live but only for its author (everybody else gets a
  404), and **Publish at** schedules it - a future date keeps it off the blog
  until that minute, the dashboard shows it under Scheduled.
- **A page per post**: visits, likes, the average rating, live and pending
  comments, approve/hide with one button and an answer box; the answer is signed
  with the author name and shows under the comment on the blog once that comment
  is approved. A switch right there turns "Only logged in readers" on and off.

The pages are scoped to `request.user`: a post id in the url that belongs to
somebody else is a 404, not a peek.

Only the length is a hard password rule (8 characters). A password that looks
like the username, is only digits or is on the common list is accepted, and the
code page shows a dismissible warning alert about it. The same relaxed policy
applies to the change form.

## Settings layout

- `travelo/settings.py`: everything shared
- `travelo/setting/dev.py`: local development, imported by `manage.py`
- `travelo/setting/prod.py`: the server, used by `wsgi.py` and `asgi.py`

`prod.py` refuses to start without `DJANGO_SECRET_KEY` and
`DJANGO_ALLOWED_HOSTS`, see `.env.example`. Other things it changes: HTTPS
redirect, HSTS, secure cookies, whitenoise for static files and real SMTP when
the mail variables are set.

## Search engines, shares and speed

Every page says what it is, once:

- `<link rel="canonical">` is the bare path, so `?utm_source=mail` and
  `?page=2` variants point at the page itself.
- `www.<host>` is a 301 to `<host>` (`website.middleware.CanonicalHostMiddleware`),
  keeping the path and the query string. Two hosts for the same pages split the
  ranking signals, one host with a canonical tag does not.
- Open Graph and Twitter card tags, taken from `seo_title`, `seo_description`,
  `seo_image` and `og_type` when a view sets them (the post page uses the post,
  the profile page uses the person). The fallbacks live in
  `website/context_processors.py`.
- JSON-LD: `WebSite` and `Organization` on every page, `BlogPosting` on a post
  (with headline, date, author and the publisher logo), `ProfilePage` with a
  `Person` on a profile. Search results, the dashboard and the account pages are
  `noindex`.
- Google Analytics is only in the page when `GOOGLE_ANALYTICS_ID` is set in
  `.env`; otherwise there is no third party script at all.
- The two fonts ship with the site (`statics/webfonts/`, `@font-face` at the top
  of `style.css`, the latin one preloaded): no request to a font CDN and no
  `@import` in the stylesheet. The three home slides are the covers of Italy,
  Australia and Indonesia, and a phone gets a 900px copy of the slide.
- A cover is 1600px wide but a card draws it at 400, so the pictures get small
  copies (`blog/italy.w400.jpg`, `blog/italy.w800.jpg`, `blog/italy.w1200.jpg`,
  avatars `96` and `192`) and the templates offer them with `srcset`/`sizes`.
  They are a build product and stay out of git; draw them after a deploy (or
  after uploading a new picture):

```bash
python manage.py make_image_variants
```

The command is idempotent, skips pictures that are already small enough, and
`--force` redraws the copies after the original was replaced.

## Deploying (Render / Railway / any VPS)

```bash
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py make_image_variants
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
- Signup is two steps. The form saves a `PendingSignup` row and mails a six
  digit code; the `User` is created only when that code comes back, so an
  unconfirmed address is never a real account. The code expires in 10 minutes,
  five wrong tries lock it, a new code needs a 60 second wait, and abandoned
  rows are purged after a day. Locally the mail backend is the console one, so
  `runserver` prints the code in the terminal.
- Logging in with the email and password of an unconfirmed signup does not
  fail: it mails a new code and opens the code page.
- `db.sqlite3` and the demo covers in `media/blog/` are committed on purpose so
  a clone runs without extra steps. New uploads (avatars, post images) land in
  `media/` and stay ignored. The demo accounts all use `1234`, never put real
  data in that file.
- Every `User` gets a `Profile` from a `post_save` signal; a data migration
  fills the row for accounts that existed before the profile did.
- Tests: `python manage.py test`