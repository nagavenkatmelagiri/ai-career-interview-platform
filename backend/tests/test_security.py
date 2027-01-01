"""Attacks on the API: tokens, other people's objects, hostile files and requests, and unsafe settings."""
import bz2
import io
import json
import logging
import time
import uuid
import zipfile
import zlib
from datetime import timedelta
from pathlib import Path

import docx
import jwt
import pytest
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from ai.parsing import isolated
from ai.parsing.errors import ResumeParseError
from ai.parsing.isolated import parse_resume_isolated
from apps.applications.models import Application
from apps.interviews.models import InterviewSession, InterviewTurn
from apps.jobs.models import JobDescription
from apps.jobs.tasks import analyze_job_task
from apps.matching.models import MatchAnalysis
from apps.practice.models import PracticeTest
from apps.resumes.models import Resume
from apps.resumes.tasks import parse_resume_task
from config.production import check_production
from core.logs import PrivateFormatter

User = get_user_model()
PASSWORD = "Correct-horse-42"
PDF = (Path(__file__).parent / "fixtures" / "resumes" / "single_column.pdf").read_bytes()
LOGIN = "/api/v1/auth/token"
database = pytest.mark.django_db


@pytest.fixture(autouse=True)
def nothing_real(settings, tmp_path, monkeypatch):
    settings.MEDIA_ROOT = tmp_path
    for task in (parse_resume_task, analyze_job_task):
        monkeypatch.setattr(task, "delay", lambda *args: None)


@pytest.fixture
def people():
    return [User.objects.create_user(username=f"{n}@example.com", email=f"{n}@example.com", password=PASSWORD)
            for n in ("owner", "stranger")]


@pytest.fixture
def admin():
    email = "admin@example.com"
    return User.objects.create_superuser(username=email, email=email, password=PASSWORD)


def client_for(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(user)}")
    return client


def own_everything(user):
    resume = Resume.objects.create(
        user=user, file_name="cv.pdf", storage_url=f"resumes/{user.pk}/x.pdf", file_size_bytes=1,
        mime_type="application/pdf", status="COMPLETED", embedding=[1.0] + [0.0] * 383, parsed_json={})
    job = JobDescription.objects.create(
        user=user, title="Developer", raw_text="text", embedding=[1.0] + [0.0] * 383,
        parsed_requirements={"skills": []})
    match = MatchAnalysis.objects.create(
        user=user, resume=resume, job_description=job, overall_score=0, hard_skill_score=0, soft_skill_score=0,
        experience_score=0)
    interview = InterviewSession.objects.create(user=user, resume=resume, job_description=job)
    InterviewTurn.objects.create(session=interview, turn_order=1, question_text="What is a tuple?")
    test = PracticeTest.objects.create(user=user, area="DATABASE", questions=[])
    application = Application.objects.create(user=user, resume=resume, job_description=job)
    return {
        "application_id": application.pk, "resume_id": resume.pk, "job_id": job.pk, "interview_id": interview.pk, "match": match.pk, "test_id": test.pk}


def counts():
    return [model.objects.count() for model in (
        Resume, JobDescription, MatchAnalysis, InterviewSession, InterviewTurn, PracticeTest, Application)]


# --- Tokens -------------------------------------------------------------------


@database
def test_forged_and_expired_tokens_are_refused(people):
    user = people[0]
    good = AccessToken.for_user(user)
    claims = dict(good.payload)
    expired = AccessToken.for_user(user)
    expired.set_exp(lifetime=-timedelta(seconds=1))
    head, body, signature = str(good).split(".")
    other_user = jwt.utils.base64url_encode(json.dumps({**claims, "user_id": str(people[1].pk)}).encode()).decode()
    bad = {
        "missing": "", "nonsense": "abc", "expired": str(expired),
        "unsigned": jwt.encode(claims, None, algorithm="none"),
        "another key": jwt.encode(claims, "k" * 60, algorithm="HS256"),
        "another algorithm": jwt.encode(claims, django_settings.SECRET_KEY, algorithm="HS512"),
        "changed owner": f"{head}.{other_user}.{signature}",
        "refresh token": str(RefreshToken.for_user(user)),
        "unknown user": jwt.encode({**claims, "user_id": str(uuid.uuid4())}, django_settings.SECRET_KEY, "HS256"),
    }
    for name, token in bad.items():
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        assert client.get("/api/v1/resumes/").status_code == 401, name
    assert client_for(user).get("/api/v1/resumes/").status_code == 200


