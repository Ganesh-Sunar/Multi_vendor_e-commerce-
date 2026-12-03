from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Sum
from django.shortcuts import redirect, render

from apps.accounts.models import User
from apps.accounts.permissions import role_required
from apps.catalog.models import Product
from apps.orders.models import Order, OrderItem
from apps.vendors.models import VendorProfile


def home(request):
    """Send each user to the dashboard that matches their role."""
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    target = {"admin": "dashboards:admin", "vendor": "dashboards:vendor"}.get(request.user.role, "dashboards:customer")
    return redirect(target)


@role_required(User.Role.ADMIN)
def admin_dashboard(request):
    paid = Order.objects.filter(payment_status=Order.PaymentStatus.PAID)
    context = {
        "users": User.objects.count(),
        "customers": User.objects.filter(role=User.Role.CUSTOMER).count(),
        "vendors_total": VendorProfile.objects.count(),
        "vendors_pending": VendorProfile.objects.filter(status=VendorProfile.Status.PENDING).count(),
        "products": Product.objects.count(),
        "orders": Order.objects.count(),
        "revenue": paid.aggregate(s=Sum("total"))["s"] or Decimal("0"),
        "by_status": Order.objects.values("status").annotate(n=Count("id")).order_by("status"),
        "recent_orders": Order.objects.select_related("customer")[:8],
        "pending_vendors": VendorProfile.objects.select_related("user").filter(status=VendorProfile.Status.PENDING)[:5],
    }
    return render(request, "dashboards/admin.html", context)


@role_required(User.Role.VENDOR)
def vendor_dashboard(request):
    shop = getattr(request.user, "vendor_profile", None)
    if shop is None or not shop.is_approved:
        return render(request, "dashboards/vendor.html", {"shop": shop, "not_approved": True})
    line_total = ExpressionWrapper(F("price") * F("quantity"), output_field=DecimalField(max_digits=14, decimal_places=2))
    items = OrderItem.objects.filter(vendor=shop).exclude(status=OrderItem.Status.CANCELLED)
    context = {
        "shop": shop,
        "product_count": shop.products.count(),
        "low_stock": shop.products.filter(stock__lte=5).order_by("stock")[:5],
        "units_sold": items.aggregate(n=Sum("quantity"))["n"] or 0,
        "revenue": items.aggregate(s=Sum(line_total))["s"] or Decimal("0"),
        "pending_items": items.filter(status=OrderItem.Status.PENDING).count(),
        "recent_items": OrderItem.objects.filter(vendor=shop).select_related("order", "product").order_by("-order__created_at")[:8],
    }
    return render(request, "dashboards/vendor.html", context)


@role_required(User.Role.CUSTOMER)
def customer_dashboard(request):
    orders = request.user.orders.exclude(status=Order.Status.CANCELLED)
    context = {
        "order_count": request.user.orders.count(),
        "active_orders": orders.filter(status__in=[Order.Status.PENDING, Order.Status.PROCESSING]).count(),
        "total_spent": orders.aggregate(s=Sum("total"))["s"] or Decimal("0"),
        "recent_orders": request.user.orders.prefetch_related("items")[:5],
    }
    return render(request, "dashboards/customer.html", context)
