from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path


def healthz(request):
    """Endpoint di health-check per orchestratori/reverse proxy (Docker, load balancer web)."""
    return HttpResponse("ok")


urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),
    path("healthz", healthz, name="healthz"),
    path("crm/", include("crm.urls")),
    path("preventivi/", include("preventivi.urls")),
    path("", include("core.urls")),
]
