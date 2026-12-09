"""Management command to run the automated MongoDB -> PostgreSQL Address Book pipeline."""
import signal
import threading

from django.core.management.base import BaseCommand

from contacts.pipeline import AddressPipelineService


class Command(BaseCommand):
    help = "Detect new address documents in MongoDB, transform them, and shift them to PostgreSQL."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--once",
            action="store_true",
            help="Run a single catch-up sweep of pending MongoDB entries and exit.",
        )
        parser.add_argument(
            "--poll-interval",
            type=float,
            default=None,
            help="Polling fallback interval in seconds when MongoDB Change Streams are unavailable.",
        )

    def handle(self, *args, **options) -> None:
        service = AddressPipelineService()

        if options["once"]:
            results = service.sweep_pending(detection_mode="manual_cli")
            succeeded = sum(1 for r in results if r.status == "success")
            failed = sum(1 for r in results if r.status == "failed")
            self.stdout.write(
                self.style.SUCCESS(
                    f"Pipeline sweep finished: {len(results)} processed ({succeeded} succeeded, {failed} failed)."
                )
            )
            return

        stop_event = threading.Event()

        def _shutdown(signum, frame) -> None:
            self.stdout.write(f"\nReceived signal {signum}; shutting down pipeline...")
            stop_event.set()

        signal.signal(signal.SIGINT, _shutdown)
        signal.signal(signal.SIGTERM, _shutdown)

        self.stdout.write(self.style.SUCCESS("Starting automated MongoDB -> PostgreSQL pipeline..."))
        service.run_forever(stop_event=stop_event, poll_interval=options["poll_interval"])
