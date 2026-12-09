"""Django admin registration for relational Address Book models."""
from django.contrib import admin

from .models import Address, Contact, PipelineRunLog, Tag


class AddressInline(admin.TabularInline):
    model = Address
    extra = 1


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ("full_name", "email", "phone", "company", "source", "mongo_source_id", "migrated_at")
    search_fields = ("full_name", "first_name", "last_name", "email", "company", "mongo_source_id")
    list_filter = ("source", "tags")
    inlines = [AddressInline]


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ("contact", "label", "street_line1", "city", "state", "postal_code", "country", "is_primary")
    search_fields = ("street_line1", "city", "postal_code", "country", "contact__full_name")
    list_filter = ("label", "country", "is_primary")


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name", "created_at")
    search_fields = ("name",)


@admin.register(PipelineRunLog)
class PipelineRunLogAdmin(admin.ModelAdmin):
    list_display = ("mongo_id", "status", "contact", "addresses_created", "shifted_from_mongo", "detection_mode", "duration_ms", "processed_at")
    list_filter = ("status", "detection_mode", "shifted_from_mongo")
    search_fields = ("mongo_id", "error_message", "contact__full_name")
    readonly_fields = ("raw_document", "processed_at")
