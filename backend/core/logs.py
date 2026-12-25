"""Log formatting that keeps personal data out of log files."""
import logging
import re

_EMAIL = re.compile(r"[^\s@<>()\"'=:,\[\]]+@[^\s@<>()\"',\]]+\.[a-z]{2,}", re.IGNORECASE)
# PostgreSQL repeats the values of a rejected row here.
_ROW_VALUES = re.compile(r"(DETAIL:|CONTEXT:|Failing row contains).*")
_URL_PASSWORD = re.compile(r"(\w+://[^\s:/@]*:)[^\s@]+@")


class PrivateFormatter(logging.Formatter):
    def format(self, record):
        text = _URL_PASSWORD.sub(r"\1[hidden]@", super().format(record))
        return _EMAIL.sub("[email]", _ROW_VALUES.sub(r"\1 [hidden]", text))