@database
def test_an_access_token_cannot_be_refreshed(people):
    response = APIClient().post("/api/v1/auth/token/refresh", {"refresh": str(AccessToken.for_user(people[0]))})
    assert response.status_code == 401


@database
def test_disabled_and_deleted_accounts_lose_access_at_once(people):
    for user, end in ((people[0], lambda u: User.objects.filter(pk=u.pk).update(is_active=False)),
                      (people[1], lambda u: u.delete())):
        client, refresh = client_for(user), str(RefreshToken.for_user(user))
        assert client.get("/api/v1/auth/me").status_code == 200
        email = user.email
        end(user)
        assert client.get("/api/v1/auth/me").status_code == 401
        assert APIClient().post("/api/v1/auth/token/refresh", {"refresh": refresh}).status_code == 401
        assert APIClient().post(LOGIN, {"email": email, "password": PASSWORD}).status_code == 401


@database
def test_a_password_change_ends_every_older_login(people):
    client, refresh = client_for(people[0]), str(RefreshToken.for_user(people[0]))
    changed = client.post(
        "/api/v1/auth/password", {"current_password": PASSWORD, "new_password": "Another-horse-43"})
    assert changed.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401
    assert APIClient().post("/api/v1/auth/token/refresh", {"refresh": refresh}).status_code == 401


# --- Ownership ----------------------------------------------------------------

OBJECT_REQUESTS = [
    (method, path) for path, methods in {
        "/api/v1/resumes/{resume_id}/": ("get", "delete"),
        "/api/v1/resumes/{resume_id}/status/": ("get",),
        "/api/v1/resumes/{resume_id}/retry/": ("post",),
        "/api/v1/resumes/{resume_id}/suggested-jobs/": ("get",),
        "/api/v1/jobs/{job_id}/": ("get", "delete"),
        "/api/v1/jobs/{job_id}/status/": ("get",),
        "/api/v1/jobs/{job_id}/match/{resume_id}/": ("get", "post"),
        "/api/v1/admin/jobs/{job_id}/": ("get", "patch", "delete"),
        "/api/v1/admin/jobs/{job_id}/interview-questions/": ("get", "post"),
        "/api/v1/interviews/{interview_id}/": ("get", "delete"),
        "/api/v1/interviews/{interview_id}/retry/": ("post",),
        "/api/v1/interviews/{interview_id}/finish/": ("post",),
        "/api/v1/interviews/{interview_id}/questions/1/answer/": ("post",),
        "/api/v1/interviews/{interview_id}/questions/1/retry/": ("post",),
        "/api/v1/applications/{application_id}/": ("delete",),
        "/api/v1/practice-tests/{test_id}/": ("get",),
        "/api/v1/practice-tests/{test_id}/submit/": ("post",),
    }.items() for method in methods]


def test_every_object_address_is_covered():
    from tests.test_api import _api_paths

    known = {path.replace("{", "<uuid:").replace("}", ">").replace("/1/", "/<int:number>/")
             for _, path in OBJECT_REQUESTS}
    # Any administrator may read these. test_applications.py checks who else may not.
    known.add("/api/v1/admin/applications/<uuid:application_id>/")
    known.add("/api/v1/admin/interview-questions/<uuid:question_id>/")  # The same, in test_job_questions.py.
    known.add("/api/v1/admin/questions/<uuid:question_id>/")  # Not personal. test_practice.py checks who may use it.
    assert {path for path in _api_paths() if "<" in path} == known


