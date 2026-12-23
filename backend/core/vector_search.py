"""Nearest-neighbour search on the HNSW cosine indexes."""
from django.db import connection, transaction
from pgvector.django import CosineDistance

MAX_RESULTS = 50


def nearest(queryset, vector: list[float], limit: int) -> list:
    """Return up to `limit` rows of `queryset`, closest first, each with a `distance` (0 = same).

    HNSW applies filters after it picks candidates, so a filtered search can return too few
    rows. Iterative scans keep looking, and an exact scan runs if the result is still short.
    """
    if not 1 <= limit <= MAX_RESULTS:
        raise ValueError(f"limit must be between 1 and {MAX_RESULTS}")
    ranked = (
        queryset.filter(embedding__isnull=False)
        .annotate(distance=CosineDistance("embedding", vector))
        .order_by("distance")[:limit]
    )
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL hnsw.iterative_scan = strict_order")
        rows = list(ranked)
        if len(rows) < limit:
            cursor.execute("SET LOCAL enable_indexscan = off")
            rows = list(ranked.all())
            # SET LOCAL lasts until the outermost transaction ends.
            cursor.execute("SET LOCAL enable_indexscan TO DEFAULT")
        cursor.execute("SET LOCAL hnsw.iterative_scan TO DEFAULT")
    return rows
