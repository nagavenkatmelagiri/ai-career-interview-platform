import time

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.db import connection

from apps.jobs.tasks import analyze_job_task
from apps.resumes.tasks import parse_resume_task
from apps.skills.catalog import load_catalog, read_catalog
from tests.test_celery import JOB, PDF, running_worker

pytestmark = pytest.mark.integration


def poll(client, url):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        body = client.get(url).raise_for_status().json()
        if body["ready_to_match"] or body["status"] == "FAILED":
            return body
        time.sleep(0.2)
    pytest.fail(f"Timed out waiting for {url}: {body}")


@pytest.mark.django_db(transaction=True)
def test_the_whole_flow_over_http(live_server, settings, tmp_path, monkeypatch):
    settings.MEDIA_ROOT = tmp_path / "media"
    load_catalog(read_catalog())
    db = connection.settings_dict
    assert db["NAME"].startswith("test_")
    url = f"postgres://{db['USER']}:{db['PASSWORD']}@{db['HOST']}:{db['PORT']}/{db['NAME']}"
    account = {"email": "priya@example.com", "password": "Correct-horse-42"}

    with (
        running_worker(tmp_path / "worker.log", DATABASE_URL=url, MEDIA_ROOT=str(settings.MEDIA_ROOT)) as queue,
        httpx.Client(base_url=f"{live_server.url}/api/v1", timeout=30) as client,
    ):
        for task in (parse_resume_task, analyze_job_task):
            monkeypatch.setattr(
                task, "delay", lambda pk, task=task: task.apply_async([pk], queue=queue, expires=60))

        assert client.post("/auth/register", json=account).status_code == 201

        def login(who):
            return {"Authorization": f"Bearer {client.post('/auth/token', json=who).json()['access']}"}

        admin = {"email": "admin@example.com", "password": "Correct-horse-43"}
        get_user_model().objects.create_superuser(username=admin["email"], **admin)
        client.headers.update(login(account))

        resume = client.post("/resumes/", files={"file": ("cv.pdf", PDF.read_bytes(), "application/pdf")})
        job = client.post(
            "/admin/jobs/", json={"title": "Backend Developer", "text": JOB.read_text(encoding="utf-8")},
            headers=login(admin))
        assert (resume.status_code, job.status_code) == (201, 201)
        resume_id, job_id = resume.json()["id"], job.json()["id"]
        for path in (f"/resumes/{resume_id}/status/", f"/jobs/{job_id}/status/"):
            assert poll(client, path)["status"] == "COMPLETED"

        report = client.post(f"/jobs/{job_id}/match/{resume_id}/").raise_for_status().json()
        assert client.get(f"/jobs/{job_id}/match/{resume_id}/").json() == report

    # Technical: 5 of 6 required and 1 of 3 preferred = 5.5 of 7.5, x 65 = 47.67. Experience 25, soft 0.
    assert {name: part["points"] for name, part in report["parts"].items()} == {
        "technical": 47.67, "experience": 25.0, "soft": 0.0}
    assert report["overall_score"] == 72.67
    choice = next(item for item in report["matched_skills"] if len(item["options"]) > 1)
    assert (choice["skill"], choice["met_by"]) == ("PostgreSQL or MySQL", ["PostgreSQL"])
