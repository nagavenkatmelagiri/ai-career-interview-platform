"""Rule-based extraction of structured data from resume sections.

Values that cannot be identified are None or empty. Nothing is guessed silently:
each entry keeps its original heading text so it can be checked.
"""
import re
from datetime import date

from ai.parsing.clean import BULLET
from ai.parsing.dates import find_date_range, total_months
from ai.parsing.sections import HEADER

# The lookbehind keeps matching linear on long unbroken strings.
_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<![\w/.-])\+?\(?\d[\d\s().-]{8,18}\d(?![\w/])")
_URL = re.compile(r"(?:https?://|www\.)[^\s|,;<>]+|\b(?:linkedin\.com|github\.com|gitlab\.com)/[^\s|,;<>]+", re.I)
_ROLE = re.compile(
    r"\b(?:engineer|developer|intern|internship|analyst|scientist|manager|consultant|architect|designer|"
    r"administrator|lead|director|associate|assistant|specialist|tester|programmer|trainee|researcher|"
    r"coordinator|executive|officer|teacher|lecturer|professor|instructor|freelancer|founder|head|"
    r"student|devops|technician|accountant|writer|editor|recruiter|supervisor)\b", re.I)
_INSTITUTION = re.compile(r"\b(?:university|college|institute|school|academy|vidyalaya|polytechnic|IIT|NIT|IIIT|BITS)\b", re.I)
_DEGREE = re.compile(
    r"\b(?:bachelor|master|doctor|diploma|associate degree|ph\.?\s?d|b\.?\s?tech|m\.?\s?tech|b\.?\s?sc|m\.?\s?sc|"
    r"b\.?\s?com|m\.?\s?com|bca|mca|bba|mba|b\.e\.?|m\.e\.?|b\.a\.?|m\.a\.?|b\.s\.?|m\.s\.?|"
    r"higher secondary|senior secondary|intermediate|hsc|ssc|class (?:x|xii|10|12)|1[02]th)(?![\w])", re.I)
_GRADE = re.compile(r"\b(?:c?gpa|percentage|score|grade)\b\s*[:\-]?\s*(\d{1,3}(?:\.\d+)?\s*(?:/\s*\d+(?:\.\d+)?|%)?)", re.I)
_PERCENT = re.compile(r"\b(\d{2}(?:\.\d+)?\s*%)")
_GPA_LAST = re.compile(r"\b(\d{1,2}(?:\.\d+)?(?:\s*/\s*\d+)?)\s*c?gpa\b", re.I)
# Text between separators, keeping parentheses whole: "AWS (EC2, S3)". The length
# limit keeps matching linear when brackets are never closed.
_SKILL = re.compile(r"(?:\([^()]{0,100}\)|[^,;|•])+")
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")


def extract_structure(sections: dict[str, list[str]], links: list[str], today: date) -> dict:
    experience, months = _experience(sections.get("experience", []), today)
    return {
        "contact": _contact(sections, links),
        "summary": " ".join(_strip_bullet(x) for x in sections.get("summary", [])) or None,
        "experience": experience,
        "total_experience_months": months,
        "education": _education(sections.get("education", [])),
        "projects": _projects(sections.get("projects", [])),
        "skills": _skills(sections.get("skills", [])),
        "certifications": _items(sections.get("certifications", [])),
        "coursework": _skills(_items(sections.get("coursework", []))),
        "coding_practice": _items(sections.get("coding_practice", [])),
        "achievements": _items(sections.get("achievements", [])),
        "languages": _skills(sections.get("languages", [])),
    }


def _strip_bullet(line: str) -> str:
    return line.removeprefix(BULLET)


def _trim(text: str) -> str:
    """Strip separators and brackets left over from splitting, but keep "(MPC)"."""
    text = text.strip(" ,|")
    if text.count("(") != text.count(")") or re.fullmatch(r"\([^()]*\)", text):
        text = text.strip(" ,()")
    return text


def _items(lines: list[str]) -> list[str]:
    """Rejoin wrapped lines and return one string per item."""
    has_bullets = any(line.startswith(BULLET) for line in lines)
    longest = max(map(len, lines), default=0)
    items: list[str] = []
    previous = ""
    for line in lines:
        # A line continues the previous one if it starts in lowercase, or if the
        # previous line was full width and nothing marks this one as a new item.
        wrapped = line[0].islower() or (longest >= 70 and len(previous) >= 0.8 * longest)
        if items and not line.startswith(BULLET) and (wrapped or (has_bullets and previous.endswith(","))):
            items[-1] += " " + line
        else:
            items.append(_strip_bullet(line))
        previous = line
    return items


# --- Contact -----------------------------------------------------------------

def _contact(sections: dict[str, list[str]], links: list[str]) -> dict:
    everything = [line for lines in sections.values() for line in lines]
    top = sections[HEADER] + sections.get("contact", [])
    # Prefer the top of the resume: references also contain emails and numbers.
    email = _first(_EMAIL, top) or _first(_EMAIL, [x for x in links if x.startswith("mailto:")]) \
        or _first(_EMAIL, everything)
    urls = [u.rstrip(".)/") for line in everything for u in _URL.findall(line)]
    urls += [u.rstrip("/") for u in links if u.lower().startswith(("http://", "https://"))]
    linkedin = next((u for u in urls if "linkedin.com/" in u.lower()), None)
    github = next((u for u in urls if "github.com/" in u.lower()), None)
    return {
        "name": _name(sections[HEADER]),
        "email": email,
        "phone": _phone(top) or _phone(everything),
        "linkedin": linkedin,
        "github": github,
        "other_links": [u for u in dict.fromkeys(urls)
                        if not re.search(r"(?:linkedin|github)\.com/", u, re.I)],
    }


def _first(pattern: re.Pattern, lines: list[str]) -> str | None:
    return next((m[0] for line in lines if (m := pattern.search(line))), None)


def _phone(lines: list[str]) -> str | None:
    for line in lines:
        for match in _PHONE.finditer(line):
            digits = re.sub(r"\D", "", match[0])
            if 10 <= len(digits) <= 15 and not find_date_range(match[0]):
                return match[0].strip()
    return None


def _name(header: list[str]) -> str | None:
    for line in header[:5]:
        candidate = re.split(r"\s*[|,•]\s*|\s+-\s+", line)[0].strip()
        words = candidate.split()
        if (
            2 <= len(words) <= 5
            and all(re.fullmatch(r"[^\W\d_][^\W\d_.'\-]*(?:[.'\-][^\W\d_]*)*", w) for w in words)
            and words[0][0].isupper() and words[-1][0].isupper()
            and not _ROLE.search(candidate)
            and candidate.lower() not in ("curriculum vitae", "resume cv")
        ):
            return candidate.title() if candidate.isupper() else candidate
    return None


# --- Experience --------------------------------------------------------------

def _experience(lines: list[str], today: date) -> tuple[list[dict], int]:
    dated = [
        (i, r) for i, line in enumerate(lines)
        if not line.startswith(BULLET) and len(line) <= 150 and (r := find_date_range(line))
    ]
    if not dated:
        return [], 0

    # Resumes use one layout throughout, so the number of heading lines above the
    # first date tells us where every later entry begins.
    lines_above = min(dated[0][0], 2)
    starts = []
    for index, _ in dated:
        start = index
        floor = starts[-1][1] + 1 if starts else 0
        while start > floor and index - start < lines_above and not lines[start - 1].startswith(BULLET):
            start -= 1
        starts.append((start, index))

    entries = []
    for n, ((start, date_index), (_, dates)) in enumerate(zip(starts, dated, strict=True)):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(lines)
        date_line = lines[date_index]
        heading = lines[start:date_index]
        heading.append((date_line[:dates.span[0]] + " " + date_line[dates.span[1]:]).strip(" |,()-"))
        heading = [x for x in heading if x]
        body = lines[date_index + 1:end]
        # "Title  2020 - 2021" is usually followed by a line with the company.
        if len(heading) < 2 and len(_heading_parts(heading)) < 2 and body and _looks_like_heading(body[0]):
            heading.append(body.pop(0))
        title, organization = _title_and_organization(heading)
        first, last = dates.month_interval(today)
        entries.append({
            "title": title,
            "organization": organization,
            "heading": " | ".join(heading),
            "start": dates.start,
            "end": dates.end,
            "is_current": dates.is_current,
            "months": max(last - first, 0),
            "description": _items(body),
        })
    return entries, total_months([r for _, r in dated], today)


def _looks_like_heading(line: str) -> bool:
    return not line.startswith(BULLET) and len(line) <= 70 and not line.endswith(".")


def _heading_parts(heading: list[str]) -> list[str]:
    parts = [_trim(p) for line in heading for p in re.split(r"\s*\|\s*|\s+-\s+|,\s+|\s+(?:at|@)\s+", line)]
    return [p for p in parts if p]


def _title_and_organization(heading: list[str]) -> tuple[str | None, str | None]:
    parts = _heading_parts(heading)
    title = next((p for p in parts if _ROLE.search(p)), None)
    organization = next((p for p in parts if p != title), None) if title else None
    return title, organization


# --- Education ---------------------------------------------------------------

def _education(lines: list[str]) -> list[dict]:
    entries: list[dict] = []
    for raw in lines:
        line = _strip_bullet(raw)
        dates = find_date_range(line)
        years = _YEAR.findall(line)
        grade = _GRADE.search(line)
        percent = _PERCENT.search(line) or _GPA_LAST.search(line)
        found = {
            "degree": None, "institution": None,
            "start": dates.start if dates else None,
            "end": dates.end if dates else (years[-1] if years else None),
            "grade": grade[1].strip() if grade else (percent[1].strip() if percent else None),
        }
        text = line[:dates.span[0]] + line[dates.span[1]:] if dates else line
        for part in re.split(r"\s*\|\s*|\s+-\s+|,\s+", text):
            part = _trim(part)
            if not found["degree"] and _DEGREE.search(part):
                found["degree"] = part
            elif not found["institution"] and _INSTITUTION.search(part):
                found["institution"] = part
        # A second degree or institution means a new entry has started.
        if not entries or any(found[k] and entries[-1][k] for k in ("degree", "institution")):
            entries.append({"degree": None, "institution": None, "start": None, "end": None,
                            "grade": None, "text": []})
        entry = entries[-1]
        for key, value in found.items():
            entry[key] = entry[key] or value
        entry["text"].append(line)
    return entries


# --- Projects and skills -----------------------------------------------------

_TITLE, _TECHNOLOGIES, _DETAIL = "title", "technologies", "detail"
_TECHNOLOGY_LABEL = re.compile(
    r"^(?:technologies|technology|tech stack|tech|tools|tools and technologies|stack)(?: used)?\s*:\s*", re.I)
_STATUS = re.compile(
    r"[\s|,(\[-]+(in development|under development|in progress|work in progress|ongoing|completed)[)\]]?$", re.I)
_LINK_LABEL = re.compile(
    r"\s*(?:\s[|-]\s|[|(\[])\s*(code|source code|source|github|repo|repository|demo|live demo|live|website|link)[)\]]?$", re.I)
_SITE = re.compile(
    # A bare "name.io" could be a library such as socket.io, so it needs more to count as a link.
    r"[\s|,(\[]+(https?://\S+?|www\.\S+?|[a-z0-9-]+(?:\.[a-z0-9-]+)*\.com(?:/\S*?)?|"
    r"[a-z0-9-]+(?:\.[a-z0-9-]+)+\.[a-z]{2,}(?:/\S*?)?|[a-z0-9-]+\.[a-z]{2,}/\S*?)[)\]]?$")
_UNFINISHED = re.compile(r"\b(?:and|or|with|using|in|of|for|to|the|a|an|by|on|from|via)$", re.I)


def _projects(lines: list[str]) -> list[dict]:
    projects: list[dict] = []
    for item, kind in _project_lines(lines):
        if kind == _TITLE or not projects:
            projects.append({**_project_title(item), "technologies": [], "description": []})
        elif kind == _TECHNOLOGIES:
            known = projects[-1]["technologies"]
            # The end of a wrapped list can be a single item.
            known += [x for x in _technologies(item) or _skills([item]) if x not in known]
        else:
            projects[-1]["description"].append(item)
    return projects


def _project_title(text: str) -> dict:
    """Separate the name from a status and links, which are often aligned to its right."""
    name, status, links, labels = text, None, [], []
    # The limit is far above any real title and keeps the work bounded.
    while len(name) <= 200:
        if not status and (match := _STATUS.search(name)):
            status = match[1]
        elif match := _LINK_LABEL.search(name):
            labels.insert(0, match[1])
        elif match := _SITE.search(name):
            links.insert(0, match[1])
        else:
            break
        rest = name[:match.start()].rstrip(" |,-")
        if not rest:
            break
        name = rest
    return {"name": name, "status": status, "links": links, "link_labels": labels}


def _project_lines(lines: list[str]):
    """Yield (text, kind) for every project title, technology list and detail."""
    has_bullets = any(line.startswith(BULLET) for line in lines)
    if not has_bullets or lines[0].startswith(BULLET):
        # Bulleted titles, or a PDF that lost its bullet characters.
        previous = None
        for item in _items(lines):
            if previous == _TITLE and _technologies(item):
                previous = _TECHNOLOGIES
            else:
                previous = _TITLE if has_bullets or _looks_like_title(item) else _DETAIL
            yield item, previous
        return

    longest = max(map(len, lines))
    details: list[str] = []
    previous = _DETAIL
    for index, line in enumerate(lines):
        following = lines[index + 1] if index + 1 < len(lines) else ""
        before = lines[index - 1] if index else ""
        if _TECHNOLOGY_LABEL.match(_strip_bullet(line)):
            kind = _TECHNOLOGIES
        elif line.startswith(BULLET):
            kind = _DETAIL
        elif previous == _TITLE and _technologies(line):
            kind = _TECHNOLOGIES
        elif previous == _TECHNOLOGIES and before.endswith(","):
            kind = _TECHNOLOGIES
        elif index == 0 or (not line[0].islower() and (
                _looks_like_title(line)
                or _is_title_by_position(line, following, before.endswith(".") or len(before) < 0.8 * longest))):
            kind = _TITLE
        else:
            kind = _DETAIL

        if kind == _DETAIL:
            details.append(line)
        else:
            yield from ((item, _DETAIL) for item in _items(details))
            details = []
            yield _strip_bullet(line), kind
        previous = kind
    yield from ((item, _DETAIL) for item in _items(details))


def _looks_like_title(line: str) -> bool:
    word = line.split()[0]
    first = re.sub(r"\W", "", word).lower()
    # Descriptions usually open with a past-tense verb ("Built", "Trained"), but not "AI-Assisted".
    is_action = (first.endswith("ed") and "-" not in word) or first in {
        "built", "wrote", "led", "made", "ran", "using", "used", "won", "set", "technologies", "tech", "tools"}
    return _has_title_shape(line) and not is_action


def _has_title_shape(line: str) -> bool:
    return len(line) <= 90 and not line.endswith((".", ","))


def _is_title_by_position(line: str, following: str, previous_ended: bool) -> bool:
    """Recognise "Distributed Cache", which opens like a description, by what surrounds it."""
    if not _has_title_shape(line) or _UNFINISHED.search(line) or not previous_ended:
        return False
    return bool(_STATUS.search(line)) or (not following.startswith(BULLET) and bool(_technologies(following)))


def _technologies(line: str) -> list[str]:
    """Return the items of a line such as "React, Django, Docker", or [] if it is something else."""
    line = _strip_bullet(line)
    label = _TECHNOLOGY_LABEL.match(line)
    if not label and (
        len(line) > 200 or line.endswith(".") or line[0].islower()
        or _ROLE.search(line) or _INSTITUTION.search(line) or _YEAR.search(line) or _URL.search(line)
    ):
        return []
    items = _skills([line[label.end():] if label else line])
    items = [re.sub(r"^and\s+", "", item) for item in items]
    if label:
        return items
    is_list = len(items) >= 2 or line.endswith(",")
    return items if is_list and all(len(item.split()) <= 4 and len(item) <= 40 for item in items) else []


def _skills(lines: list[str]) -> list[str]:
    skills: dict[str, str] = {}  # Lowercase key removes repeats, keeping the first spelling.
    for line in lines:
        # Drop row labels such as "Frameworks:".
        values = re.sub(r"^[^:,|]{1,40}:\s*", "", _strip_bullet(line))
        for value in _SKILL.findall(values):
            value = value.strip(" .")
            if value and len(value) <= 60:
                skills.setdefault(value.lower(), value)
    return list(skills.values())
