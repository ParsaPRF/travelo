"""Entry point for cPanel's "Setup Python App" (Passenger).

The panel asks for a startup file and an entry point, point it at this file and
at ``application``. gunicorn deployments keep using ``travelo.wsgi`` and can
ignore this file.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'travelo.setting.prod')

from travelo.wsgi import application  # noqa: E402,F401
