import math

import pytest

from ai.embeddings import documents
from ai.embeddings.documents import embed_document, split_into_chunks
from ai.embeddings.encoder import get_model

pytestmark = pytest.mark.integration


def similarity(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


@pytest.mark.parametrize("text", ["word " * 2000, "Built an API.\n" * 400, "x9$é" * 1000])
def test_every_chunk_fits_the_model_and_nothing_is_lost(text):
    chunks = [chunk for chunk, _ in split_into_chunks(text)]
    tokenizer = get_model().tokenizer
    assert len(chunks) > 1
    assert max(len(tokenizer(chunk)["input_ids"]) for chunk in chunks) <= 256
    assert "".join("".join(chunks).split()) == "".join(text.split())


def test_chunks_end_at_line_breaks():
    lines = {"Built an API with Django."}
    for chunk, _ in split_into_chunks("Built an API with Django.\n" * 200):
        assert set(chunk.split("\n")) == lines


def test_text_past_the_token_limit_changes_the_vector():
    start = "Pastry chef in a bakery. " * 60  # More than 256 tokens.
    long = embed_document(start + "Python developer building Django APIs. " * 60)
    query = embed_document("Python backend developer")
    assert math.isclose(similarity(long, long), 1.0, abs_tol=1e-6)
    assert similarity(long, query) > similarity(embed_document(start), query) + 0.1


def test_blank_text_has_no_vector():
    assert embed_document(" \n ") is None


def test_work_is_bounded(monkeypatch):
    sizes = []
    monkeypatch.setattr(documents, "embed_texts", lambda texts: sizes.append(len(texts)) or [[1.0]] * len(texts))
    embed_document("word " * 240 * 50)
    assert sizes == [documents.MAX_CHUNKS]
