"""Embed text of any length. Framework-independent: no Django imports."""
import logging
import math

from ai.embeddings.encoder import embed_texts, get_model

logger = logging.getLogger(__name__)

# The model reads 256 tokens including two markers. The margin covers words that
# tokenize differently once a chunk is cut out of its document.
CHUNK_TOKENS = 240
# Bounds the work for one document, because Windows workers ignore Celery time limits.
MAX_CHUNKS = 40


def split_into_chunks(text: str) -> list[tuple[str, int]]:
    """Split text into (chunk, token count) pairs that each fit the model."""
    offsets = get_model().tokenizer(
        text, add_special_tokens=False, return_offsets_mapping=True, truncation=False, verbose=False
    )["offset_mapping"]
    chunks = []
    first = 0
    while first < len(offsets):
        last = min(first + CHUNK_TOKENS, len(offsets))
        if last < len(offsets):
            last = _best_break(text, offsets, first, last)
        chunks.append((text[offsets[first][0]:offsets[last - 1][1]], last - first))
        first = last
    return chunks


def _best_break(text: str, offsets, first: int, last: int) -> int:
    """Prefer ending at a line, then at a word, without making chunks tiny."""
    word_break = None
    for index in range(last, first + CHUNK_TOKENS // 2, -1):
        gap = text[offsets[index - 1][1]:offsets[index][0]]
        if "\n" in gap:
            return index
        if gap and word_break is None:
            word_break = index
    return word_break or last


def embed_document(text: str) -> list[float] | None:
    """Return one unit-length vector: the average of the chunks, weighted by their length.

    Returns None when there is nothing to embed.
    """
    chunks = split_into_chunks(text)
    if len(chunks) > MAX_CHUNKS:
        logger.warning("Embedding only the first %d of %d chunks", MAX_CHUNKS, len(chunks))
        chunks = chunks[:MAX_CHUNKS]
    vectors = embed_texts([chunk for chunk, _ in chunks])
    if not vectors:
        return None
    total = [
        sum(value * weight for value, (_, weight) in zip(column, chunks, strict=True))
        for column in zip(*vectors, strict=True)
    ]
    length = math.sqrt(sum(value * value for value in total))
    return [value / length for value in total] if length else None
