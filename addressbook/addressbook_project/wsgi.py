"""WSGI config for addressbook_project."""
import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "addressbook_project.settings")
application = get_wsgi_application()
