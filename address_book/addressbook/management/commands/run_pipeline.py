import signal
import threading

from django.core.management.base import BaseCommand

from addressbook.pipeline.worker import run_pending_sweep, watch_loop


class Command(BaseCommand):
    help = 'Run the automated MongoDB -> PostgreSQL Address Book ETL pipeline.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--once',
            action='store_true',
            help='Process all pending MongoDB records once and exit.',
        )
        parser.add_argument(
            '--poll-interval',
            type=float,
            default=None,
            help='Polling interval in seconds when Change Streams are unavailable.',
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=None,
            help='Maximum pending documents to claim per batch.',
        )
        parser.add_argument(
            '--shift-mode',
            choices=['delete', 'archive'],
            default=None,
            help='Whether to delete or archive MongoDB documents after shifting to PostgreSQL.',
        )

    def handle(self, *args, **options):
        if options['once']:
            summary = run_pending_sweep(
                batch_size=options['batch_size'],
                shift_mode=options['shift_mode'],
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f"Pipeline sweep complete: processed={summary['processed']}, "
                    f"shifted={summary['shifted']}, skipped={summary['skipped']}, "
                    f"failed={summary['failed']}"
                )
            )
            return

        stop_event = threading.Event()

        def _handle_signal(signum, frame):
            self.stdout.write('\nStopping pipeline gracefully...')
            stop_event.set()

        signal.signal(signal.SIGINT, _handle_signal)
        signal.signal(signal.SIGTERM, _handle_signal)

        self.stdout.write(self.style.SUCCESS('Starting MongoDB -> PostgreSQL automated pipeline...'))
        watch_loop(
            stop_event=stop_event,
            poll_interval=options['poll_interval'],
            batch_size=options['batch_size'],
            shift_mode=options['shift_mode'],
        )

