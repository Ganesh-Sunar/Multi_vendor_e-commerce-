from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    path("vendors/", include("apps.vendors.urls")),
    path("cart/", include("apps.cart.urls")),
    path("orders/", include("apps.orders.urls")),
    path("payments/", include("apps.payments.urls")),
    path("dashboard/", include("apps.dashboards.urls")),
    path("", include("apps.catalog.urls")),
]

# Uploaded media (logos, product images, profile photos).
# Dev: Django serves it. Production: served by Django too, so images work on Render;
# attach a Render persistent disk (MEDIA_ROOT) or use object storage so uploads survive
# redeploys - see README "Media files in production".
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    urlpatterns += [re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT})]
