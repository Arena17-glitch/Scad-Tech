from dataclasses import dataclass, field
from typing import Any

COUNTRY_ALIASES: dict[str, tuple[str, str]] = {
    'us': ('US', 'United States'),
    'usa': ('US', 'United States'),
    'united states': ('US', 'United States'),
    'united states of america': ('US', 'United States'),
    'ca': ('CA', 'Canada'),
    'canada': ('CA', 'Canada'),
    'uk': ('GB', 'United Kingdom'),
    'gb': ('GB', 'United Kingdom'),
    'great britain': ('GB', 'United Kingdom'),
    'united kingdom': ('GB', 'United Kingdom'),
    'in': ('IN', 'India'),
    'ind': ('IN', 'India'),
    'india': ('IN', 'India'),
    'au': ('AU', 'Australia'),
    'aus': ('AU', 'Australia'),
    'australia': ('AU', 'Australia'),
    'de': ('DE', 'Germany'),
    'germany': ('DE', 'Germany'),
    'fr': ('FR', 'France'),
    'france': ('FR', 'France'),
    'jp': ('JP', 'Japan'),
    'japan': ('JP', 'Japan'),
    'sg': ('SG', 'Singapore'),
    'singapore': ('SG', 'Singapore'),
}

ALLOWED_LABELS = {'home', 'work', 'billing', 'shipping', 'other'}

LABEL_ALIASES = {
    'home': 'home',
    'residential': 'home',
    'personal': 'home',
    'work': 'work',
    'office': 'work',
    'business': 'work',
    'billing': 'billing',
    'shipping': 'shipping',
    'delivery': 'shipping',
    'other': 'other',
}


class TransformationError(ValueError):
    """Raised when a MongoDB document cannot be transformed into relational rows."""


@dataclass(frozen=True)
class NormalizedAddress:
    label: str
    street_line1: str
    street_line2: str
    city: str
    state_province: str
    postal_code: str
    country_code: str
    country_name: str
    is_primary: bool


@dataclass(frozen=True)
class NormalizedContactPayload:
    first_name: str
    last_name: str
    full_name: str
    email: str | None
    phone: str
    company: str
    notes: str
    tags: list[str] = field(default_factory=list)
    addresses: list[NormalizedAddress] = field(default_factory=list)
    source: str = 'intake'


def _clean_str(value: Any) -> str:
    if value is None:
        return ''
    return str(value).strip()


def _normalize_country(raw_country: Any, raw_code: Any = None) -> tuple[str, str]:
    candidate = _clean_str(raw_code) or _clean_str(raw_country)
    if not candidate:
        return ('US', 'United States')
    key = candidate.lower()
    if key in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[key]
    if len(candidate) == 2 and candidate.isalpha():
        code = candidate.upper()
        name = _clean_str(raw_country) if _clean_str(raw_country) and len(_clean_str(raw_country)) > 2 else code
        return (code, name)
    return (candidate[:2].upper(), candidate[:100])


def _normalize_label(raw_label: Any) -> str:
    cleaned = _clean_str(raw_label).lower()
    if not cleaned:
        return 'home'
    return LABEL_ALIASES.get(cleaned, 'other')


def _normalize_tags(raw_tags: Any) -> list[str]:
    if not raw_tags:
        return []
    if isinstance(raw_tags, str):
        items = [part.strip().lower() for part in raw_tags.split(',')]
    elif isinstance(raw_tags, (list, tuple, set)):
        items = [_clean_str(item).lower() for item in raw_tags]
    else:
        return []
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item[:64])
    return result


def _split_name(full_name: str, first_name: str, last_name: str) -> tuple[str, str, str]:
    if full_name and (not first_name):
        parts = full_name.split(None, 1)
        first_name = parts[0]
        last_name = last_name or (parts[1] if len(parts) > 1 else '')
    elif not full_name:
        full_name = f'{first_name} {last_name}'.strip()
    return first_name[:120], last_name[:120], full_name[:255]