@database
def test_another_persons_objects_look_like_they_do_not_exist(people, monkeypatch):
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", dict.fromkeys(ScopedRateThrottle.THROTTLE_RATES))
    ids, stranger = own_everything(people[0]), client_for(people[1])
    people[1].is_staff = people[1].is_superuser = True  # Administrators manage shared jobs only.
    people[1].save()
    before = counts()
    for method, path in OBJECT_REQUESTS:
        body = {"answer": "A tuple cannot be changed after it is made.", "answers": []}
        response = getattr(stranger, method)(path.format(**ids), body if method == "post" else None, format="json")
        assert response.status_code == 404, (method, path, response.content)
    assert counts() == before
    for name in ("resumes", "jobs", "matches", "interviews", "practice-tests", "applications"):
        assert stranger.get(f"/api/v1/{name}/").json()["count"] == 0


@database
def test_two_peoples_objects_cannot_be_mixed(people):
    mine, theirs, client = own_everything(people[0]), own_everything(people[1]), client_for(people[0])
    before = counts()
    for resume, job in ((mine["resume_id"], theirs["job_id"]), (theirs["resume_id"], mine["job_id"])):
        assert client.post(f"/api/v1/jobs/{job}/match/{resume}/").status_code == 404
        created = client.post("/api/v1/interviews/", {
            "resume_id": resume, "job_id": job, "interview_type": "BEHAVIORAL", "question_count": 3})
        assert created.status_code == 404
    assert counts() == before


@database
def test_nobody_can_give_themselves_more_rights(people):
    client = client_for(people[0])
    client.patch("/api/v1/auth/me", {
        "is_staff": True, "is_superuser": True, "role": "ADMIN", "email": "x@example.com", "id": str(uuid.uuid4())})
    user = User.objects.get(pk=people[0].pk)
    assert (user.is_staff, user.is_superuser, user.role, user.email) == (False, False, "CANDIDATE", people[0].email)
    client.patch("/api/v1/auth/me", {"is_admin": True}, format="json")
    assert client.get("/api/v1/auth/me").json()["is_admin"] is False


@database
def test_the_owner_of_a_new_job_cannot_be_chosen(people, admin):
    client_for(admin).post("/api/v1/admin/jobs/", {
        "title": "Developer", "text": "Python developer " * 10, "user": str(people[1].pk), "visibility": "PRIVATE"},
        format="json")
    job = JobDescription.objects.get()
    assert (job.user, job.visibility) == (admin, "OPEN")


# --- Hostile files ------------------------------------------------------------


def pdf_with(content: bytes, pages: int = 1) -> bytes:
    stream = zlib.compress(content, 9)
    kids = b" ".join(b"%d 0 R" % (4 + n) for n in range(pages))
    objects = [
        b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[%s]/Count %d>>" % (kids, pages),
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
        *[b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 600 800]/Resources<</Font<</F1 3 0 R>>>>/Contents %d 0 R>>"
          % (4 + pages)] * pages,
        b"<</Length %d/Filter/FlateDecode>>stream\n%s\nendstream" % (len(stream), stream)]
    data, offsets = b"%PDF-1.7\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(data))
        data += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    table = b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    return data + b"xref\n0 %d\n0000000000 65535 f \n%strailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (
        len(objects) + 1, table, len(objects) + 1, len(data))


def docx_with(body: str, start: str = "") -> bytes:
    empty, result = io.BytesIO(), io.BytesIO()
    docx.Document().save(empty)
    name_space = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    with zipfile.ZipFile(empty) as source, zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as target:
        for name in source.namelist():
            target.writestr(name, source.read(name) if name != "word/document.xml" else
                            f'<?xml version="1.0"?>{start}<w:document {name_space}><w:body>{body}</w:body></w:document>')
    return result.getvalue()


SENTENCE = "Priya Sharma worked as a software developer in Pune with Python and Django. "


