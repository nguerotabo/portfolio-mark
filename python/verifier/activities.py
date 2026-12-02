"""The reading rules: one raw CSV row becomes one normalized activity, or a refusal."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from typing import Any

from .errors import Refusal
from .reader import RawRow, parse_date, parse_number

# 0.00005 x price + 0.00005 x shares + half a cent, all in dollars.
_UNIT_TOLERANCE = Fraction(5, 100000)
_HALF_CENT = Fraction(1, 200)


def dollars_json(amount: Fraction) -> int | float:
    """Dollar amounts in an error's fields (the cash `gap`, the below-zero `shortfall`).

    A whole amount is an integer. Anything else is a JSON number.
    """
    if amount.denominator == 1:
        return int(amount)
    return float(amount)


@dataclass(frozen=True)
class Activity:
    row: int
    day: date
    time: str  # empty when the file has none
    kind: str  # buy, sale, deposit, dividend, interest, tax
    symbol: str  # empty on a pure cash row
    currency: str
    quantity: str | None
    unit_price: str | None
    cash: int  # signed whole cents
    shares: Fraction  # zero on every row that is not a trade

    def to_dict(self) -> dict[str, Any]:
        return {
            "date": self.day.isoformat(),
            "time": self.time or None,
            "type": self.kind,
            "symbol": self.symbol or None,
            "currency": self.currency,
            "quantity": self.quantity,
            "unitPrice": self.unit_price,
            "cash": self.cash,
            "sourceRow": self.row,
        }


def sort_key(raw: RawRow) -> tuple[date, str]:
    # An empty time sorts before every timed row on its date. sorted() is stable, so rows with the
    # same timestamp keep file order.
    return parse_date(raw.fields["effective_date"]), raw.fields["effective_time"]


def cash_cents(raw: RawRow) -> int:
    cents = parse_number(raw.fields["net_cash_amount"]) * 100
    if cents.denominator != 1:
        raise ValueError(f"row {raw.line}: net_cash_amount is not whole cents")
    return int(cents)


def is_deposit(raw: RawRow) -> bool:
    fields = raw.fields
    return (
        fields["activity_type"] == "MoneyMovement"
        and fields["activity_sub_type"] == "EFT"
        and parse_number(fields["net_cash_amount"]) > 0
    )


def _classify(raw: RawRow) -> str:
    fields = raw.fields
    kind, sub = fields["activity_type"], fields["activity_sub_type"]
    if kind == "Trade" and sub == "BUY":
        return "buy"
    if kind == "Trade" and sub == "SELL":
        return "sale"
    if kind == "MoneyMovement" and sub == "EFT":
        cash = parse_number(fields["net_cash_amount"])
        if cash > 0:
            return "deposit"
        if cash < 0:
            raise Refusal("withdrawal", {"row": raw.line}, "No withdrawal.")
        # A transfer of nothing is neither a deposit nor a withdrawal. The spec lists no third case.
    elif kind == "Dividend" and sub == "-":
        if not fields["symbol"]:
            raise Refusal("dividend-symbol", {"row": raw.line}, "Dividend with no symbol.")
        return "dividend"
    elif kind == "Interest" and sub == "-":
        return "interest"
    elif kind == "Tax" and sub == "NRT":
        return "tax"
    raise Refusal(
        "type",
        {"type": kind, "subType": sub, "row": raw.line},
        f"Unknown activity type {kind!r} with sub-type {sub!r}.",
    )


def _check_trade_cash(
    raw: RawRow, kind: str, shares: Fraction, price: Fraction, cents: int
) -> None:
    commission_text = raw.fields["commission"]
    commission = parse_number(commission_text) if commission_text else Fraction(0)
    gross = shares * price
    expected = -(gross + commission) if kind == "buy" else gross - commission
    gap = abs(Fraction(cents, 100) - expected)
    tolerance = _UNIT_TOLERANCE * price + _UNIT_TOLERANCE * shares + _HALF_CENT
    if gap > tolerance:
        raise Refusal("cash", {"row": raw.line, "gap": dollars_json(gap)}, "Cash is wrong.")


def normalize(raw: RawRow) -> Activity:
    """Classify one row and apply its own reading rules. Account and currency are checked by the
    caller, because the first row in sort order sets them."""
    fields = raw.fields
    kind = _classify(raw)
    cents = cash_cents(raw)
    shares = Fraction(0)
    if kind in ("buy", "sale"):
        shares = parse_number(fields["quantity"])
        _check_trade_cash(raw, kind, shares, parse_number(fields["unit_price"]), cents)
    return Activity(
        row=raw.line,
        day=parse_date(fields["effective_date"]),
        time=fields["effective_time"],
        kind=kind,
        symbol=fields["symbol"],
        currency=fields["currency"],
        quantity=fields["quantity"] or None,
        unit_price=fields["unit_price"] or None,
        cash=cents,
        shares=shares,
    )
