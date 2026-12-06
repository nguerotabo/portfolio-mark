"""The reading rules: one raw CSV row becomes one normalized activity, or a refusal."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, time
from fractions import Fraction
from typing import Any

from .errors import Refusal
from .reader import RawRow

# 0.00005 x price + 0.00005 x shares + half a cent, all in dollars.
_UNIT_TOLERANCE = Fraction(5, 100000)
_HALF_CENT = Fraction(1, 200)

# The spec's number, date, and time. Fraction and fromisoformat accept more than these. A number
# may carry a spreadsheet's $ and thousands commas.
_NUMBER = re.compile(r"-?\$?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_TIME = re.compile(r"\d{2}:\d{2}(:\d{2})?")

# How a row reads, from its activity_type. A Trade also needs BUY or SELL.
_KINDS = {
    "BonusPayment": "bonus",
    "Dividend": "dividend",
    "Fee": "fee",
    "Interest": "interest",
    "MoneyMovement": "money",
    "NonResidentTax": "tax",
    "Refund": "fee",
    "ReturnOfCapital": "dividend",
    "Tax": "tax",
}
_TRADES = {"BUY": "buy", "SELL": "sale"}
_SPLITS = {"CONSOLIDATION": "split", "SPLIT": "split"}


def dollars_json(amount: Fraction) -> int | str:
    """Dollar amounts in an error's fields (the cash `gap`, the below-zero `shortfall`).

    A whole amount is an integer. Anything else is a string holding the exact decimal, with no
    trailing zeros.
    """
    if amount.denominator == 1:
        return int(amount)
    # Both amounts come from four-decimal numbers, so the decimal ends.
    places = 0
    scaled = abs(amount)
    while scaled.denominator != 1:
        if places > 40:
            raise ValueError(f"{amount} has no finite decimal")
        scaled *= 10
        places += 1
    digits = str(int(scaled)).rjust(places + 1, "0")
    sign = "-" if amount < 0 else ""
    return f"{sign}{digits[:-places]}.{digits[-places:]}"


@dataclass(frozen=True)
class Activity:
    row: int
    day: date
    time: time | None
    kind: str  # buy, sale, deposit, withdrawal, dividend, interest, tax, fee, split
    symbol: str  # empty on a pure cash row
    currency: str
    account: str
    quantity: str | None
    unit_price: str | None
    cash: int  # signed whole cents
    shares: Fraction  # the trade's share count, the split row's signed count, else zero

    def sort_key(self) -> tuple[date, bool, time, int]:
        # A row with no time sorts before every timed row on its date. Then file order.
        return self.day, self.time is not None, self.time or time(), self.row

    def to_dict(self) -> dict[str, Any]:
        return {
            "date": self.day.isoformat(),
            "time": self.time.strftime("%H:%M:%S") if self.time else None,
            "type": self.kind,
            "symbol": self.symbol or None,
            "currency": self.currency,
            "quantity": self.quantity,
            "unitPrice": self.unit_price,
            "cash": self.cash,
            "sourceRow": self.row,
        }


def _bad_cell(raw: RawRow, column: str) -> Refusal:
    return Refusal("cell", {"row": raw.line, "column": column}, f"Unreadable {column}.")


def _unknown_type(raw: RawRow) -> Refusal:
    kind, sub = raw.fields["activity_type"], raw.fields["activity_sub_type"]
    return Refusal(
        "type",
        {"type": kind, "subType": sub, "row": raw.line},
        f"Unknown activity type {kind!r} with sub-type {sub!r}.",
    )


def _plain(text: str) -> str:
    """The text without a spreadsheet's $ and thousands commas."""
    return text.replace("$", "").replace(",", "")


def _number(text: str) -> Fraction | None:
    return Fraction(_plain(text)) if _NUMBER.fullmatch(text) else None


