from decimal import Decimal

from django.conf import settings
from django.db import models


class Cart(models.Model):
    """Database-backed cart: one per customer, survives logout/devices."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cart of {self.user}"

    @property
    def items_with_products(self):
        # select_related avoids one query per item (the classic N+1 problem)
        return self.items.select_related("product", "product__vendor")

    @property
    def total(self):
        return sum((i.subtotal for i in self.items_with_products), Decimal("0"))

    @property
    def count(self):
        return sum(i.quantity for i in self.items.all())


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["cart", "product"], name="unique_product_per_cart")]

    @property
    def subtotal(self):
        return self.product.price * self.quantity
