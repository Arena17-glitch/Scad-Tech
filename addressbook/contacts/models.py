"""Relational PostgreSQL models for the Address Book application."""
from django.db import models


class Tag(models.Model):
    """Normalized tag label attached to contacts."""

    name = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Contact(models.Model):
    """Structured contact record migrated from MongoDB into PostgreSQL."""

    mongo_source_id = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        help_text="Original MongoDB ObjectId before shift into PostgreSQL.",
    )
    first_name = models.CharField(max_length=120, blank=True)
    last_name = models.CharField(max_length=120, blank=True)
    full_name = models.CharField(max_length=255, db_index=True)
    email = models.EmailField(blank=True, db_index=True)
    phone = models.CharField(max_length=64, blank=True)
    company = models.CharField(max_length=200, blank=True)
    notes = models.TextField(blank=True)
    source = models.CharField(max_length=64, default="mongodb_pipeline")
    extra_metadata = models.JSONField(default=dict, blank=True)
    tags = models.ManyToManyField(Tag, related_name="contacts", blank=True)
    source_created_at = models.DateTimeField(null=True, blank=True)
    migrated_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-migrated_at", "full_name"]

    def __str__(self) -> str:
        return self.full_name or self.email or f"Contact #{self.pk}"


class Address(models.Model):
    """Normalized physical/postal address belonging to a Contact."""

    LABEL_CHOICES = [
        ("home", "Home"),
        ("work", "Work"),
        ("billing", "Billing"),
        ("shipping", "Shipping"),
        ("other", "Other"),
    ]

    contact = models.ForeignKey(
        Contact,
        on_delete=models.CASCADE,
        related_name="addresses",
    )
    label = models.CharField(max_length=32, choices=LABEL_CHOICES, default="home")
    street_line1 = models.CharField(max_length=255)
    street_line2 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=120, db_index=True)
    state = models.CharField(max_length=120, blank=True)
    postal_code = models.CharField(max_length=32, blank=True, db_index=True)
    country = models.CharField(max_length=120, default="United States", db_index=True)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_primary", "label", "id"]
        verbose_name_plural = "Addresses"

    def __str__(self) -> str:
        parts = [self.street_line1, self.city, self.state, self.postal_code, self.country]
        return ", ".join(p for p in parts if p)


class PipelineRunLog(models.Model):
    """Audit log in PostgreSQL for each MongoDB -> PostgreSQL shift operation."""

    STATUS_CHOICES = [
        ("success", "Success"),
        ("failed", "Failed"),
    ]

    mongo_id = models.CharField(max_length=64, db_index=True)
    contact = models.ForeignKey(
        Contact,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pipeline_logs",
    )
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, db_index=True)
    addresses_created = models.PositiveIntegerField(default=0)
    shifted_from_mongo = models.BooleanField(default=False)
    detection_mode = models.CharField(max_length=32, default="manual")
    duration_ms = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    raw_document = models.JSONField(default=dict, blank=True)
    processed_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-processed_at", "-id"]

    def __str__(self) -> str:
        return f"[{self.status}] mongo_id={self.mongo_id} ({self.detection_mode})"
