"""
Creates the first admin from env vars (ADMIN_USERNAME, ADMIN_EMAIL, ADMIN_PASSWORD).
Handy on Render's free plan where there is no shell access. Does nothing if vars are
missing or the user already exists.
"""
import os

from django.core.management.base import BaseCommand

from apps.accounts.models import User


class Command(BaseCommand):
    help = "Create an admin user from environment variables if it does not exist."

    def handle(self, *args, **options):
        username = os.environ.get("ADMIN_USERNAME")
        email = os.environ.get("ADMIN_EMAIL")
        password = os.environ.get("ADMIN_PASSWORD")
        if not (username and email and password):
            self.stdout.write("ensure_admin: ADMIN_* variables not set, skipping.")
            return
        if User.objects.filter(username=username).exists():
            self.stdout.write("ensure_admin: admin already exists.")
            return
        User.objects.create_superuser(username=username, email=email, password=password)
        self.stdout.write(self.style.SUCCESS(f"ensure_admin: created admin '{username}'."))
