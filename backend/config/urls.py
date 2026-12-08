from django.contrib import admin
from django.urls import path

from trading.api.api import api
from trading.views import dashboard_index, favicon, healthz

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", api.urls),
    path("healthz", healthz, name="healthz"),
    path("favicon.ico", favicon, name="favicon_ico"),
    path("favicon.svg", favicon, name="favicon_svg"),
    path("", dashboard_index, name="dashboard"),
]
