"""Transform semi-structured MongoDB contact/address documents into relational data."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from .mongo import to_json_safe


class TransformationError(ValueError):
    """Raised when a MongoDB document cannot be transformed into relational models."""


_LABEL_MAP = {
    "home": "home",
    "personal": "home",
    "residence": "home",
    "residential": "home",
    "work": "work",
    "office": "work",
    "business": "work",
    "billing": "billing",
    "shipping": "shipping",
    "delivery": "shipping",
    "other": "other",
}

_KNOWN_CONTACT_KEYS = {
    "_id",
    "id",
    "first_name",
    "last_name",
    "full_name",
    "name",
    "email",
    "emails",
    "phone",
    "phone_number",
    "mobile",
    "phones",
    "company",
    "organization",
    "org",
    "notes",
    "note",
    "tags",
    "source",
    "address",
    "addresses",
    "street",
    "street_line1",
    "address_line1",
    "address1",
    "street_line2",
    "address_line2",
    "address2",
    "apt",
    "suite",
    "city",
    "town",
    "state",
    "province",
    "region",
    "postal_code",
    "zip",
    "zip_code",
    "postcode",
    "country",
    "label",
    "type",
    "is_primary",
    "pipeline_status",
    "created_at",
    "processed_at",
    "processing_started_at",
    "error_message",
}


@dataclass(frozen=True)
class TransformedAddress:
    """Normalized relational address payload ready for PostgreSQL insertion."""

    label: str
    street_line1: str
    street_line2: str
    city: str
    state: str
    postal_code: str
    country: str
    is_primary: bool


@dataclass(frozen=True)
class TransformedContact:
    """Normalized relational contact payload ready for PostgreSQL insertion."""

    mongo_source_id: str
    first_name: str
    last_name: str
    full_name: str
    email: str
    phone: str
    company: str
    notes: str
    source: str
    tags: list[str]
    addresses: list[TransformedAddress]
    extra_metadata: dict[str, Any] = field(default_factory=dict)
    source_created_at: Optional[datetime] = None


def _clean_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _first_present(mapping: dict[str, Any], *keys: str) -> str:
    for key in keys:
        val = mapping.get(key)
        if isinstance(val, list) and val:
            cleaned = _clean_str(val[0])
            if cleaned:
                return cleaned
        elif val is not None:
            cleaned = _clean_str(val)
            if cleaned:
                return cleaned
    return ""


def _extract_names(doc: dict[str, Any]) -> tuple[str, str, str]:
    first_name = _clean_str(doc.get("first_name"))
    last_name = _clean_str(doc.get("last_name"))
    full_name = _clean_str(doc.get("full_name"))

    name_field = doc.get("name")
    if isinstance(name_field, dict):
        first_name = first_name or _first_present(name_field, "first", "first_name", "given")
        last_name = last_name or _first_present(name_field, "last", "last_name", "family")
        full_name = full_name or _clean_str(name_field.get("full"))
    elif isinstance(name_field, str) and not full_name:
        full_name = name_field.strip()

    if not full_name and (first_name or last_name):
        full_name = f"{first_name} {last_name}".strip()
    elif full_name and not (first_name or last_name):
        parts = full_name.split(None, 1)
        first_name = parts[0]
        last_name = parts[1] if len(parts) > 1 else ""

    return first_name, last_name, full_name


def _extract_tags(raw_tags: Any) -> list[str]:
    if not raw_tags:
        return []
    if isinstance(raw_tags, str):
        items = raw_tags.split(",")
    elif isinstance(raw_tags, (list, tuple, set)):
        items = list(raw_tags)
    else:
        return []

    seen: set[str] = set()
    normalized: list[str] = []
    for item in items:
        tag = _clean_str(item).lower()
        if tag and tag not in seen:
            seen.add(tag)
            normalized.append(tag[:64])
    return normalized


def _normalize_label(raw_label: Any) -> str:
    cleaned = _clean_str(raw_label).lower()
    return _LABEL_MAP.get(cleaned, "other" if cleaned else "home")


def _parse_address_dict(raw: dict[str, Any]) -> Optional[TransformedAddress]:
    street_line1 = _first_present(raw, "street_line1", "street", "address_line1", "address1", "line1")
    street_line2 = _first_present(raw, "street_line2", "address_line2", "address2", "line2", "apt", "suite")
    city = _first_present(raw, "city", "town", "locality")
    state = _first_present(raw, "state", "province", "region", "county")
    postal_code = _first_present(raw, "postal_code", "zip", "zip_code", "postcode")
    country = _first_present(raw, "country", "country_name") or "United States"
    label = _normalize_label(raw.get("label") or raw.get("type"))
    is_primary = bool(raw.get("is_primary", False))

    if not street_line1 and not city:
        return None
    if not street_line1 or not city:
        raise TransformationError(
            "Each address must include both a street address (street_line1/street) and city."
        )

    return TransformedAddress(
        label=label,
        street_line1=street_line1[:255],
        street_line2=street_line2[:255],
        city=city[:120],
        state=state[:120],
        postal_code=postal_code[:32],
        country=country[:120],
        is_primary=is_primary,
    )


def _extract_addresses(doc: dict[str, Any]) -> list[TransformedAddress]:
    raw_candidates: list[dict[str, Any]] = []

    if isinstance(doc.get("addresses"), list):
        for entry in doc["addresses"]:
            if isinstance(entry, dict):
                raw_candidates.append(entry)
            else:
                raise TransformationError("Elements of 'addresses' must be objects.")

    if isinstance(doc.get("address"), dict):
        raw_candidates.append(doc["address"])

    # Support flat root-level address fields when no nested addresses were given
    if not raw_candidates:
        flat_addr = _parse_address_dict(doc)
        if flat_addr is not None:
            parsed = [flat_addr]
        else:
            parsed = []
    else:
        parsed = []
        for candidate in raw_candidates:
            addr = _parse_address_dict(candidate)
            if addr is not None:
                parsed.append(addr)

    if not parsed:
        raise TransformationError(
            "Incoming document must contain at least one valid address with street and city."
        )

    # Guarantee exactly one primary address
    has_primary = any(addr.is_primary for addr in parsed)
    normalized: list[TransformedAddress] = []
    primary_assigned = False
    for idx, addr in enumerate(parsed):
        should_be_primary = (addr.is_primary and not primary_assigned) or (not has_primary and idx == 0)
        if should_be_primary:
            primary_assigned = True
        normalized.append(
            TransformedAddress(
                label=addr.label,
                street_line1=addr.street_line1,
                street_line2=addr.street_line2,
                city=addr.city,
                state=addr.state,
                postal_code=addr.postal_code,
                country=addr.country,
                is_primary=should_be_primary,
            )
        )
    return normalized


def _parse_created_at(raw_dt: Any) -> Optional[datetime]:
    if isinstance(raw_dt, datetime):
        return raw_dt if raw_dt.tzinfo else raw_dt.replace(tzinfo=timezone.utc)
    if isinstance(raw_dt, str) and raw_dt.strip():
        try:
            dt = datetime.fromisoformat(raw_dt.strip().replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def transform_mongo_document(doc: dict[str, Any]) -> TransformedContact:
    """Validate and transform a raw MongoDB document into relational structures."""
    if not isinstance(doc, dict):
        raise TransformationError("Document must be a dictionary.")

    mongo_source_id = _clean_str(doc.get("_id") or doc.get("id"))
    if not mongo_source_id:
        raise TransformationError("Document is missing '_id'.")

    first_name, last_name, full_name = _extract_names(doc)
    email = _first_present(doc, "email", "emails")
    if not full_name and email:
        full_name = email.split("@", 1)[0]
        first_name = full_name
    if not full_name:
        raise TransformationError("Document must include a contact name (full_name/first_name) or email.")

    phone = _first_present(doc, "phone", "phone_number", "mobile", "phones")
    company = _first_present(doc, "company", "organization", "org")
    notes = _first_present(doc, "notes", "note")
    source = _clean_str(doc.get("source")) or "mongodb_pipeline"
    tags = _extract_tags(doc.get("tags"))
    addresses = _extract_addresses(doc)

    extra_metadata = {
        str(k): to_json_safe(v)
        for k, v in doc.items()
        if str(k) not in _KNOWN_CONTACT_KEYS
    }

    return TransformedContact(
        mongo_source_id=mongo_source_id[:64],
        first_name=first_name[:120],
        last_name=last_name[:120],
        full_name=full_name[:255],
        email=email[:254],
        phone=phone[:64],
        company=company[:200],
        notes=notes,
        source=source[:64],
        tags=tags,
        addresses=addresses,
        extra_metadata=extra_metadata,
        source_created_at=_parse_created_at(doc.get("created_at")),
    )
