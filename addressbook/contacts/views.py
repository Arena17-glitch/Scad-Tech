"""Views and JSON API endpoints for the Address Book application."""
from __future__ import annotations

import json
import logging
from typing import Any

from django.contrib import messages
from django.db import connection
from django.db.models import Q, QuerySet
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .models import Address, Contact, PipelineRunLog, Tag
from .mongo import MongoStagingRepository
from .pipeline import AddressPipelineService
from .serializers import serialize_contact, serialize_pipeline_log

logger = logging.getLogger(__name__)


def _filter_contacts(request: HttpRequest) -> QuerySet[Contact]:
    qs = Contact.objects.prefetch_related("addresses", "tags").distinct()
    q = (request.GET.get("q") or "").strip()
    city = (request.GET.get("city") or "").strip()
    country = (request.GET.get("country") or "").strip()
    tag = (request.GET.get("tag") or "").strip().lower()

    if q:
        qs = qs.filter(
            Q(full_name__icontains=q)
            | Q(email__icontains=q)
            | Q(phone__icontains=q)
            | Q(company__icontains=q)
            | Q(addresses__street_line1__icontains=q)
            | Q(addresses__city__icontains=q)
            | Q(addresses__postal_code__icontains=q)
        )
    if city:
        qs = qs.filter(addresses__city__icontains=city)
    if country:
        qs = qs.filter(addresses__country__icontains=country)
    if tag:
        qs = qs.filter(tags__name=tag)
    return qs


def _get_mongo_snapshot(limit: int = 50) -> dict[str, Any]:
    repo = MongoStagingRepository()
    try:
        entries = repo.list_incoming_entries(limit=limit)
        pending_count = repo.count_incoming_entries("pending")
        failed_count = repo.count_incoming_entries("failed")
        total_count = repo.count_incoming_entries()
        healthy, detail = repo.ping()
        return {
            "healthy": healthy,
            "detail": detail,
            "entries": entries,
            "pending_count": pending_count,
            "failed_count": failed_count,
            "total_count": total_count,
        }
    except Exception as exc:
        logger.warning("MongoDB unavailable during snapshot: %s", exc)
        return {
            "healthy": False,
            "detail": str(exc),
            "entries": [],
            "pending_count": 0,
            "failed_count": 0,
            "total_count": 0,
        }


def dashboard(request: HttpRequest) -> HttpResponse:
    """Main Address Book dashboard showing MongoDB staging and PostgreSQL relational data."""
    if request.method == "POST":
        return _handle_dashboard_submission(request)

    contacts = _filter_contacts(request)
    mongo_state = _get_mongo_snapshot()
    logs = PipelineRunLog.objects.select_related("contact")[:25]
    all_tags = Tag.objects.all()

    context = {
        "contacts": contacts,
        "mongo": mongo_state,
        "logs": logs,
        "all_tags": all_tags,
        "stats": {
            "mongo_staging": mongo_state["total_count"],
            "mongo_pending": mongo_state["pending_count"],
            "mongo_failed": mongo_state["failed_count"],
            "pg_contacts": Contact.objects.count(),
            "pg_addresses": Address.objects.count(),
            "pipeline_runs": PipelineRunLog.objects.count(),
        },
        "filters": {
            "q": request.GET.get("q", ""),
            "city": request.GET.get("city", ""),
            "country": request.GET.get("country", ""),
            "tag": request.GET.get("tag", ""),
        },
    }
    return render(request, "contacts/dashboard.html", context)


def _handle_dashboard_submission(request: HttpRequest) -> HttpResponse:
    """Insert a newly submitted contact & address document into MongoDB staging."""
    raw_json_mode = request.POST.get("submission_mode") == "raw_json"
    repo = MongoStagingRepository()

    try:
        if raw_json_mode:
            raw_text = (request.POST.get("raw_json") or "").strip()
            payload = json.loads(raw_text)
            if not isinstance(payload, dict):
                raise ValueError("JSON payload must be an object.")
            payload.setdefault("source", "web_raw_json")
        else:
            tags_raw = request.POST.get("tags", "")
            tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
            addresses = []

            labels = request.POST.getlist("addr_label")
            streets1 = request.POST.getlist("addr_street1")
            streets2 = request.POST.getlist("addr_street2")
            cities = request.POST.getlist("addr_city")
            states = request.POST.getlist("addr_state")
            postals = request.POST.getlist("addr_postal")
            countries = request.POST.getlist("addr_country")

            for idx, street1 in enumerate(streets1):
                s1 = street1.strip()
                c = cities[idx].strip() if idx < len(cities) else ""
                if not s1 and not c:
                    continue
                addresses.append(
                    {
                        "label": labels[idx].strip() if idx < len(labels) else "home",
                        "street_line1": s1,
                        "street_line2": streets2[idx].strip() if idx < len(streets2) else "",
                        "city": c,
                        "state": states[idx].strip() if idx < len(states) else "",
                        "postal_code": postals[idx].strip() if idx < len(postals) else "",
                        "country": (countries[idx].strip() if idx < len(countries) else "") or "United States",
                        "is_primary": idx == 0,
                    }
                )

            payload = {
                "full_name": request.POST.get("full_name", "").strip(),
                "email": request.POST.get("email", "").strip(),
                "phone": request.POST.get("phone", "").strip(),
                "company": request.POST.get("company", "").strip(),
                "notes": request.POST.get("notes", "").strip(),
                "tags": tags,
                "source": "web_form",
                "addresses": addresses,
            }

        mongo_id = repo.insert_incoming_entry(payload)
        messages.success(
            request,
            f"Saved new entry to MongoDB staging (ID: {mongo_id}). "
            "The automated pipeline will transform and shift it into PostgreSQL.",
        )
    except Exception as exc:
        messages.error(request, f"Could not stage document in MongoDB: {exc}")

    return redirect("contacts:dashboard")


