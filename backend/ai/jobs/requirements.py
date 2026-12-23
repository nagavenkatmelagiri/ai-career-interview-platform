"""Read skill and experience requirements from job text. Framework-independent and rule-based.

Wording decides whether a skill is required ("must have") or preferred ("a plus"). A skill
without such wording counts as required and is flagged as assumed. Every result keeps the
sentence it came from.
"""
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

from ai.parsing.clean import BULLET
from ai.skills.matcher import SKILLS_SECTION, SkillMatch, SkillMatcher

MAX_YEARS = 30
MAX_SOURCE_CHARS = 300


class Need(Enum):
    REQUIRED = "required"
    PREFERRED = "preferred"
    ASSUMED = "assumed"  # Counts as required, but the text does not say so.
    NOT_NEEDED = "not_needed"


# When a skill is mentioned more than once, the clearest statement wins.
_STRENGTH = {Need.REQUIRED: 3, Need.PREFERRED: 2, Need.NOT_NEEDED: 1, Need.ASSUMED: 0}


@dataclass(frozen=True)
class RequiredSkill:
    key: str
    text: str  # As written in the job
    source: str
    need: Need
    minimum_years: Decimal | None


@dataclass(frozen=True)
class Alternatives:
    """One requirement that any of these skills meets: "PostgreSQL or MySQL"."""
    keys: tuple[str, ...]
    source: str
    need: Need


@dataclass
class JobRequirements:
    skills: list[RequiredSkill] = field(default_factory=list)
    alternatives: list[Alternatives] = field(default_factory=list)
    minimum_years: Decimal | None = None
    minimum_years_source: str | None = None
    relevant_text: str = ""  # The job without company boilerplate


# --- Headings ------------------------------------------------------------------

_IGNORED = "ignored"
_HEADINGS = {
    Need.REQUIRED: "requirements, required, required skills, required qualifications, required experience, "
                   "key requirements, job requirements, minimum requirements, minimum qualifications, "
                   "basic qualifications, essential skills, essential, must have, must haves, must have skills, "
                   "mandatory skills, what you need, what youll need, what you must have, what we require",
    Need.PREFERRED: "preferred, preferred skills, preferred qualifications, preferred experience, nice to have, "
                    "nice to haves, nice to have skills, good to have, good to have skills, bonus, bonus points, "
                    "bonus skills, desirable, desirable skills, desired skills, desired qualifications, "
                    "additional qualifications, optional, optional skills, pluses, extra credit",
    Need.ASSUMED: "qualifications, skills, technical skills, key skills, skills and qualifications, "
                  "skills and experience, experience, tech stack, our tech stack, technologies, tools, "
                  "responsibilities, key responsibilities, roles and responsibilities, duties, about the role, "
                  "about the job, the role, role overview, job description, job summary, overview, summary, "
                  "what youll do, what you will do, what youll bring, what you bring, about you, who you are, "
                  "what were looking for, what we are looking for, soft skills, education",
    _IGNORED: "about us, about the company, about our company, company overview, company description, who we are, "
              "our company, our story, our mission, our values, our culture, benefits, perks, "
              "perks and benefits, benefits and perks, what we offer, we offer, why join us, compensation, "
              "salary, compensation and benefits, how to apply, application process, equal opportunity, "
              "equal opportunity employer, equal employment opportunity, diversity and inclusion, disclaimer",
}
_KIND_BY_HEADING = {name.strip(): kind for kind, names in _HEADINGS.items() for name in names.split(",")}
_LEGAL_NOTICE = re.compile(
    r"\bequal[- ](?:employment[- ])?opportunity\b|\bwithout regard to\b|\bprivacy policy\b", re.IGNORECASE)


# "one of the following", but not "one of the largest" or "one of our teams".
_ONE_OF = re.compile(
    r"\b(?:one(?:\s+or\s+more)?|any(?:\s+one)?)\s+of\b(?!\s+(?:the(?!\s+following)|our|your|an?)\b)",
    re.IGNORECASE,
)
_ONE_OF_LEAD_IN = re.compile(r"[\w\s-]{0,50}[:(]?\s{0,5}")  # "these languages: "


def _heading_kind(text: str):
    if len(text) > 60:
        return None
    key = re.sub(r"[^a-z ]", "", text.lower().replace("&", "and").replace("-", " "))
    return _KIND_BY_HEADING.get(" ".join(key.split()))


