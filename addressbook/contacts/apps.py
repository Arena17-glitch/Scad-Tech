"""AppConfig for the contacts Address Book application."""
import os
import sys

from django.apps import AppConfig
from django.conf import settings


class ContactsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "contacts"

    def ready(self) -> None:
        if not getattr(settings, "PIPELINE_IN_PROCESS_WATCHER", False):
            return

        # Skip watcher during CLI management commands (except runserver's child worker)
        if len(sys.argv) >= 2 and sys.argv[1] in {
            "migrate",
            "makemigrations",
            "test",
            "collectstatic",
            "shell",
            "run_pipeline",
            "seed_mongo",
        }:
            return

        if len(sys.argv) >= 2 and sys.argv[1] == "runserver" and os.environ.get("RUN_MAIN") != "true":
            return

        from .pipeline import start_background_watcher

        start_background_watcher()
