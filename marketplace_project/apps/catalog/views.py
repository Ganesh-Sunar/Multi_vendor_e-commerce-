from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.accounts.permissions import role_required
from apps.vendors.decorators import approved_vendor_required
from apps.vendors.models import VendorProfile

from .forms import CategoryForm, ProductForm, ProductImageForm
from .models import Category, Product, ProductImage

SORT_OPTIONS = {
    "newest": "-created_at",
    "price_low": "price",
    "price_high": "-price",
    "name": "name",
}


def public_products():
    """Only active products from APPROVED vendors are visible to shoppers."""
    return Product.objects.filter(
        is_active=True, vendor__status=VendorProfile.Status.APPROVED
    ).select_related("vendor", "category")


def product_list(request):
    products = public_products()
    q = request.GET.get("q", "").strip()
    category = request.GET.get("category", "")
    vendor = request.GET.get("vendor", "")
    min_price = request.GET.get("min_price", "")
    max_price = request.GET.get("max_price", "")
    sort = request.GET.get("sort", "newest")

    if q:
        products = products.filter(Q(name__icontains=q) | Q(description__icontains=q))
    if category:
        products = products.filter(category__slug=category)
    if vendor:
        products = products.filter(vendor__slug=vendor)
    try:
        if min_price:
            products = products.filter(price__gte=min_price)
        if max_price:
            products = products.filter(price__lte=max_price)
    except Exception:  # invalid decimal typed in the URL
        messages.error(request, "Invalid price filter.")
    products = products.order_by(SORT_OPTIONS.get(sort, "-created_at"))

    page = Paginator(products, 9).get_page(request.GET.get("page"))
    # keep filters when moving between pages
    params = request.GET.copy()
    params.pop("page", None)
    context = {
        "page_obj": page,
        "categories": Category.objects.all(),
        "vendors": VendorProfile.objects.filter(status=VendorProfile.Status.APPROVED),
        "querystring": params.urlencode(),
        "q": q, "category": category, "vendor": vendor,
        "min_price": min_price, "max_price": max_price, "sort": sort,
    }
    return render(request, "catalog/product_list.html", context)


def product_detail(request, slug):
    product = get_object_or_404(public_products().prefetch_related("images"), slug=slug)
    related = public_products().filter(category=product.category).exclude(pk=product.pk)[:4]
    return render(request, "catalog/product_detail.html", {"product": product, "related": related})


# ---------------- Vendor: product management (own products only) ----------------
@approved_vendor_required
def vendor_product_list(request):
    products = request.user.vendor_profile.products.select_related("category")
    page = Paginator(products, 10).get_page(request.GET.get("page"))
    return render(request, "catalog/vendor_product_list.html", {"page_obj": page})


@approved_vendor_required
def vendor_product_create(request):
    form = ProductForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        product = form.save(commit=False)
        product.vendor = request.user.vendor_profile  # ownership set server-side, never from the form
        product.save()
        messages.success(request, "Product created.")
        return redirect("catalog:vendor_product_list")
    return render(request, "catalog/vendor_product_form.html", {"form": form, "title": "Add product"})


def _own_product_or_404(request, pk):
    # Filtering by vendor=request.user.vendor_profile IS the ownership check:
    # another vendor's product simply does not exist for this user (404).
    return get_object_or_404(Product, pk=pk, vendor=request.user.vendor_profile)


@approved_vendor_required
def vendor_product_edit(request, pk):
    product = _own_product_or_404(request, pk)
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    image_form = ProductImageForm()
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Product updated.")
        return redirect("catalog:vendor_product_list")
    return render(request, "catalog/vendor_product_form.html", {
        "form": form, "image_form": image_form, "product": product, "title": "Edit product"})


@approved_vendor_required
@require_POST
def vendor_product_add_image(request, pk):
    product = _own_product_or_404(request, pk)
    form = ProductImageForm(request.POST, request.FILES)
    if form.is_valid():
        ProductImage.objects.create(product=product, image=form.cleaned_data["image"])
        messages.success(request, "Image added.")
    else:
        messages.error(request, "Could not upload that image.")
    return redirect("catalog:vendor_product_edit", pk=pk)


@approved_vendor_required
@require_POST
def vendor_product_delete_image(request, pk, image_id):
    product = _own_product_or_404(request, pk)
    get_object_or_404(ProductImage, pk=image_id, product=product).delete()
    return redirect("catalog:vendor_product_edit", pk=pk)


@approved_vendor_required
def vendor_product_delete(request, pk):
    product = _own_product_or_404(request, pk)
    if request.method == "POST":
        try:
            product.delete()
            messages.success(request, "Product deleted.")
        except Exception:
            messages.error(request, "This product is part of past orders and cannot be deleted. Deactivate it instead.")
        return redirect("catalog:vendor_product_list")
    return render(request, "confirm_delete.html", {"object": product, "back": "catalog:vendor_product_list"})


# ---------------- Admin: category management ----------------
@role_required(User.Role.ADMIN)
def category_list(request):
    form = CategoryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Category added.")
        return redirect("catalog:category_list")
    return render(request, "catalog/category_list.html", {"categories": Category.objects.all(), "form": form})


@role_required(User.Role.ADMIN)
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    form = CategoryForm(request.POST or None, instance=category)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Category updated.")
        return redirect("catalog:category_list")
    return render(request, "catalog/category_edit.html", {"form": form, "category": category})


@role_required(User.Role.ADMIN)
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == "POST":
        if category.products.exists():
            messages.error(request, "Category has products; move or delete them first.")
        else:
            category.delete()
            messages.success(request, "Category deleted.")
        return redirect("catalog:category_list")
    return render(request, "confirm_delete.html", {"object": category, "back": "catalog:category_list"})


# ---------------- Admin: platform-wide product moderation ----------------
@role_required(User.Role.ADMIN)
def admin_product_list(request):
    products = Product.objects.select_related("vendor", "category")
    page = Paginator(products, 15).get_page(request.GET.get("page"))
    return render(request, "catalog/admin_product_list.html", {"page_obj": page})


@role_required(User.Role.ADMIN)
@require_POST
def admin_product_toggle(request, pk):
    product = get_object_or_404(Product, pk=pk)
    product.is_active = not product.is_active
    product.save(update_fields=["is_active"])
    messages.success(request, f"{product.name} is now {'active' if product.is_active else 'hidden'}.")
    return redirect("catalog:admin_product_list")
