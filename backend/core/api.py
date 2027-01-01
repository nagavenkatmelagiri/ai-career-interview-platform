"""Shared behaviour of the REST API: errors, paging and rate limits."""
import hashlib
import logging
from datetime import timedelta

from django.core.exceptions import RequestDataTooBig
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.exceptions import APIException
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


class ApiError(APIException):
    """An expected problem with a stable `code` and a message that is safe to show."""

    def __init__(self, code: str, message: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        self.status_code = status_code
        super().__init__(message, code)


class ErrorSerializer(serializers.Serializer):
    detail = serializers.CharField()
    code = serializers.CharField()


def exception_handler(exc, context):
    if isinstance(exc, RequestDataTooBig):
        exc = ApiError("request_too_large", "The request is too large.", status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
    response = drf_exception_handler(exc, context)
    if response is None:
        # The details go to the log, never to the client, even when DEBUG is on.
        logger.error("Unhandled API error", exc_info=exc)
        return Response(
            {"detail": "Something went wrong. Please try again later.", "code": "internal_error"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    if isinstance(response.data, dict) and "detail" in response.data and "code" not in response.data:
        codes = exc.get_codes() if isinstance(exc, APIException) else "not_found"
        response.data["code"] = codes if isinstance(codes, str) else "error"
    return response


class Pagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


# A comment, because a docstring here would appear in the public API docs.
# Applies `throttle_scope` to POST only, so polling and reading meet just the general limit.
class ThrottledPostMixin:
    def get_throttles(self):
        throttles = super().get_throttles()
        return [*throttles, ScopedRateThrottle()] if self.request.method == "POST" else throttles


class FailedLoginThrottle(SimpleRateThrottle):
    """Limits wrong passwords for one account, from whatever address they come.

    Only failures count, so normal logins never use it up. Call `record()` after a failure.
    """

    scope = "login_failures"

    def get_cache_key(self, request, view):
        email = request.data.get("email") if isinstance(request.data, dict) else None
        if not isinstance(email, str):
            return None
        return self._key_for(email)

    def _key_for(self, email: str) -> str:
        # Hashed, so that Redis does not hold a list of email addresses.
        ident = hashlib.sha256(email.strip().lower().encode("utf-8", "replace")).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": ident}

    def forget(self, email: str) -> None:
        """Start counting afresh, because the owner has proved who they are."""
        self.cache.delete(self._key_for(email))

    def throttle_success(self):
        return True

    def record(self, request, view):
        self.allow_request(request, view)
        if self.key:
            self.history.insert(0, self.now)
            self.cache.set(self.key, self.history, self.duration)


# Longer than any task may take, plus time in the queue. After this the worker must have stopped.
STALLED_AFTER = timedelta(minutes=15)


def stalled_error(changed_at, message="Processing stopped. Delete this item and add it again.") -> dict | None:
    """The error to show for background work that never finished."""
    if timezone.now() - changed_at < STALLED_AFTER:
        return None
    return {"code": "stalled", "message": message}
