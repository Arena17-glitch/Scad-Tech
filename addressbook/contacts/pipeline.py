"""Automated MongoDB -> PostgreSQL detection, transformation, and shift pipeline."""
from __future__ import annotations

from dataclasses import dataclass
import logging
import threading
import time
from typing import Any, Optional

from django.conf import settings
from django.db import close_old_connections, transaction
from pymongo.errors import OperationFailure, PyMongoError

from .models import Address, Contact, PipelineRunLog, Tag
from .mongo import MongoStagingRepository, to_json_safe
from .transformer import TransformationError, transform_mongo_document

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PipelineResult:
    """Outcome summary for processing a single MongoDB staging document."""

    mongo_id: str
    status: str
    contact_id: Optional[int] = None
    addresses_created: int = 0
    shifted_from_mongo: bool = False
    error_message: str = ""


class AddressPipelineService:
    """Detects new MongoDB address documents, transforms them, and shifts them to PostgreSQL."""

    def __init__(self, repo: Optional[MongoStagingRepository] = None) -> None:
        self.repo = repo or MongoStagingRepository()

    def process_document(
        self,
        doc: dict[str, Any],
        detection_mode: str = "manual",
    ) -> PipelineResult:
        """Transform one claimed MongoDB document, persist to PostgreSQL, and shift out of MongoDB."""
        started = time.monotonic()
        mongo_id = str(doc.get("_id") or doc.get("id") or "")
        raw_snapshot = to_json_safe(doc)

        try:
            transformed = transform_mongo_document(doc)
            delete_from_mongo = bool(getattr(settings, "PIPELINE_SHIFT_DELETE_FROM_MONGO", True))

            with transaction.atomic():
                contact, _created = Contact.objects.update_or_create(
                    mongo_source_id=transformed.mongo_source_id,
                    defaults={
                        "first_name": transformed.first_name,
                        "last_name": transformed.last_name,
                        "full_name": transformed.full_name,
                        "email": transformed.email,
                        "phone": transformed.phone,
                        "company": transformed.company,
                        "notes": transformed.notes,
                        "source": transformed.source,
                        "extra_metadata": transformed.extra_metadata,
                        "source_created_at": transformed.source_created_at,
                    },
                )

                # Replace addresses cleanly on idempotent re-run
                contact.addresses.all().delete()
                address_objs = [
                    Address(
                        contact=contact,
                        label=addr.label,
                        street_line1=addr.street_line1,
                        street_line2=addr.street_line2,
                        city=addr.city,
                        state=addr.state,
                        postal_code=addr.postal_code,
                        country=addr.country,
                        is_primary=addr.is_primary,
                    )
                    for addr in transformed.addresses
                ]
                Address.objects.bulk_create(address_objs)

                tag_objs = [Tag.objects.get_or_create(name=name)[0] for name in transformed.tags]
                contact.tags.set(tag_objs)

                duration_ms = int((time.monotonic() - started) * 1000)
                PipelineRunLog.objects.create(
                    mongo_id=mongo_id,
                    contact=contact,
                    status="success",
                    addresses_created=len(address_objs),
                    shifted_from_mongo=delete_from_mongo,
                    detection_mode=detection_mode,
                    duration_ms=duration_ms,
                    raw_document=raw_snapshot,
                )

            # Shift out of MongoDB only after the PostgreSQL transaction commits
            shifted = self.repo.complete_shift(
                mongo_id,
                delete_from_mongo=delete_from_mongo,
            )

            logger.info(
                "Shifted MongoDB entry %s -> PostgreSQL Contact #%s (%d addresses, mode=%s, %dms)",
                mongo_id,
                contact.pk,
                len(address_objs),
                detection_mode,
                duration_ms,
            )
            return PipelineResult(
                mongo_id=mongo_id,
                status="success",
                contact_id=contact.pk,
                addresses_created=len(address_objs),
                shifted_from_mongo=shifted and delete_from_mongo,
            )

        except (TransformationError, Exception) as exc:
            duration_ms = int((time.monotonic() - started) * 1000)
            error_msg = str(exc)
            logger.exception("Pipeline failed for MongoDB entry %s: %s", mongo_id, error_msg)
            if mongo_id:
                try:
                    self.repo.mark_failed(mongo_id, error_msg)
                except Exception:  # pragma: no cover - defensive Mongo failure handling
                    logger.exception("Failed to mark MongoDB entry %s as failed", mongo_id)
            PipelineRunLog.objects.create(
                mongo_id=mongo_id or "unknown",
                contact=None,
                status="failed",
                addresses_created=0,
                shifted_from_mongo=False,
                detection_mode=detection_mode,
                duration_ms=duration_ms,
                error_message=error_msg,
                raw_document=raw_snapshot,
            )
            return PipelineResult(
                mongo_id=mongo_id,
                status="failed",
                error_message=error_msg,
            )

    def process_by_id(
        self,
        mongo_id: str,
        detection_mode: str = "change_stream",
    ) -> Optional[PipelineResult]:
        """Claim a specific pending MongoDB document by ID and shift it to PostgreSQL."""
        doc = self.repo.claim_by_id(mongo_id)
        if doc is None:
            return None
        return self.process_document(doc, detection_mode=detection_mode)

    def sweep_pending(
        self,
        detection_mode: str = "poll_sweep",
        limit: int = 100,
    ) -> list[PipelineResult]:
        """Claim and process all currently pending MongoDB documents up to `limit`."""
        results: list[PipelineResult] = []
        for _ in range(limit):
            doc = self.repo.claim_next_pending()
            if doc is None:
                break
            results.append(self.process_document(doc, detection_mode=detection_mode))
        return results

    def run_forever(
        self,
        stop_event: threading.Event,
        poll_interval: Optional[float] = None,
    ) -> None:
        """Continuously detect and shift new MongoDB entries using Change Streams or polling fallback."""
        interval = float(
            poll_interval
            if poll_interval is not None
            else getattr(settings, "PIPELINE_POLL_INTERVAL_SECONDS", 2.0)
        )

        logger.info("Starting automated Address Book pipeline (poll_interval=%.2fs)", interval)
        try:
            self.repo.ensure_indexes()
        except Exception as exc:
            logger.warning("Could not ensure MongoDB indexes yet: %s", exc)

        # Initial catch-up sweep for entries inserted while pipeline was offline
        close_old_connections()
        self.sweep_pending(detection_mode="startup_sweep")

        while not stop_event.is_set():
            close_old_connections()
            if getattr(settings, "MONGO_USE_MOCK", False):
                self._run_polling_loop(stop_event, interval)
                break

            try:
                self._watch_change_stream(stop_event, interval)
            except (OperationFailure, NotImplementedError, TypeError) as exc:
                logger.info(
                    "MongoDB Change Stream unavailable (%s); falling back to polling every %.2fs",
                    exc,
                    interval,
                )
                self._run_polling_loop(stop_event, interval)
                break
            except PyMongoError as exc:
                logger.warning("MongoDB connection issue in pipeline (%s); retrying in %.2fs", exc, interval)
                stop_event.wait(interval)
            except Exception:  # pragma: no cover - defensive loop guard
                logger.exception("Unexpected error in pipeline watcher; retrying in %.2fs", interval)
                stop_event.wait(interval)

        logger.info("Automated Address Book pipeline stopped.")

    def _watch_change_stream(self, stop_event: threading.Event, sweep_interval: float) -> None:
        collection = self.repo.get_collection()
        pipeline_filter = [{"$match": {"operationType": "insert"}}]
        last_sweep = time.monotonic()

        with collection.watch(pipeline_filter, max_await_time_ms=1000) as stream:
            logger.info("Listening to MongoDB Change Stream on %s.%s", settings.MONGO_DB, settings.MONGO_COLLECTION)
            while not stop_event.is_set():
                change = stream.try_next()
                if change is not None:
                    close_old_connections()
                    doc_id = str(change.get("documentKey", {}).get("_id", ""))
                    if doc_id:
                        self.process_by_id(doc_id, detection_mode="change_stream")
                    continue

                now = time.monotonic()
                if now - last_sweep >= max(sweep_interval * 3, 5.0):
                    close_old_connections()
                    self.sweep_pending(detection_mode="poll_sweep")
                    last_sweep = now

    def _run_polling_loop(self, stop_event: threading.Event, interval: float) -> None:
        logger.info("Pipeline polling mode active (interval=%.2fs)", interval)
        while not stop_event.is_set():
            try:
                close_old_connections()
                self.sweep_pending(detection_mode="poll_sweep")
            except Exception:
                logger.exception("Error during pipeline polling sweep")
            stop_event.wait(interval)


_watcher_lock = threading.Lock()
_watcher_thread: Optional[threading.Thread] = None
_watcher_stop: Optional[threading.Event] = None


def start_background_watcher() -> bool:
    """Start an in-process daemon watcher thread if not already running."""
    global _watcher_thread, _watcher_stop
    with _watcher_lock:
        if _watcher_thread is not None and _watcher_thread.is_alive():
            return False
        stop_event = threading.Event()
        service = AddressPipelineService()
        thread = threading.Thread(
            target=service.run_forever,
            args=(stop_event,),
            name="addressbook-pipeline-watcher",
            daemon=True,
        )
        _watcher_stop = stop_event
        _watcher_thread = thread
        thread.start()
        logger.info("Started in-process pipeline background watcher thread.")
        return True


def stop_background_watcher() -> None:
    """Signal the in-process daemon watcher thread to stop."""
    global _watcher_thread, _watcher_stop
    with _watcher_lock:
        if _watcher_stop is not None:
            _watcher_stop.set()
        if _watcher_thread is not None:
            _watcher_thread.join(timeout=3.0)
        _watcher_stop = None
        _watcher_thread = None
