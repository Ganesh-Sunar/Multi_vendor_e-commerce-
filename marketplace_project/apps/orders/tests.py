import base64
import json
from decimal import Decimal
from unittest import mock

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.catalog.models import Category, Product
from apps.orders.models import Order, OrderItem
from apps.payments import esewa
from apps.payments.models import Payment
from apps.vendors.models import VendorProfile


def make_vendor(username, approved=True):
    user = User.objects.create_user(username, f"{username}@x.com", "pass12345!", role="vendor")
    profile = VendorProfile.objects.create(
        user=user, shop_name=f"{username} shop",
        status=VendorProfile.Status.APPROVED if approved else VendorProfile.Status.PENDING)
    return user, profile


class BaseCase(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name="Gadgets")
        self.v1, self.shop1 = make_vendor("vendor1")
        self.v2, self.shop2 = make_vendor("vendor2")
        self.p1 = Product.objects.create(vendor=self.shop1, category=self.cat, name="Phone", price=Decimal("1000"), stock=5)
        self.p2 = Product.objects.create(vendor=self.shop2, category=self.cat, name="Cable", price=Decimal("200.50"), stock=10)
        self.customer = User.objects.create_user("cust", "cust@x.com", "pass12345!")
        self.admin = User.objects.create_superuser("boss", "boss@x.com", "pass12345!")

    def place_order(self, method="cod"):
        self.client.force_login(self.customer)
        self.client.post(reverse("cart:add", args=[self.p1.pk]), {"quantity": 2})
        self.client.post(reverse("cart:add", args=[self.p2.pk]), {"quantity": 1})
        return self.client.post(reverse("orders:checkout"), {
            "full_name": "Sita", "phone": "98", "address": "Street 1", "city": "KTM",
            "payment_method": method})


class AuthTests(BaseCase):
    def test_register_customer_and_vendor(self):
        r = self.client.post(reverse("accounts:register"), {
            "username": "newvendor", "email": "nv@x.com", "role": "vendor", "shop_name": "NV Shop",
            "password1": "Str0ng!pass99", "password2": "Str0ng!pass99"})
        self.assertEqual(r.status_code, 302)
        user = User.objects.get(username="newvendor")
        self.assertEqual(user.vendor_profile.status, "pending")

    def test_cannot_self_register_as_admin(self):
        r = self.client.post(reverse("accounts:register"), {
            "username": "hacker", "email": "h@x.com", "role": "admin",
            "password1": "Str0ng!pass99", "password2": "Str0ng!pass99"})
        self.assertEqual(r.status_code, 200)  # form re-rendered with an error
        self.assertFalse(User.objects.filter(username="hacker").exists())

    def test_role_protection(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse("vendors:admin_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("catalog:vendor_product_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("dashboards:admin")).status_code, 403)

    def test_anonymous_redirected(self):
        r = self.client.get(reverse("orders:history"))
        self.assertEqual(r.status_code, 302)
        self.assertIn("login", r.url)


