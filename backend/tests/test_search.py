import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from pgvector.django import CosineDistance

from ai.embeddings.config import EMBEDDING_DIMENSION
from ai.embeddings.documents import embed_document
from apps.resumes import search as resume_search
from apps.resumes.models import Resume
from apps.resumes.search import search_resumes
from apps.skills import search as skill_search
from apps.skills.models import Skill
from apps.skills.search import search_skills

pytestmark = pytest.mark.django_db


def vector(x, y=0.0):
    return [x, y] + [0.0] * (EMBEDDING_DIMENSION - 2)


@pytest.fixture(autouse=True)
def query_vector(request, monkeypatch):
    if "integration" in request.keywords:
        return
    for module in (resume_search, skill_search):
        monkeypatch.setattr(module, "embed_document", lambda text: vector(1.0) if text.strip() else None)


@pytest.fixture
def users():
    create = get_user_model().objects.create_user
    return create(username="owner"), create(username="other")


def build(user, name, embedding, **extra):
    return Resume(user=user, file_name=name, storage_url="x", file_size_bytes=1,
                  mime_type="application/pdf", status="COMPLETED", embedding=embedding, **extra)


def names(results):
    return [resume.file_name for resume in results]


def test_resumes_are_ranked_and_limited_to_their_owner(users):
    owner, other = users
    Resume.objects.bulk_create([
        build(owner, "far", vector(0.0, 1.0)),
        build(owner, "near", vector(0.8, 0.6)),
        build(owner, "no vector", None),
        build(owner, "deleted", vector(1.0), is_deleted=True),
        build(other, "someone else's", vector(1.0)),
    ])
    results = search_resumes(owner, "query")
    assert names(results) == ["near", "far"]
    assert [r.distance for r in results] == pytest.approx([0.2, 1.0], abs=1e-6)
    assert names(search_resumes(owner, "query", limit=1)) == ["near"]
    assert names(search_resumes(other, "query")) == ["someone else's"]
    assert search_resumes(None, "query") == []


def test_filtered_index_search_still_returns_every_match(users):
    owner, other = users
    Resume.objects.bulk_create(
        [build(other, f"closer {i}", vector(1.0, i / 10_000)) for i in range(400)]
        + [build(owner, f"mine {i}", vector(0.1, 1.0 + i)) for i in range(3)]
    )
    plain = (
        Resume.objects.filter(user=owner, is_deleted=False)
        .order_by(CosineDistance("embedding", vector(1.0)))[:3]
    )
    settings = "SELECT current_setting('enable_indexscan'), current_setting('hnsw.iterative_scan')"
    with connection.cursor() as cursor:
        cursor.execute(settings)
        before = cursor.fetchone()
        # A large table would make PostgreSQL choose the index without these.
        for option in ("enable_seqscan", "enable_bitmapscan", "enable_sort"):
            cursor.execute(f"SET LOCAL {option} = off")
        assert "resumes_embedding_hnsw" in plain.explain()
        # pgvector 1.0 turned iterative scans on by default, so switch them off to show the problem.
        cursor.execute("SET LOCAL hnsw.iterative_scan = off")
        assert len(plain) < 3  # Closer rows of another user use up the candidates.
        cursor.execute("SET LOCAL hnsw.iterative_scan TO DEFAULT")

        with CaptureQueriesContext(connection) as queries:
            assert names(search_resumes(owner, "query", limit=3)) == ["mine 0", "mine 1", "mine 2"]
        # Checked by name too: from pgvector 1.0 the default would hide a missing setting.
        executed = [query["sql"] for query in queries]
        assert "SET LOCAL hnsw.iterative_scan = strict_order" in executed
        assert "SET LOCAL enable_indexscan = off" not in executed

        cursor.execute(settings)
        assert cursor.fetchone() == before  # Later queries are unaffected.


def test_skill_search_ignores_deleted_skills_and_missing_vectors():
    for name, embedding, deleted in [("a", vector(1.0), False), ("b", None, False), ("c", vector(1.0), True)]:
        Skill.objects.create(name=name, canonical_name=name, embedding=embedding, is_deleted=deleted)
    assert [skill.name for skill in search_skills("query")] == ["a"]


def test_blank_queries_and_bad_limits(users):
    assert search_skills("  ") == []
    assert search_resumes(users[0], "") == []
    for limit in (0, -1, 51):
        with pytest.raises(ValueError, match="limit"):
            search_skills("query", limit=limit)


@pytest.mark.integration
def test_search_by_meaning_with_the_real_model(users):
    owner, _ = users
    Resume.objects.bulk_create([
        build(owner, "chef", embed_document("Pastry chef in a bakery, making bread and cakes")),
        build(owner, "backend", embed_document("Built web APIs with Django and PostgreSQL")),
    ])
    assert names(search_resumes(owner, "Python server-side engineer")) == ["backend", "chef"]
