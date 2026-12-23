from io import StringIO

import pytest
from django.core.management import call_command

from ai.embeddings.config import EMBEDDING_DIMENSION
from apps.skills import embeddings
from apps.skills.embeddings import refresh_skill_embeddings
from apps.skills.models import Skill

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def embedded(monkeypatch):
    """Replace the model with one that records its input."""
    texts = []

    def fake(batch):
        texts.extend(batch)
        return [[float(len(t)), float(sum(map(ord, t)))] + [0.0] * (EMBEDDING_DIMENSION - 2) for t in batch]

    monkeypatch.setattr(embeddings, "embed_texts", fake)
    return texts


def create(name, *aliases, **extra):
    return Skill.objects.create(name=name, canonical_name=name, aliases=list(aliases), **extra)


def test_vectors_use_names_and_aliases_and_repeat_runs_change_nothing(embedded):
    create("JavaScript", "JS", "ES6")
    create("Django")
    assert refresh_skill_embeddings() == 2
    assert embedded == ["Django", "JavaScript (JS, ES6)"]
    before = list(Skill.objects.order_by("pk").values_list("updated_at", flat=True))
    assert refresh_skill_embeddings() == 0
    assert list(Skill.objects.order_by("pk").values_list("updated_at", flat=True)) == before


def test_renamed_or_realiased_skills_are_rebuilt():
    create("Django")
    skill = create("React")
    refresh_skill_embeddings()
    Skill.objects.filter(pk=skill.pk).update(aliases=["ReactJS"])
    assert refresh_skill_embeddings(only_missing=True) == 0
    assert refresh_skill_embeddings() == 1
    Skill.objects.filter(pk=skill.pk).update(name="React.js")
    assert refresh_skill_embeddings() == 1


def test_deleted_skills_are_skipped():
    create("Old", is_deleted=True)
    assert refresh_skill_embeddings() == 0


def test_skill_edited_during_the_build_keeps_no_stale_vector(monkeypatch):
    skill = create("React")
    fake = embeddings.embed_texts

    def edit_then_embed(batch):
        Skill.objects.filter(pk=skill.pk).update(name="Preact")
        return fake(batch)

    monkeypatch.setattr(embeddings, "embed_texts", edit_then_embed)
    assert refresh_skill_embeddings() == 0
    skill.refresh_from_db()
    assert skill.embedding is None


def test_dry_run_writes_nothing():
    create("React")
    out = StringIO()
    call_command("embed_skills", dry_run=True, stdout=out)
    assert "Dry run, nothing saved: 1 skill embeddings" in out.getvalue()
    assert not Skill.objects.filter(embedding__isnull=False).exists()
    call_command("embed_skills", stdout=out)
    assert Skill.objects.filter(embedding__isnull=False).count() == 1
