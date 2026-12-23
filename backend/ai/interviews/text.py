"""Text helpers for interviews."""
import re

_CONTACT = re.compile(
    r"\S+@\S+"
    r"|(?:https?://|www\.)\S+"
    r"|(?:linkedin|github|gitlab)\.com\S*"
    r"|\+?\d(?:[\s().-]*\d){8,}",
    re.IGNORECASE)
_SAME = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-"})


def remove_contact_details(text: str, name: str | None = None) -> str:
    """Take out emails, links, phone numbers and the person's name before text goes to the model."""
    text = _CONTACT.sub("[removed]", text)
    if name and name.strip():
        text = re.sub(rf"\b{re.escape(name.strip())}\b", "[removed]", text, flags=re.IGNORECASE)
    return text


def normalize(text: str) -> str:
    """Ignore differences in case, spacing and typographic marks."""
    return " ".join(text.translate(_SAME).casefold().split())


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:['+#.-][^\W_]+)*[+#]*", normalize(text))