def _relevant_lines(text: str) -> Iterator[tuple[str, object, bool, bool]]:
    """Yield (line, section kind, is a heading, is a bullet), leaving out company boilerplate."""
    lines = text.split("\n")
    kind = Need.ASSUMED
    for index, raw in enumerate(lines):
        line = raw.removeprefix(BULLET).strip()
        if not line:
            continue
        heading = _heading_kind(line)
        if heading is not None:
            kind = heading
            if kind != _IGNORED:
                yield line, kind, True, False
            continue
        if _is_unknown_heading(lines, index, after_ignored=kind == _IGNORED):
            kind = Need.ASSUMED
        label, colon, rest = line.partition(":")
        label_kind = _heading_kind(label) if colon and rest.strip() else None
        line_kind = label_kind or kind  # "Nice to have: Docker" covers its own line only.
        if line_kind != _IGNORED and not _LEGAL_NOTICE.search(line):
            yield line, line_kind, False, raw.startswith(BULLET)


def _is_unknown_heading(lines: list[str], index: int, after_ignored: bool) -> bool:
    """A heading that is not in the list still ends the section before it."""
    line = lines[index]
    if line.startswith(BULLET) or len(line) > 60 or line.endswith((".", ",", ";")) or _ONE_OF.search(line):
        return False
    following = next((other for other in lines[index + 1:index + 3] if other), "")
    starts_block = index > 0 and not lines[index - 1]
    return line.endswith(":") or following.startswith(BULLET) or (after_ignored and starts_block)


# --- Required or preferred -----------------------------------------------------

_SENTENCE_END = re.compile(r"(?<=[.!?])(?<!e\.g\.)(?<!i\.e\.)\s+(?=[A-Z])")
_CLAUSE_END = re.compile(r"[;()]|\s-\s|,?\s+(?:but|while|whereas|although)\s", re.IGNORECASE)
_MARKER = re.compile(
    r"""
    (?P<none_span>\bno\b[^.;,:]{0,80}?\b(?:needed|required|necessary|expected|mandatory|assumed)\b)
    |(?P<none_prefix>(?:\bnot|n['’]t|\bno)\s+need(?:\s+to\s+know)?\b|\bnot\s+looking\s+for\b
        |(?:\bnot|n['’]t)\s+use\b)
    |(?P<none>(?:\bnot|n['’]t)\s+(?:strictly\s+|necessarily\s+)?
        (?:required|needed|necessary|mandatory|essential|expected|a\s+must)\b)
    |(?P<preferred_prefix>\b(?:nice|good|great)[- ]to[- ]haves?\b|\bideally\b|\bpreferably\b
        |\bbonus\s+(?:points|if|for)\b|\b(?:preferred|bonus|desired|desirable|optional)\s*:)
    |(?P<preferred>\bpreferred\b|\bpreferable\b|\bdesirable\b|\bdesired\b|\badvantageous\b|\bbeneficial\b
        |\boptional\b|\b(?:an|added)\s+advantage\b|\ba\s+(?:\w+\s+)?(?:plus|bonus)\b(?!\s+years))
    |(?P<required>\b(?:is|are)\s+(?:a\s+)?must\b|\ba\s+must\b|(?<!as\s)\brequired\b(?!\s*:)|\bmandatory\b
        |\bessential\b)
    |(?P<required_prefix>\bmust(?:[- ]haves?)?\b|\b(?:required|requirements?)\s*:)
    """,
    re.IGNORECASE | re.VERBOSE,
)
_REJECTED_BEFORE = re.compile(r"\b(?:not|rather\s+than|instead\s+of|other\s+than|migrat\w+\s+from)\s+$", re.IGNORECASE)
_PLURAL = re.compile(r"\b(?:are|both|all)\b", re.IGNORECASE)
_NEEDS = {"none": Need.NOT_NEEDED, "preferred": Need.PREFERRED, "required": Need.REQUIRED}


