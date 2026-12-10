import json
from typing import Any

from django.db.models import Q
from django.http import HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from pymongo.errors import PyMongoError

from addressbook.models import Address, Contact, PipelineSyncLog, Tag
from addressbook.mongo import (
    get_intake_counts,
    insert_incoming_record,
    list_incoming_records,
    retry_failed_record,
)
from addressbook.pipeline.worker import get_pipeline_status, run_pending_sweep


def _parse_json_body(request: HttpRequest) -> dict[str, Any]:
    if not request.body:
        return {}
    try:
        data = json.loads(request.body.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f'Invalid JSON payload: {exc}') from exc
    if not isinstance(data, dict):
        raise ValueError('JSON body must be an object.')
    return data


def _serialize_contact(contact: Contact) -> dict[str, Any]:
    return {
        'id': contact.pk,
        'first_name': contact.first_name,
        'last_name': contact.last_name,
        'full_name': contact.full_name,
        'email': contact.email,
        'phone': contact.phone,
        'company': contact.company,
        'notes': contact.notes,
        'tags': [t.name for t in contact.tags.all()],
        'addresses': [
            {
                'id': addr.pk,
                'label': addr.label,
                'label_display': addr.get_label_display(),
                'street_line1': addr.street_line1,
                'street_line2': addr.street_line2,
                'city': addr.city,
                'state_province': addr.state_province,
                'postal_code': addr.postal_code,
                'country_code': addr.country_code,
                'country_name': addr.country_name,
                'is_primary': addr.is_primary,
                'source_mongo_id': addr.source_mongo_id,
                'created_at': addr.created_at.isoformat(),
            }
            for addr in contact.addresses.all()
        ],
        'created_at': contact.created_at.isoformat(),
        'updated_at': contact.updated_at.isoformat(),
    }


def _serialize_sync_log(log: PipelineSyncLog) -> dict[str, Any]:
    return {
        'id': log.pk,
        'mongo_id': log.mongo_id,
        'status': log.status,
        'source': log.source,
        'contact_id': log.contact_id,
        'contact_name': log.contact.full_name if log.contact else None,
        'addresses_created': log.addresses_created,
        'error_message': log.error_message,
        'raw_snapshot': log.raw_snapshot,
        'shifted_at': log.shifted_at.isoformat(),
    }


@require_GET
def api_root(request: HttpRequest):
    """Return API overview and available Model-View endpoints."""
    return JsonResponse({
        'service': 'Address Book (Model-View JSON API)',
        'endpoints': {
            'intake': '/api/intake/',
            'intake_retry': '/api/intake/<mongo_id>/retry/',
            'pipeline_status': '/api/pipeline/status/',
            'pipeline_trigger': '/api/pipeline/trigger/',
            'contacts': '/api/contacts/',
            'contact_detail': '/api/contacts/<contact_id>/',
            'contact_add_address': '/api/contacts/<contact_id>/addresses/',
            'admin': '/admin/',
        },
    })


@csrf_exempt
@require_http_methods(['GET', 'POST'])
def intake_records(request: HttpRequest):
    """GET: list MongoDB intake documents. POST: insert a new document into MongoDB."""
    if request.method == 'GET':
        status = request.GET.get('status') or None
        try:
            limit = min(int(request.GET.get('limit', 50)), 200)
        except ValueError:
            limit = 50
        try:
            docs = list_incoming_records(status=status, limit=limit)
            counts = get_intake_counts()
        except PyMongoError as exc:
            return JsonResponse({'error': f'MongoDB unavailable: {exc}'}, status=503)
        return JsonResponse({'counts': counts, 'documents': docs})

    try:
        payload = _parse_json_body(request)
    except ValueError as exc:
        return JsonResponse({'error': str(exc)}, status=400)

    if not payload:
        return JsonResponse({'error': 'Request body cannot be empty.'}, status=400)

    try:
        inserted = insert_incoming_record(payload)
    except PyMongoError as exc:
        return JsonResponse({'error': f'Failed to write to MongoDB: {exc}'}, status=503)

    return JsonResponse(
        {
            'message': 'Record stored in MongoDB intake queue for automated pipeline processing.',
            'mongo_id': inserted['mongo_id'],
            'document': inserted['document'],
        },
        status=201,
    )


@csrf_exempt
@require_POST
def retry_intake_record(request: HttpRequest, mongo_id: str):
    """Reset a failed MongoDB document back to pending for reprocessing."""
    try:
        retried = retry_failed_record(mongo_id)
    except PyMongoError as exc:
        return JsonResponse({'error': f'MongoDB unavailable: {exc}'}, status=503)

    if not retried:
        return JsonResponse({'error': 'Failed MongoDB document not found.'}, status=404)
    return JsonResponse({'message': f'Document {mongo_id} queued for retry.'})


