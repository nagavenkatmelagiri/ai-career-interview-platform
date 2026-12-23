"""Find date ranges such as "Jan 2020 - Present" and measure them."""
import re
from dataclasses import dataclass
from datetime import date

_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
    r"sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b\.?"
)
_YEAR = r"(?:19|20)\d{2}(?!\d)"
_POINT = rf"(?:{_MONTH},?\s*{_YEAR}|(?:0?[1-9]|1[0-2])\s*/\s*{_YEAR}|{_YEAR})"
_NOW = r"(?:present|current(?:ly)?|now|today|till\s+date|ongoing)\b"
_RANGE = re.compile(
    rf"(?<![\w/])(?P<start>{_POINT}|{_MONTH})\s*(?:-|\bto\b|\buntil\b)\s*(?P<end>{_POINT}|{_NOW})",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class DateRange:
    start: str  # "2020" or "2020-01"
    end: str | None  # None when current
    span: tuple[int, int]  # Position in the line

    @property
    def is_current(self) -> bool:
        return self.end is None

    def month_interval(self, today: date) -> tuple[int, int]:
        """Half-open interval in months. Year-only ranges count from January to January."""
        start = _month_index(self.start)
        if self.end is None:
            return start, max(start, today.year * 12 + today.month)
        return start, _month_index(self.end) + (1 if "-" in self.end else 0)


def _month_index(value: str) -> int:
    year, _, month = value.partition("-")
    return int(year) * 12 + (int(month) - 1 if month else 0)


def _parse_point(text: str) -> tuple[int | None, int | None]:
    year = re.search(_YEAR, text)
    word = re.match(_MONTH, text, re.IGNORECASE)
    number = re.match(r"(\d{1,2})\s*/", text)
    month = _MONTHS.index(text[:3].lower()) + 1 if word else int(number[1]) if number else None
    return (int(year[0]) if year else None), month


def _format(year: int, month: int | None) -> str:
    return f"{year}-{month:02d}" if month else str(year)


def find_date_range(line: str) -> DateRange | None:
    match = _RANGE.search(line)
    if not match:
        return None
    start_year, start_month = _parse_point(match["start"])
    is_current = re.fullmatch(_NOW, match["end"], re.IGNORECASE) is not None
    end_year, end_month = (None, None) if is_current else _parse_point(match["end"])
    start_year = start_year or end_year  # "Jun - Aug 2022"
    if start_year is None or (end_year and (end_year, end_month or 12) < (start_year, start_month or 1)):
        return None
    end = None if is_current else _format(end_year, end_month)
    return DateRange(_format(start_year, start_month), end, match.span())


def total_months(ranges: list[DateRange], today: date) -> int:
    """Total covered months, counting overlapping jobs once."""
    total, covered_until = 0, 0
    for start, end in sorted(r.month_interval(today) for r in ranges):
        start = max(start, covered_until)
        if end > start:
            total += end - start
            covered_until = end
    return total
