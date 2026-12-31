"""Choose what to ask about. Plain rules, so that every question starts from a real fact."""
import random
from dataclasses import dataclass, field
from enum import Enum


class TopicKind(Enum):
    PROJECT = "project"  # Something the person built.
    SKILL = "skill"  # A skill the job asks for and the resume shows.
    GAP = "gap"  # A skill the job asks for and the resume does not show.


@dataclass(frozen=True)
class Topic:
    kind: TopicKind
    name: str
    facts: tuple[str, ...] = field(default=())  # Lines from the resume or the job.


# Mostly what the person knows, with something from their own work and something to stretch them.
_ORDER = (TopicKind.PROJECT, TopicKind.SKILL, TopicKind.GAP, TopicKind.SKILL, TopicKind.SKILL)

# Behavioural questions are written by hand: they need no personal facts, so a model could only
# add mistakes. The key is the topic shown to the person.
BEHAVIOURAL = {
    "Communication": "Tell me about a time you had to explain something complicated to someone without your background.",
    "Teamwork": "Tell me about a time you worked in a team to finish something difficult.",
    "Leadership": "Tell me about a time you guided others towards a goal.",
    "Problem Solving": "Tell me about a difficult problem you solved. How did you work out what to do?",
    "Time Management": "Tell me about a time you had too much to do and not enough time.",
    "Adaptability": "Tell me about a time plans changed suddenly and you had to adjust.",
    "Collaboration": "Tell me about a time you depended on another person or team to get your work done.",
    "Disagreement": "Tell me about a time you disagreed with someone about how to do the work.",
    "Learning": "Tell me about a time you had to learn something new quickly.",
    "Mistakes": "Tell me about a mistake you made at work or in a project, and what you did next.",
    "Ownership": "Tell me about a time you noticed something that needed doing and did it without being asked.",
    "Feedback": "Tell me about a time you received critical feedback. What did you do with it?",
}


def choose_technical(topics: list[Topic], count: int, rng: random.Random) -> list[Topic]:
    """Pick `count` topics. A topic repeats only when there are too few."""
    if not topics:
        return []
    chosen: list[Topic] = []
    left: list[Topic] = []
    for turn in range(count):
        if not left:
            left = rng.sample(topics, len(topics))
        wanted = _ORDER[turn % len(_ORDER)]
        topic = next((item for item in left if item.kind is wanted), left[0])
        left.remove(topic)
        chosen.append(topic)
    return chosen


def choose_behavioural(
    job_skills: list[str], count: int, rng: random.Random, covered: frozenset[str] = frozenset()
) -> list[tuple[str, str]]:
    """Return (topic, question) pairs, starting with the soft skills the job names.

    `covered` holds topics in lower case that are already asked about.
    """
    free = [name for name in BEHAVIOURAL if name.lower() not in covered]
    asked = [name for name in job_skills if name in free]
    others = [name for name in free if name not in asked]
    names = rng.sample(asked, len(asked)) + rng.sample(others, len(others))
    return [(name, BEHAVIOURAL[name]) for name in names[:count]]
