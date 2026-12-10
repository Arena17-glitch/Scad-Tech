import os
import sys

from django.apps import AppConfig
from django.conf import settings


def _should_autostart_pipeline() -> bool:
    if not getattr(settings, 'AUTO_START_PIPELINE', False):
        return False

    argv = sys.argv
    if len(argv) >= 2 and os.path.basename(argv[0]) == 'manage.py':
        cmd = argv[1]
        if cmd == 'runserver':
            return '--noreload' in argv or os.environ.get('RUN_MAIN') == 'true'
        return False

    # Non-manage.py servers (e.g. wsgi/asgi)
    return 'pytest' not in argv[0]


class AddressbookConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'addressbook'

    def ready(self):
        if _should_autostart_pipeline():
            from addressbook.pipeline.worker import start_background_pipeline

            start_background_pipeline()
