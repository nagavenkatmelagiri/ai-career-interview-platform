import json
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from ai.embeddings.config import EMBEDDING_DIMENSION
from apps.skills import embeddings
from apps.skills.catalog import CatalogError, read_catalog
from apps.skills.models import Skill, SkillCategory


def entry(name, *aliases, category="FRAMEWORK", **extra):
    return {"name": name, "category": category, "aliases": list(aliases), **extra}


@pytest.fixture(autouse=True)
def fake_model(monkeypatch):
    monkeypatch.setattr(
        embeddings, "embed_texts",
        lambda texts: [[float(len(text))] + [1.0] * (EMBEDDING_DIMENSION - 1) for text in texts])


@pytest.fixture
def write(tmp_path):
    def _write(*entries):
        path = tmp_path / "skills.json"
        path.write_text(json.dumps(entries), encoding="utf-8")
        return path

    return _write


def load(path=None, **options):
    out = StringIO()
    if path:
        options["file"] = path
    call_command("load_skills", stdout=out, **options)
    return out.getvalue()


def snapshot():
    rows = Skill.objects.order_by("name").values()
    return [{**row, "embedding": list(row["embedding"])} for row in rows]


# --- The curated file ---------------------------------------------------------


def test_curated_list_is_valid_and_covers_every_category():
    entries = read_catalog()
    assert 180 <= len(entries) <= 240
    assert {e["category"] for e in entries} == set(SkillCategory.values)


def test_curated_list_flags_short_ambiguous_names():
    ambiguous = {term for e in read_catalog() for term in e.get("ambiguous", [])}
    assert {"Go", "R", "C"} <= ambiguous


def test_interchangeable_families_have_rivals_of_one_category():
    families = {}
    for e in read_catalog():
        if "interchangeable" in e:
            families.setdefault(e["interchangeable"], []).append(e["category"])
    assert families
    for family, categories in families.items():
        assert len(categories) > 1 and len(set(categories)) == 1, family


# --- Validation ---------------------------------------------------------------


@pytest.mark.parametrize(
    "entries, message",
    [
        ([entry("React", "RJS"), entry("Redux", "rjs")], "already used by React"),
        ([entry("React"), entry("Redux", "REACT")], "already used by React"),
        ([entry("React"), entry("react")], "already used by React"),
        ([entry("React", "react")], "repeats its name"),
        ([entry("React", "RJS", "rjs")], "repeats its name"),
        ([entry("React", category="LIBRARY")], "unknown category"),
        ([entry("React", " RJS")], "must be trimmed"),
        ([entry("")], "must be trimmed"),
        ([entry("x" * 121)], "must be trimmed"),
        ([entry("React", alias="RJS")], "unknown keys"),
        ([{"name": "React"}], "missing or unknown keys"),
        ([entry("React", ambiguous=["Go"])], "not a name or alias"),
        ([entry("React", interchangeable=1)], "must be text"),
        (["React"], "must be an object"),
        ([], "non-empty list"),
    ],
)
def test_invalid_lists_are_rejected(write, entries, message):
    with pytest.raises(CatalogError, match=message):
        read_catalog(write(*entries))


def test_unreadable_file_is_rejected(tmp_path):
    path = tmp_path / "skills.json"
    with pytest.raises(CatalogError, match="Could not read"):
        read_catalog(path)
    path.write_text("[{", encoding="utf-8")
    with pytest.raises(CatalogError, match="Could not read"):
        read_catalog(path)


# --- Embeddings ---------------------------------------------------------------


@pytest.mark.django_db
def test_category_change_keeps_the_embedding(write, monkeypatch):
    load(write(entry("React")))
    monkeypatch.setattr(embeddings, "embed_texts", lambda texts: pytest.fail("rebuilt") if texts else [])
    load(write(entry("React", category="ARCHITECTURE")))
    assert Skill.objects.get().embedding is not None


@pytest.mark.django_db
def test_changed_aliases_never_keep_an_old_embedding(write):
    load(write(entry("React")))
    load(write(entry("React", "ReactJS")), skip_embeddings=True)
    assert Skill.objects.get().embedding is None


