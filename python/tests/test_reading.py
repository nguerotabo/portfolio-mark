"""Reading rules the fixtures do not reach: unreadable cells, any MoneyMovement, a refund, zero
cash, spreadsheet numbers, and a chosen account."""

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


def test_mixed_line_endings_keep_source_rows(tmp_path: Path) -> None:
    text = (
        f"{HEADER}\r\n"
        "2026-06-01,,,DEMO,,Interest,-,Café\vCorp\u2028Ltd,,,,CAD,,,,1\r"
        "2026-06-02,,,DEMO,,Interest,-,,,,,CAD,,,,1\n"
        "2026-06-03,,,DEMO,,Interest,-,,,,,CAD,,,,1"
    )
    (tmp_path / "activities.csv").write_bytes(text.encode("utf-8"))
    report = run_case(str(tmp_path))
    assert [row["sourceRow"] for row in report["activities"]] == [2, 3, 4]


def test_encoding_refuses_before_missing_columns(tmp_path: Path) -> None:
    (tmp_path / "activities.csv").write_bytes(b"name\r\nfirst\rCaf\xe9\nlast")
    error = run_case(str(tmp_path))["error"]
    assert error["code"] == "encoding"
    assert error["fields"] == {"row": 3}


@pytest.mark.parametrize(
    ("column", "row", "header"),
    [
        ("net_cash_amount", '2026-06-01,,,DEMO,,Interest,-,,,,,CAD,,,,"1,00"', HEADER),
        ("net_cash_amount", "2026-06-01,,,DEMO,,Interest,-,,,,,CAD,,,,$-5", HEADER),
        ("net_cash_amount", "2026-06-01,,,DEMO,,Interest,-,,,,,CAD,,,,1e3", HEADER),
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


def test_report_cash_counts_buys_only_with_deposits(tmp_path: Path) -> None:
    deposit = "2026-06-01,,,DEMO,,BonusPayment,CASHBACK,,,,,CAD,,,,20"
    buy = "2026-06-01,,,DEMO,,Trade,BUY,,,Stock A,,CAD,2,5,0,-10"
    sale = "2026-06-01,,,DEMO,,Trade,SELL,,,Stock A,,CAD,-1,6,0,6"
    interest = "2026-06-01,,,DEMO,,Interest,-,,,,,CAD,,,,0.03"
    assert "cash" not in read(tmp_path, buy, sale, interest)

    (tmp_path / "run.json").write_text('{"asOf": "2026-06-01", "fund": "FUND"}', encoding="utf-8")
    (tmp_path / "prices.csv").write_text(
        "symbol,date,close\nFUND,2026-06-01,10\nStock A,2026-06-01,6\n", encoding="utf-8"
    )
    assert run_case(str(tmp_path))["cash"] == 6 * 100 + 3
    assert read(tmp_path, deposit, buy, sale, interest)["cash"] == (20 - 10 + 6) * 100 + 3
    assert set(read(tmp_path, sale)) == {"error"}


def test_held_fund_is_paid_only_by_its_dividend_row(tmp_path: Path) -> None:
    buy = "2026-06-01,,,DEMO,,Trade,BUY,,,FUND,,CAD,20,50,0,-1000"
    dividend = "2026-06-17,,,DEMO,,Dividend,-,,,FUND,,CAD,10.0000,,,10"
    (tmp_path / "run.json").write_text('{"asOf": "2026-06-19", "fund": "FUND"}', encoding="utf-8")
    (tmp_path / "prices.csv").write_text(
        "symbol,date,close\nFUND,2026-06-01,50\nFUND,2026-06-19,55\n", encoding="utf-8"
    )
    (tmp_path / "distributions.csv").write_text(
        "symbol,ex_date,amount_per_share\nFUND,2026-06-15,0.50\n", encoding="utf-8"
    )
    pending = read(tmp_path, buy)
    paid = read(tmp_path, buy, dividend)
    pick = paid["picks"][0]
    assert pending["paths"]["account"] < pending["paths"]["benchmark"]
    assert pending["picks"][0]["impact"] == -pick["dividends"]
    assert paid["paths"]["account"] == paid["paths"]["benchmark"]
    assert pick["lots"][0]["account"] + pick["dividends"] == pick["lots"][0]["fund"]
    assert pick["impact"] == 0


def test_cash_alone_says_which_way_money_went_and_zero_cash_is_skipped(tmp_path: Path) -> None:
    report = read(
        tmp_path,
        "2026-06-01,,,DEMO,,BonusPayment,CASHBACK,,,,,CAD,0,,,0",
        "2026-06-01,,,DEMO,,MoneyMovement,E_TRFOUT,,,,,CAD,5.0000,,,5",
        "2026-06-02,,,DEMO,,MoneyMovement,EFT,,,,,CAD,,,,0.00",
        "2026-06-02,,,DEMO,,BonusPayment,CASHBACK,,,,,CAD,,,,-1",
        "2026-06-03,,,DEMO,,MoneyMovement,E_TRFIN,,,,,CAD,,,,-1",
    )
    kinds = [(row["type"], row["sourceRow"]) for row in report["activities"]]
    assert kinds == [("deposit", 3), ("withdrawal", 5), ("withdrawal", 6)]


def test_a_spreadsheet_number_reads_without_its_dollar_sign_and_commas(tmp_path: Path) -> None:
    report = read(
        tmp_path,
        '2026-06-01,,,DEMO,,MoneyMovement,EFT,,,,,CAD,,,,"$1,250.00"',
        '2026-06-01,,,DEMO,,Trade,BUY,,,Stock A,,CAD,1,"$1,250.00",$0,"-$1,250.00"',
    )
    deposit, buy = report["activities"]
    assert deposit["cash"] == 125000
    assert (buy["unitPrice"], buy["cash"]) == ("1250.00", -125000)


def test_a_split_row_keeps_its_signed_quantity_and_blank_cash_is_zero(tmp_path: Path) -> None:
    after, before = read(
        tmp_path,
        "2026-06-01,,,DEMO,,CorporateAction,SPLIT,,,Stock A,,,2,,,",
        "2026-06-01,,,DEMO,,CorporateAction,SPLIT,,,Stock A,,,-1,,,0",
    )["activities"]
    assert (after["type"], after["quantity"], after["cash"], after["currency"]) == (
        "split",
        "2",
        0,
        "",
    )
    assert before["quantity"] == "-1"


@pytest.mark.parametrize(
    ("code", "fields", "row"),
    [
        (
            "cell",
            {"row": 2, "column": "net_cash_amount"},
            "2026-06-01,,,DEMO,,CorporateAction,SPLIT,,,Stock A,,CAD,2,,,5",
        ),
        (
            "cell",
            {"row": 2, "column": "quantity"},
            "2026-06-01,,,DEMO,,CorporateAction,CONSOLIDATION,,,Stock A,,,,,,",
        ),
        (
            "type",
            {"row": 2, "type": "CorporateAction", "subType": "SPLIT"},
            "2026-06-01,,,DEMO,,CorporateAction,SPLIT,,,,,,2,,,",
        ),
    ],
)
def test_a_split_row_needs_no_cash_a_symbol_and_a_number_of_shares(
    tmp_path: Path, code: str, fields: dict, row: str
) -> None:
    error = read(tmp_path, row)["error"]
    assert (error["code"], error["fields"]) == (code, fields)


def test_a_chosen_account_skips_the_other_accounts_rows_even_unreadable_ones(
    tmp_path: Path,
) -> None:
    rows = (
        "2026-06-01,,,OTHER,,CorporateAction,MERGER,,,Stock A,,,0.5,,,",
        "2026-06-01,,,DEMO,,MoneyMovement,EFT,,,,,CAD,,,,5",
    )
    error = read(tmp_path, *rows)["error"]
    assert error["code"] == "account"
    assert error["fields"] == {"row": 3, "accounts": ["OTHER", "DEMO"]}
    (tmp_path / "account.json").write_text('{"account": "DEMO"}', encoding="utf-8")
    assert [row["sourceRow"] for row in read(tmp_path, *rows)["activities"]] == [3]
