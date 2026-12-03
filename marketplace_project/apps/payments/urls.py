from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("esewa/start/<int:order_id>/", views.esewa_start, name="esewa_start"),
    path("esewa/success/", views.esewa_success, name="esewa_success"),
    path("esewa/failure/", views.esewa_failure, name="esewa_failure"),
]
