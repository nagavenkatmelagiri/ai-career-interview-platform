"""Find known skills in resume text. Framework-independent: skills are passed in as plain data.

Matching is by exact name or alias, so a result always points at words in the text.
Terms that are also ordinary words ("Go", "Excel") need extra evidence; see _is_supported and _is_listed_with.
"""
import re
from bisect import bisect_left
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from ai.parsing.clean import BULLET

SKILLS_SECTION = "skills"
MAX_CONTEXT_CHARS = 300
LINE_WINDOW = 500

# Splitting off every symbol makes "C#/.NET" and "Python3,Django" match reliably;
# spaCy's English tokenizer keeps some of these joined.
_TOKEN = re.compile(r"[^\W_]+|[^\w\s]|_")
# Skill names inside addresses ("github.com/me/django-app") are not evidence of a skill.
_ADDRESS = re.compile(
    r"https?://\S+|www\.\S+|\S+@\S+\.\w+|(?:[\w-]+\.)+(?:com|org|dev|edu|gov|github\.io)\b(?:/\S*)?",
    re.IGNORECASE,
)
# "Tech stack: Go, React" outside the skills section is still a list of skills.
_SKILL_LABEL = re.compile(
    r"\s*(?:•\s*)?(?:key |core )?(?:tech(?:nical|nologies|nology)?|skills?|stack|tools|languages|frameworks|environment)"
    r"\b[^:.]{0,25}:",
    re.IGNORECASE,
)
_ITEM_DELIMITER = re.compile(r"[,;|•:()/]|\s-\s")
_VERSION = re.compile(r"[\s.]*(?:v?\d{1,2}(?:\.\w+)*\+?)?[\s.]*")
_LIST_CONNECTOR = re.compile(r"\s*(?:[,/|;&+(]|,\s*(?:and|or))\s*", re.IGNORECASE)
_WORD_CONNECTOR = re.compile(r"\s+(?:and|or)\s+", re.IGNORECASE)
_WITH = re.compile(r"\s+with\s+", re.IGNORECASE)  # "Go with Python" can be a verb at the start
_USED_WITH = re.compile(r"\b(?:using|in|with|via|on)\s+$", re.IGNORECASE)
# "Proficient in Excel", "knowledge of React". Capitals are still checked.
_EXPERIENCE_WITH = re.compile(
    r"\b(?:experienced?|knowledge|proficien(?:t|cy)|expertise|famili(?:ar|arity)|skilled|fluen(?:t|cy)|years)"
    r"\s+(?:with|in|of|using)\s+$",
    re.IGNORECASE,
)
_SENTENCE_START = re.compile(r"(?:^|[.!?•])\s*$")
_YEAR_NEXT = re.compile(r"\s+(?:19|20)\d{2}\b")
_TECHNICAL_NOUN_NEXT = re.compile(
    r"\s+(?:apis?|apps?|applications|backend|charts|clusters?|components|dashboards?|databases?|developer|"
    r"engineer|formulas|framework|front-?end|functions|hooks|library|macros|methodolog(?:y|ies)|microservices?|"
    r"experience|expertise|knowledge|skills|"
    r"modules|pipelines?|programming|queries|reports|scripts?|scripting|services|spreadsheets?|sprints?|teams?|"
    r"tests|workers?)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SkillTerms:
    key: str  # Returned unchanged in SkillMatch
    name: str
    aliases: tuple[str, ...] = ()
    ambiguous: frozenset[str] = frozenset()  # Names or aliases that are also ordinary words
    category: str = ""
    family: str = ""  # Rivals such as React and Angular share a family


@dataclass(frozen=True)
class SkillMatch:
    key: str
    text: str  # As written in the resume
    section: str
    context: str  # The line it came from
    start: int  # Position in the section's text
    end: int


@dataclass(frozen=True)
class _Candidate:
    key: str
    term: str
    ambiguous: bool
    start: int
    end: int


class SkillMatcher:
    def __init__(self, skills: Iterable[SkillTerms]):
        # Imported lazily: loading spaCy is slow and most Django commands don't need it.
        import spacy
        from spacy.matcher import PhraseMatcher

        self._vocab = spacy.blank("en").vocab
        self._matcher = PhraseMatcher(self._vocab, attr="LOWER")
        self._terms: dict[int, tuple[str, str, bool]] = {}
        self.skills: dict[str, SkillTerms] = {}
        for skill in skills:
            self.skills[skill.key] = skill
            for term in dict.fromkeys([skill.name, *skill.aliases]):
                rule = f"{skill.key}\n{term}"
                self._terms[self._vocab.strings.add(rule)] = (skill.key, term, term in skill.ambiguous or len(term) == 1)
                self._matcher.add(rule, [self._doc(term)[0]])

    def find(self, sections: Mapping[str, str]) -> list[SkillMatch]:
        """Return every mention, in reading order. A skill can appear more than once."""
        return [match for name, text in sections.items() for match in self._find_in_section(name, text)]

    def _doc(self, text: str):
        from spacy.tokens import Doc

        spans = [m.span() for m in _TOKEN.finditer(text)]
        return Doc(self._vocab, words=[text[a:b] for a, b in spans]), spans

    def _find_in_section(self, section: str, text: str) -> list[SkillMatch]:
        original = _join_wrapped_lines(text)
        text = _ADDRESS.sub(lambda m: " " * len(m[0]), original)
        doc, spans = self._doc(text)
        candidates = []
        for rule, first, last in self._matcher(doc):
            key, term, ambiguous = self._terms[rule]
            start, end = spans[first][0], spans[last - 1][1]
            if _same_spelling(text[start:end], term) and _has_clean_edges(text, start, end):
                candidates.append(_Candidate(key, term, ambiguous, start, end))

        candidates = _longest(candidates)
        accepted: set[_Candidate] = set()
        certain: list[int] = []  # Positions of unambiguous skills, in order
        for item in candidates:
            line_start, line_end = _line_bounds(text, item.start, item.end)
            in_list = section == SKILLS_SECTION or bool(_SKILL_LABEL.match(text, line_start, line_end))
            # "ml" and "ts" are only skills in prose when written "ML" and "TS".
            is_clear = not item.ambiguous and (
                in_list or len(item.term) > 2 or text[item.start:item.end] == item.term)
            if is_clear:
                certain.append(item.start)
            if is_clear or (in_list and _is_whole_item(text, item, line_start, line_end)):
                accepted.add(item)

        accepted.update(
            item for item in candidates if item.ambiguous and _is_supported(text, item, certain))
        # An accepted skill supports the next one in a list: "Node, Express and MongoDB".
        # One pass in each direction is enough to reach the ends of any list.
        for ordered in (candidates, candidates[::-1]):
            for neighbour, item in zip(ordered, ordered[1:]):
                if neighbour in accepted and item.ambiguous and _is_listed_with(text, item, neighbour):
                    accepted.add(item)

        return [
            SkillMatch(item.key, original[item.start:item.end], section, _context(original, item), item.start, item.end)
            for item in sorted(accepted, key=lambda item: item.start)
        ]


def _join_wrapped_lines(text: str) -> str:
    """Replace line breaks inside a sentence with spaces, keeping every position the same."""
    return re.sub(r"(?<=,)\n(?!•)|\n(?=[a-z])", " ", text)


def _same_spelling(found: str, term: str) -> bool:
    """Tokens ignore spaces, so rule out "hard. Net" for ".NET" but allow "CI / CD"."""
    def normalize(value):
        return re.sub(r"\s*/\s*", "/", re.sub(r"\s+", " ", value)).casefold()

    return normalize(found) == normalize(term)


def _has_clean_edges(text: str, start: int, end: int) -> bool:
    """Reject a skill that is only part of a longer name, such as "js" in "Three.js"."""
    before, after = text[max(0, start - 40):start], text[end:end + 2]
    if before.endswith("_") or after.startswith(("_", "#", "++")):
        return False
    if not text[start].isalnum() and before[-1:].isalnum():
        return False  # ".NET" in "VB.NET"
    if re.search(r"[^\W\d_][^\W_]*\.$", before) or re.match(r"\.[^\W\d_]", after):
        return False
    if end - start == 1 and (before[-1:] in tuple("&'’-") or after[:1] in tuple("&'’-")):
        return False  # "R&D", "C-level"
    return True


def _longest(candidates: list[_Candidate]) -> list[_Candidate]:
    chosen: list[_Candidate] = []
    taken: set[int] = set()
    for item in sorted(candidates, key=lambda item: (item.start - item.end, item.start)):
        positions = range(item.start, item.end)
        if taken.isdisjoint(positions):
            taken.update(positions)
            chosen.append(item)
    return sorted(chosen, key=lambda item: item.start)


def _line_bounds(text: str, start: int, end: int) -> tuple[int, int]:
    # The window keeps the work linear when a file has no line breaks.
    window_start, window_end = max(0, start - LINE_WINDOW), min(len(text), end + LINE_WINDOW)
    line_start = max(text.rfind("\n", window_start, start) + 1, window_start)
    line_end = text.find("\n", end, window_end)
    return line_start, window_end if line_end == -1 else line_end


def _is_whole_item(text: str, item: _Candidate, line_start: int, line_end: int) -> bool:
    before = _ITEM_DELIMITER.split(text[line_start:item.start])[-1]
    after = _ITEM_DELIMITER.split(text[item.end:line_end])[0]
    return not before.strip() and _VERSION.fullmatch(after) is not None


def _looks_like_name(text: str, item: _Candidate) -> bool:
    """The capitals match and it is not a season ("Spring 2022")."""
    return text[item.start:item.end] == item.term and not _YEAR_NEXT.match(text, item.end)


def _starts_sentence(text: str, item: _Candidate) -> bool:
    """Any word can be capitalized here, so capitals prove nothing: "Excel in Python projects"."""
    line_start, _ = _line_bounds(text, item.start, item.end)
    return _SENTENCE_START.search(text[line_start:item.start]) is not None


def _is_supported(text: str, item: _Candidate, certain: list[int]) -> bool:
    """Decide whether the words around an ambiguous term show that it is a skill."""
    if not _looks_like_name(text, item):
        return False
    if _TECHNICAL_NOUN_NEXT.match(text, item.end):
        return True
    line_start, line_end = _line_bounds(text, item.start, item.end)
    if _EXPERIENCE_WITH.search(text[line_start:item.start]):
        return True
    has_skill_in_line = bisect_left(certain, line_start) < bisect_left(certain, line_end)
    if not has_skill_in_line or _starts_sentence(text, item):
        return False
    is_acronym = len(item.term) > 2 and item.term.isupper()  # "REST", "IAM"
    return is_acronym or _USED_WITH.search(text[line_start:item.start]) is not None


def _is_listed_with(text: str, item: _Candidate, neighbour: _Candidate) -> bool:
    if not _looks_like_name(text, item):
        return False
    first, second = sorted((item, neighbour), key=lambda c: c.start)
    if second.start - first.end > 20:
        return False
    gap = text[first.end:second.start]
    return bool(
        _LIST_CONNECTOR.fullmatch(gap)
        or _WORD_CONNECTOR.fullmatch(gap)
        or (_WITH.fullmatch(gap) and not _starts_sentence(text, item))
    )


def _context(text: str, item: _Candidate) -> str:
    start, end = _line_bounds(text, item.start, item.end)
    if end - start > MAX_CONTEXT_CHARS:
        start = max(start, item.start - MAX_CONTEXT_CHARS // 2)
        end = min(end, start + MAX_CONTEXT_CHARS)
    return text[start:end].removeprefix(BULLET).strip()
