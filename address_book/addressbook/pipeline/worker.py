import logging
import threading
from datetime import datetime, timezone
from typing import Any

from django.conf import settings
from django.db import close_old_connections
from pymongo.errors import OperationFailure, PyMongoError

from addressbook.models import PipelineState, PipelineSyncLog
from addressbook.mongo import (
    claim_document_by_id,
    claim_next_pending_batch,
    ensure_mongo_indexes,
    get_intake_collection,
)
from addressbook.pipeline.loader import shift_document_to_postgres

logger = logging.getLogger('addressbook.pipeline')

RESUME_TOKEN_KEY = 'change_stream_resume_token'

_status_lock = threading.Lock()
_pipeline_status: dict[str, Any] = {
    'running': False,
    'mode': 'idle',
    'last_run_at': None,
    'last_error': None,
    'total_shifted': 0,
    'total_failed': 0,
}
_runner_thread: threading.Thread | None = None
_runner_stop_event: threading.Event | None = None


def _update_status(**kwargs: Any) -> None:
    with _status_lock:
        _pipeline_status.update(kwargs)


def get_pipeline_status() -> dict[str, Any]:
    with _status_lock:
        return dict(_pipeline_status)


def run_pending_sweep(
    batch_size: int | None = None,
    shift_mode: str | None = None,
    collection=None,
) -> dict[str, int]:
    """Claim and shift all currently pending MongoDB records into PostgreSQL."""
    effective_batch = batch_size or settings.PIPELINE_BATCH_SIZE
    summary = {'processed': 0, 'shifted': 0, 'skipped': 0, 'failed': 0}

    while True:
        claimed = claim_next_pending_batch(batch_size=effective_batch, collection=collection)
        if not claimed:
            break

        for doc in claimed:
            log = shift_document_to_postgres(doc, shift_mode=shift_mode, collection=collection)
            summary['processed'] += 1
            if log.status == PipelineSyncLog.Status.SHIFTED:
                summary['shifted'] += 1
            elif log.status == PipelineSyncLog.Status.SKIPPED:
                summary['skipped'] += 1
            else:
                summary['failed'] += 1

        if len(claimed) < effective_batch:
            break

    if summary['processed'] > 0:
        with _status_lock:
            _pipeline_status['total_shifted'] += summary['shifted']
            _pipeline_status['total_failed'] += summary['failed']
            _pipeline_status['last_run_at'] = datetime.now(timezone.utc).isoformat()

    return summary


def _load_resume_token() -> dict[str, Any] | None:
    state = PipelineState.objects.filter(key=RESUME_TOKEN_KEY).first()
    if state and isinstance(state.value, dict) and state.value:
        return state.value
    return None


def _save_resume_token(token: dict[str, Any] | None) -> None:
    if not token:
        return
    PipelineState.objects.update_or_create(
        key=RESUME_TOKEN_KEY,
        defaults={'value': token},
    )


def _is_change_stream_unsupported(exc: OperationFailure) -> bool:
    # Code 40573: The $changeStream stage is only supported on replica sets
    # Code 136: capped / unsupported change stream topology
    if exc.code in (40573, 136):
        return True
    return 'replica set' in str(exc).lower() or 'changestream' in str(exc).lower()


