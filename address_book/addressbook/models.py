from django.db import models


class Tag(models.Model):
    """Normalized tag attached to contacts in PostgreSQL."""

    name = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self) -> str:
        return self.name


class Contact(models.Model):
    """Normalized contact record stored in PostgreSQL."""

    first_name = models.CharField(max_length=120)
    last_name = models.CharField(max_length=120, blank=True)
    full_name = models.CharField(max_length=255, db_index=True)
    email = models.EmailField(unique=True, null=True, blank=True)
    phone = models.CharField(max_length=50, blank=True, db_index=True)
    company = models.CharField(max_length=150, blank=True)
    notes = models.TextField(blank=True)
    tags = models.ManyToManyField(Tag, blank=True, related_name='contacts')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['full_name', 'id']

    def save(self, *args, **kwargs):
        if not self.full_name:
            self.full_name = f'{self.first_name} {self.last_name}'.strip()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.full_name or self.email or f'Contact #{self.pk}'


class Address(models.Model):
    """Normalized relational address linked to a Contact in PostgreSQL."""

    class Label(models.TextChoices):
        HOME = 'home', 'Home'
        WORK = 'work', 'Work'
        BILLING = 'billing', 'Billing'
        SHIPPING = 'shipping', 'Shipping'
        OTHER = 'other', 'Other'

    contact = models.ForeignKey(
        Contact,
        on_delete=models.CASCADE,
        related_name='addresses',
    )
    label = models.CharField(
        max_length=32,
        choices=Label.choices,
        default=Label.HOME,
    )
    street_line1 = models.CharField(max_length=255)
    street_line2 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=120, db_index=True)
    state_province = models.CharField(max_length=120, blank=True)
    postal_code = models.CharField(max_length=30, blank=True, db_index=True)
    country_code = models.CharField(max_length=2, default='US', db_index=True)
    country_name = models.CharField(max_length=100, default='United States')
    is_primary = models.BooleanField(default=False)
    source_mongo_id = models.CharField(
        max_length=96,
        unique=True,
        null=True,
        blank=True,
        help_text='Idempotency key derived from the originating MongoDB document _id.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_primary', 'id']
        verbose_name_plural = 'Addresses'

    def __str__(self) -> str:
        return f'{self.street_line1}, {self.city} ({self.get_label_display()})'


class PipelineSyncLog(models.Model):
    """Audit trail of MongoDB -> PostgreSQL document transformations and shifts."""

    class Status(models.TextChoices):
        SHIFTED = 'shifted', 'Shifted'
        FAILED = 'failed', 'Failed'
        SKIPPED = 'skipped', 'Skipped (Duplicate)'

    mongo_id = models.CharField(max_length=64, db_index=True)
    status = models.CharField(max_length=16, choices=Status.choices, db_index=True)
    source = models.CharField(max_length=64, blank=True, default='intake')
    contact = models.ForeignKey(
        Contact,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sync_logs',
    )
    addresses_created = models.PositiveIntegerField(default=0)
    raw_snapshot = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    shifted_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-shifted_at', '-id']

    def __str__(self) -> str:
        return f'Mongo {self.mongo_id} -> {self.status}'


class PipelineState(models.Model):
    """Persists pipeline metadata such as MongoDB Change Stream resume tokens."""

    key = models.CharField(max_length=64, unique=True)
    value = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.key
