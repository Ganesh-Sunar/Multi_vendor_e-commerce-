from django import forms
from django.contrib.auth.forms import UserCreationForm

from apps.vendors.models import VendorProfile

from .models import User


class RegisterForm(UserCreationForm):
    # Admin is deliberately NOT offered here: nobody can self-register as admin.
    ROLE_CHOICES = [(User.Role.CUSTOMER, "Customer"), (User.Role.VENDOR, "Vendor (seller)")]

    role = forms.ChoiceField(choices=ROLE_CHOICES, initial=User.Role.CUSTOMER)
    shop_name = forms.CharField(
        max_length=120, required=False, help_text="Required if you register as a vendor."
    )

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name", "phone", "role")

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("role") == User.Role.VENDOR and not cleaned.get("shop_name"):
            self.add_error("shop_name", "Shop name is required for vendors.")
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = self.cleaned_data["role"]
        if commit:
            user.save()
            if user.role == User.Role.VENDOR:
                VendorProfile.objects.create(user=user, shop_name=self.cleaned_data["shop_name"])
        return user


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "phone", "profile_image")
