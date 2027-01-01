"""Emails to the owner about errors and about parts of the site that stop working."""
import logging
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest
from django.core.cache import cache

from core import alerts, watch
from core.alerts import AlertHandler
from core.watch import PAUSE_SECONDS, REMIND_SECONDS, Problem, Watcher

OWNER = "owner@example.com"


@pytest.fixture
def owner(settings):
    settings.ALERT_EMAIL = OWNER


@pytest.fixture
def log(owner):
    """A logger of the app whose errors go to a new alert handler only."""
    logger = logging.Logger("apps.resumes.tasks")
    logger.addHandler(AlertHandler())
    return logger


def fail(text="secret resume text of a@b.com"):
    raise ValueError(text)


def log_failure(logger, message="Analysis failed for resume %s", *args):
    try:
        fail()
    except ValueError:
        logger.exception(message, *(args or ("resume-id-1",)))


def test_an_error_is_sent_without_personal_data(log, mailoutbox):
    log_failure(log)

    [mail] = mailoutbox
    assert mail.to == [OWNER]
    assert "ValueError" in mail.body and "Analysis failed for resume %s" in mail.body
    assert "tests/test_alerts.py" in mail.body and "in fail" in mail.body
    for private in ("secret", "a@b.com", "resume-id-1"):
        assert private not in mail.body + mail.subject


def test_text_of_other_packages_is_left_out(log, mailoutbox):
    log.name = "some.package"
    log.error("Could not read a@b.com")
    assert "a@b.com" not in mailoutbox[0].body and "see the log" in mailoutbox[0].body


def test_the_same_error_is_sent_once_an_hour(log, mailoutbox, monkeypatch):
    log_failure(log)
    log_failure(log, "Another message about it %s", "x")
    assert len(mailoutbox) == 1

    other_process = logging.Logger("apps.other")
    other_process.addHandler(AlertHandler())
    log_failure(other_process)
    assert len(mailoutbox) == 1

    cache.clear()
    later = alerts.time.monotonic() + PAUSE_SECONDS
    monkeypatch.setattr(alerts.time, "monotonic", lambda: later)
    log_failure(log)
    assert len(mailoutbox) == 2


def test_different_errors_have_a_common_limit(owner, mailoutbox):
    for number in range(alerts.MAX_PER_HOUR + 5):
        logger = logging.Logger(f"apps.{number}")  # A new handler each time, as in many processes.
        logger.addHandler(AlertHandler())
        logger.handle(logger.makeRecord(logger.name, logging.ERROR, __file__, number, "Broken", (), None))
    assert len(mailoutbox) == alerts.MAX_PER_HOUR


def test_it_works_without_the_shared_cache(log, mailoutbox, monkeypatch):
    def down(*args):
        raise ConnectionError

    monkeypatch.setattr(alerts, "cache", SimpleNamespace(add=down))
    log_failure(log)
    log_failure(log)
    assert len(mailoutbox) == 1


def test_warnings_strangers_and_repeats_are_not_sent(log, mailoutbox):
    log.warning("Only a warning")
    log.name = "django.security.DisallowedHost"
    log.error("Invalid HTTP_HOST header: %s", "evil.example")
    log.name = "django.request"
    log.error("%s: %s", "Internal Server Error", "/api/v1/resumes/")
    assert mailoutbox == []


def test_no_address_means_no_email(log, mailoutbox, settings):
    settings.ALERT_EMAIL = ""
    log_failure(log)
    assert mailoutbox == []


def test_a_broken_mail_server_does_not_break_the_app(log, monkeypatch, caplog):
    def refuse(*args, **kwargs):
        raise OSError("user:password refused")

    monkeypatch.setattr(alerts, "send_mail", refuse)
    log_failure(log)
    assert "could not be sent: OSError" in caplog.text and "password" not in caplog.text


def test_errors_of_requests_and_tasks_reach_the_handler(api_client_error, mailoutbox):
    assert api_client_error.status_code == 500
    [mail] = mailoutbox  # One, although Django logs the failed request as well.
    assert "RuntimeError" in mail.body and "secret" not in mail.body


@pytest.fixture
def api_client_error(owner, monkeypatch, client):
    def broken(self, request):
        raise RuntimeError("secret")

    monkeypatch.setattr("core.views.HealthView.get", broken)
    monkeypatch.setattr(_installed_handler(), "_sent", {})
    return client.get("/api/health/")


def _installed_handler() -> AlertHandler:
    """The one from LOGGING, which both the root logger and Django's use."""
    [handler] = [item for item in logging.getLogger().handlers if isinstance(item, AlertHandler)]
    assert handler in logging.getLogger("django").handlers
    return handler


# The watcher

BROKEN = {"Website": "It does not answer."}


@pytest.fixture
def sent():
    return []


@pytest.fixture
def step(sent):
    """Report what was found at a time in seconds."""
    watcher = Watcher()

    def run(found, now, delivered=True):
        def send(subject, text):
            sent.append((subject, text))
            return delivered

        watcher.report(found, now, send)

    return run


