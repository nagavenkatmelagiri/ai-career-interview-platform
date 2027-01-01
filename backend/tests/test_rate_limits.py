"""The general limit for all requests, and the one for comparing. Other limits are tested with their feature."""
import uuid

import pytest
from django.contrib.auth import get_user_model
from django.core.cache.backends.redis import RedisCache
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from core.throttles import GeneralThrottle

pytestmark = pytest.mark.django_db
JOBS, LOGIN = "/api/v1/jobs/", "/api/v1/auth/token"


def client_for(name):
    client = APIClient()
    client.force_authenticate(get_user_model().objects.create_user(username=name))
    return client


@pytest.fixture
def three_per_minute(monkeypatch):
    monkeypatch.setattr(GeneralThrottle, "THROTTLE_RATES", {"general": "3/min"})


def test_all_requests_of_a_user_count_together(three_per_minute):
    user, other = client_for("user"), client_for("other")
    paths = [JOBS, "/api/v1/resumes/", "/api/v1/matches/", "/api/v1/interviews/"]
    responses = [user.get(path) for path in paths]
    assert [response.status_code for response in responses] == [200, 200, 200, 429]
    assert responses[-1].json()["code"] == "throttled" and 0 < int(responses[-1]["Retry-After"]) <= 60
    assert other.get(JOBS).status_code == 200  # The same address, but another person.


def test_writing_counts_towards_the_general_limit_too(three_per_minute):
    user = client_for("user")
    codes = [user.post(f"/api/v1/jobs/{uuid.uuid4()}/match/{uuid.uuid4()}/").status_code for _ in range(4)]
    assert codes == [404, 404, 404, 429]


def test_visitors_are_limited_by_address(three_per_minute):
    def visit(address):
        return APIClient().post(LOGIN, {"email": "a@example.com", "password": "x"}, REMOTE_ADDR=address).status_code

    assert [visit("10.0.0.1") for _ in range(4)] == [401, 401, 401, 429]
    assert visit("10.0.0.2") == 401


def test_the_health_check_is_never_limited(three_per_minute):
    assert {APIClient().get("/api/health/").status_code for _ in range(5)} == {200}


def test_comparing_has_its_own_limit_but_reading_a_report_does_not(monkeypatch):
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {"match_create": "2/hour"})
    user, path = client_for("user"), f"/api/v1/jobs/{uuid.uuid4()}/match/{uuid.uuid4()}/"
    assert [user.post(path).status_code for _ in range(3)] == [404, 404, 429]
    assert user.get(path).status_code == 404
    assert client_for("other").post(path).status_code == 404


def test_reading_works_while_redis_is_down(monkeypatch):
    monkeypatch.setattr(GeneralThrottle, "cache", RedisCache("redis://127.0.0.1:1/0", {}))  # Nothing listens there.
    assert client_for("user").get(JOBS).status_code == 200


def test_the_general_limit_leaves_room_for_busy_pages():
    """A page that waits for work asks every 1.5 seconds. Two such tabs must never meet the limit."""
    requests, seconds = GeneralThrottle().parse_rate(GeneralThrottle.THROTTLE_RATES["general"])
    assert requests / seconds >= 2 * (1 / 1.5) * 2