@pytest.mark.parametrize("data, code", [
    (pdf_with(b" " * 20_000_000), "corrupt_file"),  # 20 KB that unpack to 20 MB
    (docx_with("<w:p/>" * 2_000_000), "file_too_large"),
    (docx_with("<w:tbl>" * 50_000 + "</w:tbl>" * 50_000), "corrupt_file"),
    (pdf_with(b"BT (x) Tj ET").replace(b"/Kids[4 0 R]", b"/Kids[2 0 R]"), "corrupt_file"),  # Contains itself
    (pdf_with(b"BT (x) Tj ET")[:200], "corrupt_file"),
])
def test_bombs_and_broken_files_get_a_clear_answer(data, code):
    started = time.monotonic()
    with pytest.raises(ResumeParseError) as problem:
        parse_resume_isolated(data)
    assert problem.value.code == code
    assert time.monotonic() - started < 15


def test_a_file_that_takes_too_long_is_stopped():
    slow = pdf_with(b"BT /F1 9 Tf 1 1 Td (a) Tj ET\n" * 100_000, pages=15)
    started = time.monotonic()
    with pytest.raises(ResumeParseError) as problem:
        parse_resume_isolated(slow, timeout=3)
    assert problem.value.code == "too_complex"
    assert time.monotonic() - started < 10


def test_the_reader_gets_no_secrets_and_survives_a_crash(monkeypatch):
    seen = {}

    def run(command, **options):
        seen.update(options["env"])
        return type("Result", (), {"stdout": b""})  # What a killed process leaves behind.

    monkeypatch.setenv("SECRET_KEY", "x")
    monkeypatch.setattr(isolated.subprocess, "run", run)
    with pytest.raises(ResumeParseError):
        parse_resume_isolated(b"%PDF-")
    assert seen and not {"SECRET_KEY", "DATABASE_URL", "REDIS_URL"} & set(seen)


