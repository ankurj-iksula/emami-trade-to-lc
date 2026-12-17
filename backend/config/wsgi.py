"""Module: config / WSGI entry point.
The web container starts the app from here.
Scope: infra
"""

import os

from django.core.wsgi import get_wsgi_application

# Use the project settings unless the container sets others.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
# The single entry point the web server calls.
application = get_wsgi_application()
