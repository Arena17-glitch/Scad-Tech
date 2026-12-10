from django.contrib import admin

from .models import Address, Contact, PipelineState, PipelineSyncLog, Tag


class AddressInline(admin.TabularInline):
    model = Address
    extra = 0
    readonly_fields = ('source_mongo_id', 'created_at', 'updated_at')


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'email', 'phone', 'company', 'address_count', 'created_at')
    search_fields = ('full_name', 'email', 'phone', 'company')
    filter_horizontal = ('tags',)
    inlines = [AddressInline]

    @admin.display(description='Addresses')
    def address_count(self, obj):
        return obj.addresses.count()


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('contact', 'label', 'street_line1', 'city', 'country_code', 'is_primary')
    list_filter = ('label', 'country_code', 'is_primary')
    search_fields = ('street_line1', 'city', 'postal_code', 'contact__full_name')
    readonly_fields = ('source_mongo_id', 'created_at', 'updated_at')


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ('name', 'created_at')
    search_fields = ('name',)


@admin.register(PipelineSyncLog)
class PipelineSyncLogAdmin(admin.ModelAdmin):
    list_display = ('mongo_id', 'status', 'source', 'contact', 'addresses_created', 'shifted_at')
    list_filter = ('status', 'source')
    search_fields = ('mongo_id', 'error_message', 'contact__full_name')
    readonly_fields = ('mongo_id', 'status', 'source', 'contact', 'addresses_created', 'raw_snapshot', 'error_message', 'shifted_at')


@admin.register(PipelineState)
class PipelineStateAdmin(admin.ModelAdmin):
    list_display = ('key', 'updated_at')
