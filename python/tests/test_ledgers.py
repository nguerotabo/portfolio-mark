"""The generator's own arithmetic. These are not engine results."""

from __future__ import annotations

from decimal import Decimal

from ledgers import (
    HALF_CENT_SHARES,
    Ledger,
    Row,
    half_cent_close,
    plain,
    split_buy,
    trading_days,
    whole_cents,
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
