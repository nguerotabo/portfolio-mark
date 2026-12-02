"""Reads a case folder's files. Every number is parsed from its text into a Fraction.

`Fraction("185.8904")` is exact. `Fraction(185.8904)` carries the float's binary error, so no
number in this package ever passes through a float on its way in.
"""

from __future__ import annotations

import csv
import json
import os
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from datetime import date
from fractions import Fraction

from .errors import Refusal

# The sixteen columns of the Wealthsimple export, in order.
ALL_COLUMNS = (
    "effective_date",
    "effective_time",
    "settlement_date",
    "account_id",
    "account_type",
    "activity_type",
    "activity_sub_type",
    "description",
    "direction",
    "symbol",
    "name",
    "currency",
    "quantity",
    "unit_price",
    "commission",
    "net_cash_amount",
)

# The eleven the spec reads. The rest are ignored.
READ_COLUMNS = (
    "effective_date",
    "effective_time",
    "account_id",
    "activity_type",
    "activity_sub_type",
    "symbol",
    "currency",
    "quantity",
    "unit_price",
    "commission",
    "net_cash_amount",
)


def parse_number(text: str) -> Fraction:
    return Fraction(text.strip())


def parse_date(text: str) -> date:
    return date.fromisoformat(text.strip())


@dataclass(frozen=True)
class RawRow:
    """One CSV record. `line` is the CSV line number, so the first activity is line 2."""

    line: int
    fields: dict[str, str]


def read_activities(path: str) -> list[RawRow]:
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if header is None:
            raise Refusal(
                "column", {"column": READ_COLUMNS[0]}, f"Missing column {READ_COLUMNS[0]}."
            )
        header = [name.strip() for name in header]
        for column in READ_COLUMNS:
            if column not in header:
                raise Refusal("column", {"column": column}, f"Missing column {column}.")
        for column in header:
            if column not in ALL_COLUMNS:
                raise Refusal("column", {"column": column}, f"Unknown column {column}.")

        rows: list[RawRow] = []
        previous_line = reader.line_num
        for record in reader:
            # A quoted field can span lines, so the record starts after the previous record ended.
            start = previous_line + 1
            previous_line = reader.line_num
            if not record:
                continue
            padded = (list(record) + [""] * len(header))[: len(header)]
            values = {name: value.strip() for name, value in zip(header, padded, strict=True)}
            rows.append(RawRow(start, values))
        return rows


@dataclass(frozen=True)
class Series:
    dates: tuple[date, ...]
    closes: tuple[Fraction, ...]


class PriceBook:
    """Raw closes by symbol, sorted by date."""

    def __init__(self, series: dict[str, Series]) -> None:
        self.series = series

    def get(self, symbol: str) -> Series | None:
        return self.series.get(symbol)

    def first_on_or_after(self, symbol: str, day: date) -> tuple[date, Fraction] | None:
        series = self.series.get(symbol)
        if series is None:
            return None
        index = bisect_left(series.dates, day)
        if index == len(series.dates):
            return None
        return series.dates[index], series.closes[index]

    def last_on_or_before(self, symbol: str, day: date) -> tuple[date, Fraction] | None:
        series = self.series.get(symbol)
        if series is None:
            return None
        index = bisect_right(series.dates, day) - 1
        if index < 0:
            return None
        return series.dates[index], series.closes[index]


def read_prices(path: str) -> PriceBook:
    if not os.path.exists(path):
        return PriceBook({})
    by_symbol: dict[str, dict[date, Fraction]] = {}
    with open(path, newline="", encoding="utf-8-sig") as handle:
        for record in csv.DictReader(handle):
            symbol = record["symbol"].strip()
            by_symbol.setdefault(symbol, {})[parse_date(record["date"])] = parse_number(
                record["close"]
            )
    series = {}
    for symbol, closes in by_symbol.items():
        days = sorted(closes)
        series[symbol] = Series(tuple(days), tuple(closes[day] for day in days))
    return PriceBook(series)


def read_distributions(path: str) -> dict[str, dict[date, Fraction]]:
    """symbol -> ex-date -> amount per share. Two rows on one ex-date add up."""
    result: dict[str, dict[date, Fraction]] = {}
    if not os.path.exists(path):
        return result
    with open(path, newline="", encoding="utf-8-sig") as handle:
        for record in csv.DictReader(handle):
            symbol = record["symbol"].strip()
            ex_date = parse_date(record["ex_date"])
            amount = parse_number(record["amount_per_share"])
            per_symbol = result.setdefault(symbol, {})
            per_symbol[ex_date] = per_symbol.get(ex_date, Fraction(0)) + amount
    return result


@dataclass(frozen=True)
class Run:
    as_of_text: str
    as_of: date
    fund: str


def read_run(path: str) -> Run | None:
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8-sig") as handle:
        data = json.load(handle)
    as_of_text = str(data["asOf"]).strip()
    return Run(as_of_text, parse_date(as_of_text), str(data["fund"]))