def _needs(sentence: str, mentions: list[SkillMatch], default: Need) -> dict[SkillMatch, Need]:
    """Decide what the wording of one sentence says about each skill in it."""
    needs = dict.fromkeys(mentions, default)
    if not mentions:
        return needs
    markers = list(_MARKER.finditer(sentence))
    breaks = [match.span() for match in _CLAUSE_END.finditer(sentence)]
    after_skills: list[tuple[Need, list[SkillMatch]]] = []
    previous_end = 0
    for position, marker in enumerate(markers):
        name, _, style = marker.lastgroup.partition("_")
        need = _NEEDS[name]
        start, end = marker.span()
        if style == "span":  # "no Java experience needed"
            after_skills.append((need, [m for m in mentions if start <= m.start and m.end <= end]))
            previous_end = end
            continue
        in_brackets = sentence[:start].rstrip().endswith("(") and sentence[end:].lstrip().startswith(")")
        reach = sentence.rstrip()[:-1].rfind("(", 0, start) if in_brackets else start
        clause_start = max([previous_end, *(b for _, b in breaks if b <= reach)])
        before = [m for m in mentions if clause_start <= m.start and m.end <= reach]
        after = [m for m in mentions if m.start >= end]
        if not in_brackets and after and (style == "prefix" or not before):
            stop = markers[position + 1].start() if position + 1 < len(markers) else len(sentence)
            if need is Need.NOT_NEEDED:
                stop = min([stop, *(a for a, _ in breaks if a >= end), *_find(sentence, ",", end)])
            for mention in after:
                if mention.start < stop:
                    needs[mention] = need
        elif before:
            after_skills.append((need, before[-1:] if in_brackets else _described(
                sentence, before, clause_start, start, need)))
        elif after_skills and after_skills[-1][0] is Need.NOT_NEEDED:
            after_skills.append((need, after_skills[-1][1]))  # "Java is not required but a plus"
        previous_end = end
    # "Docker is a plus" is more specific than "must have" earlier in the sentence.
    for need, described in after_skills:
        needs.update(dict.fromkeys(described, need))
    for mention in mentions:
        if _REJECTED_BEFORE.search(sentence[max(0, mention.start - 30):mention.start]):
            needs[mention] = Need.NOT_NEEDED
    return needs


def _find(text: str, value: str, start: int) -> list[int]:
    position = text.find(value, start)
    return [position] if position != -1 else []


def _described(sentence: str, before: list[SkillMatch], start: int, end: int, need: Need) -> list[SkillMatch]:
    """Find which skills "... is a plus" refers to: the last item, or the whole list it ends."""
    if need is Need.REQUIRED or _PLURAL.search(sentence, before[-1].end, end):
        return before
    last_comma = sentence.rfind(",", start, before[-1].start)
    if last_comma == -1:
        return before
    # "Docker, Kubernetes preferred" is one list; "Built with Python, Docker preferred" is not.
    names = sentence[start:last_comma]
    for mention in before:
        names = names.replace(mention.text, "")
    if not re.sub(r"\b(?:and|or)\b|[\s,/]", "", names):
        return before
    return [mention for mention in before if mention.start > last_comma]


# --- Alternatives --------------------------------------------------------------

_OR = re.compile(r"\s*[,(]?\s*(?:and\s*/\s*)?\bor\s+", re.IGNORECASE)
_COMMA = re.compile(r"\s*,\s*")
_SLASH = re.compile(r"\s*/\s*")
_AND = re.compile(r"\s*,?\s*(?:\band\b|&)\s*", re.IGNORECASE)


def _alternatives(sentence: str, mentions: list[SkillMatch], matcher: SkillMatcher) -> list[list[SkillMatch]]:
    """Group skills that the sentence offers as a choice.

    "A or B" and "one of A, B and C" are clear. A slash is not: "React/Angular" is a choice
    but "HTML/CSS" is a list, so it only counts between skills of the same family.
    """
    if len(mentions) < 2:
        return []
    skills = [matcher.skills[mention.key] for mention in mentions]
    gaps = [sentence[a.end:b.start] for a, b in zip(mentions, mentions[1:])]
    joined = [
        bool(_OR.fullmatch(gap) or (_SLASH.fullmatch(gap) and a.family and a.family == b.family))
        for gap, a, b in zip(gaps, skills, skills[1:])
    ]
    for index in range(len(gaps) - 2, -1, -1):
        # "MySQL, MariaDB or SQLite" is one choice, but Python stays out of "Python, MySQL or SQLite".
        if joined[index + 1] and _COMMA.fullmatch(gaps[index]) and _same_category(skills[index:index + 2]):
            joined[index] = True

    for opening in _ONE_OF.finditer(sentence):
        first = next((i for i, m in enumerate(mentions) if m.start >= opening.end()), None)
        if first is None or not _ONE_OF_LEAD_IN.fullmatch(sentence, opening.end(), mentions[first].start):
            continue
        seen_or = False
        for index in range(first, len(gaps)):
            is_or = _OR.fullmatch(gaps[index]) is not None
            is_and = _AND.fullmatch(gaps[index]) is not None
            listed = is_or or _COMMA.fullmatch(gaps[index]) or _SLASH.fullmatch(gaps[index])
            # "one of Python or Java, and SQL": the choice ended before "and".
            if seen_or or not (listed or (is_and and _same_category(skills[index:index + 2]))):
                break
            joined[index] = True
            seen_or = is_or or is_and

    groups, current = [], [mentions[0]]
    for is_joined, mention in zip([*joined, False], [*mentions[1:], None]):
        if is_joined:
            current.append(mention)
        else:
            groups.append(current)
            current = [mention]
    return [group for group in groups if len({mention.key for mention in group}) > 1]


