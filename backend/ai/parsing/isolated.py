"""Read a resume in a separate process, so a hostile file cannot stop or slow the caller.

The process has a time limit and gets no passwords or keys from the environment.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

from ai.parsing.errors import ResumeParseError
from ai.parsing.parser import ParsedResume, parse_resume

TIMEOUT_SECONDS = 30
MAX_MEMORY_BYTES = 1024 ** 3  # Enforced on Linux only; Windows has no simple equivalent.
_BACKEND = Path(__file__).resolve().parents[2]
_SAFE_VARIABLES = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "LANG")


def parse_resume_isolated(data: bytes, timeout: float = TIMEOUT_SECONDS) -> ParsedResume:
    """Like parse_resume(), but always returns or raises ResumeParseError within the time limit."""
    environment = {name: os.environ[name] for name in _SAFE_VARIABLES if name in os.environ}
    try:
        process = subprocess.run(
            [sys.executable, "-m", "ai.parsing.isolated"], input=data, capture_output=True, timeout=timeout,
            cwd=_BACKEND, env=environment, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as exc:
        raise ResumeParseError("too_complex", "The file took too long to read. Save it again as a simple PDF.") from exc
    try:
        reply = json.loads(process.stdout)
    except ValueError as exc:  # It crashed or ran out of memory.
        raise ResumeParseError("corrupt_file", "The file is damaged and could not be read.") from exc
    if "error" in reply:
        raise ResumeParseError(reply["error"]["code"], reply["error"]["message"])
    return ParsedResume(reply["text"], reply["data"])


def _main() -> None:
    try:
        import resource  # Not available on Windows.

        resource.setrlimit(resource.RLIMIT_AS, (MAX_MEMORY_BYTES, MAX_MEMORY_BYTES))
    except ImportError:
        pass
    try:
        parsed = parse_resume(sys.stdin.buffer.read())
        reply = {"text": parsed.text, "data": parsed.data}
    except ResumeParseError as exc:
        reply = {"error": {"code": exc.code, "message": exc.message}}
    sys.stdout.write(json.dumps(reply))  # ASCII only, so the console's encoding does not matter.


if __name__ == "__main__":
    _main()
