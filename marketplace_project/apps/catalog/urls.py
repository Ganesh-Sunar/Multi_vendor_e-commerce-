from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    path("", views.product_list, name="product_list"),
    path("product/<slug:slug>/", views.product_detail, name="product_detail"),
    # vendor
    path("vendor/products/", views.vendor_product_list, name="vendor_product_list"),
    path("vendor/products/new/", views.vendor_product_create, name="vendor_product_create"),
    path("vendor/products/<int:pk>/edit/", views.vendor_product_edit, name="vendor_product_edit"),
    path("vendor/products/<int:pk>/delete/", views.vendor_product_delete, name="vendor_product_delete"),
    path("vendor/products/<int:pk>/images/add/", views.vendor_product_add_image, name="vendor_product_add_image"),
    path("vendor/products/<int:pk>/images/<int:image_id>/delete/", views.vendor_product_delete_image, name="vendor_product_delete_image"),
    # admin
    path("manage/categories/", views.category_list, name="category_list"),
    path("manage/categories/<int:pk>/edit/", views.category_edit, name="category_edit"),
    path("manage/categories/<int:pk>/delete/", views.category_delete, name="category_delete"),
    path("manage/products/", views.admin_product_list, name="admin_product_list"),
    path("manage/products/<int:pk>/toggle/", views.admin_product_toggle, name="admin_product_toggle"),
]
