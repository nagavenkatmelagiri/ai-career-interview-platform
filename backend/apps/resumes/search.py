from ai.embeddings.documents import embed_document
from apps.resumes.models import Resume
from core.vector_search import nearest


def search_resumes(user, query: str, limit: int = 10) -> list[Resume]:
    """Return the user's own resumes closest in meaning to `query`, each with a `distance`."""
    vector = embed_document(query)
    if vector is None:
        return []
    own = Resume.objects.filter(user=user, is_deleted=False)
    return nearest(own.defer("embedding", "raw_text"), vector, limit)
