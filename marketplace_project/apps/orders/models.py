from decimal import Decimal

from django.conf import settings
from django.db import models, transaction


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    class PaymentMethod(models.TextChoices):
        COD = "cod", "Cash on Delivery"
        ESEWA = "esewa", "eSewa"

    class PaymentStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"

    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders")
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=80)
    note = models.CharField(max_length=255, blank=True)
    payment_method = models.CharField(max_length=10, choices=PaymentMethod.choices)
    payment_status = models.CharField(max_length=10, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Order #{self.pk}"

    @property
    def is_cancellable(self):
        return self.status in (self.Status.PENDING,) and self.payment_status != self.PaymentStatus.PAID

    @transaction.atomic
    def cancel(self):
        """Cancel the order and put stock back (only once)."""
        if self.status == self.Status.CANCELLED:
            return
        for item in self.items.select_related("product"):
            item.set_status(OrderItem.Status.CANCELLED, refresh=False)
        self.status = self.Status.CANCELLED
        self.save(update_fields=["status"])

    @transaction.atomic
    def refresh_status(self):
        """Derive the overall status from the vendor-controlled item statuses."""
        statuses = set(self.items.values_list("status", flat=True))
        if not statuses:
            return
        if statuses == {OrderItem.Status.CANCELLED}:
            new = self.Status.CANCELLED
        elif statuses <= {OrderItem.Status.DELIVERED, OrderItem.Status.CANCELLED}:
            new = self.Status.COMPLETED
        elif statuses == {OrderItem.Status.PENDING}:
            new = self.Status.PENDING
        else:
            new = self.Status.PROCESSING
        update = []
        if new != self.status:
            self.status = new
            update.append("status")
        # Cash on Delivery is considered paid once everything was delivered
        if new == self.Status.COMPLETED and self.payment_method == self.PaymentMethod.COD \
                and self.payment_status != self.PaymentStatus.PAID:
            self.payment_status = self.PaymentStatus.PAID
            update.append("payment_status")
            self.payments.filter(status="pending").update(status="success")
        if update:
            self.save(update_fields=update)


class OrderItem(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        SHIPPED = "shipped", "Shipped"
        DELIVERED = "delivered", "Delivered"
        CANCELLED = "cancelled", "Cancelled"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="order_items")
    vendor = models.ForeignKey("vendors.VendorProfile", on_delete=models.PROTECT, related_name="order_items")
    # Snapshot fields: the order keeps the name/price at purchase time
    product_name = models.CharField(max_length=160)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)

    @property
    def subtotal(self):
        return self.price * self.quantity

    def set_status(self, new_status, refresh=True):
        """Change status; cancelling returns the stock to the product."""
        if new_status == self.status:
            return
        with transaction.atomic():
            if new_status == self.Status.CANCELLED and self.status != self.Status.CANCELLED:
                from apps.catalog.models import Product
                Product.objects.filter(pk=self.product_id).update(stock=models.F("stock") + self.quantity)
            self.status = new_status
            self.save(update_fields=["status"])
            if refresh:
                self.order.refresh_status()
