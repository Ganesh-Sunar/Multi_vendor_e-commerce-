from django import forms

from .models import VendorProfile


class VendorProfileForm(forms.ModelForm):
    class Meta:
        model = VendorProfile
        fields = ("shop_name", "description", "logo", "address", "phone")
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}
