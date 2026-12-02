"""Hand-built ledgers, then Hypothesis.

`MARK_LEDGERS` is how many ledgers Hypothesis draws. The default is 10. CI sets it to 200 on
every push, and to a few thousand on a money-path pull request. A failure prints the shrunk case
so it can be saved as a fixture.
"""

from __future__ import annotations

import os
from decimal import Decimal

from harness import check_drawn
from hypothesis import HealthCheck, given, settings
from ledgers import FUND, TWIN, Drawn, Ledger, Row, half_cent_close, ledgers, trading_days

EXAMPLES = int(os.environ.get("MARK_LEDGERS", "10"))


def _constant(price: str) -> tuple[Decimal, ...]:
    return tuple(Decimal(price) for _ in range(8))


def test_a_flat_single_contribution_ledger() -> None:
    days = trading_days(8)
    rows = (
        Row(0, "", "deposit", "", Decimal(0), Decimal(0), Decimal("1000")),
        Row(1, "10:00:00", "buy", "S1", Decimal(4), Decimal("10"), Decimal("-40")),
        Row(1, "10:00:00", "buy", "S2", Decimal(2), Decimal("10"), Decimal("-20")),
        Row(3, "11:00:00", "sell", "S1", Decimal(2), Decimal("12"), Decimal("24")),
        Row(5, "12:00:00", "dividend", "S1", Decimal(0), Decimal(0), Decimal("5")),
        Row(6, "13:00:00", "interest", "", Decimal(0), Decimal(0), Decimal("3")),
    )
    ledger = Ledger(
        days,
        7,
        ((FUND, _constant("10")), ("S1", _constant("12")), ("S2", _constant("10"))),
        None,
        None,
        rows,
    )
    check_drawn(
        Drawn(
            ledger=ledger,
            split_index=1,
            swap=(1, 2),
            single_contribution=True,
            flat_fund=True,
            twin_symbol=None,
        )
    )


def test_a_half_cent_lot_agrees() -> None:
    days = trading_days(8)
    close = half_cent_close(2, 10)
    assert Decimal(2) * close * 100 % 1 == Decimal("0.5")
    rows = (
        Row(0, "", "deposit", "", Decimal(0), Decimal(0), Decimal("90")),
        Row(1, "10:00:00", "buy", "S1", Decimal(2), Decimal("10"), Decimal("-20")),
        Row(1, "10:00:00", "buy", "S2", Decimal(2), Decimal("10"), Decimal("-20")),
        Row(3, "11:00:00", "sell", "S2", Decimal(1), Decimal("10"), Decimal("10")),
        Row(5, "12:00:00", "dividend", "S1", Decimal(0), Decimal(0), Decimal("4")),
        Row(6, "13:00:00", "interest", "", Decimal(0), Decimal(0), Decimal("1")),
    )
    ledger = Ledger(
        days,
        7,
        ((FUND, _constant("15")), ("S1", tuple(close for _ in days)), ("S2", _constant("10"))),
        5,
        Decimal("0.50"),
        rows,
    )
    check_drawn(
        Drawn(
            ledger=ledger,
            split_index=1,
            swap=(1, 2),
            single_contribution=True,
            flat_fund=False,
            twin_symbol=None,
        )
    )


def test_a_fund_twin_has_zero_impact() -> None:
    days = trading_days(8)
    prices = _constant("20")
    rows = (
        Row(1, "10:00:00", "buy", TWIN, Decimal(4), Decimal("20"), Decimal("-80")),
        Row(1, "10:00:00", "buy", TWIN, Decimal(6), Decimal("20"), Decimal("-120")),
        Row(3, "11:00:00", "sell", TWIN, Decimal(4), Decimal("20"), Decimal("80")),
        Row(5, "12:00:00", "dividend", TWIN, Decimal(0), Decimal(0), Decimal("3")),
    )
    ledger = Ledger(days, 7, ((FUND, prices), (TWIN, prices)), 5, Decimal("0.50"), rows)
    check_drawn(
        Drawn(
            ledger=ledger,
            split_index=0,
            swap=(0, 1),
            single_contribution=False,
            flat_fund=False,
            twin_symbol=TWIN,
        )
    )


def test_two_contribution_dates() -> None:
    days = trading_days(8)
    fund = tuple(Decimal(price) for price in ("10", "10", "10", "11", "11", "11", "12", "12"))
    stock = tuple(Decimal(price) for price in ("10", "10", "10", "10", "11", "11", "11", "12"))
    rows = (
        Row(1, "10:00:00", "buy", "S1", Decimal(4), Decimal("10"), Decimal("-40")),
        Row(1, "10:00:00", "buy", "S2", Decimal(2), Decimal("10"), Decimal("-20")),
        Row(3, "11:00:00", "sell", "S1", Decimal(2), Decimal("10"), Decimal("20")),
        Row(4, "10:30:00", "buy", "S1", Decimal(2), Decimal("11"), Decimal("-22")),
        Row(5, "12:00:00", "dividend", "S1", Decimal(0), Decimal(0), Decimal("2")),
        Row(6, "13:00:00", "interest", "", Decimal(0), Decimal(0), Decimal("1")),
    )
    ledger = Ledger(
        days,
        7,
        ((FUND, fund), ("S1", stock), ("S2", _constant("10"))),
        5,
        Decimal("0.50"),
        rows,
    )
    check_drawn(
        Drawn(
            ledger=ledger,
            split_index=0,
            swap=(0, 1),
            single_contribution=False,
            flat_fund=False,
            twin_symbol=None,
        )
    )


@settings(
    max_examples=EXAMPLES,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(ledgers())
def test_generated_ledgers(drawn: Drawn) -> None:
    check_drawn(drawn)