def test_a_short_interruption_is_not_reported(step, sent):
    step(BROKEN, 0)
    step({}, 300)
    step(BROKEN, 600)
    assert sent == []


def test_a_problem_is_reported_once_then_daily_then_as_solved(step, sent):
    for now in range(0, 3000, 300):
        step(BROKEN, now)
    assert sent == [("problem with Website", "Website: It does not answer.")]

    step(BROKEN, 300 + REMIND_SECONDS)
    assert len(sent) == 2

    step({}, 600 + REMIND_SECONDS)
    assert len(sent) == 2
    step({}, 900 + REMIND_SECONDS)
    step({}, 1200 + REMIND_SECONDS)
    assert sent[2:] == [("Website works again", "Website: works again.")]


def test_a_part_that_comes_and_goes_is_reported_once_an_hour(step, sent):
    now = 0
    while now < PAUSE_SECONDS:
        for found in (BROKEN, BROKEN, {}, {}):
            step(found, now)
            now += 300
    assert [subject for subject, _ in sent if "problem" in subject] == ["problem with Website"]


def test_another_problem_is_reported_at_once(step, sent):
    both = {**BROKEN, "Disk": "It is full."}
    for now, found in enumerate((BROKEN, BROKEN, both, both)):
        step(found, now)
    assert [subject for subject, _ in sent] == ["problem with Website", "problem with Disk"]


def test_an_email_that_failed_is_tried_again(step, sent):
    step(BROKEN, 0)
    step(BROKEN, 300, delivered=False)
    step(BROKEN, 600)
    step(BROKEN, 900)
    assert len(sent) == 2


def test_one_failing_check_does_not_hide_the_others(monkeypatch):
    def crash():
        raise RuntimeError("secret")

    def full():
        raise Problem("It is full.")

    monkeypatch.setattr(watch, "CHECKS", {"Website": crash, "Workers": lambda: None, "Disk": full})
    assert watch.look() == {"Website": "This could not be checked (RuntimeError).", "Disk": "It is full."}


@pytest.fixture
def backups(tmp_path, monkeypatch):
    monkeypatch.setattr(watch, "BACKUPS", tmp_path)

    def add(age, ending=""):
        (tmp_path / f"{datetime.now(UTC) - age:%Y-%m-%d-%H%M%S}{ending}").mkdir()

    return add


def test_backups_must_be_complete_and_recent(backups):
    backups(timedelta(hours=1), ".partial")
    with pytest.raises(Problem, match="no backup yet"):
        watch.check_backups()
    backups(timedelta(hours=27))
    with pytest.raises(Problem, match="newest backup is from"):
        watch.check_backups()
    backups(timedelta(hours=25))
    watch.check_backups()


def test_the_disk_must_have_room(backups, monkeypatch):
    for free, problem in ((11, False), (9, True)):
        monkeypatch.setattr(
            watch.shutil, "disk_usage", lambda path, free=free: SimpleNamespace(total=100e9, free=free * 1e9))
        if problem:
            with pytest.raises(Problem, match="9.0 GB of 100 GB"):
                watch.check_disk()
        else:
            watch.check_disk()


@pytest.mark.parametrize("queues, problem", [
    (["celery", "celery-interviews"], None),
    (["celery"], "interview worker"),
    (["celery-interviews"], "The worker does not"),
    (None, "The worker does not"),
])
def test_both_workers_must_answer(monkeypatch, settings, queues, problem):
    settings.CELERY_TASK_DEFAULT_QUEUE, settings.INTERVIEW_QUEUE = "celery", "celery-interviews"
    answer = queues and {f"worker {name}": [{"name": name}] for name in queues}
    monkeypatch.setattr(
        "config.celery.app.control.inspect", lambda **kwargs: SimpleNamespace(active_queues=lambda: answer))
    if problem:
        with pytest.raises(Problem, match=problem):
            watch.check_workers()
    else:
        watch.check_workers()


def test_the_ai_model_must_be_installed(monkeypatch, settings):
    settings.OLLAMA_MODEL = "qwen3:8b"

    def answer(models):
        request = httpx.Request("GET", "http://ollama/api/tags")
        monkeypatch.setattr(httpx, "get", lambda *args, **kwargs: httpx.Response(
            200, json={"models": [{"name": name} for name in models]}, request=request))

    answer(["qwen3:8b"])
    watch.check_ai_model()
    answer(["other:1b"])
    with pytest.raises(Problem, match="does not have the model qwen3:8b"):
        watch.check_ai_model()

    def refuse(*args, **kwargs):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "get", refuse)
    with pytest.raises(Problem, match="Ollama does not answer"):
        watch.check_ai_model()


def test_a_website_that_does_not_answer_is_a_problem(monkeypatch):
    monkeypatch.setenv("WATCH_URL", "http://127.0.0.1:9/")
    with pytest.raises(Problem, match="does not answer"):
        watch.check_website()
