from functools import wraps

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from apps.accounts.models import User


def approved_vendor_required(view_func):
    """Only logged-in vendors whose shop was approved by an admin may pass."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"/accounts/login/?next={request.path}")
        if request.user.role != User.Role.VENDOR:
            raise PermissionDenied
        profile = getattr(request.user, "vendor_profile", None)
        if profile is None or not profile.is_approved:
            messages.warning(request, "Your shop must be approved by an admin before you can use this page.")
            return redirect("vendors:profile")
        return view_func(request, *args, **kwargs)

    return _wrapped
