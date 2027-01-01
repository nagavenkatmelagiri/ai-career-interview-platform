"""Looks at the whole site every few minutes and emails the owner when a part stops working, or works again.

A part that has stopped cannot report that itself. Production runs this in its own container: python -m core.watch
It cannot notice that the whole server is down. That needs a service somewhere else.
"""
import logging
import os
import re
import shutil
import time
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")  # As in manage.py.

logger = logging.getLogger(__name__)

EVERY_SECONDS = 5 * 60
ROUNDS = 2  # A part must fail this many times in a row, so that a restart is not reported.
PAUSE_SECONDS = 60 * 60  # Before the same part is reported again after it worked in between.
REMIND_SECONDS = 24 * 60 * 60
BACKUPS = Path("/backups")
MAX_BACKUP_AGE = timedelta(hours=26)
MIN_FREE_DISK = 0.1

_BACKUP_NAME = re.compile(r"20\d\d-\d\d-\d\d-\d{6}")


class Problem(Exception):
    """Something that the owner should know, in words without personal data."""


def check_website():
    from django.conf import settings

    request = urllib.request.Request(
        os.environ.get("WATCH_URL", "http://web:8080/api/health/"), headers={"Host": settings.ALLOWED_HOSTS[0]})
    try:
        # Without a proxy, like every other connection inside the site.
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=10).close()
    except OSError as error:
        raise Problem("The website, the server or the database does not answer.") from error


def check_workers():
    from django.conf import settings

    from config.celery import app

    try:
        answers = app.control.inspect(timeout=10).active_queues() or {}
    except Exception as error:
        raise Problem("Redis does not answer, so no background work can start.") from error
    queues = {queue["name"] for answer in answers.values() for queue in answer}
    if settings.CELERY_TASK_DEFAULT_QUEUE not in queues:
        raise Problem("The worker does not answer. Resumes and jobs are not read, and emails are not sent.")
    if settings.INTERVIEW_QUEUE not in queues:
        raise Problem("The interview worker does not answer. Interviews get no questions and no feedback.")


def check_ai_model():
    import httpx
    from django.conf import settings

    try:
        answer = httpx.get(f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/tags", timeout=10, trust_env=False)
        models = {model["name"] for model in answer.raise_for_status().json()["models"]}
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        raise Problem("Ollama does not answer, so interviews do not work.") from error
    if not {settings.OLLAMA_MODEL, f"{settings.OLLAMA_MODEL}:latest"} & models:
        raise Problem(f"Ollama does not have the model {settings.OLLAMA_MODEL}, so interviews do not work.")


def check_backups():
    # Only complete backups have a name without an ending. See docker/backup.sh.
    names = [path.name for path in BACKUPS.iterdir() if _BACKUP_NAME.fullmatch(path.name)]
    if not names:
        raise Problem("There is no backup yet. The log of nightly-backup says why.")
    newest = datetime.strptime(max(names), "%Y-%m-%d-%H%M%S").replace(tzinfo=UTC)
    if datetime.now(UTC) - newest > MAX_BACKUP_AGE:
        raise Problem(f"The newest backup is from {newest:%Y-%m-%d %H:%M} UTC. The log of nightly-backup says why.")


def check_disk():
    disk = shutil.disk_usage(BACKUPS)
    if disk.free < disk.total * MIN_FREE_DISK:
        raise Problem(f"The disk is almost full: {disk.free / 1e9:.1f} GB of {disk.total / 1e9:.0f} GB are free.")


CHECKS = {
    "Website": check_website, "Workers": check_workers, "AI model": check_ai_model,
    "Backups": check_backups, "Disk": check_disk,
}


def look() -> dict[str, str]:
    """The parts that do not work now, with the reason."""
    found = {}
    for part, check in CHECKS.items():
        try:
            check()
        except Problem as problem:
            found[part] = str(problem)
        except Exception as error:  # One broken check must not hide the others.
            found[part] = f"This could not be checked ({type(error).__name__})."
    return found


class Watcher:
    """Decides what is worth an email."""

    def __init__(self):
        self._failed = {}  # How many times in a row each part failed.
        self._worked = {}  # How many times in a row a reported part worked.
        self._open = {}  # When each part that is still broken was last reported.
        self._last = {}  # When each part was last reported, also if it works again.

    def report(self, found: dict[str, str], now: float, send) -> None:
        for part in CHECKS:
            self._failed[part] = self._failed.get(part, 0) + 1 if part in found else 0
            self._worked[part] = 0 if part in found else self._worked.get(part, 0) + 1
        broken = [
            part for part in found if self._failed[part] >= ROUNDS
            and now - self._last.get(part, -PAUSE_SECONDS) >= (REMIND_SECONDS if part in self._open else PAUSE_SECONDS)]
        solved = [part for part in self._open if self._worked[part] >= ROUNDS]
        if not broken and not solved:
            return
        lines = [f"{part}: {found[part]}" for part in broken] + [f"{part}: works again." for part in solved]
        subject = f"problem with {', '.join(broken)}" if broken else f"{', '.join(solved)} works again"
        logger.warning("%s", " ".join(lines))
        # If the email could not be sent, the next round tries again.
        if send(subject, "\n".join(lines)):
            for part in broken:
                self._open[part] = self._last[part] = now
            for part in solved:
                del self._open[part]


def main() -> None:
    django.setup()
    from django.conf import settings

    from core.alerts import send_alert

    def send(subject, text):
        return send_alert(subject, text) if settings.ALERT_EMAIL else True

    logger.warning("Checking the site every %d minutes. %s", EVERY_SECONDS // 60, (
        "Problems are sent by email." if settings.ALERT_EMAIL else
        "ALERT_EMAIL is empty, so problems appear only in this log."))
    watcher = Watcher()
    while True:
        time.sleep(EVERY_SECONDS)
        watcher.report(look(), time.monotonic(), send)


if __name__ == "__main__":
    main()
