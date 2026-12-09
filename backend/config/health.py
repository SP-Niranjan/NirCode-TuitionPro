from django.conf import settings
from django.db import DatabaseError, connection
from django.http import FileResponse, Http404, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


@never_cache
@require_safe
def live(request):
    request.get_host()
    return JsonResponse({"status": "ok"})


@never_cache
@require_safe
def ready(request):
    request.get_host()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


@never_cache
@require_safe
def spa(request):
    request.get_host()
    try:
        page = (settings.WHITENOISE_ROOT / "index.html").open("rb")
    except FileNotFoundError:
        raise Http404 from None
    return FileResponse(page, content_type="text/html; charset=utf-8")
