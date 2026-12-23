"""Normalize extracted text while keeping its line structure."""
import re
import unicodedata

BULLET = "• "
_BULLET_START = re.compile(r"^(?:[•●○▪■□◦‣⁃∙·➢➤►▸❖✓✔*\uf0b7\uf0a7\uf0d8]\s*|[-o]\s+)")
_DASHES = str.maketrans(dict.fromkeys("‐‑‒–—―−", "-"))


def clean_text(text: str) -> str:
    # NFKC expands ligatures ("ﬁ" -> "fi") and turns non-breaking spaces into spaces.
    text = unicodedata.normalize("NFKC", text).translate(_DASHES)
    text = re.sub(r"\r\n?|[\v\f\x85\u2028\u2029]", "\n", text)
    # Drops NUL, zero-width and surrogate characters; PostgreSQL rejects some of them.
    text = "".join(
        ch for ch in text if ch in "\n\t" or unicodedata.category(ch) not in ("Cc", "Cf", "Cs")
    )

    lines: list[str] = []
    pending_bullet = False
    for raw_line in text.split("\n"):
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            if lines and lines[-1]:
                lines.append("")
            continue
        body = _BULLET_START.sub("", line + " ", count=1).strip()
        is_bullet = body != line
        if is_bullet and not body:
            pending_bullet = True  # Some PDFs put the bullet on its own line.
            continue
        lines.append(BULLET + body if is_bullet or pending_bullet else line)
        pending_bullet = False
    return "\n".join(lines).strip()
