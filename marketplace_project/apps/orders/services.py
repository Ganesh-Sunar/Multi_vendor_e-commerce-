"""Business logic for turning a cart into an order (kept out of the view)."""
from django.db import transaction

from apps.catalog.models import Product

from .models import Order, OrderItem


class CheckoutError(Exception):
    pass


@transaction.atomic
def create_order_from_cart(user, cart, form):
    items = list(cart.items.select_related("product", "product__vendor"))
    if not items:
        raise CheckoutError("Your cart is empty.")

    # Lock the product rows so two customers cannot buy the last item together
    products = {
        p.pk: p
        for p in Product.objects.select_for_update().filter(pk__in=[i.product_id for i in items])
    }
    order = form.save(commit=False)
    order.customer = user
    order.total = 0
    order.save()

    total = 0
    for item in items:
        product = products[item.product_id]
        if not product.is_active or not product.vendor.is_approved:
            raise CheckoutError(f"{product.name} is no longer available.")
        if item.quantity > product.stock:
            raise CheckoutError(f"Only {product.stock} of {product.name} left in stock.")
        product.stock -= item.quantity
        product.save(update_fields=["stock"])
        OrderItem.objects.create(
            order=order, product=product, vendor=product.vendor,
            product_name=product.name, price=product.price, quantity=item.quantity,
        )
        total += product.price * item.quantity
    order.total = total
    order.save(update_fields=["total"])
    cart.items.all().delete()
    return order
