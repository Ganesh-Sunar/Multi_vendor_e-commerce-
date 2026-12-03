from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.accounts.permissions import role_required
from apps.catalog.views import public_products

from .models import Cart, CartItem


def get_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


@role_required(User.Role.CUSTOMER)
def cart_detail(request):
    cart = get_cart(request.user)
    return render(request, "cart/cart.html", {"cart": cart, "items": cart.items_with_products})


@role_required(User.Role.CUSTOMER)
@require_POST
def add_to_cart(request, product_id):
    product = get_object_or_404(public_products(), pk=product_id)
    try:
        qty = max(1, int(request.POST.get("quantity", 1)))
    except ValueError:
        qty = 1
    cart = get_cart(request.user)
    item, created = CartItem.objects.get_or_create(cart=cart, product=product, defaults={"quantity": 0})
    new_qty = item.quantity + qty
    if new_qty > product.stock:
        new_qty = product.stock
        messages.warning(request, f"Only {product.stock} in stock; quantity adjusted.")
    if new_qty <= 0:
        item.delete()
        messages.error(request, "Sorry, this product is out of stock.")
    else:
        item.quantity = new_qty
        item.save()
        messages.success(request, f"Added {product.name} to your cart.")
    return redirect(request.POST.get("next") or "cart:detail")


@role_required(User.Role.CUSTOMER)
@require_POST
def update_cart(request, item_id):
    # Ownership: item must belong to THIS user's cart
    item = get_object_or_404(CartItem.objects.select_related("product"), pk=item_id, cart__user=request.user)
    try:
        qty = int(request.POST.get("quantity", 1))
    except ValueError:
        qty = item.quantity
    if qty <= 0:
        item.delete()
    else:
        if qty > item.product.stock:
            qty = item.product.stock
            messages.warning(request, f"Only {qty} in stock.")
        item.quantity = qty
        item.save()
    return redirect("cart:detail")


@role_required(User.Role.CUSTOMER)
@require_POST
def remove_from_cart(request, item_id):
    get_object_or_404(CartItem, pk=item_id, cart__user=request.user).delete()
    messages.info(request, "Item removed.")
    return redirect("cart:detail")
