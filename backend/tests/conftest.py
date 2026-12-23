import pytest


@pytest.fixture(autouse=True)
def local_cache(settings):
    """Keep rate-limit counters out of Redis, and fresh for every test."""
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    from django.core.cache import cache

    cache.clear()
