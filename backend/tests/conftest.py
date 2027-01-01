import pytest


@pytest.fixture(autouse=True)
def local_cache(settings):
    """Keep rate-limit counters out of Redis, and fresh for every test. Errors in tests alert nobody."""
    settings.ALERT_EMAIL = ""
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    from django.core.cache import cache

    cache.clear()


@pytest.fixture(autouse=True)
def queued_emails(monkeypatch):
    """Tasks that would send an email, as (name, user id). Nothing reaches a real queue."""
    from apps.accounts.tasks import send_confirm_link_task, send_reset_link_task

    queued = []
    for name, task in (("confirm", send_confirm_link_task), ("reset", send_reset_link_task)):
        monkeypatch.setattr(task, "delay", lambda user_id, name=name: queued.append((name, user_id)))
    return queued
