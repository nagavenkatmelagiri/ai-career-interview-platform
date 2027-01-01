"""Logging out cancels the login on the server."""
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.accounts import sessions
from apps.accounts.serializers import new_tokens

pytestmark = pytest.mark.django_db
URL = "/api/v1/auth/"


@pytest.fixture
def user():
    return get_user_model().objects.create_user(username="priya@example.com", password="Correct-horse-42")


def post(path, **body):
    return APIClient().post(URL + path, body, format="json")


def test_a_cancelled_login_cannot_be_renewed_but_others_can(user):
    here, elsewhere = new_tokens(user), new_tokens(user)
    assert post("token/refresh", refresh=here["refresh"]).status_code == 200
    assert post("logout", refresh=here["refresh"]).status_code == 204
    for _ in range(2):
        response = post("token/refresh", refresh=here["refresh"])
        assert (response.status_code, response.json()["code"]) == (401, "session_ended")
    assert post("token/refresh", refresh=elsewhere["refresh"]).status_code == 200


def test_logging_out_works_twice_and_with_useless_tokens(user):
    expired = RefreshToken.for_user(user)
    expired.set_exp(lifetime=timedelta(seconds=-1))
    forged = new_tokens(user)["refresh"][:-5] + "AAAAA"
    used = new_tokens(user)["refresh"]
    for token in (str(expired), forged, "nonsense", str(AccessToken.for_user(user)), used, used):
        assert post("logout", refresh=token).status_code == 204


def test_a_forged_token_cancels_nothing(user):
    real = new_tokens(user)["refresh"]
    header, body, signature = real.split(".")
    post("logout", refresh=f"{header}.{body}.{signature[::-1]}")
    assert post("token/refresh", refresh=real).status_code == 200


def test_logout_needs_a_token():
    assert "refresh" in post("logout").json()
    assert post("logout", refresh="x" * 2001).status_code == 400


def test_the_note_lasts_as_long_as_the_login_and_holds_no_token(user, monkeypatch):
    saved = []
    monkeypatch.setattr(sessions, "cache", SimpleNamespace(set=lambda *note: saved.append(note)))
    token = RefreshToken.for_user(user)
    token.set_exp(lifetime=timedelta(hours=2))
    sessions.end_login(str(token))
    [(key, value, seconds)] = saved
    assert key == f"ended_login_{token['jti']}" and value is True
    assert 7190 < seconds <= 7201
