"""Score how well a resume fits a job, using fixed rules. Framework-independent."""
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

# Points out of 100. Weights of parts that cannot be assessed are spread over the others.
WEIGHTS = {"technical": Decimal(65), "experience": Decimal(25), "soft": Decimal(10)}
REQUIRED_WEIGHT = Decimal(1)
PREFERRED_WEIGHT = Decimal("0.5")
_CENT = Decimal("0.01")


@dataclass(frozen=True)
class JobSkillInput:
    keys: tuple[str, ...]  # Usually one skill. Any one of several alternatives is enough.
    is_soft: bool
    is_required: bool
    importance: Decimal = Decimal(1)

    @property
    def weight(self) -> Decimal:
        return (REQUIRED_WEIGHT if self.is_required else PREFERRED_WEIGHT) * self.importance


@dataclass(frozen=True)
class Part:
    points: Decimal | None  # None means not assessed
    maximum: Decimal | None
    explanation: str


@dataclass(frozen=True)
class Score:
    overall: Decimal | None  # Always the exact sum of the assessed parts
    parts: dict[str, Part]


def score_match(
    job_skills: Iterable[JobSkillInput],
    held: Collection[str],
    required_years: Decimal,
    resume_months: int | None,
    experience_listed: bool = True,
) -> Score:
    """`resume_months` is None when the resume's total experience is not known.

    `experience_listed` says whether the resume has a work experience section at all. Without
    one, experience scores zero; with one that has no readable dates, it is not assessed.
    """
    job_skills = list(job_skills)
    ratios: dict[str, Decimal | None] = {}
    explanations: dict[str, str] = {}
    for part, is_soft in (("technical", False), ("soft", True)):
        ratios[part], explanations[part] = _skill_ratio(
            [skill for skill in job_skills if skill.is_soft == is_soft], held, "soft" if is_soft else "technical")
    ratios["experience"], explanations["experience"] = _experience_ratio(
        required_years, resume_months, experience_listed)

    # Years or soft skills alone say too little about fit, so they never produce a score.
    if ratios["technical"] is None:
        reason = " No score is given without technical skills to compare."
        return Score(None, {part: Part(None, None, explanations[part] + reason) for part in WEIGHTS})

    assessed = sum(WEIGHTS[part] for part, ratio in ratios.items() if ratio is not None)
    parts = {}
    for part, weight in WEIGHTS.items():
        share = weight * 100 / assessed
        parts[part] = Part(None, None, explanations[part]) if ratios[part] is None else Part(
            _round(share * ratios[part]), _round(share), explanations[part])
    return Score(sum(part.points for part in parts.values() if part.points is not None), parts)


def _round(value: Decimal) -> Decimal:
    return value.quantize(_CENT, ROUND_HALF_UP)


def _skill_ratio(skills: list[JobSkillInput], held: Collection[str], label: str) -> tuple[Decimal | None, str]:
    total = sum((skill.weight for skill in skills), Decimal(0))
    if not total:
        return None, f"Not assessed: no {label} skills were recognised in the job."
    matched = [skill for skill in skills if any(key in held for key in skill.keys)]
    earned = sum((skill.weight for skill in matched), Decimal(0))
    counts = []
    for required, name in ((True, "required"), (False, "preferred")):
        group = [skill for skill in skills if skill.is_required == required]
        if group:
            counts.append(f"{sum(skill in matched for skill in group)} of {len(group)} {name}")
    return earned / total, (
        f"Matched {' and '.join(counts)} {label} skills: {_plain(earned)} of {_plain(total)} weighted.")


def _experience_ratio(
    required_years: Decimal, resume_months: int | None, experience_listed: bool
) -> tuple[Decimal | None, str]:
    if required_years <= 0:
        return None, "Not assessed: the job does not state a minimum."
    if resume_months is None and not experience_listed:
        return Decimal(0), f"No work experience is listed; the job asks for {_plain(required_years)} years."
    if resume_months is None:
        return None, (
            f"Not assessed: the job asks for {_plain(required_years)} years, but the resume's total "
            "experience could not be read.")
    ratio = min(Decimal(1), Decimal(resume_months) / (required_years * 12))
    return ratio, (
        f"The resume shows {resume_months // 12} years {resume_months % 12} months; "
        f"the job asks for {_plain(required_years)} years.")


def _plain(value: Decimal) -> str:
    return f"{value.normalize():f}"
