from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("checkout/", views.checkout, name="checkout"),
    path("", views.order_history, name="history"),
    path("<int:pk>/", views.order_detail, name="detail"),
    path("<int:pk>/cancel/", views.order_cancel, name="cancel"),
    # vendor
    path("vendor/", views.vendor_orders, name="vendor_orders"),
    path("vendor/item/<int:pk>/status/", views.vendor_item_status, name="vendor_item_status"),
    # admin
    path("manage/", views.admin_orders, name="admin_list"),
    path("manage/<int:pk>/", views.admin_order_detail, name="admin_detail"),
    path("manage/<int:pk>/cancel/", views.admin_order_cancel, name="admin_cancel"),
]
