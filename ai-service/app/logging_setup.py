"""Logging with redaction. Message text and audio are never logged."""
from __future__ import annotations

import logging
import re

_REDACT = [
    (re.compile(r"(?i)bearer\s+[\w.\-]+"), "Bearer [redacted]"),
    (re.compile(r"(?i)((?:api[_-]?key|token|subscription-key)[\"'=:\s]+)[\w.\-]{6,}"), r"\1[redacted]"),
    (re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"), "[phone]"),
]


def redact(text: str) -> str:
    for pattern, replacement in _REDACT:
        text = pattern.sub(replacement, text)
    return text


class RedactFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg, record.args = redact(record.getMessage()), ()
        return True


def setup_logging(level: str) -> None:
    handler = logging.StreamHandler()
    handler.addFilter(RedactFilter())
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logging.basicConfig(level=level.upper(), handlers=[handler], force=True)
    logging.getLogger("httpx").setLevel(logging.WARNING)
