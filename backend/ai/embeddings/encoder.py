"""Text embeddings. Framework-independent: no Django imports."""
from collections.abc import Sequence
from functools import lru_cache

from ai.embeddings.config import EMBEDDING_DIMENSION, EMBEDDING_MODEL_NAME


@lru_cache(maxsize=1)
def get_model():
    # Imported lazily: loading torch is slow and most Django commands don't need it.
    from sentence_transformers import SentenceTransformer

    # CPU keeps GPU memory free for Ollama.
    try:
        # Avoids network calls, which could stall a worker, once the model is downloaded.
        return SentenceTransformer(EMBEDDING_MODEL_NAME, device="cpu", local_files_only=True)
    except OSError:
        return SentenceTransformer(EMBEDDING_MODEL_NAME, device="cpu")


def embed_texts(texts: Sequence[str]) -> list[list[float]]:
    """Return one unit-length vector per text.

    The model silently truncates input past its token limit (256), so callers
    must split long documents first.
    """
    if not texts:
        return []
    vectors = get_model().encode(list(texts), normalize_embeddings=True)
    if vectors.shape != (len(texts), EMBEDDING_DIMENSION):
        raise ValueError(f"Unexpected embedding shape: {vectors.shape}")
    return vectors.tolist()
