from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.accounts.permissions import role_required
from apps.cart.views import get_cart
from apps.payments.models import Payment
from apps.vendors.decorators import approved_vendor_required

from .forms import CheckoutForm
from .models import Order, OrderItem
from .services import CheckoutError, create_order_from_cart


# ---------------- Customer ----------------
@role_required(User.Role.CUSTOMER)
def checkout(request):
    cart = get_cart(request.user)
    items = cart.items_with_products
    if not items:
        messages.info(request, "Your cart is empty.")
        return redirect("catalog:product_list")
    initial = {
        "full_name": request.user.get_full_name(), "phone": request.user.phone,
        "payment_method": Order.PaymentMethod.COD,
    }
    form = CheckoutForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            order = create_order_from_cart(request.user, cart, form)
        except CheckoutError as exc:
            messages.error(request, str(exc))
            return redirect("cart:detail")
        Payment.objects.create(order=order, method=order.payment_method, amount=order.total)
        if order.payment_method == Order.PaymentMethod.ESEWA:
            return redirect("payments:esewa_start", order_id=order.pk)
        messages.success(request, f"Order #{order.pk} placed. Pay cash on delivery.")
        return redirect("orders:detail", pk=order.pk)
    return render(request, "orders/checkout.html", {"form": form, "cart": cart, "items": items})


@role_required(User.Role.CUSTOMER)
def order_history(request):
    orders = request.user.orders.prefetch_related("items")
    page = Paginator(orders, 10).get_page(request.GET.get("page"))
    return render(request, "orders/history.html", {"page_obj": page})


@role_required(User.Role.CUSTOMER)
def order_detail(request, pk):
    order = get_object_or_404(Order.objects.prefetch_related("items__product", "payments"), pk=pk, customer=request.user)
    return render(request, "orders/detail.html", {"order": order})


@role_required(User.Role.CUSTOMER)
@require_POST
def order_cancel(request, pk):
    order = get_object_or_404(Order, pk=pk, customer=request.user)
    if order.is_cancellable:
        order.cancel()
        messages.success(request, f"Order #{order.pk} cancelled.")
    else:
        messages.error(request, "This order can no longer be cancelled.")
    return redirect("orders:detail", pk=pk)


# ---------------- Vendor ----------------
@approved_vendor_required
def vendor_orders(request):
    items = (OrderItem.objects.filter(vendor=request.user.vendor_profile)
             .select_related("order", "order__customer", "product").order_by("-order__created_at"))
    status = request.GET.get("status", "")
    if status in OrderItem.Status.values:
        items = items.filter(status=status)
    page = Paginator(items, 15).get_page(request.GET.get("page"))
    return render(request, "orders/vendor_orders.html", {
        "page_obj": page, "status": status, "statuses": OrderItem.Status.choices})


@approved_vendor_required
@require_POST
def vendor_item_status(request, pk):
    # Ownership check: vendor can only touch their own order items
    item = get_object_or_404(OrderItem.objects.select_related("order"), pk=pk, vendor=request.user.vendor_profile)
    new_status = request.POST.get("status")
    if item.order.status == Order.Status.CANCELLED:
        messages.error(request, "This order was cancelled.")
    elif item.order.payment_method == Order.PaymentMethod.ESEWA and item.order.payment_status != Order.PaymentStatus.PAID \
            and new_status in (OrderItem.Status.SHIPPED, OrderItem.Status.DELIVERED):
        messages.error(request, "Waiting for the customer's eSewa payment before shipping.")
    elif new_status in OrderItem.Status.values:
        item.set_status(new_status)
        messages.success(request, "Order item updated.")
    return redirect(request.POST.get("next") or "orders:vendor_orders")


# ---------------- Admin ----------------
@role_required(User.Role.ADMIN)
def admin_orders(request):
    orders = Order.objects.select_related("customer").prefetch_related("items")
    status = request.GET.get("status", "")
    if status in Order.Status.values:
        orders = orders.filter(status=status)
    method = request.GET.get("method", "")
    if method in Order.PaymentMethod.values:
        orders = orders.filter(payment_method=method)
    page = Paginator(orders, 15).get_page(request.GET.get("page"))
    return render(request, "orders/admin_orders.html", {
        "page_obj": page, "status": status, "method": method,
        "statuses": Order.Status.choices, "methods": Order.PaymentMethod.choices})


@role_required(User.Role.ADMIN)
def admin_order_detail(request, pk):
    order = get_object_or_404(Order.objects.select_related("customer").prefetch_related("items__vendor", "payments"), pk=pk)
    return render(request, "orders/detail.html", {"order": order, "admin_view": True})


@role_required(User.Role.ADMIN)
@require_POST
def admin_order_cancel(request, pk):
    order = get_object_or_404(Order, pk=pk)
    order.cancel()
    messages.success(request, f"Order #{order.pk} cancelled and stock restored.")
    return redirect("orders:admin_detail", pk=pk)
