"""Every fixture in spec/fixtures, through the Python engine, against its expected.json."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from verifier import run_case
from verifier.compare import check_expected

FIXTURES = Path(__file__).resolve().parents[2] / "spec" / "fixtures"
CASES = sorted(path for path in FIXTURES.iterdir() if (path / "expected.json").is_file())


def test_fixtures_are_found() -> None:
    assert CASES, f"no fixtures under {FIXTURES}"


@pytest.mark.parametrize("case", CASES, ids=lambda path: path.name)
def test_fixture(case: Path) -> None:
    expected = json.loads((case / "expected.json").read_text(encoding="utf-8"))
    actual = run_case(str(case))
    difference = check_expected(expected, actual)
    assert difference is None, f"{case.name}: {difference}"
