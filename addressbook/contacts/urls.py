"""URL routing for the contacts Address Book web UI and JSON API."""
from django.urls import path

from . import views

app_name = "contacts"

urlpatterns = [
    # Web UI
    path("", views.dashboard, name="dashboard"),
    path("contacts/<int:pk>/", views.contact_detail, name="contact_detail"),
    path("contacts/<int:pk>/edit/", views.contact_edit, name="contact_edit"),
    path("contacts/<int:pk>/delete/", views.contact_delete, name="contact_delete"),
    path("pipeline/trigger/", views.trigger_pipeline_view, name="trigger_pipeline"),
    path("pipeline/retry-failed/", views.retry_failed_view, name="retry_failed"),
    # JSON API
    path("api/health/", views.api_health, name="api_health"),
    path("api/incoming/", views.api_incoming_collection, name="api_incoming"),
    path("api/contacts/", views.api_contacts_list, name="api_contacts"),
    path("api/contacts/<int:pk>/", views.api_contact_detail, name="api_contact_detail"),
    path("api/pipeline/logs/", views.api_pipeline_logs, name="api_pipeline_logs"),
    path("api/pipeline/trigger/", views.api_pipeline_trigger, name="api_pipeline_trigger"),
    path("api/pipeline/retry-failed/", views.api_pipeline_retry_failed, name="api_pipeline_retry_failed"),
    path("api/dashboard-state/", views.api_dashboard_state, name="api_dashboard_state"),
]