class VendorTests(BaseCase):
    def test_vendor_cannot_edit_other_vendors_product(self):
        self.client.force_login(self.v1)
        self.assertEqual(self.client.get(reverse("catalog:vendor_product_edit", args=[self.p2.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("catalog:vendor_product_delete", args=[self.p2.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("catalog:vendor_product_edit", args=[self.p1.pk])).status_code, 200)

    def test_unapproved_vendor_blocked(self):
        user, _ = make_vendor("pendingv", approved=False)
        self.client.force_login(user)
        r = self.client.get(reverse("catalog:vendor_product_list"))
        self.assertRedirects(r, reverse("vendors:profile"))

    def test_vendor_creates_product_owned_by_self(self):
        self.client.force_login(self.v1)
        self.client.post(reverse("catalog:vendor_product_create"), {
            "name": "New thing", "category": self.cat.pk, "price": "50", "stock": 3, "is_active": "on"})
        self.assertEqual(Product.objects.get(name="New thing").vendor, self.shop1)

    def test_admin_approves_vendor(self):
        user, profile = make_vendor("pv2", approved=False)
        self.client.force_login(self.admin)
        self.client.post(reverse("vendors:admin_set_status", args=[profile.pk, "approved"]))
        profile.refresh_from_db()
        self.assertTrue(profile.is_approved)


class CatalogTests(BaseCase):
    def test_unapproved_vendor_products_hidden(self):
        _, pending = make_vendor("hidden", approved=False)
        Product.objects.create(vendor=pending, category=self.cat, name="Secret", price=1, stock=1)
        r = self.client.get(reverse("catalog:product_list"))
        self.assertNotContains(r, "Secret")
        self.assertContains(r, "Phone")

    def test_search_filter_sort(self):
        r = self.client.get(reverse("catalog:product_list"), {"q": "cab"})
        self.assertContains(r, "Cable"); self.assertNotContains(r, "Phone")
        r = self.client.get(reverse("catalog:product_list"), {"sort": "price_high", "min_price": "500"})
        self.assertContains(r, "Phone"); self.assertNotContains(r, "Cable")

    def test_pagination(self):
        for i in range(12):
            Product.objects.create(vendor=self.shop1, category=self.cat, name=f"Bulk {i}", price=5, stock=1)
        r = self.client.get(reverse("catalog:product_list"))
        self.assertEqual(len(r.context["page_obj"]), 9)


class CartAndOrderTests(BaseCase):
    def test_cod_checkout_flow(self):
        r = self.place_order("cod")
        order = Order.objects.get()
        self.assertRedirects(r, reverse("orders:detail", args=[order.pk]))
        self.assertEqual(order.total, Decimal("2200.50"))
        self.assertEqual(order.items.count(), 2)
        self.p1.refresh_from_db(); self.assertEqual(self.p1.stock, 3)
        self.assertEqual(self.customer.cart.items.count(), 0)
        # history
        self.assertContains(self.client.get(reverse("orders:history")), f"#{order.pk}" if False else "Cash on Delivery")

    def test_cannot_exceed_stock(self):
        self.client.force_login(self.customer)
        self.client.post(reverse("cart:add", args=[self.p1.pk]), {"quantity": 99})
        self.assertEqual(self.customer.cart.items.get().quantity, 5)

    def test_customer_cannot_view_others_order(self):
        self.place_order()
        order = Order.objects.get()
        other = User.objects.create_user("other", "o@x.com", "pass12345!")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("orders:detail", args=[order.pk])).status_code, 404)

    def test_cancel_restores_stock(self):
        self.place_order()
        order = Order.objects.get()
        self.client.post(reverse("orders:cancel", args=[order.pk]))
        order.refresh_from_db(); self.p1.refresh_from_db()
        self.assertEqual(order.status, "cancelled"); self.assertEqual(self.p1.stock, 5)

    def test_vendor_only_sees_and_updates_own_items(self):
        self.place_order()
        item1 = OrderItem.objects.get(vendor=self.shop1)
        item2 = OrderItem.objects.get(vendor=self.shop2)
        self.client.force_login(self.v1)
        r = self.client.get(reverse("orders:vendor_orders"))
        self.assertContains(r, "Phone"); self.assertNotContains(r, "Cable")
        self.assertEqual(self.client.post(reverse("orders:vendor_item_status", args=[item2.pk]), {"status": "shipped"}).status_code, 404)
        self.client.post(reverse("orders:vendor_item_status", args=[item1.pk]), {"status": "delivered"})
        item1.refresh_from_db(); self.assertEqual(item1.status, "delivered")

    def test_cod_marked_paid_when_all_delivered(self):
        self.place_order()
        for item in OrderItem.objects.all():
            item.set_status("delivered")
        order = Order.objects.get()
        self.assertEqual(order.status, "completed"); self.assertEqual(order.payment_status, "paid")

    def test_dashboards_render(self):
        self.place_order()
        for user, name in [(self.customer, "customer"), (self.v1, "vendor"), (self.admin, "admin")]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse(f"dashboards:{name}")).status_code, 200)
        self.assertEqual(self.client.get(reverse("orders:admin_list")).status_code, 200)


