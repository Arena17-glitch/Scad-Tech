"""JSON serialization helpers for PostgreSQL models."""
from __future__ import annotations

from typing import Any

from .models import Address, Contact, PipelineRunLog


def serialize_address(address: Address) -> dict[str, Any]:
    return {
        "id": address.pk,
        "label": address.label,
        "street_line1": address.street_line1,
        "street_line2": address.street_line2,
        "city": address.city,
        "state": address.state,
        "postal_code": address.postal_code,
        "country": address.country,
        "is_primary": address.is_primary,
        "created_at": address.created_at.isoformat(),
    }


def serialize_contact(contact: Contact) -> dict[str, Any]:
    return {
        "id": contact.pk,
        "mongo_source_id": contact.mongo_source_id,
        "first_name": contact.first_name,
        "last_name": contact.last_name,
        "full_name": contact.full_name,
        "email": contact.email,
        "phone": contact.phone,
        "company": contact.company,
        "notes": contact.notes,
        "source": contact.source,
        "tags": [t.name for t in contact.tags.all()],
        "addresses": [serialize_address(a) for a in contact.addresses.all()],
        "extra_metadata": contact.extra_metadata,
        "source_created_at": contact.source_created_at.isoformat() if contact.source_created_at else None,
        "migrated_at": contact.migrated_at.isoformat(),
        "updated_at": contact.updated_at.isoformat(),
    }


def serialize_pipeline_log(log: PipelineRunLog) -> dict[str, Any]:
    return {
        "id": log.pk,
        "mongo_id": log.mongo_id,
        "contact_id": log.contact_id,
        "contact_name": log.contact.full_name if log.contact else None,
        "status": log.status,
        "addresses_created": log.addresses_created,
        "shifted_from_mongo": log.shifted_from_mongo,
        "detection_mode": log.detection_mode,
        "duration_ms": log.duration_ms,
        "error_message": log.error_message,
        "processed_at": log.processed_at.isoformat(),
    }
