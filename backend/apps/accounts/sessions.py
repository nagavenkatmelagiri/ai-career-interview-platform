"""Logins that a person ended by logging out.

Only the random id of a login is kept, in Redis and only until the login would have expired anyway.
A database table would need cleaning up, and the ready-made one stores whole tokens.
"""
from django.core.cache import cache
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import aware_utcnow

_KEY = "ended_login_{}"


def end_login(refresh_token: str) -> None:
    """Make sure that this refresh token can never be used again."""
    try:
        token = RefreshToken(refresh_token)
    except TokenError:
        return  # Expired or not ours, so it is useless already.
    seconds_left = token["exp"] - int(aware_utcnow().timestamp())
    cache.set(_KEY.format(token["jti"]), True, max(1, seconds_left + 1))


def has_ended(token: RefreshToken) -> bool:
    return cache.get(_KEY.format(token["jti"])) is not None