def _same_category(skills) -> bool:
    return len({skill.category for skill in skills}) == 1


def _opens_choice(line: str) -> bool:
    """"Experience with one of the following:", with the options on the next lines."""
    return line.endswith(":") and any(
        _ONE_OF_LEAD_IN.fullmatch(line, match.end()) for match in _ONE_OF.finditer(line))


def _is_bare_item(line: str, mentions: list[SkillMatch]) -> bool:
    for mention in mentions:
        line = line.replace(mention.text, "")
    return bool(mentions) and not re.sub(r"\bor\b|[\s,/;.()]", "", line)


def _apply_alternatives(
    groups: list[tuple[list[str], Need, str]], best: dict[str, RequiredSkill], alone: dict[str, Need]
) -> list[Alternatives]:
    """Keep real choices, and give every option the need of its group."""
    kept: dict[frozenset, Alternatives] = {}
    settled, optional = set(), set()
    for keys, need, source in groups:
        keys = tuple(key for key in dict.fromkeys(keys) if best[key].need is not Need.NOT_NEEDED)
        if any(alone.get(key) is Need.REQUIRED for key in keys):
            # "PostgreSQL is required" elsewhere settles "PostgreSQL or MySQL".
            settled.update(keys)
        elif len(keys) > 1:
            known = kept.get(frozenset(keys))
            if known is None or _STRENGTH[need] > _STRENGTH[known.need]:
                kept[frozenset(keys)] = Alternatives(keys, source, need)
            optional.update(keys)
    for key in settled - optional - set(alone):
        del best[key]
    # A skill in two choices takes the clearer need, so the strongest group is applied last.
    for group in sorted(kept.values(), key=lambda group: _STRENGTH[group.need]):
        for key in group.keys:
            old = best[key]
            best[key] = RequiredSkill(key, old.text, old.source, group.need, None)
    return list(kept.values())


# --- Years ---------------------------------------------------------------------

_WORD_NUMBERS = {word: number for number, word in enumerate(
    "one two three four five six seven eight nine ten".split(), start=1)}
_NUMBER = rf"(?:\d{{1,2}}(?:\.\d)?|{'|'.join(_WORD_NUMBERS)})"
_YEARS = re.compile(
    rf"(?<![\w.])(?P<low>{_NUMBER})\s?(?:\+|plus|or\s+more)?\s?(?:(?:-|to)\s?{_NUMBER}\s?\+?\s?)?"
    r"(?:years?|yrs?)\b",
    re.IGNORECASE,
)
_NOT_A_REQUIREMENT = re.compile(
    r"\bin\s+business\b|\bcombined\b|\bcollective\b|\byears?\s+(?:ago|old)\b|\bfounded\b|\bsince\s+\d{4}\b"
    r"|\bwe(?:\s+have|\s+bring|['’]ve)\b|\bour\s+(?:team|company|firm|founders?|engineers|people|clients|history)\b"
    r"|,\s+we\b|\bhistory\s+of\b|\bpast\s+(?:\w+\s+)?years?\b",
    re.IGNORECASE,
)
_EXPERIENCE = re.compile(r"\bexp(?:erience|erienced)?\b", re.IGNORECASE)


@dataclass(frozen=True)
class _Years:
    value: Decimal
    skills: tuple[SkillMatch, ...]


