from django.contrib import admin

from .models import VendorProfile


@admin.action(description="Approve selected vendors")
def approve(modeladmin, request, queryset):
    queryset.update(status=VendorProfile.Status.APPROVED)


@admin.action(description="Reject selected vendors")
def reject(modeladmin, request, queryset):
    queryset.update(status=VendorProfile.Status.REJECTED)


@admin.register(VendorProfile)
class VendorProfileAdmin(admin.ModelAdmin):
    list_display = ("shop_name", "user", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("shop_name", "user__username", "user__email")
    actions = [approve, reject]
