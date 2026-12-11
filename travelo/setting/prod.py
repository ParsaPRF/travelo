"""Settings for a real deployment (gunicorn travelo.wsgi:application)."""
import os

from django.core.exceptions import ImproperlyConfigured

from travelo.settings import *  # noqa: F401,F403
from travelo.settings import MIDDLEWARE

DEBUG = False

SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', '').strip()
if not SECRET_KEY:
    raise ImproperlyConfigured(
        'DJANGO_SECRET_KEY is not set. Generate one with: '
        'python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"'
    )

ALLOWED_HOSTS = [
    host.strip() for host in os.environ.get('DJANGO_ALLOWED_HOSTS', '').split(',')
    if host.strip()
]
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured(
        'DJANGO_ALLOWED_HOSTS is empty, set it to the domains of the site '
        '(comma separated), for example "example.com,www.example.com".'
    )

# HTTPS is terminated by the proxy in front of the app
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = os.environ.get('DJANGO_SECURE_SSL_REDIRECT', 'True') == 'True'
SECURE_HSTS_SECONDS = int(os.environ.get('DJANGO_HSTS_SECONDS', '31536000'))
# Every subdomain of this domain has to serve a valid certificate while this is
# on, a browser that has seen the header will refuse plain http there for the
# whole max-age. Keep it on when they do; turn it off before adding a new
# subdomain that is not on https yet.
SECURE_HSTS_INCLUDE_SUBDOMAINS = (
    os.environ.get('DJANGO_HSTS_INCLUDE_SUBDOMAINS', 'True') == 'True'
)
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',')
    if origin.strip()
]

# real mail on the server; without SMTP credentials mails are only printed
if (os.environ.get('EMAIL_HOST') and os.environ.get('EMAIL_HOST_USER')
        and not os.environ.get('GOOGLE_REFRESH_TOKEN')):
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'

# static files get collected into STATIC_ROOT and served by whitenoise
# (collectstatic is still needed: python manage.py collectstatic)
# after SecurityMiddleware, static files need the https redirect too
MIDDLEWARE = list(MIDDLEWARE)
MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
    },
}