def _years(sentence: str, mentions: list[SkillMatch]) -> list[_Years]:
    if _NOT_A_REQUIREMENT.search(sentence):
        return []
    found = []
    matches = list(_YEARS.finditer(sentence))
    for position, match in enumerate(matches):
        low = match["low"].lower()
        value = Decimal(_WORD_NUMBERS.get(low, low))
        if not 0 < value <= MAX_YEARS:
            continue
        limit = matches[position + 1].start() if position + 1 < len(matches) else len(sentence)
        # "3+ years of Python and Django, strong communication" ends at the comma.
        clause = re.compile(r"[,;()]").search(sentence, match.end())
        clause_end = min(limit, clause.start() if clause else limit)
        skills = [m for m in mentions if match.end() <= m.start < clause_end]
        if not skills:  # "Python (3+ years)", "Python: 3 years"
            skills = [m for m in mentions if re.fullmatch(r"\s*[(:-]\s*", sentence[m.end:match.start()][:10])]
        nearby = sentence[max(0, match.start() - 40):match.start()] + " | " + sentence[match.end():match.end() + 80]
        if skills or _EXPERIENCE.search(nearby):
            found.append(_Years(value, tuple(skills)))
    # "3 years with a Master's or 5 with a Bachelor's experience": the lower bar is enough.
    if len(found) > 1 and re.search(r"\bor\b(?!\s+more)", sentence[matches[0].end():matches[-1].start()], re.I):
        found = [min(found, key=lambda item: item.value)]
    return found


# --- Entry point ---------------------------------------------------------------

def read_requirements(text: str, matcher: SkillMatcher) -> JobRequirements:
    """Read cleaned job text (see ai.parsing.clean). The caller limits its length."""
    result = JobRequirements()
    best: dict[str, RequiredSkill] = {}
    skill_years: dict[str, Decimal] = {}
    general: list[tuple[Decimal, str]] = []
    from_skills: list[tuple[Decimal, str]] = []
    kept = []
    groups: list[tuple[list[str], Need, str]] = []
    alone: dict[str, Need] = {}  # The clearest mention of a skill outside any choice
    choice: tuple[list[str], Need, str] | None = None  # Open while its options are being listed
    for line, kind, is_heading, is_bullet in _relevant_lines(text):
        kept.append(line)
        if is_heading:
            choice = None
            continue
        if _opens_choice(line):
            choice = ([], kind, line[:MAX_SOURCE_CHARS])
            groups.append(choice)
        elif choice:
            options = matcher.find({SKILLS_SECTION: line})
            known = [matcher.skills[key] for key in [*choice[0][:1], *(m.key for m in options)]]
            if not (is_bullet and _is_bare_item(line, options) and _same_category(known)):
                choice = None
        for sentence in _SENTENCE_END.split(line):
            # Bullets and labelled lines in a job are lists of skills, as in a resume.
            mentions = matcher.find({SKILLS_SECTION: sentence})
            source = sentence.strip()[:MAX_SOURCE_CHARS]
            needs = _needs(sentence, mentions, kind)
            in_choice = set()
            if choice and mentions:
                choice[0].extend(mention.key for mention in mentions)
                in_choice.update(mentions)
            else:
                for group in _alternatives(sentence, mentions, matcher):
                    strongest = max((needs[m] for m in group), key=_STRENGTH.get)
                    groups.append(([m.key for m in group], strongest, source))
                    in_choice.update(group)
            for mention, need in needs.items():
                if mention not in in_choice and _STRENGTH[need] >= _STRENGTH[alone.get(mention.key, Need.ASSUMED)]:
                    alone[mention.key] = need
            for mention, need in needs.items():
                current = best.get(mention.key)
                if current is None or _STRENGTH[need] > _STRENGTH[current.need]:
                    best[mention.key] = RequiredSkill(mention.key, mention.text, source, need, None)

            optional = kind is Need.PREFERRED or any(
                m.lastgroup.startswith("preferred") for m in _MARKER.finditer(sentence))
            for years in _years(sentence, mentions):
                wanted = [m for m in years.skills if needs[m] is not Need.NOT_NEEDED]
                for mention in wanted:
                    skill_years[mention.key] = max(years.value, skill_years.get(mention.key, years.value))
                if not optional and (wanted or not years.skills):
                    (from_skills if years.skills else general).append((years.value, source))

    result.alternatives = _apply_alternatives(groups, best, alone)
    result.skills = [
        RequiredSkill(s.key, s.text, s.source, s.need, skill_years.get(s.key))
        for s in best.values() if s.need is not Need.NOT_NEEDED
    ]
    # "5 years of Python" also means at least five years overall.
    if stated := general or from_skills:
        result.minimum_years, result.minimum_years_source = max(stated, key=lambda item: item[0])
    result.relevant_text = "\n".join(kept)
    return result
