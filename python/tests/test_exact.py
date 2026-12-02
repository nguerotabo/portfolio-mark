"""The arithmetic rules from the spec's Money section, on their own."""

from __future__ import annotations

from fractions import Fraction

import pytest

from verifier.compare import check_expected, check_same, first_difference
from verifier.engine import cents
from verifier.reader import parse_number


def test_numbers_come_from_text() -> None:
    assert parse_number("185.8904") == Fraction(1858904, 10000)
    assert parse_number("185.8904") != Fraction(185.8904)


@pytest.mark.parametrize(
    ("dollars", "expected"),
    [
        (Fraction(125, 1000), 12),  # 12.5 cents -> 12
        (Fraction(135, 1000), 14),  # 13.5 cents -> 14
        (Fraction(-125, 1000), -12),
        (Fraction(-135, 1000), -14),
        (Fraction(1, 1000), 0),
        (Fraction(7, 1), 700),
    ],
)
def test_round_half_to_even(dollars: Fraction, expected: int) -> None:
    assert cents(dollars) == expected


def test_compare_ignores_messages_but_not_codes_or_fields() -> None:
    error = {"error": {"code": "cash", "fields": {"row": 2, "gap": 50}, "message": "a"}}
    same = {"error": {"code": "cash", "fields": {"row": 2, "gap": 50}, "message": "b"}}
    other_field = {"error": {"code": "cash", "fields": {"row": 3, "gap": 50}, "message": "a"}}
    other_code = {"error": {"code": "type", "fields": {"row": 2, "gap": 50}, "message": "a"}}
    assert check_same(error, same) is None
    assert check_same(error, other_field) is not None
    assert check_same(error, other_code) is not None


def test_expected_holds_only_the_fields_it_checks() -> None:
    actual = {"headline": 5, "paths": {"account": 1}, "warnings": []}
    assert check_expected({"headline": 5}, actual) is None
    assert check_expected({"headline": 6}, actual) is not None
    assert check_expected({"picks": []}, actual) is not None


def test_a_bool_is_not_a_number() -> None:
    assert first_difference(1, True) is not None
