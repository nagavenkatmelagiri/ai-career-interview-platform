"""Print the parsed result for a local file: python -m ai.parsing resume.pdf"""
import json
import sys
from pathlib import Path

from ai.parsing.errors import ResumeParseError
from ai.parsing.parser import parse_resume

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m ai.parsing <resume.pdf|resume.docx>")
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        result = parse_resume(Path(sys.argv[1]).read_bytes())
    except ResumeParseError as exc:
        sys.exit(f"{exc.code}: {exc.message}")
    print(json.dumps(result.data, indent=2, ensure_ascii=False))
