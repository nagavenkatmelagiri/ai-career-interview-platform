from ai.embeddings.documents import embed_document
from apps.skills.models import Skill
from core.vector_search import nearest


def search_skills(query: str, limit: int = 10) -> list[Skill]:
    """Return the skills closest in meaning to `query`, each with a `distance`."""
    vector = embed_document(query)
    if vector is None:
        return []
    return nearest(Skill.objects.filter(is_deleted=False).defer("embedding"), vector, limit)
