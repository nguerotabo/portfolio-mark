"""A refusal stops the whole run and returns one error: a code, named fields, and a message."""

from __future__ import annotations

from typing import Any


class Refusal(Exception):
    def __init__(self, code: str, fields: dict[str, Any], message: str) -> None:
        super().__init__(message)
        self.code = code
        self.fields = fields
        self.message = message

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "fields": self.fields, "message": self.message}
