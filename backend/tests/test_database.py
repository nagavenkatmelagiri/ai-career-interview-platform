import pytest
from django.core.management import call_command
from django.db import connection
from pgvector.django import CosineDistance

from ai.embeddings.config import EMBEDDING_DIMENSION
from apps.skills.models import Skill

pytestmark = pytest.mark.django_db


def unit_vector(*components):
    return list(components) + [0.0] * (EMBEDDING_DIMENSION - len(components))


def test_migrations_enable_pgvector_in_a_fresh_database():
    assert connection.settings_dict["NAME"].startswith("test_")
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
        assert cursor.fetchone()


def test_models_match_migrations():
    call_command("makemigrations", check=True, dry_run=True, verbosity=0)


def test_cosine_search_orders_by_similarity():
    Skill.objects.create(name="far", canonical_name="far", embedding=unit_vector(0.0, 1.0))
    Skill.objects.create(name="near", canonical_name="near", embedding=unit_vector(0.8, 0.6))
    Skill.objects.create(name="same", canonical_name="same", embedding=unit_vector(1.0, 0.0))

    results = list(
        Skill.objects.annotate(
            distance=CosineDistance("embedding", unit_vector(1.0, 0.0))
        ).order_by("distance")
    )

    assert [skill.name for skill in results] == ["same", "near", "far"]
    assert [skill.distance for skill in results] == pytest.approx([0.0, 0.2, 1.0], abs=1e-6)
