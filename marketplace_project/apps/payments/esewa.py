"""
eSewa ePay v2 helpers (signature creation, response verification, status check).

Flow (official docs, ePay v2):
 1. Server builds form fields + HMAC-SHA256 signature and the browser POSTs them to eSewa.
 2. User pays on eSewa; eSewa redirects the browser to success_url?data=<base64 JSON>
    (or to failure_url).
 3. Server decodes `data`, recomputes the signature with the secret key and compares it,
    then (optionally) confirms with the transaction status check API.
"""
import base64
import hashlib
import hmac
import json
import logging
from decimal import Decimal, InvalidOperation

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

REQUEST_SIGNED_FIELDS = "total_amount,transaction_uuid,product_code"


def generate_signature(message: str) -> str:
    digest = hmac.new(settings.ESEWA_SECRET_KEY.encode(), message.encode(), hashlib.sha256).digest()
    return base64.b64encode(digest).decode()


def build_signature_message(data: dict, signed_field_names: str) -> str:
    """'total_amount=100,transaction_uuid=abc,product_code=EPAYTEST' (order matters!)."""
    return ",".join(f"{name}={data[name]}" for name in signed_field_names.split(","))


def fmt_amount(value) -> str:
    return f"{Decimal(value):.2f}"


def build_payment_form(payment) -> dict:
    """Fields that the browser must POST to eSewa."""
    total = fmt_amount(payment.amount)
    fields = {
        "amount": total,
        "tax_amount": "0",
        "product_service_charge": "0",
        "product_delivery_charge": "0",
        "total_amount": total,
        "transaction_uuid": payment.transaction_uuid,
        "product_code": settings.ESEWA_PRODUCT_CODE,
        "success_url": f"{settings.SITE_URL}/payments/esewa/success/",
        "failure_url": f"{settings.SITE_URL}/payments/esewa/failure/",
        "signed_field_names": REQUEST_SIGNED_FIELDS,
    }
    fields["signature"] = generate_signature(build_signature_message(fields, REQUEST_SIGNED_FIELDS))
    return fields


def decode_response(encoded: str) -> dict:
    return json.loads(base64.b64decode(encoded).decode())


def verify_response_signature(data: dict) -> bool:
    try:
        message = build_signature_message(data, data["signed_field_names"])
        expected = generate_signature(message)
        return hmac.compare_digest(expected, data["signature"])
    except (KeyError, TypeError):
        return False


def parse_amount(value) -> Decimal:
    """eSewa may return amounts like '1,000.0' - strip the thousands separator."""
    try:
        return Decimal(str(value).replace(",", ""))
    except InvalidOperation:
        return Decimal("-1")


def check_status(transaction_uuid: str, total_amount) -> dict | None:
    """Second, server-to-server confirmation. Returns the JSON or None if unreachable."""
    params = {
        "product_code": settings.ESEWA_PRODUCT_CODE,
        "total_amount": fmt_amount(total_amount),
        "transaction_uuid": transaction_uuid,
    }
    try:
        response = requests.get(settings.ESEWA_STATUS_URL, params=params, timeout=10)
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("eSewa status check failed: %s", exc)
        return None