@pytest.mark.django_db
def test_embedding_failure_keeps_the_skills(write, monkeypatch):
    def fail(texts):
        raise OSError("model unavailable")

    monkeypatch.setattr(embeddings, "embed_texts", fail)
    with pytest.raises(CommandError, match="skills were saved"):
        load(write(entry("React")))
    assert Skill.objects.count() == 1


# --- Loading ------------------------------------------------------------------


@pytest.mark.django_db
def test_first_load_creates_every_skill():
    entries = read_catalog()
    assert f"{len(entries)} created, 0 updated, 0 unchanged" in load()
    assert Skill.objects.count() == len(entries)

    javascript = Skill.objects.get(name="JavaScript")
    assert javascript.canonical_name == "JavaScript"
    assert javascript.category == SkillCategory.PROGRAMMING_LANGUAGE
    assert "JS" in javascript.aliases
    assert not Skill.objects.filter(embedding__isnull=True).exists()


@pytest.mark.django_db
def test_repeat_load_changes_nothing():
    load()
    before = snapshot()
    assert f"0 created, 0 updated, {len(before)} unchanged" in load()
    assert snapshot() == before  # Includes ids and updated_at.


@pytest.mark.django_db
def test_changed_entry_updates_the_same_row(write):
    load(write(entry("React"), entry("Vue.js")))
    old = Skill.objects.get(name="React")
    Skill.objects.filter(pk=old.pk).update(description="Kept")
    untouched = Skill.objects.get(name="Vue.js").updated_at

    output = load(write(entry("React", "ReactJS", category="ARCHITECTURE"), entry("Vue.js")))

    assert "~ React" in output
    assert "0 created, 1 updated, 1 unchanged" in output
    new = Skill.objects.get(name="React")
    assert (new.pk, new.category, new.aliases) == (old.pk, "ARCHITECTURE", ["ReactJS"])
    assert new.updated_at > old.updated_at
    assert new.description == "Kept"
    assert new.embedding[0] == len("React (ReactJS)")  # Rebuilt for the new aliases.
    assert Skill.objects.get(name="Vue.js").updated_at == untouched


@pytest.mark.django_db
def test_skills_outside_the_list_are_preserved(write):
    Skill.objects.create(name="Underwater Basketry", canonical_name="Underwater Basketry", aliases=["UB"],
                         embedding=[1.0] * EMBEDDING_DIMENSION)
    before = snapshot()
    load(write(entry("React")))
    load(write(entry("Vue.js")))  # React is no longer listed.
    assert [row for row in snapshot() if row["name"] == "Underwater Basketry"] == before
    assert Skill.objects.filter(name="React").exists()


@pytest.mark.django_db
def test_dry_run_reports_changes_but_writes_nothing(write):
    load(write(entry("React")))
    before = snapshot()
    output = load(write(entry("React", "ReactJS"), entry("Vue.js")), dry_run=True)
    assert "Dry run, nothing saved: 1 created, 1 updated, 0 unchanged" in output
    assert snapshot() == before


@pytest.mark.django_db
@pytest.mark.parametrize("name, aliases", [("REACT", []), ("Preact", ["reactjs"])])
def test_conflict_with_an_unlisted_skill_saves_nothing(write, name, aliases):
    Skill.objects.create(name=name, canonical_name=name, aliases=aliases)
    with pytest.raises(CommandError, match="which the list gives to React"):
        load(write(entry("Vue.js"), entry("React", "ReactJS")))
    assert Skill.objects.count() == 1


@pytest.mark.django_db
def test_invalid_file_fails_the_command(write):
    with pytest.raises(CommandError, match="Nothing was saved"):
        load(write(entry("React"), entry("react")))
    assert not Skill.objects.exists()


@pytest.mark.django_db
def test_failure_part_way_rolls_back(write, monkeypatch):
    original = Skill.save

    def fail_on_second(self, *args, **kwargs):
        if self.name == "Vue.js":
            raise RuntimeError("boom")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Skill, "save", fail_on_second)
    with pytest.raises(RuntimeError):
        load(write(entry("React"), entry("Vue.js")))
    assert not Skill.objects.exists()
