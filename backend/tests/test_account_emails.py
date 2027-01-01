"""Choosing a new password and confirming an address, both with a link sent by email."""
import importlib
import re
from datetime import datetime, timedelta
from smtplib import SMTPServerDisconnected

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import mail, signing
from django.core.cache import cache
from django.utils import timezone
from kombu.exceptions import OperationalError
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts import tasks
from apps.accounts.emails import CONFIRM_LIFETIME, confirm_token, reset_token
from apps.accounts.serializers import new_tokens

pytestmark = pytest.mark.django_db
User = get_user_model()
URL = "/api/v1/auth/"
EMAIL, PASSWORD, NEW = "priya@example.com", "Correct-horse-42", "Another-horse-43"


@pytest.fixture
def user():
    return User.objects.create_user(username=EMAIL, email=EMAIL, password=PASSWORD, first_name="Priya")


def post(path, user=None, **body):
    client = APIClient()
    if user:
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(user)}")
    return client.post(URL + path, body, format="json")


def log_in(password):
    return post("token", email=EMAIL, password=password).status_code


def link_in(message):
    """The page and the token of the only link in an email."""
    [(page, token)] = re.findall(r"^http://localhost:5173/([a-z-]+)#(\S+)$", message.body, re.MULTILINE)
    return page, token


def later(monkeypatch, **delay):
    """Move the clocks that the links look at."""
    moved = datetime.now() + timedelta(**delay)
    monkeypatch.setattr("django.contrib.auth.tokens.PasswordResetTokenGenerator._now", lambda self: moved)
    monkeypatch.setattr("django.core.signing.time.time", moved.timestamp)


# --- A forgotten password -----------------------------------------------------


def test_from_a_forgotten_password_to_a_new_one(user, queued_emails):
    before = new_tokens(user)
    assert post("password/forgot", email=" PRIYA@example.com ").status_code == 204
    assert queued_emails == [("reset", str(user.pk))]
    tasks.send_reset_link_task.apply(args=[str(user.pk)])

    [message] = mail.outbox
    assert message.to == [EMAIL] and "one hour" in message.body
    page, token = link_in(message)
    assert page == "reset-password"
    assert post("password/reset", token=token, new_password=NEW).status_code == 204
    assert (log_in(PASSWORD), log_in(NEW)) == (401, 200)
    assert post("token/refresh", refresh=before["refresh"]).status_code == 401  # Other logins have ended.
    user.refresh_from_db()
    assert user.email_confirmed  # The link came to this address.


def test_a_reset_link_works_once(user):
    token = reset_token(user)
    assert post("password/reset", token=token, new_password=NEW).status_code == 204
    again = post("password/reset", token=token, new_password="Third-horse-44")
    assert (again.status_code, again.json()["code"]) == (400, "invalid_link")
    assert log_in(NEW) == 200


def test_a_password_change_ends_an_unused_reset_link(user):
    token = reset_token(user)
    post("password", user, current_password=PASSWORD, new_password=NEW)
    assert post("password/reset", token=token, new_password="Third-horse-44").json()["code"] == "invalid_link"


@pytest.mark.parametrize("minutes, status", [(59, 204), (61, 400)])
def test_a_reset_link_works_for_an_hour(user, monkeypatch, minutes, status):
    token = reset_token(user)
    later(monkeypatch, minutes=minutes)
    assert post("password/reset", token=token, new_password=NEW).status_code == status


def test_wrong_reset_links_change_nothing(user):
    other = User.objects.create_user(username="ben@example.com", email="ben@example.com", password=PASSWORD)
    token = reset_token(user)
    proof = token.partition(".")[2]
    for wrong in (token[:-1] + ("a" if token[-1] != "a" else "b"), f"{other.pk.hex}.{proof}", proof, "x.y", ".", "x" * 200,
                  "0" * 32 + "." + proof, confirm_token(user)[:200], f"{user.pk.hex}."):
        response = post("password/reset", token=wrong, new_password=NEW)
        assert (response.status_code, response.json()["code"]) == (400, "invalid_link"), wrong
    assert post("password/reset", token="x" * 201, new_password=NEW).status_code == 400
    assert log_in(PASSWORD) == 200


def test_a_weak_password_does_not_use_up_the_link(user):
    token = reset_token(user)
    for weak in ("short", "password123", EMAIL):
        assert "new_password" in post("password/reset", token=token, new_password=weak).json()
    assert post("password/reset", token=token, new_password=NEW).status_code == 204


def test_nobody_learns_which_addresses_have_an_account(user, queued_emails):
    disabled = User.objects.create_user(username="old@example.com", email="old@example.com", is_active=False)
    answers = [post("password/forgot", email=email) for email in (EMAIL, "nobody@example.com", disabled.email)]
    assert {(answer.status_code, answer.content) for answer in answers} == {(204, b"")}
    # A task is queued every time, so that the answers take equally long too.
    assert queued_emails == [("reset", str(user.pk)), ("reset", None), ("reset", None)]
    for user_id in (None, str(disabled.pk)):
        tasks.send_reset_link_task.apply(args=[user_id])
    assert mail.outbox == []


def test_a_disabled_account_cannot_use_its_link(user):
    token, confirm = reset_token(user), confirm_token(user)
    User.objects.update(is_active=False)
    assert post("password/reset", token=token, new_password=NEW).status_code == 400
    assert post("email/confirm", token=confirm).status_code == 400


def test_one_account_gets_one_reset_email_in_five_minutes(user):
    for _ in range(3):
        tasks.send_reset_link_task.apply(args=[str(user.pk)])
    assert len(mail.outbox) == 1
    cache.clear()  # What five minutes do.
    tasks.send_reset_link_task.apply(args=[str(user.pk)])
    assert len(mail.outbox) == 2