@require_GET
def contact_detail(request: HttpRequest, pk: int) -> HttpResponse:
    """View a migrated PostgreSQL Contact with all normalized Addresses and pipeline audit logs."""
    contact = get_object_or_404(
        Contact.objects.prefetch_related("addresses", "tags", "pipeline_logs"),
        pk=pk,
    )
    return render(request, "contacts/contact_detail.html", {"contact": contact})


@require_http_methods(["GET", "POST"])
def contact_edit(request: HttpRequest, pk: int) -> HttpResponse:
    """Edit relational Contact details stored in PostgreSQL."""
    contact = get_object_or_404(Contact.objects.prefetch_related("tags", "addresses"), pk=pk)
    if request.method == "POST":
        contact.first_name = request.POST.get("first_name", "").strip()
        contact.last_name = request.POST.get("last_name", "").strip()
        full_name = request.POST.get("full_name", "").strip()
        contact.full_name = full_name or f"{contact.first_name} {contact.last_name}".strip() or contact.full_name
        contact.email = request.POST.get("email", "").strip()
        contact.phone = request.POST.get("phone", "").strip()
        contact.company = request.POST.get("company", "").strip()
        contact.notes = request.POST.get("notes", "").strip()
        contact.save()

        tags_raw = request.POST.get("tags", "")
        tag_names = [t.strip().lower() for t in tags_raw.split(",") if t.strip()]
        tag_objs = [Tag.objects.get_or_create(name=name)[0] for name in dict.fromkeys(tag_names)]
        contact.tags.set(tag_objs)

        messages.success(request, f"Updated PostgreSQL contact '{contact.full_name}'.")
        return redirect("contacts:contact_detail", pk=contact.pk)

    tags_csv = ", ".join(contact.tags.values_list("name", flat=True))
    return render(
        request,
        "contacts/contact_form.html",
        {"contact": contact, "tags_csv": tags_csv},
    )


@require_POST
def contact_delete(request: HttpRequest, pk: int) -> HttpResponse:
    """Delete a Contact (and cascaded Addresses) from PostgreSQL."""
    contact = get_object_or_404(Contact, pk=pk)
    name = contact.full_name
    contact.delete()
    messages.success(request, f"Deleted PostgreSQL contact '{name}'.")
    return redirect("contacts:dashboard")


@require_POST
def trigger_pipeline_view(request: HttpRequest) -> HttpResponse:
    """Web form action to manually run a pipeline sweep."""
    service = AddressPipelineService()
    results = service.sweep_pending(detection_mode="manual_ui")
    succeeded = sum(1 for r in results if r.status == "success")
    failed = sum(1 for r in results if r.status == "failed")
    messages.info(
        request,
        f"Pipeline sweep complete: {len(results)} processed ({succeeded} shifted to PostgreSQL, {failed} failed).",
    )
    return redirect("contacts:dashboard")


@require_POST
def retry_failed_view(request: HttpRequest) -> HttpResponse:
    """Reset failed MongoDB documents to pending and re-run the pipeline."""
    repo = MongoStagingRepository()
    reset_count = repo.retry_failed()
    service = AddressPipelineService(repo=repo)
    results = service.sweep_pending(detection_mode="manual_retry")
    messages.info(
        request,
        f"Reset {reset_count} failed MongoDB entries; processed {len(results)} entries.",
    )
    return redirect("contacts:dashboard")


# ---------------------------------------------------------------------------
# JSON API Endpoints
# ---------------------------------------------------------------------------

