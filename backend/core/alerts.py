"""Emails about errors to the owner of the site (ALERT_EMAIL).

They say what broke and where in the code, but leave out the error's own words, because these can contain a
person's data. The log on the server has them.
"""
import hashlib
import logging
import threading
import time
import traceback
from datetime import UTC, datetime
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail

logger = logging.getLogger(__name__)

PAUSE_SECONDS = 60 * 60  # Between two emails about the same error.
MAX_PER_HOUR = 10  # For all errors together, so that alerts do not use up the mail service's daily limit.
_WAIT_SECONDS = 5  # How long a request or task may wait for the mail server.


def send_alert(subject: str, text: str) -> bool:
    """Say whether the mail server took it. Never raises, because alerts must not cause errors themselves."""
    try:
        return bool(send_mail(f"CareerAI: {subject}", text, settings.DEFAULT_FROM_EMAIL, [settings.ALERT_EMAIL]))
    except Exception as error:
        logger.warning("An alert could not be sent: %s", type(error).__name__)
        return False


class AlertHandler(logging.Handler):
    """Emails every logged error, but the same one only once an hour."""

    def __init__(self):
        super().__init__(logging.ERROR)
        self._sent = {}  # Used as well as the shared cache, which may be what is broken.

    def emit(self, record):
        if not settings.ALERT_EMAIL or not _matters(record):
            return
        try:
            where, text = _describe(record)
            if self._is_new(hashlib.sha256(where.encode()).hexdigest()):
                thread = threading.Thread(target=send_alert, args=("something went wrong", text), daemon=True)
                thread.start()
                thread.join(_WAIT_SECONDS)
        except Exception as error:
            # Not handleError(), which would print the record with everything in it.
            logger.warning("An alert could not be made: %s", type(error).__name__)

    def _is_new(self, key: str) -> bool:
        now = time.monotonic()
        self._sent = {old: sent for old, sent in self._sent.items() if now - sent < PAUSE_SECONDS}
        if key in self._sent or len(self._sent) >= MAX_PER_HOUR:
            return False
        self._sent[key] = now
        try:
            if not cache.add(f"alert_{key}", 1, PAUSE_SECONDS):
                return False
            hour = f"alerts_{int(time.time() // 3600)}"
            cache.add(hour, 0, 2 * 3600)
            return cache.incr(hour) <= MAX_PER_HOUR
        except Exception:
            return True  # Each process then counts for itself.


def _matters(record) -> bool:
    # Strangers cause these by asking for odd addresses, as often as they like.
    if record.name.startswith("django.security"):
        return False
    # Django repeats a failed request here without the reason, after it was logged with one.
    return record.name != "django.request" or bool(record.exc_info)


def _describe(record) -> tuple[str, str]:
    """What makes this error different from others, and the email about it."""
    error = record.exc_info[1] if record.exc_info else None
    frames = traceback.extract_tb(error.__traceback__) if error else []
    lines = [f"{_short(frame.filename)}:{frame.lineno} in {frame.name}" for frame in frames]
    own = [line for line in lines if not line.startswith("...")]
    place = (own or lines or [f"{_short(record.pathname)}:{record.lineno}"])[-1]
    kind = type(error).__name__ if error else record.levelname
    # The unfilled message. Without values to fill in, it may already contain them, unless it is our own.
    message = record.msg if record.args or record.name.startswith(("apps.", "core.", "ai.")) else ""
    text = "\n".join([
        f"What: {kind}",
        f"Message: {message or '(see the log)'}",
        f"Where: {place}",
        f"Time: {datetime.fromtimestamp(record.created, UTC):%Y-%m-%d %H:%M:%S} UTC",
        "",
        *(["Steps that led to it, the last one at the end:", *lines, ""] if lines else []),
        "The log on the server has the details. They are left out here because they can contain personal data.",
        "The same error is not sent again for an hour.",
    ])
    return f"{kind} {place}", text


def _short(filename: str) -> str:
    """Paths of our own code from backend/ on, and "..." before the last part of all others."""
    path = Path(filename)
    if path.is_relative_to(settings.BASE_DIR) and "site-packages" not in path.parts:
        return path.relative_to(settings.BASE_DIR).as_posix()
    return ".../" + "/".join(path.parts[-2:])
