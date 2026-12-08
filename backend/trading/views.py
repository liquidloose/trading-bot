from pathlib import Path

from django.conf import settings
from django.http import FileResponse, HttpResponse, JsonResponse
from django.views.decorators.http import require_GET


@require_GET
def healthz(_request):
    return JsonResponse({"status": "ok", "phase": "1A"})


@require_GET
def dashboard_index(_request):
    """Serve the built React SPA when present; otherwise a short placeholder."""
    index = Path(settings.BASE_DIR) / "static" / "dashboard" / "index.html"
    if index.exists():
        return FileResponse(index.open("rb"), content_type="text/html")
    return HttpResponse(
        "<!doctype html><html><body><h1>Trading bot</h1>"
        "<p>Dashboard build not found. Run the frontend build or use Docker.</p>"
        "<p><a href='/admin/'>Admin</a> · <a href='/api/docs'>API docs</a></p>"
        "</body></html>",
        content_type="text/html",
    )
