import logging
from typing import Any

from django.conf import settings
from django.db import transaction

from addressbook.models import Address, Contact, PipelineSyncLog, Tag
from addressbook.mongo import mark_failed, mark_shifted, serialize_mongo_doc
from addressbook.pipeline.transformer import TransformationError, transform_document

logger = logging.getLogger('addressbook.pipeline')


def _resolve_contact(payload) -> Contact:
    """Find an existing Contact by email (if provided) or create a new one."""
    contact = None
    if payload.email:
        contact = Contact.objects.filter(email__iexact=payload.email).first()

    if contact is None:
        contact = Contact.objects.create(
            first_name=payload.first_name,
            last_name=payload.last_name,
            full_name=payload.full_name,
            email=payload.email,
            phone=payload.phone,
            company=payload.company,
            notes=payload.notes,
        )
    else:
        updated_fields: list[str] = []
        if payload.phone and not contact.phone:
            contact.phone = payload.phone
            updated_fields.append('phone')
        if payload.company and not contact.company:
            contact.company = payload.company
            updated_fields.append('company')
        if payload.notes and not contact.notes:
            contact.notes = payload.notes
            updated_fields.append('notes')
        if updated_fields:
            contact.save(update_fields=[*updated_fields, 'updated_at'])

    if payload.tags:
        tag_objects = [Tag.objects.get_or_create(name=name)[0] for name in payload.tags]
        contact.tags.add(*tag_objects)

    return contact


def shift_document_to_postgres(
    doc: dict[str, Any],
    shift_mode: str | None = None,
    collection=None,
) -> PipelineSyncLog:
    """Transform a MongoDB document, persist it in PostgreSQL, and shift it out of MongoDB."""
    raw_id = doc.get('_id')
    mongo_id = str(raw_id) if raw_id is not None else ''
    effective_shift_mode = (shift_mode or settings.PIPELINE_SHIFT_MODE).lower()
    snapshot = serialize_mongo_doc(doc)

    try:
        payload = transform_document(doc)
    except TransformationError as exc:
        logger.warning('Transformation failed for Mongo doc %s: %s', mongo_id, exc)
        if raw_id is not None:
            mark_failed(raw_id, str(exc), collection=collection)
        return PipelineSyncLog.objects.create(
            mongo_id=mongo_id,
            status=PipelineSyncLog.Status.FAILED,
            source=str(doc.get('source') or 'intake')[:64],
            raw_snapshot=snapshot,
            error_message=str(exc),
        )

    try:
        with transaction.atomic():
            contact = _resolve_contact(payload)
            addresses_created = 0
            total_addrs = len(payload.addresses)

            for idx, addr in enumerate(payload.addresses):
                idempotency_key = mongo_id if total_addrs == 1 else f'{mongo_id}:{idx}'
                if idempotency_key and Address.objects.filter(source_mongo_id=idempotency_key).exists():
                    continue

                if addr.is_primary:
                    contact.addresses.filter(is_primary=True).update(is_primary=False)

                Address.objects.create(
                    contact=contact,
                    label=addr.label,
                    street_line1=addr.street_line1,
                    street_line2=addr.street_line2,
                    city=addr.city,
                    state_province=addr.state_province,
                    postal_code=addr.postal_code,
                    country_code=addr.country_code,
                    country_name=addr.country_name,
                    is_primary=addr.is_primary,
                    source_mongo_id=idempotency_key or None,
                )
                addresses_created += 1

            log_status = (
                PipelineSyncLog.Status.SHIFTED
                if addresses_created > 0
                else PipelineSyncLog.Status.SKIPPED
            )
            sync_log = PipelineSyncLog.objects.create(
                mongo_id=mongo_id,
                status=log_status,
                source=payload.source,
                contact=contact,
                addresses_created=addresses_created,
                raw_snapshot=snapshot,
            )

        if raw_id is not None:
            mark_shifted(raw_id, shift_mode=effective_shift_mode, collection=collection)

        logger.info(
            'Shifted Mongo doc %s -> Contact #%s (%s), addresses_created=%s, mode=%s',
            mongo_id,
            contact.pk,
            contact.full_name,
            addresses_created,
            effective_shift_mode,
        )
        return sync_log

    except Exception as exc:
        logger.exception('Unexpected error shifting Mongo doc %s into PostgreSQL', mongo_id)
        if raw_id is not None:
            mark_failed(raw_id, str(exc), collection=collection)
        return PipelineSyncLog.objects.create(
            mongo_id=mongo_id,
            status=PipelineSyncLog.Status.FAILED,
            source=payload.source,
            raw_snapshot=snapshot,
            error_message=str(exc),
        )

