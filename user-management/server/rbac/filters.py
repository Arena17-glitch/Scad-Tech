from __future__ import annotations

import django_filters

from .models import AuditLog


class AuditLogFilter(django_filters.FilterSet):
    """FilterSet supporting ?action= filtering on audit logs."""

    action = django_filters.CharFilter(field_name="action", lookup_expr="iexact")

    class Meta:
        model = AuditLog
        fields = ["action"]
