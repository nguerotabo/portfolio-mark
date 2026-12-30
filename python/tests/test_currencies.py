"""A stock's valuation close is the only price converted into the activities' currency."""

from __future__ import annotations

from datetime import date
from fractions import Fraction
from pathlib import Path

import pytest

from verifier import run_case
from verifier.reader import read_prices, read_rates

HEADER = (
    "effective_date,account_id,activity_type,activity_sub_type,symbol,currency,"
    "quantity,unit_price,net_cash_amount\n"
)
BUY = "2026-06-01,DEMO,Trade,BUY,STOCK,CAD,10,14,-140\n"
FUND = "FUND,2026-06-01,50,\nFUND,2026-06-12,56,\n"
STOCK = "STOCK,2026-06-12,10,USD\n"


def case(tmp_path: Path, prices: str, rates: str = "", rows: str = BUY) -> dict:
    (tmp_path / "activities.csv").write_text(HEADER + rows, encoding="utf-8")
    (tmp_path / "run.json").write_text('{"asOf": "2026-06-13", "fund": "FUND"}', encoding="utf-8")
    (tmp_path / "prices.csv").write_text("symbol,date,close,currency\n" + prices, encoding="utf-8")
    if rates:
        (tmp_path / "rates.csv").write_text("currency,date,rate\n" + rates, encoding="utf-8")
    return run_case(str(tmp_path))


def test_prices_keep_each_symbols_currency_or_blank_without_the_column(tmp_path: Path) -> None:
    path = tmp_path / "prices.csv"
    path.write_text("symbol,date,close\nSTOCK,2026-06-12,10\n", encoding="utf-8")
    assert read_prices(str(path)).series["STOCK"].currency == ""
    path.write_text("symbol,date,close,currency\n" + FUND + STOCK, encoding="utf-8")
    prices = read_prices(str(path))
    assert prices.series["FUND"].currency == ""
    assert prices.series["STOCK"].currency == "USD"


def test_rates_are_optional_and_exact_by_currency_and_date(tmp_path: Path) -> None:
    path = tmp_path / "rates.csv"
    assert read_rates(str(path)) == {}
    path.write_text(
        "currency,date,rate\nUSD,2026-06-12,1.3725\nEUR,2026-06-12,1.55\n", encoding="utf-8"
    )
    assert read_rates(str(path)) == {
        ("USD", date(2026, 6, 12)): Fraction(13725, 10000),
        ("EUR", date(2026, 6, 12)): Fraction(155, 100),
    }


@pytest.mark.parametrize("day", ["2026-06-05", "2026-06-11", "2026-06-12"])
def test_last_rate_including_seventh_day_before_the_close(tmp_path: Path, day: str) -> None:
    domestic = case(tmp_path, FUND + "STOCK,2026-06-12,13.725,CAD\n")
    assert "paths" in domestic
    rates = f"USD,{day},1.3725\nUSD,2026-06-13,1.5\nEUR,2026-06-12,1.6\n"
    if day != "2026-06-05":
        rates += "USD,2026-06-05,1.2\n"
    assert case(tmp_path, FUND + STOCK, rates) == domestic


@pytest.mark.parametrize(
    "rates", ["", "USD,2026-06-04,1.36\n", "USD,2026-06-13,1.5\n", "EUR,2026-06-12,1.55\n"]
)
def test_missing_rate_names_the_close_date_before_a_missing_fund_close(
    tmp_path: Path, rates: str
) -> None:
    error = case(tmp_path, STOCK, rates)["error"]
    assert error["code"] == "missing-rate"
    assert error["fields"] == {"currency": "USD", "date": "2026-06-12"}


def test_stale_stock_close_refuses_before_its_rate_and_the_fund(tmp_path: Path) -> None:
    error = case(tmp_path, "STOCK,2026-06-05,10,USD\n")["error"]
    assert error["code"] == "missing-close"
    assert error["fields"] == {"symbol": "STOCK", "date": "2026-06-13"}


def test_first_purchase_checks_the_fund_before_the_next_stock(tmp_path: Path) -> None:
    rows = BUY + BUY.replace("STOCK", "ANOTHER")
    prices = STOCK + "FUND,2026-06-01,50,\n"
    error = case(tmp_path, prices, "USD,2026-06-12,1.3725\n", rows)["error"]
    assert error["code"] == "missing-close"
    assert error["fields"] == {"symbol": "FUND", "date": "2026-06-13"}


def test_foreign_fund_closes_are_missing_even_with_rates(tmp_path: Path) -> None:
    fund = "FUND,2026-06-01,50,USD\nFUND,2026-06-12,56,USD\n"
    rates = "USD,2026-06-01,1.36\nUSD,2026-06-12,1.3725\n"
    error = case(tmp_path, fund + STOCK, rates)["error"]
    assert error["code"] == "missing-close"
    assert error["fields"] == {"symbol": "FUND", "date": "2026-06-01"}


def test_split_rows_do_not_set_the_activities_currency(tmp_path: Path) -> None:
    (tmp_path / "splits.csv").write_text(
        "symbol,date,new_shares,old_shares\nOTHER,2026-05-29,2,1\n", encoding="utf-8"
    )
    rows = (
        "2026-05-29,DEMO,CorporateAction,SPLIT,OTHER,,2,,\n"
        "2026-05-29,DEMO,CorporateAction,SPLIT,OTHER,,-1,,\n"
    ) + BUY.replace("CAD", "USD")
    assert "paths" in case(tmp_path, FUND + STOCK, rows=rows)


def test_only_the_split_adjusted_close_is_converted(tmp_path: Path) -> None:
    rows = (
        BUY + "2026-06-12,DEMO,Trade,SELL,STOCK,CAD,-1,16,16\n"
        "2026-06-12,DEMO,Dividend,-,STOCK,CAD,,,2\n"
    )
    domestic = case(tmp_path, FUND + "STOCK,2026-06-12,13.725,CAD\n", rows=rows)
    assert "paths" in domestic
    (tmp_path / "splits.csv").write_text(
        "symbol,date,new_shares,old_shares\nSTOCK,2026-06-13,2,1\n", encoding="utf-8"
    )
    prices = FUND + "STOCK,2026-06-11,10,USD\n" + STOCK
    rates = "USD,2026-06-11,1\nUSD,2026-06-12,1.3725\n"
    assert case(tmp_path, prices, rates, rows) == domestic


def test_a_fully_sold_stock_needs_no_rate_even_after_a_split(tmp_path: Path) -> None:
    (tmp_path / "splits.csv").write_text(
        "symbol,date,new_shares,old_shares\nSTOCK,2026-06-10,2,1\n", encoding="utf-8"
    )
    rows = BUY + "2026-06-12,DEMO,Trade,SELL,STOCK,CAD,-20,8,160\n"
    assert "paths" in case(tmp_path, FUND + STOCK, rows=rows)