@require_GET
def pipeline_status(request: HttpRequest):
    """Return live pipeline worker status, Mongo/Postgres counts, and recent sync logs."""
    try:
        mongo_counts = get_intake_counts()
        mongo_docs = list_incoming_records(limit=25)
        mongo_connected = True
        mongo_error = None
    except PyMongoError as exc:
        mongo_counts = {'pending': 0, 'processing': 0, 'failed': 0, 'shifted': 0, 'total': 0}
        mongo_docs = []
        mongo_connected = False
        mongo_error = str(exc)

    logs = [
        _serialize_sync_log(log)
        for log in PipelineSyncLog.objects.select_related('contact').all()[:25]
    ]

    return JsonResponse({
        'worker': get_pipeline_status(),
        'mongo': {
            'connected': mongo_connected,
            'error': mongo_error,
            'counts': mongo_counts,
            'documents': mongo_docs,
        },
        'postgres': {
            'contacts_count': Contact.objects.count(),
            'addresses_count': Address.objects.count(),
            'tags_count': Tag.objects.count(),
            'sync_shifted_count': PipelineSyncLog.objects.filter(
                status=PipelineSyncLog.Status.SHIFTED
            ).count(),
            'sync_failed_count': PipelineSyncLog.objects.filter(
                status=PipelineSyncLog.Status.FAILED
            ).count(),
        },
        'logs': logs,
    })


@csrf_exempt
@require_POST
def trigger_pipeline(request: HttpRequest):
    """Manually trigger an immediate MongoDB -> PostgreSQL sweep."""
    try:
        summary = run_pending_sweep()
    except PyMongoError as exc:
        return JsonResponse({'error': f'MongoDB unavailable: {exc}'}, status=503)
    return JsonResponse({'summary': summary})


@require_GET
def contacts_list(request: HttpRequest):
    """List structured contacts and nested addresses from PostgreSQL."""
    qs = Contact.objects.prefetch_related('addresses', 'tags').all()

    query = (request.GET.get('q') or '').strip()
    if query:
        qs = qs.filter(
            Q(full_name__icontains=query)
            | Q(email__icontains=query)
            | Q(phone__icontains=query)
            | Q(company__icontains=query)
            | Q(addresses__street_line1__icontains=query)
            | Q(addresses__city__icontains=query)
            | Q(addresses__postal_code__icontains=query)
        ).distinct()

    country = (request.GET.get('country') or '').strip().upper()
    if country:
        qs = qs.filter(addresses__country_code=country).distinct()

    tag = (request.GET.get('tag') or '').strip().lower()
    if tag:
        qs = qs.filter(tags__name=tag).distinct()

    contacts = [_serialize_contact(c) for c in qs[:100]]
    all_tags = list(Tag.objects.values_list('name', flat=True))
    return JsonResponse({'contacts': contacts, 'tags': all_tags})


@csrf_exempt
@require_http_methods(['GET', 'DELETE'])
def contact_detail(request: HttpRequest, contact_id: int):
    """Fetch or delete a single contact from PostgreSQL."""
    contact = get_object_or_404(
        Contact.objects.prefetch_related('addresses', 'tags'),
        pk=contact_id,
    )
    if request.method == 'DELETE':
        contact.delete()
        return JsonResponse({'deleted': True, 'id': contact_id})
    return JsonResponse({'contact': _serialize_contact(contact)})


@csrf_exempt
@require_POST
def add_address_for_contact(request: HttpRequest, contact_id: int):
    """Stage an additional address for an existing contact in MongoDB for pipeline shifting."""
    contact = get_object_or_404(Contact, pk=contact_id)
    try:
        address_data = _parse_json_body(request)
    except ValueError as exc:
        return JsonResponse({'error': str(exc)}, status=400)

    document = {
        'contact': {
            'full_name': contact.full_name,
            'first_name': contact.first_name,
            'last_name': contact.last_name,
            'email': contact.email,
            'phone': contact.phone,
            'company': contact.company,
        },
        'address': address_data,
        'metadata': {'source': 'contact_add_address'},
    }
    try:
        inserted = insert_incoming_record(document)
    except PyMongoError as exc:
        return JsonResponse({'error': f'Failed to write to MongoDB: {exc}'}, status=503)

    return JsonResponse(
        {
            'message': 'Additional address staged in MongoDB for automated pipeline shift.',
            'mongo_id': inserted['mongo_id'],
        },
        status=201,
    )
