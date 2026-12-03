import uuid

from django.db import models


class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"

    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE, related_name="payments")
    method = models.CharField(max_length=10)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    # eSewa fields
    transaction_uuid = models.CharField(max_length=64, unique=True, blank=True, null=True)
    transaction_code = models.CharField(max_length=64, blank=True)  # eSewa reference ("RefId")
    raw_response = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Payment {self.pk} ({self.method}) for order {self.order_id}"

    def new_transaction_uuid(self):
        """eSewa needs a unique transaction_uuid for every attempt."""
        self.transaction_uuid = f"{self.order_id}-{uuid.uuid4().hex[:10]}"
        return self.transaction_uuid