def _extract_address(raw_addr: dict[str, Any], default_primary: bool = False) -> NormalizedAddress:
    if not isinstance(raw_addr, dict):
        raise TransformationError('Address entry must be an object.')

    street_line1 = (
        _clean_str(raw_addr.get('street_line1'))
        or _clean_str(raw_addr.get('street'))
        or _clean_str(raw_addr.get('address_line1'))
        or _clean_str(raw_addr.get('line1'))
    )
    street_line2 = (
        _clean_str(raw_addr.get('street_line2'))
        or _clean_str(raw_addr.get('apt'))
        or _clean_str(raw_addr.get('suite'))
        or _clean_str(raw_addr.get('address_line2'))
        or _clean_str(raw_addr.get('line2'))
    )
    city = _clean_str(raw_addr.get('city')) or _clean_str(raw_addr.get('town'))
    state_province = (
        _clean_str(raw_addr.get('state_province'))
        or _clean_str(raw_addr.get('state'))
        or _clean_str(raw_addr.get('province'))
        or _clean_str(raw_addr.get('region'))
    )
    postal_code = (
        _clean_str(raw_addr.get('postal_code'))
        or _clean_str(raw_addr.get('zip'))
        or _clean_str(raw_addr.get('zip_code'))
        or _clean_str(raw_addr.get('postcode'))
    ).upper()

    if not street_line1:
        raise TransformationError('Missing required street address (street_line1 / street).')
    if not city:
        raise TransformationError('Missing required city.')

    country_code, country_name = _normalize_country(
        raw_addr.get('country') or raw_addr.get('country_name'),
        raw_addr.get('country_code'),
    )
    raw_primary = raw_addr.get('is_primary')
    if raw_primary is None:
        raw_primary = raw_addr.get('primary')
    is_primary = bool(raw_primary) if raw_primary is not None else default_primary

    return NormalizedAddress(
        label=_normalize_label(raw_addr.get('label') or raw_addr.get('type')),
        street_line1=street_line1[:255],
        street_line2=street_line2[:255],
        city=city[:120],
        state_province=state_province[:120],
        postal_code=postal_code[:30],
        country_code=country_code,
        country_name=country_name,
        is_primary=is_primary,
    )


def transform_document(doc: dict[str, Any]) -> NormalizedContactPayload:
    """Transform a flexible MongoDB document into a structured relational payload."""
    if not isinstance(doc, dict):
        raise TransformationError('Incoming document must be a JSON/BSON object.')

    contact_section = doc.get('contact') if isinstance(doc.get('contact'), dict) else {}
    metadata_section = doc.get('metadata') if isinstance(doc.get('metadata'), dict) else {}

    full_name_raw = _clean_str(contact_section.get('full_name') or contact_section.get('name') or doc.get('full_name') or doc.get('name'))
    first_raw = _clean_str(contact_section.get('first_name') or doc.get('first_name'))
    last_raw = _clean_str(contact_section.get('last_name') or doc.get('last_name'))
    first_name, last_name, full_name = _split_name(full_name_raw, first_raw, last_raw)

    if not full_name:
        raise TransformationError('Missing required contact name (full_name or first_name).')

    email_raw = _clean_str(
        contact_section.get('email')
        or contact_section.get('email_address')
        or doc.get('email')
        or doc.get('email_address')
    ).lower()
    email = email_raw or None
    if email and '@' not in email:
        raise TransformationError(f'Invalid email address: {email}')

    phone = _clean_str(
        contact_section.get('phone')
        or contact_section.get('phone_number')
        or contact_section.get('mobile')
        or doc.get('phone')
        or doc.get('phone_number')
    )[:50]
    company = _clean_str(
        contact_section.get('company')
        or contact_section.get('organization')
        or doc.get('company')
        or doc.get('organization')
    )[:150]
    notes = _clean_str(
        contact_section.get('notes')
        or metadata_section.get('notes')
        or doc.get('notes')
    )
    tags = _normalize_tags(contact_section.get('tags') or doc.get('tags'))
    source = _clean_str(metadata_section.get('source') or doc.get('source') or 'intake')[:64]

    raw_addresses: list[dict[str, Any]] = []
    if isinstance(doc.get('addresses'), list) and doc['addresses']:
        raw_addresses = doc['addresses']
    elif isinstance(doc.get('address'), dict):
        raw_addresses = [doc['address']]
    else:
        flat_addr_keys = ('street_line1', 'street', 'address_line1', 'line1', 'city', 'town')
        if any(doc.get(k) for k in flat_addr_keys):
            raw_addresses = [doc]

    if not raw_addresses:
        raise TransformationError('Document must include at least one address.')

    addresses = [
        _extract_address(raw_addr, default_primary=(idx == 0))
        for idx, raw_addr in enumerate(raw_addresses)
    ]

    return NormalizedContactPayload(
        first_name=first_name,
        last_name=last_name,
        full_name=full_name,
        email=email,
        phone=phone,
        company=company,
        notes=notes,
        tags=tags,
        addresses=addresses,
        source=source,
    )