def test_word_files_cannot_read_files_from_the_server(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("TOPSECRET")
    attack = docx_with(
        f"<w:p><w:r><w:t>{SENTENCE * 2}&x;</w:t></w:r></w:p>", f'<!DOCTYPE a [<!ENTITY x SYSTEM "{secret.as_uri()}">]>')
    try:
        assert "TOPSECRET" not in parse_resume_isolated(attack).text
    except ResumeParseError:
        pass  # Refusing the file is fine too.


@database
@pytest.mark.parametrize("name", ["../../../evil.pdf", "C:\\Windows\\evil.pdf", "<script>alert(1)</script>.pdf",
                                  "a" * 400 + ".pdf", "cv\x00.pdf", "cv.pdf.exe"])
def test_file_names_never_reach_the_disk(people, tmp_path, name):
    client = client_for(people[0])
    response = client.post("/api/v1/resumes/", {"file": SimpleUploadedFile(name, PDF)}, format="multipart")
    assert response.status_code == 201
    resume = Resume.objects.get()
    stored = [path for path in tmp_path.rglob("*") if path.is_file()]
    assert [path.parent for path in stored] == [tmp_path / "resumes" / str(people[0].pk)]
    assert uuid.UUID(stored[0].stem) and stored[0].suffix == ".pdf"
    assert "\x00" not in resume.file_name and len(resume.file_name) <= 255


# --- Hostile requests ---------------------------------------------------------


@database
def test_large_requests_are_refused_unread(people, admin):
    client = client_for(people[0])
    big = SimpleUploadedFile("cv.pdf", b"%PDF-1.7" + b"0" * 7 * 1024 * 1024)
    response = client.post("/api/v1/resumes/", {"file": big}, format="multipart")
    assert (response.status_code, response.json()["code"]) == (413, "request_too_large")
    text = client_for(admin).post("/api/v1/admin/jobs/", {"title": "x", "text": "a" * 2 * 1024 * 1024}, format="json")
    assert (text.status_code, text.json()["code"]) == (413, "request_too_large")
    assert counts()[:2] == [0, 0]


@database
@pytest.mark.parametrize("body, content_type, code", [
    (b"[" * 200_000, "application/json", 400),
    (b"{not json", "application/json", 400),
    (b'"text"', "application/json", 400),
    (b"[1]", "application/json", 400),
    (b"\xff\xfe", "application/json", 400),
    (b'{"email": {"a": 1}, "password": ["x"]}', "application/json", 400),
    (b'{"email": "a\\u0000@example.com", "password": "x"}', "application/json", 400),
    (bz2.compress(b'{"email": "' + b"a" * 1_000_000 + b'"}'), "application/json; charset=bz2_codec", 400),
    (b"<a/>", "application/xml", 415),
])
def test_malformed_logins_are_refused_cleanly(body, content_type, code):
    response = APIClient(raise_request_exception=False).generic("POST", LOGIN, body, content_type=content_type)
    assert response.status_code == code, response.content


@database
def test_hostile_text_is_stored_as_plain_text(admin):
    text = "<script>alert(1)</script> '; DROP TABLE jobs; -- \x00 {{7*7}} Python developer " * 5
    created = client_for(admin).post("/api/v1/admin/jobs/", {"title": "Dev\x00eloper", "text": text}, format="json")
    # The framework refuses NUL characters. Everything else is only text.
    assert created.status_code == 400
    created = client_for(admin).post(
        "/api/v1/admin/jobs/", {"title": "Developer", "text": text.replace("\x00", "")}, format="json")
    assert created.status_code == 201 and created["Content-Type"] == "application/json"
    assert "<script>" in JobDescription.objects.get().raw_text


@database
def test_guessing_one_password_from_many_addresses_is_stopped(people, monkeypatch):
    monkeypatch.setattr(SimpleRateThrottle, "THROTTLE_RATES", {
        "general": "100/min", "login": "100/min", "login_failures": "3/hour"})

    def log_in(password, address, email=people[0].email):
        return APIClient().post(LOGIN, {"email": email, "password": password}, REMOTE_ADDR=address).status_code

    assert [log_in(PASSWORD, "10.0.0.9") for _ in range(5)] == [200] * 5  # Correct logins are not counted.
    assert [log_in("wrong", f"10.0.0.{n}") for n in range(4)] == [401, 401, 401, 429]
    assert log_in(PASSWORD, "10.0.0.8", people[0].email.upper()) == 429
    assert log_in(PASSWORD, "10.0.0.8", people[1].email) == 200


@database
def test_every_scope_has_a_limit():
    rates = ScopedRateThrottle.THROTTLE_RATES
    assert set(rates) == {
        "general", "register", "login", "login_failures", "password_change", "account_delete", "resume_upload", "job_submit",
        "match_create", "token_refresh", "password_forgot", "email_link", "email_resend",
        "interview_start", "interview_answer", "practice_start", "job_apply"}
    assert all(rates.values())


# --- Browser rules ------------------------------------------------------------


@database
def test_other_websites_cannot_use_the_api():
    for method in ("get", "options"):
        response = getattr(APIClient(), method)(
            LOGIN, HTTP_ORIGIN="https://evil.example", HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST")
        assert not [name for name in response.headers if name.startswith("Access-Control")]


@database
def test_only_listed_websites_can_use_the_api(settings):
    settings.CORS_ALLOWED_ORIGINS = ["https://app.example"]
    allowed = {origin: APIClient().get(LOGIN, HTTP_ORIGIN=origin).get("Access-Control-Allow-Origin")
               for origin in ("https://app.example", "https://app.example.evil.test", "http://app.example", "null")}
    assert allowed == {"https://app.example": "https://app.example", "https://app.example.evil.test": None,
                       "http://app.example": None, "null": None}


@database
def test_api_answers_carry_protective_headers():
    headers = APIClient().get("/api/v1/resumes/").headers
    assert "default-src 'none'" in headers["Content-Security-Policy"]
    assert (headers["X-Frame-Options"], headers["X-Content-Type-Options"], headers["Cache-Control"]) == (
        "DENY", "nosniff", "no-store")
    assert headers["Referrer-Policy"] == "same-origin"


@database
def test_unknown_hosts_are_refused():
    assert APIClient().get("/api/health/", HTTP_HOST="evil.example").status_code == 400


# --- Production settings ------------------------------------------------------

SAFE = {
    "debug": False, "secret_key": "q8Zr2vL0xWm5Yk7Tn3Bc9Hd1Jf6Gs4Pa-uEoIiRtXyCzVbNjMlK", "allowed_hosts": ["app.test"],
    "cors_origins": [], "database": {"ENGINE": "django.db.backends.postgresql", "PASSWORD": "w8Kq2nZx7Lp4"},
    "https": True, "site_url": "https://app.test", "email_host": "smtp.app.test", "email_from": "hello@app.test"}


def test_safe_production_settings_are_accepted():
    check_production(**SAFE)
    # A trial on your own computer, which prints its emails.
    check_production(**{**SAFE, "https": False, "site_url": "http://localhost:8080", "email_host": "", "email_from": ""})


@pytest.mark.parametrize("change, message", [
    ({"debug": True}, "DEBUG"),
    ({"secret_key": ""}, "SECRET_KEY"),
    ({"secret_key": "short"}, "SECRET_KEY"),
    ({"secret_key": "a" * 80}, "SECRET_KEY"),
    ({"secret_key": "django-insecure-" + SAFE["secret_key"]}, "SECRET_KEY"),
    ({"allowed_hosts": []}, "ALLOWED_HOSTS"),
    ({"allowed_hosts": ["*"]}, "ALLOWED_HOSTS"),
    ({"allowed_hosts": [".app.test"]}, "ALLOWED_HOSTS"),
    ({"cors_origins": ["*"]}, "CORS"),
    ({"database": {"ENGINE": "django.db.backends.sqlite3"}}, "DATABASE_URL"),
    ({"database": {**SAFE["database"], "PASSWORD": ""}}, "password"),
    ({"database": {**SAFE["database"], "PASSWORD": "secret_db_password"}}, "password"),
    ({"site_url": ""}, "SITE_URL"),
    ({"site_url": "http://app.test"}, "SITE_URL"),
    ({"https": False, "site_url": "app.test"}, "SITE_URL"),
    ({"email_host": ""}, "EMAIL_HOST"),
    ({"email_from": ""}, "EMAIL_FROM"),
])
def test_unsafe_production_settings_stop_the_start(change, message):
    with pytest.raises(ImproperlyConfigured, match=message) as problem:
        check_production(**{**SAFE, **change})
    for value in (change.get("secret_key"), change.get("database", {}).get("PASSWORD")):
        assert not value or value not in str(problem.value)


# --- Logs and stuck work ------------------------------------------------------


def test_logs_hide_personal_data_and_passwords():
    record = logging.LogRecord(
        "x", logging.ERROR, "", 0,
        "priya.sharma@example.com failed: redis://:hunter2@host:6379 postgres://bob:hunter2@db/x\n"
        "DETAIL:  Failing row contains (1, Priya Sharma, +91 98765 43210).", (), None)
    text = PrivateFormatter("%(message)s").format(record)
    for private in ("priya", "Priya", "hunter2", "98765"):
        assert private not in text
    assert "failed" in text and "@host:6379" in text


@database
def test_work_that_never_finished_is_shown_as_failed(people):
    ids, client = own_everything(people[0]), client_for(people[0])
    Resume.objects.update(status="PROCESSING")
    JobDescription.objects.update(parsed_requirements=None)
    paths = [f"/api/v1/resumes/{ids['resume_id']}/status/", f"/api/v1/jobs/{ids['job_id']}/status/"]
    assert [client.get(path).json()["status"] for path in paths] == ["PROCESSING", "PENDING"]
    for model in (Resume, JobDescription):
        model.objects.update(updated_at=timezone.now() - timedelta(minutes=16))
    for path in paths:
        body = client.get(path).json()
        assert (body["status"], body["error"]["code"], body["ready_to_match"]) == ("FAILED", "stalled", False)