def test_a_new_password_works_at_once_after_many_wrong_ones(user, monkeypatch):
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", dict.fromkeys(ScopedRateThrottle.THROTTLE_RATES))
    for _ in range(20):
        log_in("wrong")
    assert log_in(PASSWORD) == 429
    post("password/reset", token=reset_token(user), new_password=NEW)
    assert log_in(NEW) == 200


# --- Confirming an address ----------------------------------------------------


def test_from_registration_to_a_confirmed_address(queued_emails):
    post("register", email=EMAIL, password=PASSWORD, first_name="Visit evil.example")
    user = User.objects.get()
    assert queued_emails == [("confirm", str(user.pk))]
    tasks.send_confirm_link_task.apply(args=[str(user.pk)])
    [message] = mail.outbox
    assert message.to == [EMAIL] and "evil" not in message.body  # Nobody can send their own text through us.
    page, token = link_in(message)
    assert page == "confirm-email" and not user.email_confirmed

    for _ in range(2):  # A second click does no harm.
        assert post("email/confirm", token=token).status_code == 204
    user.refresh_from_db()
    first = user.email_verified_at
    assert timezone.now() - first < timedelta(minutes=1)
    post("email/confirm", token=token)
    user.refresh_from_db()
    assert user.email_verified_at == first


def test_the_profile_says_whether_the_address_is_confirmed(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(user)}")
    changed = client.patch(URL + "me", {"email_confirmed": True, "email_verified_at": "2026-01-01T00:00:00Z"}, format="json")
    assert changed.json()["email_confirmed"] is False
    User.objects.update(email_verified_at=timezone.now())
    assert client.get(URL + "me").json()["email_confirmed"] is True


def test_wrong_confirmation_links_confirm_nothing(user, monkeypatch):
    good = confirm_token(user)
    moved = signing.dumps([user.pk.hex, "another@example.com"], salt="accounts.confirm-email")
    for wrong in (good[:-1], moved, signing.dumps([user.pk.hex, EMAIL]), reset_token(user), "x", "a:b:c"):
        response = post("email/confirm", token=wrong)
        assert (response.status_code, response.json()["code"]) == (400, "invalid_link"), wrong
    later(monkeypatch, seconds=CONFIRM_LIFETIME.total_seconds() + 60)
    assert post("email/confirm", token=good).status_code == 400
    user.refresh_from_db()
    assert not user.email_confirmed


def test_asking_for_the_confirmation_again(user, queued_emails):
    assert post("email/resend").status_code == 401
    assert post("email/resend", user).status_code == 204
    assert queued_emails == [("confirm", str(user.pk))]
    User.objects.update(email_verified_at=timezone.now())
    assert post("email/resend", user).status_code == 204
    assert len(queued_emails) == 1
    tasks.send_confirm_link_task.apply(args=[str(user.pk)])  # Confirmed while the task was waiting.
    assert mail.outbox == []


def test_accounts_from_before_count_as_confirmed(user):
    confirmed = User.objects.create_user(username="ben", email_verified_at=timezone.now() - timedelta(days=9))
    migration = importlib.import_module("apps.accounts.migrations.0003_user_email_verified_at")
    migration.confirm_existing_accounts(apps, None)
    user.refresh_from_db()
    assert user.email_confirmed
    before, _ = confirmed.email_verified_at, confirmed.refresh_from_db()
    assert confirmed.email_verified_at == before


# --- When something is wrong --------------------------------------------------


def test_registration_works_without_a_queue_but_asking_for_an_email_says_so(user, monkeypatch):
    def fail(user_id):
        raise OperationalError("no broker")

    for task in (tasks.send_confirm_link_task, tasks.send_reset_link_task):
        monkeypatch.setattr(task, "delay", fail)
    assert post("register", email="new@example.com", password=PASSWORD).status_code == 201
    for response in (post("email/resend", user), post("password/forgot", email=EMAIL),
                     post("password/forgot", email="nobody@example.com")):
        assert (response.status_code, response.json()["code"]) == (503, "email_unavailable")


@pytest.mark.parametrize("name", ["send_reset_link_task", "send_confirm_link_task"])
def test_a_mail_server_that_fails_for_a_moment_is_tried_again(user, monkeypatch, name):
    attempts = []

    def send(*args):
        attempts.append(args)
        if len(attempts) < 3:
            raise SMTPServerDisconnected("try later")

    monkeypatch.setattr("apps.accounts.emails.send_mail", send)
    assert getattr(tasks, name).apply(args=[str(user.pk)]).successful()
    assert len(attempts) == 3


@pytest.mark.parametrize("path, scope, body", [
    ("password/forgot", "password_forgot", {"email": EMAIL}),
    ("password/reset", "email_link", {"token": "x", "new_password": NEW}),
    ("email/confirm", "email_link", {"token": "x"}),
    ("email/resend", "email_resend", {}),
])
def test_each_step_is_rate_limited(user, monkeypatch, path, scope, body):
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {scope: "2/hour"})
    codes = [post(path, user if path == "email/resend" else None, **body).status_code for _ in range(3)]
    assert codes[2] == 429 and 429 not in codes[:2]


def test_renewing_does_not_use_up_the_logins(user, monkeypatch):
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {"login": "1/min", "token_refresh": "3/min"})
    refresh = new_tokens(user)["refresh"]
    assert [post("token/refresh", refresh=refresh).status_code for _ in range(4)] == [200, 200, 200, 429]
    assert [log_in(PASSWORD) for _ in range(2)] == [200, 429]
