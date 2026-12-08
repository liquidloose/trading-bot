from pathlib import Path

from django.conf import settings
from django.http import FileResponse, HttpResponse, JsonResponse
from django.views.decorators.http import require_GET


@require_GET
def healthz(_request):
    return JsonResponse({"status": "ok", "phase": "1A"})


def _favicon_path() -> Path | None:
    candidates = [
        Path(settings.BASE_DIR) / "static" / "favicon.svg",
        Path(settings.BASE_DIR) / "static" / "dashboard" / "favicon.svg",
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


@require_GET
def favicon(_request):
    path = _favicon_path()
    if path is None:
        return HttpResponse(status=204)
    return FileResponse(path.open("rb"), content_type="image/svg+xml")


@require_GET
def dashboard_index(_request):
    """Serve the built React SPA when present; otherwise a short placeholder."""
    index = Path(settings.BASE_DIR) / "static" / "dashboard" / "index.html"
    if index.exists():
        html = index.read_text(encoding="utf-8")
        if 'rel="icon"' not in html:
            html = html.replace(
                "<head>",
                '<head>\n    <link rel="icon" href="/favicon.svg" type="image/svg+xml" />',
                1,
            )
        return HttpResponse(html, content_type="text/html")
    return HttpResponse(
        "<!doctype html><html><head>"
        '<link rel="icon" href="/favicon.svg" type="image/svg+xml" />'
        "</head><body><h1>Trading bot</h1>"
        "<p>Dashboard build not found. Run the frontend build or use Docker.</p>"
        "<p><a href='/admin/'>Admin</a> · <a href='/api/docs'>API docs</a></p>"
        "</body></html>",
        content_type="text/html",
    )