def watch_loop(
    stop_event: threading.Event,
    poll_interval: float | None = None,
    batch_size: int | None = None,
    shift_mode: str | None = None,
) -> None:
    """Continuously detect new MongoDB documents via Change Streams or polling fallback."""
    interval = poll_interval if poll_interval is not None else settings.PIPELINE_POLL_INTERVAL
    _update_status(running=True, last_error=None)
    logger.info('Automated MongoDB -> PostgreSQL pipeline started (poll_interval=%ss).', interval)

    try:
        collection = get_intake_collection()
        ensure_mongo_indexes(collection=collection)
    except PyMongoError as exc:
        logger.warning('MongoDB unavailable at pipeline startup: %s', exc)
        _update_status(mode='waiting_for_mongo', last_error=str(exc))
        collection = None

    while not stop_event.is_set():
        close_old_connections()
        try:
            if collection is None:
                collection = get_intake_collection()
                ensure_mongo_indexes(collection=collection)

            # Drain any backlog before opening a stream or sleeping
            run_pending_sweep(batch_size=batch_size, shift_mode=shift_mode, collection=collection)
            _update_status(last_run_at=datetime.now(timezone.utc).isoformat(), last_error=None)

            resume_token = _load_resume_token()
            watch_kwargs: dict[str, Any] = {'max_await_time_ms': 1000}
            if resume_token:
                watch_kwargs['resume_after'] = resume_token

            pipeline_filter = [{'$match': {'operationType': 'insert'}}]
            with collection.watch(pipeline_filter, **watch_kwargs) as stream:
                _update_status(mode='change_stream')
                logger.info('Listening to MongoDB Change Stream for real-time inserts.')
                while not stop_event.is_set():
                    change = stream.try_next()
                    if change is None:
                        _update_status(last_run_at=datetime.now(timezone.utc).isoformat())
                        continue

                    doc_id = change.get('documentKey', {}).get('_id')
                    if doc_id is not None:
                        claimed = claim_document_by_id(doc_id, collection=collection)
                        if claimed is not None:
                            log = shift_document_to_postgres(
                                claimed,
                                shift_mode=shift_mode,
                                collection=collection,
                            )
                            with _status_lock:
                                if log.status == PipelineSyncLog.Status.SHIFTED:
                                    _pipeline_status['total_shifted'] += 1
                                elif log.status == PipelineSyncLog.Status.FAILED:
                                    _pipeline_status['total_failed'] += 1
                    _save_resume_token(stream.resume_token)
                    _update_status(last_run_at=datetime.now(timezone.utc).isoformat())

        except OperationFailure as exc:
            if _is_change_stream_unsupported(exc):
                if get_pipeline_status().get('mode') != 'polling':
                    logger.info(
                        'MongoDB is standalone (Change Streams require a replica set); '
                        'using automated polling every %.2fs.',
                        interval,
                    )
                _update_status(mode='polling', last_error=None)
                stop_event.wait(interval)
            else:
                logger.error('MongoDB operation error in pipeline: %s', exc)
                _update_status(mode='error', last_error=str(exc))
                stop_event.wait(max(interval, 2.0))
        except PyMongoError as exc:
            logger.warning('MongoDB connection error in pipeline: %s', exc)
            _update_status(mode='reconnecting', last_error=str(exc))
            collection = None
            stop_event.wait(max(interval, 2.0))
        except Exception as exc:
            logger.exception('Unexpected pipeline loop error')
            _update_status(mode='error', last_error=str(exc))
            stop_event.wait(max(interval, 2.0))

    _update_status(running=False, mode='stopped')
    logger.info('Automated MongoDB -> PostgreSQL pipeline stopped.')


def start_background_pipeline() -> bool:
    """Start the in-process pipeline daemon thread if not already running."""
    global _runner_thread, _runner_stop_event
    if _runner_thread is not None and _runner_thread.is_alive():
        return False

    _runner_stop_event = threading.Event()
    _runner_thread = threading.Thread(
        target=watch_loop,
        args=(_runner_stop_event,),
        name='addressbook-mongo-pg-pipeline',
        daemon=True,
    )
    _runner_thread.start()
    return True


def stop_background_pipeline(timeout: float = 3.0) -> None:
    """Signal the background pipeline thread to stop."""
    global _runner_thread, _runner_stop_event
    if _runner_stop_event is not None:
        _runner_stop_event.set()
    if _runner_thread is not None and _runner_thread.is_alive():
        _runner_thread.join(timeout=timeout)
    _runner_thread = None
    _runner_stop_event = None

