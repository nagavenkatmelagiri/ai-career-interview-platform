"""Shared behaviour of the REST API: errors, paging and rate limits."""
import logging

from rest_framework import serializers, status
from rest_framework.exceptions import APIException
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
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
# Applies `throttle_scope` to POST only, so polling and reading are not limited.
class ThrottledPostMixin:
    def get_throttles(self):
        return [ScopedRateThrottle()] if self.request.method == "POST" else []