def _date(text: str) -> date | None:
    if not _DATE.fullmatch(text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _time(text: str) -> time | None:
    if not _TIME.fullmatch(text):
        return None
    try:
        return time.fromisoformat(text)
    except ValueError:
        return None


def _check_trade_cash(
    raw: RawRow, kind: str, shares: Fraction, price: Fraction, commission: Fraction, cents: int
) -> None:
    gross = shares * price
    expected = -(gross + commission) if kind == "buy" else gross - commission
    gap = abs(Fraction(cents, 100) - expected)
    tolerance = _UNIT_TOLERANCE * price + _UNIT_TOLERANCE * shares + _HALF_CENT
    if gap > tolerance:
        raise Refusal("cash", {"row": raw.line, "gap": dollars_json(gap)}, "Cash is wrong.")


def _split(raw: RawRow, day: date, clock: time | None) -> Activity:
    """A split row: blank or zero cash, a signed share count, no currency check."""
    fields = raw.fields
    if fields["net_cash_amount"] and _number(fields["net_cash_amount"]) != 0:
        raise _bad_cell(raw, "net_cash_amount")
    count = _number(fields["quantity"])
    if count is None:
        raise _bad_cell(raw, "quantity")
    return Activity(
        row=raw.line,
        day=day,
        time=clock,
        kind="split",
        symbol=fields["symbol"],
        currency=fields["currency"],
        account=fields["account_id"],
        quantity=_plain(fields["quantity"]),
        unit_price=_plain(fields["unit_price"]) or None,
        cash=0,
        shares=count,
    )


def normalize(raw: RawRow) -> Activity | None:
    """Apply one row's own reading rules, in the spec's order: its type, its cells, a dividend's
    symbol, a trade's cash. None for a zero-cash movement or bonus, which is skipped. Currency is
    checked by the caller, because the first row in sort order sets it."""
    fields = raw.fields
    activity_type, sub = fields["activity_type"], fields["activity_sub_type"]
    symbol = fields["symbol"]
    if activity_type == "Trade":
        kind = _TRADES.get(sub)
    elif activity_type == "CorporateAction":
        kind = _SPLITS.get(sub)
    else:
        kind = _KINDS.get(activity_type)
    cash_only = kind in ("money", "bonus")
    if kind is None or (cash_only and symbol) or (kind == "split" and not symbol):
        raise _unknown_type(raw)

    day = _date(fields["effective_date"])
    if day is None:
        raise _bad_cell(raw, raw.date_column)
    clock = None
    if fields["effective_time"]:
        clock = _time(fields["effective_time"])
        if clock is None:
            raise _bad_cell(raw, "effective_time")
    if kind == "split":
        return _split(raw, day, clock)
    dollars = _number(fields["net_cash_amount"])
    if dollars is None or (dollars * 100).denominator != 1:
        raise _bad_cell(raw, "net_cash_amount")
    cents = int(dollars * 100)
    if cash_only and cents == 0:
        return None

    quantity = _plain(fields["quantity"]) or None
    shares = Fraction(0)
    if kind in ("buy", "sale"):
        size = _number(fields["quantity"])
        if size is None:
            raise _bad_cell(raw, "quantity")
        price = _number(fields["unit_price"])
        if price is None:
            raise _bad_cell(raw, "unit_price")
        commission = Fraction(0)
        if fields["commission"]:
            found = _number(fields["commission"])
            if found is None:
                raise _bad_cell(raw, "commission")
            commission = found
        # A trade's share count is the printed size. The export prints a sale's quantity as -4.
        quantity = _plain(fields["quantity"]).removeprefix("-")
        shares = abs(size)
        _check_trade_cash(raw, kind, shares, price, commission, cents)
    elif cash_only:
        # The cash alone says which way the money went, whatever the sub-type's name says.
        kind = "deposit" if cents > 0 else "withdrawal"
    elif kind == "dividend" and not symbol:
        raise Refusal("dividend-symbol", {"row": raw.line}, "Dividend with no symbol.")

    return Activity(
        row=raw.line,
        day=day,
        time=clock,
        kind=kind,
        symbol=symbol,
        currency=fields["currency"],
        account=fields["account_id"],
        quantity=quantity,
        unit_price=_plain(fields["unit_price"]) or None,
        cash=cents,
        shares=shares,
    )
