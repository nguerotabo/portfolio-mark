"""Reading rules the fixtures do not reach: unreadable cells, any MoneyMovement, a refund."""

from __future__ import annotations

from pathlib import Path

import pytest

from verifier import run_case

HEADER = (
    "effective_date,effective_time,settlement_date,account_id,account_type,"
    "activity_type,activity_sub_type,description,direction,symbol,name,currency,"
    "quantity,unit_price,commission,net_cash_amount"
)
OLDER_HEADER = (
    "transaction_date,account_id,activity_type,activity_sub_type,symbol,currency,"
    "quantity,unit_price,net_cash_amount"
)


def read(tmp_path: Path, *rows: str, header: str = HEADER) -> dict:
    """A case with no run.json only reads, so the report is the activities or a refusal."""
    (tmp_path / "activities.csv").write_text("\n".join((header, *rows)) + "\n", encoding="utf-8")
    return run_case(str(tmp_path))


@pytest.mark.parametrize(
    ("column", "row", "header"),
    [
        ("net_cash_amount", '2026-06-01,,,DEMO,,Interest,-,,,,,CAD,,,,"1,000.00"', HEADER),
        ("net_cash_amount", "2026-06-01,,,DEMO,,Interest,-,,,,,CAD,,,,0.001", HEADER),
        ("effective_time", "2026-06-01,25:00,,DEMO,,Interest,-,,,,,CAD,,,,1", HEADER),
        ("commission", "2026-06-01,,,DEMO,,Trade,BUY,,,Stock A,,CAD,1,10,abc,-10", HEADER),
        ("transaction_date", "2026-06-01 10:00:00,DEMO,Interest,-,,CAD,,,1", OLDER_HEADER),
    ],
)
def test_an_unreadable_cell_refuses_and_names_the_column(
    tmp_path: Path, column: str, row: str, header: str
) -> None:
    error = read(tmp_path, row, header=header)["error"]
    assert error["code"] == "cell"
    assert error["fields"] == {"row": 2, "column": column}


def test_any_money_movement_reads_by_its_sign_and_a_refund_is_a_fee(tmp_path: Path) -> None:
    report = read(
        tmp_path,
        "2026-06-01,,,DEMO,,MoneyMovement,,,,,,CAD,,,,5",
        "2026-06-02,,,DEMO,,MoneyMovement,WD,,,,,CAD,,,,-5",
        "2026-06-03,,,DEMO,,Refund,-,,,,,CAD,,,,1",
    )
    kinds = [(row["type"], row["cash"]) for row in report["activities"]]
    assert kinds == [("deposit", 500), ("withdrawal", -500), ("fee", 100)]
