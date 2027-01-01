"""Apart from api.py, because the framework loads this before its own views exist."""
import logging

from redis.exceptions import RedisError
from rest_framework.throttling import UserRateThrottle

logger = logging.getLogger(__name__)


class GeneralThrottle(UserRateThrottle):
    """One limit for all requests of a user, or of an address before login."""

    scope = "general"

    def allow_request(self, request, view):
        try:
            return super().allow_request(request, view)
        except RedisError:
            # Reading saved reports should work without Redis. The limits on expensive work still need it.
            logger.warning("The general rate limit is off, because Redis cannot be reached")
            return True
