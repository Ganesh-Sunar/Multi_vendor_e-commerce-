from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.accounts.permissions import role_required
from apps.catalog.models import Product

from .forms import VendorProfileForm
from .models import VendorProfile


@role_required(User.Role.VENDOR)
def vendor_profile(request):
    profile = getattr(request.user, "vendor_profile", None)
    if profile is None:  # defensive: vendor role without a profile
        profile = VendorProfile(user=request.user)
    form = VendorProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Shop profile saved.")
        return redirect("vendors:profile")
    return render(request, "vendors/profile.html", {"form": form, "profile": profile})


def shop_detail(request, slug):
    """Public storefront of one approved vendor."""
    shop = get_object_or_404(VendorProfile, slug=slug, status=VendorProfile.Status.APPROVED)
    products = Product.objects.filter(vendor=shop, is_active=True).select_related("category")
    page = Paginator(products, 12).get_page(request.GET.get("page"))
    return render(request, "vendors/shop_detail.html", {"shop": shop, "page_obj": page})


# ---------------- Admin: vendor approval workflow ----------------
@role_required(User.Role.ADMIN)
def admin_vendor_list(request):
    status = request.GET.get("status", "")
    vendors = VendorProfile.objects.select_related("user")
    if status in VendorProfile.Status.values:
        vendors = vendors.filter(status=status)
    page = Paginator(vendors.order_by("-created_at"), 15).get_page(request.GET.get("page"))
    return render(request, "vendors/admin_list.html", {"page_obj": page, "status": status})


@role_required(User.Role.ADMIN)
@require_POST
def admin_vendor_set_status(request, pk, status):
    if status not in (VendorProfile.Status.APPROVED, VendorProfile.Status.REJECTED, VendorProfile.Status.PENDING):
        return redirect("vendors:admin_list")
    vendor = get_object_or_404(VendorProfile, pk=pk)
    vendor.status = status
    vendor.save(update_fields=["status"])
    messages.success(request, f"{vendor.shop_name} is now {vendor.get_status_display().lower()}.")
    return redirect(request.POST.get("next") or "vendors:admin_list")
