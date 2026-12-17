"""
Django settings shared by dev.py and prod.py.

Anything that differs between a laptop and a server lives in travelo/setting/.
Secrets come from environment variables so nothing private sits in git.
"""
import os
from pathlib import Path

from django.contrib.messages import constants as messages

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ('1', 'true', 'yes', 'on')


def load_env_file(path):
    # small KEY=value reader so we do not need python-dotenv just for this.
    # a variable that is already exported always wins over the file.
    try:
        lines = Path(path).read_text(encoding='utf-8').splitlines()
    except FileNotFoundError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, _, value = line.partition('=')
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value


load_env_file(BASE_DIR / '.env')


# SECRET_KEY is never committed for real deployments, prod.py requires it.
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'django-insecure-local-only-do-not-deploy')

DEBUG = env_bool('DJANGO_DEBUG', False)

ALLOWED_HOSTS = [
    host.strip() for host in os.environ.get('DJANGO_ALLOWED_HOSTS', '').split(',')
    if host.strip()
]

# django.contrib.sites is used by sitemaps, robots.txt and the reset-password mail
SITE_ID = int(os.environ.get('SITE_ID', '1'))
SITE_DOMAIN = os.environ.get('SITE_DOMAIN', '127.0.0.1:8000')
SITE_NAME = os.environ.get('SITE_NAME', 'travelo')
# the sentence that goes into <meta name="description"> when a page has none
SITE_DESCRIPTION = os.environ.get(
    'SITE_DESCRIPTION',
    'Travelo is a small travel blog about the places we visited, the routes we '
    'took and what we would do differently next time.',
)
# set a measurement id in .env to switch Google Analytics on; empty means off
GOOGLE_ANALYTICS_ID = os.environ.get('GOOGLE_ANALYTICS_ID', '')

INSTALLED_APPS = [
    'multi_captcha_admin',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    'django.contrib.sites',
    'django.contrib.sitemaps',
    'captcha',
    'django_summernote',
    'robots',
    'taggit',
    'django_extensions',
    'website.apps.WebsiteConfig',
    'blog',
    'accounts',
    'dashboard',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    # one canonical host: www.example.com is a 301 to example.com
    'website.middleware.CanonicalHostMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'travelo.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'website.context_processors.social_links',
                'website.context_processors.seo',
            ],
        },
    },
]

WSGI_APPLICATION = 'travelo.wsgi.application'
ASGI_APPLICATION = 'travelo.asgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# set DB_ENGINE to use a real database instead of the sqlite file
if os.environ.get('DB_ENGINE', '').strip():
    if os.environ.get('DB_USE_PYMYSQL') == 'True':
        import pymysql
        pymysql.install_as_MySQLdb()

    DATABASES['default'] = {
        'ENGINE': os.environ['DB_ENGINE'].strip(),
        'NAME': os.environ.get('DB_NAME', ''),
        'USER': os.environ.get('DB_USER', ''),
        'PASSWORD': os.environ.get('DB_PASSWORD', ''),
        'HOST': os.environ.get('DB_HOST', 'localhost'),
        'PORT': os.environ.get('DB_PORT', ''),
    }
    if 'mysql' in DATABASES['default']['ENGINE']:
        DATABASES['default']['OPTIONS'] = {'charset': 'utf8mb4'}

# Only the length is a hard rule. A password that looks like the username or
# is a common one is a bad idea, not a reason to send the form back; the signup
# view says so with a warning alert and lets the person continue.
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 8},
    },
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
MEDIA_URL = '/media/'
STATIC_ROOT = BASE_DIR / 'static'
MEDIA_ROOT = BASE_DIR / 'media'
STATICFILES_DIRS = [BASE_DIR / 'statics']

# nginx keeps /static/ for 30 days, so the URL of a file has to change when the
# file does.  The storage below puts a content hash in every collected name
# (css/blog.css -> css/blog.<hash>.css); see travelo/storage.py.
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'travelo.storage.HashedStaticFilesStorage'},
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# admin pages put summernote inside an iframe, so frames stay allowed on same host
X_FRAME_OPTIONS = 'SAMEORIGIN'

# bootstrap 4 alert classes
MESSAGE_TAGS = {
    messages.ERROR: 'danger',
    messages.SUCCESS: 'success',
    messages.WARNING: 'warning',
    messages.INFO: 'info',
}

# Authentication
LOGIN_URL = '/accounts/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'

# summernote
SUMMERNOTE_THEME = 'bs4'
SUMMERNOTE_CONFIG = {
    'iframe': True,
    'summernote': {
        'airMode': False,
        'width': '100%',
        'height': '480',
        'toolbar': [
            ['style', ['style']],
            ['font', ['bold', 'underline', 'clear']],
            ['fontname', ['fontname']],
            ['color', ['color']],
            ['para', ['ul', 'ol', 'paragraph']],
            ['table', ['table']],
            ['insert', ['link', 'picture', 'video']],
            ['view', ['fullscreen', 'codeview', 'help']],
        ],
    },
}

MULTI_CAPTCHA_ADMIN = {
    'engine': 'simple-captcha',
}

# the default 120x40 captcha is too small for the contact form
CAPTCHA_IMAGE_SIZE = (160, 56)
CAPTCHA_FONT_SIZE = 32

# robots.txt + sitemap.xml
ROBOTS_USE_HOST = True
ROBOTS_USE_SITEMAP = True

# Email: console in development (the reset link is printed in the terminal).
# prod.py switches to SMTP when EMAIL_HOST / EMAIL_HOST_USER are set.
EMAIL_BACKEND = os.environ.get(
    'EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend'
)
EMAIL_HOST = os.environ.get('EMAIL_HOST', '')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS', True)
EMAIL_USE_SSL = env_bool('EMAIL_USE_SSL', False)
EMAIL_TIMEOUT = int(os.environ.get('EMAIL_TIMEOUT', '15'))
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'no-reply@localhost')

# Gmail over the API, for hosts that block the outgoing smtp ports. The refresh
# token is the switch, see travelo/email_backend.py.
GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', '')
GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', '')
GOOGLE_REFRESH_TOKEN = os.environ.get('GOOGLE_REFRESH_TOKEN', '')
GMAIL_SENDER = os.environ.get('GMAIL_SENDER', '')

if GOOGLE_REFRESH_TOKEN:
    EMAIL_BACKEND = 'travelo.email_backend.GmailApiBackend'

# Password reset links stay valid for one day instead of Django's three
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24