from django.contrib import admin
from django.urls import path

from trading.api.api import api
from trading.views import dashboard_index, healthz

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", api.urls),
    path("healthz", healthz, name="healthz"),
    path("", dashboard_index, name="dashboard"),
]
