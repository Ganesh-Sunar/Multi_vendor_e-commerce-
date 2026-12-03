from django import forms

from .models import Category, Product, ProductImage


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ("name", "category", "description", "price", "stock", "image", "is_active")
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class ProductImageForm(forms.ModelForm):
    class Meta:
        model = ProductImage
        fields = ("image",)


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ("name",)
