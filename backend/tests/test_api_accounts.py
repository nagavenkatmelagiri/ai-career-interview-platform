from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.tokens import AccessToken

pytestmark = pytest.mark.django_db
User = get_user_model()
EMAIL, PASSWORD = "priya@example.com", "Correct-horse-42"


@pytest.fixture
def client():
    return APIClient()


def register(client, **values):
    return client.post("/api/v1/auth/register", {"email": EMAIL, "password": PASSWORD, **values}, format="json")


def login(client, email=EMAIL, password=PASSWORD):
    return client.post("/api/v1/auth/token", {"email": email, "password": password}, format="json")


def test_register_log_in_and_refresh(client):
    response = register(client, email=" Priya@Example.COM ", first_name="Priya")
    assert response.status_code == 201
    user = User.objects.get()
    assert response.json() == {"id": str(user.pk), "email": EMAIL, "first_name": "Priya", "last_name": ""}
    assert user.check_password(PASSWORD)

    tokens = login(client, email="PRIYA@example.com").json()
    assert set(tokens) == {"access", "refresh"}
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    assert client.get("/api/v1/resumes/").status_code == 200

    client.credentials()
    refreshed = client.post("/api/v1/auth/token/refresh", {"refresh": tokens["refresh"]}, format="json")
    assert refreshed.status_code == 200
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {refreshed.json()['access']}")
    assert client.get("/api/v1/resumes/").status_code == 200


def test_registration_cannot_grant_privileges(client):
    response = register(client, is_staff=True, is_superuser=True, role="ADMIN", is_active=False, id="1", username="root")
    assert response.status_code == 201
    user = User.objects.get()
    assert not user.is_staff and not user.is_superuser and user.is_active
    assert (user.role, user.username) == ("CANDIDATE", EMAIL)


@pytest.mark.parametrize("existing", [
    {"username": EMAIL, "email": EMAIL}, {"username": "admin", "email": "PRIYA@example.com"}])
def test_duplicate_emails_are_rejected_in_any_case(client, existing):
    User.objects.create_user(**existing)
    response = register(client, email="Priya@EXAMPLE.com")
    assert response.status_code == 400
    assert "already exists" in response.json()["email"][0]
    assert User.objects.count() == 1


def test_simultaneous_registration_is_rejected(client, monkeypatch):
    User.objects.create_user(username=EMAIL, email=EMAIL)
    # Both requests passed the check before either saved.
    monkeypatch.setattr("apps.accounts.serializers.RegisterSerializer.validate_email", lambda self, value: value)
    response = register(client)
    assert response.status_code == 400
    assert "already exists" in response.json()["email"][0]


@pytest.mark.parametrize(
    "values, field",
    [
        ({"password": "short"}, "password"),
        ({"password": "password123"}, "password"),
        ({"password": "9182736450"}, "password"),
        ({"password": EMAIL}, "password"),
        ({"email": "not-an-email"}, "email"),
        ({"email": "a" * 150 + "@example.com"}, "email"),
        ({"email": ""}, "email"),
    ],
)
def test_invalid_registration(client, values, field):
    response = register(client, **values)
    assert response.status_code == 400
    assert field in response.json()
    assert not User.objects.exists()


def test_failed_logins_all_look_the_same(client):
    register(client)
    User.objects.create_user(username="off@example.com", email="off@example.com", password=PASSWORD, is_active=False)
    answers = [
        login(client, password="wrong"), login(client, email="nobody@example.com"), login(client, email="off@example.com")]
    assert {answer.status_code for answer in answers} == {401}
    assert {str(answer.json()) for answer in answers} == {
        "{'detail': 'The email or password is incorrect.', 'code': 'invalid_credentials'}"}


def test_missing_expired_and_invalid_tokens(client):
    register(client)
    expired = AccessToken.for_user(User.objects.get())
    expired.set_exp(lifetime=timedelta(seconds=-1))
    for header in (None, f"Bearer {expired}", "Bearer nonsense"):
        client.credentials(**({"HTTP_AUTHORIZATION": header} if header else {}))
        response = client.get("/api/v1/resumes/")
        assert response.status_code == 401
        assert response.json()["code"] in ("not_authenticated", "token_not_valid")
    # An old token in the browser must not block logging in again.
    assert login(client).status_code == 200


def test_a_refresh_token_is_not_an_access_token(client):
    register(client)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {login(client).json()['refresh']}")
    assert client.get("/api/v1/resumes/").status_code == 401


@pytest.mark.parametrize("scope, call", [("login", login), ("register", register)])
def test_attempts_are_limited_and_cannot_be_disguised(client, monkeypatch, scope, call):
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {"login": "2/min", "register": "2/min"})
    for number in range(2):
        client.defaults["HTTP_X_FORWARDED_FOR"] = f"10.0.0.{number}"
        assert call(client).status_code != 429
    client.defaults["HTTP_X_FORWARDED_FOR"] = "10.0.0.99"
    response = call(client)
    assert response.status_code == 429
    assert response.json()["code"] == "throttled"
