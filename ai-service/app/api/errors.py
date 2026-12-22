from __future__ import annotations

from typing import Any


class ServiceError(Exception):
    """Every API error renders as {code, message, requestId, details}."""

    def __init__(self, code: str, message: str, status: int = 400, details: Any = None) -> None:
        super().__init__(message)
        self.code, self.message, self.status, self.details = code, message, status, details
