"""Report comparison, shared by the pytest fixture runner and `scripts/compare`.

Errors and warnings are compared by code and fields, never by wording, so `message` is dropped
from both before anything is compared.
"""

from __future__ import annotations

import copy
from typing import Any


def normalize(report: dict[str, Any]) -> dict[str, Any]:
    """A copy of the report without any `message` on its error or its warnings."""
    clean = copy.deepcopy(report)
    if isinstance(clean.get("error"), dict):
        clean["error"].pop("message", None)
    for warning in clean.get("warnings") or []:
        if isinstance(warning, dict):
            warning.pop("message", None)
    return clean


def _show(value: Any) -> str:
    return repr(value)


def first_difference(expected: Any, actual: Any, path: str = "") -> str | None:
    """The first place two JSON values differ, as `path: expected X, got Y`. None when equal.

    Dict keys and list lengths must match exactly. A bool never equals a number.
    """
    where = path or "(report)"
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in expected:
            if key not in actual:
                return f"{path}.{key}: expected {_show(expected[key])}, got nothing".lstrip(".")
            found = first_difference(expected[key], actual[key], f"{path}.{key}".lstrip("."))
            if found:
                return found
        for key in actual:
            if key not in expected:
                return f"{path}.{key}: expected nothing, got {_show(actual[key])}".lstrip(".")
        return None
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            return f"{where}: expected {len(expected)} items, got {len(actual)}"
        for index, (left, right) in enumerate(zip(expected, actual, strict=True)):
            found = first_difference(left, right, f"{path}[{index}]")
            if found:
                return found
        return None
    if isinstance(expected, bool) or isinstance(actual, bool):
        same = type(expected) is type(actual) and expected == actual
    elif isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        same = expected == actual
    else:
        same = type(expected) is type(actual) and expected == actual
    if same:
        return None
    return f"{where}: expected {_show(expected)}, got {_show(actual)}"


def check_expected(expected: dict[str, Any], actual: dict[str, Any]) -> str | None:
    """An `expected.json` holds only the fields its case checks. Each top-level key it holds must
    match the report exactly; the report's other top-level keys are not checked."""
    expected, actual = normalize(expected), normalize(actual)
    for key, value in expected.items():
        if key not in actual:
            return f"{key}: expected {_show(value)}, got nothing"
        found = first_difference(value, actual[key], key)
        if found:
            return found
    return None


def check_same(first: dict[str, Any], second: dict[str, Any]) -> str | None:
    """Two engines on one case: every field must match."""
    return first_difference(normalize(first), normalize(second))
