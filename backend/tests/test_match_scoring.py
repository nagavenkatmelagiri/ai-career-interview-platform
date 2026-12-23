from decimal import Decimal
from itertools import product

import pytest

from ai.matching.scoring import WEIGHTS, JobSkillInput, score_match


def technical(key, required=True, **extra):
    return JobSkillInput((key,), is_soft=False, is_required=required, **extra)


def soft(key, required=True):
    return JobSkillInput((key,), is_soft=True, is_required=required)


def points(score):
    return {name: part.points for name, part in score.parts.items()}


def test_weights_add_up_to_100():
    assert sum(WEIGHTS.values()) == 100


def test_all_parts():
    # Technical: (1 + 0.5) of (1 + 1 + 0.5) = 0.6, x 65 = 39
    # Experience: 24 of 48 months = 0.5, x 25 = 12.5.  Soft: 1 of 1, x 10 = 10
    jobs = [technical("a"), technical("b"), technical("c", required=False), soft("d")]
    score = score_match(jobs, {"a", "c", "d", "unrelated"}, Decimal(4), 24)
    assert points(score) == {"technical": Decimal("39.00"), "experience": Decimal("12.50"), "soft": Decimal("10.00")}
    assert score.overall == Decimal("61.50")
    assert score.parts["technical"].explanation == (
        "Matched 1 of 2 required and 1 of 1 preferred technical skills: 1.5 of 2.5 weighted.")


def test_unmentioned_parts_spread_their_weight():
    # No soft skills: technical 65/90 = 72.22, experience 25/90 = 27.78. Half of 72.22... = 36.11
    score = score_match([technical("a"), technical("b")], {"a"}, Decimal(2), 60)
    assert score.parts["technical"].maximum == Decimal("72.22")
    assert points(score) == {"technical": Decimal("36.11"), "experience": Decimal("27.78"), "soft": None}
    assert score.overall == Decimal("63.89")
    # Only technical skills: they carry all 100 points.
    assert score_match([technical("a"), technical("b")], {"a"}, Decimal(0), None).overall == Decimal("50.00")


@pytest.mark.parametrize("has_soft, years", list(product([True, False], [0, 3])))
def test_a_perfect_match_is_exactly_100(has_soft, years):
    jobs = [technical("a"), *([soft("b")] if has_soft else [])]
    assert score_match(jobs, {"a", "b"}, Decimal(years), 36).overall == 100


def test_parts_always_add_up_to_the_overall_score():
    for total, held, months in product(range(1, 8), range(8), (0, 7, 19, 40)):
        jobs = [technical(str(n), required=n % 2 == 0) for n in range(total)] + [soft("s")]
        score = score_match(jobs, {str(n) for n in range(held)}, Decimal(3), months)
        assert score.overall == sum(points(score).values())
        assert 0 <= score.overall <= 100


def test_unknown_experience_is_not_a_zero():
    unknown = score_match([technical("a")], {"a"}, Decimal(5), None)
    assert unknown.parts["experience"].points is None
    assert "could not be read" in unknown.parts["experience"].explanation
    assert unknown.overall == 100
    known_zero = score_match([technical("a")], {"a"}, Decimal(5), 0)
    assert known_zero.parts["experience"].points == 0
    assert known_zero.overall == Decimal("72.22")


@pytest.mark.parametrize("jobs", [[], [soft("a")], [technical("a", importance=Decimal(0))]])
def test_no_score_without_technical_skills(jobs):
    score = score_match(jobs, {"a"}, Decimal(1), 120)
    assert score.overall is None
    assert set(points(score).values()) == {None}


def test_no_listed_experience_scores_zero():
    jobs = [technical("a"), technical("b")]
    # Technical 1 of 2 and experience 0. Soft is not assessed, so 65 and 25 share 100 points:
    # 1/2 x 72.22 = 36.11, and 0 of 27.78.
    score = score_match(jobs, {"a"}, Decimal(3), None, experience_listed=False)
    assert (score.parts["technical"].points, score.parts["experience"].points) == (Decimal("36.11"), 0)
    assert score.parts["experience"].maximum == Decimal("27.78")
    assert score.overall == Decimal("36.11")
    assert score.parts["experience"].explanation == "No work experience is listed; the job asks for 3 years."
    # Listed but unreadable: not assessed, so technical takes all 100 points.
    assert score_match(jobs, {"a"}, Decimal(3), None).overall == 50
    # The job asks for no years: not assessed either.
    no_minimum = score_match(jobs, {"a"}, Decimal(0), None, experience_listed=False)
    assert (no_minimum.overall, no_minimum.parts["experience"].points) == (50, None)


def test_alternatives_count_once_and_any_option_is_enough():
    jobs = [technical("a"), JobSkillInput(("b", "c", "d"), is_soft=False, is_required=True)]
    for held, expected in (({"a"}, 50), ({"a", "c"}, 100), ({"a", "b", "c", "d"}, 100), ({"d"}, 50)):
        score = score_match(jobs, held, Decimal(0), None)
        assert score.overall == expected
    assert score.parts["technical"].explanation == "Matched 1 of 2 required technical skills: 1 of 2 weighted."


def test_importance_changes_the_weight():
    jobs = [technical("a", importance=Decimal(3)), technical("b")]
    assert score_match(jobs, {"a"}, Decimal(0), None).overall == Decimal("75.00")
