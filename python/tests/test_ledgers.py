"""The generator's own arithmetic. These are not engine results."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

from ledgers import (
    HALF_CENT_SHARES,
    Ledger,
    Row,
    add_withdrawal,
    end_of_day_cash_stays_non_negative,
    half_cent_close,
    plain,
    render,
    split_buy,
    spreadsheet,
    stock_split,
    trading_days,
    whole_cents,
    withdrawal_room,
)


def test_half_cent_closes_land_on_a_half_cent() -> None:
    for shares in HALF_CENT_SHARES:
        close = half_cent_close(shares, 10)
        cents = shares * close * 100
        assert cents % 1 == Decimal("0.5")
        assert whole_cents(Decimal(shares) * Decimal(10))


def test_plain_text_is_exact_and_has_no_exponent() -> None:
    assert plain(Decimal("10.0025")) == "10.0025"
    assert plain(Decimal("10.00")) == "10"
    assert plain(Decimal("-3")) == "-3"
    assert "e" not in plain(Decimal("1000")).lower()


def test_splitting_a_buy_keeps_the_shares_the_price_and_the_cash() -> None:
    days = trading_days(2)
    buy = Row(0, "10:00:00", "buy", "S1", Decimal(8), Decimal("10.50"), Decimal("-84"))
    ledger = Ledger(days, 1, (("FUND", (Decimal("10"), Decimal("10"))),), None, None, (buy,))
    split = split_buy(ledger, 0)
    assert [row.shares for row in split.rows] == [Decimal(4), Decimal(4)]
    assert {row.price for row in split.rows} == {Decimal("10.50")}
    assert {row.day for row in split.rows} == {0}
    assert sum(row.cash for row in split.rows) == buy.cash


def _cash_ledger() -> Ledger:
    days = trading_days(4)
    rows = (
        Row(0, "", "transfer", "", Decimal(0), Decimal(0), Decimal("100")),
        Row(1, "10:00:00", "buy", "S1", Decimal(6), Decimal("10"), Decimal("-60")),
        Row(2, "09:00:00", "cashback", "", Decimal(0), Decimal(0), Decimal("5")),
        Row(3, "10:00:00", "buy", "S1", Decimal(3), Decimal("10"), Decimal("-30")),
    )
    closes = (("FUND", tuple(Decimal("10") for _ in days)),)
    return Ledger(days, 3, closes, None, None, rows)


def test_withdrawal_room_keeps_every_later_end_of_day_at_zero_or_more() -> None:
    ledger = _cash_ledger()
    # Ends of day: 100, 40, 45, 15. From day 1 on, the lowest is 15.
    assert withdrawal_room(ledger, 1) == Decimal("15")
    assert withdrawal_room(ledger, 3) == Decimal("15")
    assert end_of_day_cash_stays_non_negative(add_withdrawal(ledger, 1, Decimal("15")))
    assert not end_of_day_cash_stays_non_negative(add_withdrawal(ledger, 1, Decimal("16")))


def test_e_transfers_cashback_and_withdrawals_render_as_the_export_does() -> None:
    lines = render(add_withdrawal(_cash_ledger(), 3, Decimal("7.5")))["activities.csv"].splitlines()
    assert ",MoneyMovement,E_TRFIN,,,,,CAD,100,,,100" in lines[1]
    assert ",BonusPayment,CASHBACK,,,,,CAD,5,,,5" in lines[3]
    assert lines[5].endswith(",14:00:00,,DEMO,,MoneyMovement,EFT,,,,,CAD,-7.5,,,-7.5")


def test_a_stock_split_doubles_later_shares_halves_later_prices_and_writes_its_rows() -> None:
    ledger = _cash_ledger()
    stock = ("S1", tuple(Decimal("10") for _ in ledger.days))
    split = stock_split(replace(ledger, closes=ledger.closes + (stock,)), "S1", 2)
    buys = [row for row in split.rows if row.kind == "buy"]
    assert [(row.shares, row.price, row.cash) for row in buys] == [
        (Decimal(6), Decimal("10"), Decimal("-60")),
        (Decimal(6), Decimal("5"), Decimal("-30")),
    ]
    assert split.close_on("S1") == (Decimal(10), Decimal(10), Decimal(5), Decimal(5))
    files = render(split)
    assert files["splits.csv"] == "symbol,date,new_shares,old_shares\nS1,2024-01-10,2,1\n"
    lines = files["activities.csv"].splitlines()
    assert lines[-2] == "2024-01-10,,,DEMO,,CorporateAction,SPLIT,,,S1,,,12,,,"
    assert lines[-1] == "2024-01-10,,,DEMO,,CorporateAction,SPLIT,,,S1,,,-6,,,"


def test_spreadsheet_money_has_a_dollar_sign_and_quoted_thousands() -> None:
    assert spreadsheet(Decimal("-60")) == "-$60"
    assert spreadsheet(Decimal("1234.5")) == '"$1,234.5"'
    assert spreadsheet(Decimal("-1000000.25")) == '"-$1,000,000.25"'


def test_an_export_style_case_chooses_its_account_past_another_accounts_row() -> None:
    files = render(replace(_cash_ledger(), style="export"))
    assert files["account.json"] == '{"account": "DEMO"}\n'
    lines = files["activities.csv"].splitlines()
    assert ",OTHER,Other account,,CorporateAction,MERGER," in lines[1]
    assert lines[3].endswith(",CAD,6,$10,0,-$60")
