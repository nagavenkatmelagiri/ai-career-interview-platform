import subprocess
import sys

import pytest

from ai.embeddings.config import EMBEDDING_DIMENSION
from ai.embeddings.encoder import embed_texts


def test_no_texts_returns_no_vectors():
    assert embed_texts([]) == []


def test_ai_package_does_not_import_django():
    code = (
        "import sys, ai.embeddings.encoder, ai.llm.client; "
        "sys.exit(any(m.split('.')[0] == 'django' for m in sys.modules))"
    )
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


@pytest.mark.integration
def test_embeddings_capture_meaning():
    query, related, unrelated = embed_texts(
        ["Python web developer", "Backend engineer using Django", "Pastry chef in a bakery"]
    )

    def similarity(a, b):
        return sum(x * y for x, y in zip(a, b, strict=True))

    assert len(query) == EMBEDDING_DIMENSION
    assert similarity(query, query) == pytest.approx(1.0, abs=1e-5)
    assert similarity(query, related) > similarity(query, unrelated) + 0.1