class EsewaTests(BaseCase):
    def start(self):
        self.place_order("esewa")
        order = Order.objects.get()
        r = self.client.get(reverse("payments:esewa_start", args=[order.pk]))
        return order, Payment.objects.get(order=order), r

    def signed_response(self, payment, total=None, status="COMPLETE", tamper=False):
        data = {
            "transaction_code": "000AWEO", "status": status,
            "total_amount": total or f"{payment.amount:,.1f}",  # eSewa returns e.g. "2,200.5"
            "transaction_uuid": payment.transaction_uuid, "product_code": "EPAYTEST",
            "signed_field_names": "transaction_code,status,total_amount,transaction_uuid,product_code,signed_field_names",
        }
        msg = esewa.build_signature_message(data, data["signed_field_names"])
        data["signature"] = esewa.generate_signature("x" if tamper else msg)
        return base64.b64encode(json.dumps(data).encode()).decode()

    def test_start_page_has_valid_signature(self):
        order, payment, r = self.start()
        self.assertContains(r, "rc-epay.esewa.com.np")
        fields = r.context["fields"]
        expected = esewa.generate_signature(
            f"total_amount={fields['total_amount']},transaction_uuid={payment.transaction_uuid},product_code=EPAYTEST")
        self.assertEqual(fields["signature"], expected)
        self.assertEqual(fields["total_amount"], "2200.50")

    def test_signature_is_hmac_sha256_base64(self):
        # Independent re-computation of the algorithm described in the eSewa ePay v2 docs
        import hashlib, hmac
        message = "total_amount=100,transaction_uuid=11-201-13,product_code=EPAYTEST"
        expected = base64.b64encode(
            hmac.new(b"8gBm/:&EnhH.1/q", message.encode(), hashlib.sha256).digest()).decode()
        self.assertEqual(esewa.generate_signature(message), expected)

    @mock.patch("apps.payments.esewa.check_status", return_value={"status": "COMPLETE"})
    def test_successful_payment_marks_paid(self, _):
        order, payment, _r = self.start()
        r = self.client.get(reverse("payments:esewa_success"), {"data": self.signed_response(payment)})
        self.assertRedirects(r, reverse("orders:detail", args=[order.pk]))
        order.refresh_from_db(); payment.refresh_from_db()
        self.assertEqual(order.payment_status, "paid")
        self.assertEqual(payment.status, "success")
        self.assertEqual(payment.transaction_code, "000AWEO")
        self.assertEqual(payment.raw_response["status"], "COMPLETE")

    @mock.patch("apps.payments.esewa.check_status", return_value={"status": "COMPLETE"})
    def test_tampered_signature_rejected(self, _):
        order, payment, _r = self.start()
        self.client.get(reverse("payments:esewa_success"), {"data": self.signed_response(payment, tamper=True)})
        order.refresh_from_db()
        self.assertEqual(order.payment_status, "failed")

    @mock.patch("apps.payments.esewa.check_status", return_value={"status": "COMPLETE"})
    def test_wrong_amount_rejected(self, _):
        order, payment, _r = self.start()
        self.client.get(reverse("payments:esewa_success"), {"data": self.signed_response(payment, total="1.0")})
        order.refresh_from_db()
        self.assertEqual(order.payment_status, "failed")

    @mock.patch("apps.payments.esewa.check_status", return_value={"status": "PENDING"})
    def test_status_api_disagrees(self, _):
        order, payment, _r = self.start()
        self.client.get(reverse("payments:esewa_success"), {"data": self.signed_response(payment)})
        order.refresh_from_db()
        self.assertEqual(order.payment_status, "failed")

    def test_failure_then_retry(self):
        order, payment, _r = self.start()
        self.client.get(reverse("payments:esewa_failure"))
        order.refresh_from_db(); self.assertEqual(order.payment_status, "failed")
        r = self.client.get(reverse("payments:esewa_start", args=[order.pk]))
        self.assertEqual(r.status_code, 200)
        payment.refresh_from_db(); self.assertEqual(payment.status, "pending")
