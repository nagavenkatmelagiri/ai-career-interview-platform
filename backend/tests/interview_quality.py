"""Measure how well the real model checks interview answers. Not part of the test suite.

    venv\\Scripts\\python -m tests.interview_quality [tuning | held_out | stories]

The answers are invented and were labelled by hand before the model saw them. The checker was
adjusted using "tuning" only, so "held_out" shows how it does on new questions.
"""
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

import environ

from ai.embeddings.encoder import embed_texts
from ai.interviews.answers import check_points, check_story
from ai.llm.client import OllamaClient

BACKEND = Path(__file__).resolve().parent.parent
DATA = json.loads((BACKEND / "tests/fixtures/interviews/quality.json").read_text(encoding="utf-8"))


def similarity(texts, others):
    vectors = embed_texts([*texts, *others])
    return [sum(a * b for a, b in zip(*pair)) for pair in zip(vectors[:len(texts)], vectors[len(texts):])]


def measure_points(llm, items) -> Counter:
    totals = Counter()
    for item in items:
        for case in item["answers"]:
            results = check_points(llm, similarity, item["question"], item["points"], case["answer"])
            for number, result in enumerate(results, 1):
                expected = number in case["covered"]
                totals["judgements"] += 1
                totals[f"{case['kind']} judgements"] += 1
                if result.covered != expected:
                    totals["credit given wrongly" if result.covered else "credit missed"] += 1
                    totals[f"{case['kind']} errors"] += 1
                    print(f"  [{case['kind']}] {'WRONGLY COVERED' if result.covered else 'MISSED'}: "
                          f"{result.point} <- {result.quote}")
    return totals


def measure_stories(llm, stories) -> Counter:
    totals = Counter()
    for story in stories:
        result = check_story(llm, story["question"], story["answer"])
        for part, quote in result.quotes.items():
            totals["judgements"] += 1
            if (quote is not None) != (part in story["present"]):
                totals["errors"] += 1
                print(f"  [{story['kind']}] {part}: {quote}")
        print("  tips:", *result.tips, sep="\n    ")
    return totals


if __name__ == "__main__":
    environ.Env.read_env(BACKEND / ".env")
    client = OllamaClient(
        os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434"), os.environ.get("OLLAMA_MODEL", "qwen3:8b"))
    for name in sys.argv[1:] or DATA:
        started = time.monotonic()
        measure = measure_stories if name == "stories" else measure_points
        print(name)
        print(dict(measure(client, DATA[name])), f"{time.monotonic() - started:.0f} s")