@require_GET
def api_health(request: HttpRequest) -> JsonResponse:
    """Health check endpoint verifying PostgreSQL and MongoDB connectivity."""
    pg_ok = True
    pg_detail = "connected"
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as exc:
        pg_ok = False
        pg_detail = str(exc)

    mongo_ok, mongo_detail = MongoStagingRepository().ping()
    status_code = 200 if (pg_ok and mongo_ok) else 503
    return JsonResponse(
        {
            "status": "ok" if status_code == 200 else "degraded",
            "postgresql": {"healthy": pg_ok, "detail": pg_detail},
            "mongodb": {"healthy": mongo_ok, "detail": mongo_detail},
        },
        status=status_code,
    )


@csrf_exempt
@require_http_methods(["GET", "POST"])
def api_incoming_collection(request: HttpRequest) -> JsonResponse:
    """GET: list MongoDB staging entries. POST: insert a new document into MongoDB."""
    repo = MongoStagingRepository()

    if request.method == "GET":
        status_filter = request.GET.get("status")
        entries = repo.list_incoming_entries(status=status_filter)
        return JsonResponse({"count": len(entries), "results": entries})

    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError as exc:
        return JsonResponse({"error": f"Invalid JSON body: {exc}"}, status=400)

    if not isinstance(payload, dict):
        return JsonResponse({"error": "JSON body must be an object."}, status=400)

    payload.setdefault("source", "api_ingest")
    mongo_id = repo.insert_incoming_entry(payload)
    return JsonResponse(
        {
            "mongo_id": mongo_id,
            "pipeline_status": "pending",
            "message": "Document stored in MongoDB staging for automated pipeline shift.",
        },
        status=201,
    )


@require_GET
def api_contacts_list(request: HttpRequest) -> JsonResponse:
    """List structured relational Contacts & Addresses from PostgreSQL."""
    contacts = _filter_contacts(request)
    data = [serialize_contact(c) for c in contacts]
    return JsonResponse({"count": len(data), "results": data})


@require_GET
def api_contact_detail(request: HttpRequest, pk: int) -> JsonResponse:
    """Retrieve a single relational Contact & its Addresses from PostgreSQL."""
    contact = get_object_or_404(Contact.objects.prefetch_related("addresses", "tags"), pk=pk)
    return JsonResponse(serialize_contact(contact))


@require_GET
def api_pipeline_logs(request: HttpRequest) -> JsonResponse:
    """List recent pipeline shift logs stored in PostgreSQL."""
    logs = PipelineRunLog.objects.select_related("contact")[:50]
    data = [serialize_pipeline_log(log) for log in logs]
    return JsonResponse({"count": len(data), "results": data})


@csrf_exempt
@require_POST
def api_pipeline_trigger(request: HttpRequest) -> JsonResponse:
    """Trigger an immediate sweep of pending MongoDB documents into PostgreSQL."""
    service = AddressPipelineService()
    results = service.sweep_pending(detection_mode="manual_api")
    return JsonResponse(
        {
            "processed": len(results),
            "succeeded": sum(1 for r in results if r.status == "success"),
            "failed": sum(1 for r in results if r.status == "failed"),
            "results": [
                {
                    "mongo_id": r.mongo_id,
                    "status": r.status,
                    "contact_id": r.contact_id,
                    "addresses_created": r.addresses_created,
                    "shifted_from_mongo": r.shifted_from_mongo,
                    "error_message": r.error_message,
                }
                for r in results
            ],
        }
    )


@csrf_exempt
@require_POST
def api_pipeline_retry_failed(request: HttpRequest) -> JsonResponse:
    """Reset failed MongoDB documents to pending and process them."""
    repo = MongoStagingRepository()
    reset_count = repo.retry_failed()
    service = AddressPipelineService(repo=repo)
    results = service.sweep_pending(detection_mode="api_retry")
    return JsonResponse(
        {
            "reset_count": reset_count,
            "processed": len(results),
            "succeeded": sum(1 for r in results if r.status == "success"),
            "failed": sum(1 for r in results if r.status == "failed"),
        }
    )


@require_GET
def api_dashboard_state(request: HttpRequest) -> JsonResponse:
    """Snapshot of MongoDB staging + PostgreSQL stats/logs for live UI polling."""
    mongo_state = _get_mongo_snapshot(limit=30)
    contacts = [serialize_contact(c) for c in _filter_contacts(request)[:50]]
    logs = [serialize_pipeline_log(l) for l in PipelineRunLog.objects.select_related("contact")[:20]]
    return JsonResponse(
        {
            "stats": {
                "mongo_staging": mongo_state["total_count"],
                "mongo_pending": mongo_state["pending_count"],
                "mongo_failed": mongo_state["failed_count"],
                "pg_contacts": Contact.objects.count(),
                "pg_addresses": Address.objects.count(),
                "pipeline_runs": PipelineRunLog.objects.count(),
            },
            "mongo": mongo_state,
            "contacts": contacts,
            "logs": logs,
        }
    )
