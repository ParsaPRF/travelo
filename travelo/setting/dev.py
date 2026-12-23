"""Local development settings: `python manage.py runserver` uses these."""
from travelo.settings import *  # noqa: F401,F403
from travelo.settings import INSTALLED_APPS, MIDDLEWARE

DEBUG = True

# fine to keep the fallback here, prod.py refuses to start without a real key
SECRET_KEY = 'django-insecure-local-only-do-not-deploy'

ALLOWED_HOSTS = ['127.0.0.1', 'localhost', 'testserver']

# django-debug-toolbar only belongs on a laptop
INSTALLED_APPS = INSTALLED_APPS + ['debug_toolbar']
MIDDLEWARE = [
    'debug_toolbar.middleware.DebugToolbarMiddleware',
    'website.middleware.development_404',
] + MIDDLEWARE
INTERNAL_IPS = ['127.0.0.1']
DEBUG_TOOLBAR_CONFIG = {'SHOW_COLLAPSED': True}

# cookies are sent over plain http locally
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

X_FRAME_OPTIONS = 'SAMEORIGIN'