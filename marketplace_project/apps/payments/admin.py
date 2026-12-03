from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "order", "method", "amount", "status", "transaction_code", "created_at")
    list_filter = ("method", "status")
    search_fields = ("transaction_uuid", "transaction_code")
    readonly_fields = ("raw_response",)
