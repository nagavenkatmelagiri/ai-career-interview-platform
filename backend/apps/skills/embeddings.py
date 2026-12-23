"""Keep Skill.embedding in step with each skill's name and aliases."""
from django.utils import timezone

from ai.embeddings.encoder import embed_texts
from apps.skills.models import Skill

# Rebuilding the same text can differ slightly because of batching; a real change is far larger.
_TOLERANCE = 1e-3


def embedding_text(skill: Skill) -> str:
    return f"{skill.name} ({', '.join(skill.aliases)})" if skill.aliases else skill.name


def refresh_skill_embeddings(*, only_missing: bool = False, dry_run: bool = False) -> int:
    """Save vectors that are missing or out of date, and return how many there were.

    Every vector is recomputed and compared, so edits made anywhere are noticed without
    storing extra state. The whole list takes a few seconds.
    """
    skills = Skill.objects.filter(is_deleted=False)
    if only_missing:
        skills = skills.filter(embedding__isnull=True)
    skills = list(skills.order_by("name"))
    vectors = embed_texts([embedding_text(skill) for skill in skills])
    outdated = [
        (skill, vector) for skill, vector in zip(skills, vectors, strict=True)
        if skill.embedding is None or _differs(skill.embedding, vector)
    ]
    if dry_run:
        return len(outdated)
    # Filtering on the text skips a skill that was edited while its vector was being built.
    return sum(
        Skill.objects.filter(pk=skill.pk, name=skill.name, aliases=skill.aliases)
        .update(embedding=vector, updated_at=timezone.now())
        for skill, vector in outdated
    )


def _differs(stored, vector: list[float]) -> bool:
    return any(abs(float(a) - b) > _TOLERANCE for a, b in zip(stored, vector, strict=True))
