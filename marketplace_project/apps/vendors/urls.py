from django.urls import path

from . import views

app_name = "vendors"

urlpatterns = [
    path("profile/", views.vendor_profile, name="profile"),
    path("manage/", views.admin_vendor_list, name="admin_list"),
    path("manage/<int:pk>/<str:status>/", views.admin_vendor_set_status, name="admin_set_status"),
    path("shop/<slug:slug>/", views.shop_detail, name="shop_detail"),
]
