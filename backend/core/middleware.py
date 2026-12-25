from django.conf import settings
from django.http import JsonResponse

# The API returns only data, so a browser never needs to load anything for it.
_API_POLICY = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
_DOCS = "/api/docs/"


class ApiProtectionMiddleware:
    """Refuse oversized requests before they are read, and mark API answers as private."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        length = request.META.get("CONTENT_LENGTH") or "0"
        if not length.isdecimal() or int(length) > settings.MAX_REQUEST_BYTES:
            response = JsonResponse({"detail": "The request is too large.", "code": "request_too_large"}, status=413)
        else:
            response = self.get_response(request)
        if request.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
            if request.path != _DOCS:  # Swagger UI loads scripts from the internet. It is off in production.
                response.headers.setdefault("Content-Security-Policy", _API_POLICY)
        return response
