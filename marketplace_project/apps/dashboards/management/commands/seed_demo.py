"""python manage.py seed_demo  ->  creates demo users, categories and products."""
from decimal import Decimal

from django.core.management.base import BaseCommand

from apps.accounts.models import User
from apps.catalog.models import Category, Product
from apps.vendors.models import VendorProfile

DEMO_PASSWORD = "Demo@12345"


class Command(BaseCommand):
    help = "Create demo data (admin, 2 vendors, 1 customer, categories, products)."

    def handle(self, *args, **options):
        admin, created = User.objects.get_or_create(
            username="admin", defaults={"email": "admin@example.com", "is_superuser": True, "is_staff": True})
        if created:
            admin.set_password(DEMO_PASSWORD)
            admin.save()

        customer, created = User.objects.get_or_create(
            username="customer1", defaults={"email": "customer1@example.com", "first_name": "Sita", "role": "customer"})
        if created:
            customer.set_password(DEMO_PASSWORD)
            customer.save()

        cats = {n: Category.objects.get_or_create(name=n)[0] for n in ["Electronics", "Clothing", "Books", "Home"]}

        data = {
            "techhub": ("TechHub Nepal", [
                ("Wireless Earbuds", "Electronics", "2499.00", 25), ("Smart Watch", "Electronics", "5999.00", 10),
                ("Power Bank 20000mAh", "Electronics", "2199.00", 40), ("Bluetooth Speaker", "Electronics", "3299.00", 3)]),
            "himalayanwear": ("Himalayan Wear", [
                ("Dhaka Topi", "Clothing", "799.00", 50), ("Wool Sweater", "Clothing", "2999.00", 15),
                ("Pashmina Shawl", "Clothing", "4500.00", 8), ("Cotton T-Shirt", "Clothing", "899.00", 60)]),
        }
        for username, (shop, products) in data.items():
            user, created = User.objects.get_or_create(
                username=username, defaults={"email": f"{username}@example.com", "role": "vendor"})
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
            profile, _ = VendorProfile.objects.get_or_create(
                user=user, defaults={"shop_name": shop, "status": VendorProfile.Status.APPROVED,
                                     "description": f"Welcome to {shop}!", "address": "Kathmandu"})
            for name, cat, price, stock in products:
                Product.objects.get_or_create(vendor=profile, name=name, defaults={
                    "category": cats[cat], "price": Decimal(price), "stock": stock,
                    "description": f"{name} - quality product from {shop}."})
        self.stdout.write(self.style.SUCCESS(
            f"Demo data ready. Logins (password {DEMO_PASSWORD}): admin / customer1 / techhub / himalayanwear"))
