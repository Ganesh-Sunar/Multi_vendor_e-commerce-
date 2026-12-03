import logging

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.models import User
from apps.accounts.permissions import role_required
from apps.orders.models import Order

from . import esewa
from .models import Payment

logger = logging.getLogger(__name__)


@role_required(User.Role.CUSTOMER)
def esewa_start(request, order_id):
    """Shows a tiny auto-submitting form that sends the customer to eSewa."""
    order = get_object_or_404(Order, pk=order_id, customer=request.user)
    if order.payment_method != Order.PaymentMethod.ESEWA or order.payment_status == Order.PaymentStatus.PAID \
            or order.status == Order.Status.CANCELLED:
        return redirect("orders:detail", pk=order.pk)
    payment = order.payments.filter(method="esewa").first() or Payment(order=order, method="esewa", amount=order.total)
    payment.status = Payment.Status.PENDING
    payment.new_transaction_uuid()  # a fresh uuid per attempt (retry-safe)
    payment.amount = order.total
    payment.save()
    order.payment_status = Order.PaymentStatus.PENDING
    order.save(update_fields=["payment_status"])
    return render(request, "payments/esewa_redirect.html", {
        "action": settings.ESEWA_FORM_URL, "fields": esewa.build_payment_form(payment), "order": order})


def esewa_success(request):
    encoded = request.GET.get("data", "")
    try:
        data = esewa.decode_response(encoded)
    except Exception:
        messages.error(request, "Invalid payment response.")
        return redirect("catalog:product_list")

    payment = Payment.objects.select_related("order").filter(transaction_uuid=data.get("transaction_uuid")).first()
    if payment is None:
        messages.error(request, "Unknown transaction.")
        return redirect("catalog:product_list")
    order = payment.order

    if payment.status == Payment.Status.SUCCESS:  # idempotent: user refreshed the page
        return redirect("orders:detail", pk=order.pk)

    ok = (
        esewa.verify_response_signature(data)                      # 1. signature is genuine
        and data.get("status") == "COMPLETE"                       # 2. eSewa says complete
        and data.get("product_code") == settings.ESEWA_PRODUCT_CODE
        and esewa.parse_amount(data.get("total_amount")) == payment.amount  # 3. amount matches OUR order
    )
    if ok:  # 4. server-to-server confirmation (skipped only if eSewa API is unreachable)
        status = esewa.check_status(payment.transaction_uuid, payment.amount)
        if status is not None and status.get("status") != "COMPLETE":
            ok = False

    with transaction.atomic():
        payment.raw_response = data
        if ok:
            payment.status = Payment.Status.SUCCESS
            payment.transaction_code = data.get("transaction_code", "")
            order.payment_status = Order.PaymentStatus.PAID
        else:
            payment.status = Payment.Status.FAILED
            order.payment_status = Order.PaymentStatus.FAILED
        payment.save()
        order.save(update_fields=["payment_status"])

    if ok:
        messages.success(request, f"Payment received via eSewa (ref {payment.transaction_code}). Thank you!")
    else:
        messages.error(request, "Payment could not be verified. You can retry from the order page.")
    return redirect("orders:detail", pk=order.pk)


def esewa_failure(request):
    """User cancelled or payment failed. The order is kept so they can retry or cancel."""
    last = None
    if request.user.is_authenticated:
        last = (Payment.objects.select_related("order")
                .filter(order__customer=request.user, method="esewa", status=Payment.Status.PENDING).first())
    if last:
        last.status = Payment.Status.FAILED
        last.save(update_fields=["status"])
        last.order.payment_status = Order.PaymentStatus.FAILED
        last.order.save(update_fields=["payment_status"])
        messages.error(request, "eSewa payment was not completed. You can retry or cancel the order.")
        return redirect("orders:detail", pk=last.order_id)
    messages.error(request, "eSewa payment was not completed.")
    return redirect("orders:history" if request.user.is_authenticated else "catalog:product_list")
