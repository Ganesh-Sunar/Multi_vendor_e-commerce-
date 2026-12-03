from django.urls import path

from . import views

app_name = "dashboards"

urlpatterns = [
    path("", views.home, name="home"),
    path("admin/", views.admin_dashboard, name="admin"),
    path("vendor/", views.vendor_dashboard, name="vendor"),
    path("customer/", views.customer_dashboard, name="customer"),
]
