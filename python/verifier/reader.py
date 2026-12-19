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

# The date column, newest export first. An older export has transaction_date.
DATE_COLUMNS = ("effective_date", "transaction_date")

# Read when present. Without them a row has no time and a commission of zero.
OPTIONAL_COLUMNS = ("effective_time", "commission")

# Every export has these. Any other column is ignored.
REQUIRED_COLUMNS = (
    "account_id",
    "activity_type",
    "activity_sub_type",
    "symbol",
    "currency",
    "quantity",
    "unit_price",
    "net_cash_amount",
)


def parse_number(text: str) -> Fraction:
    return Fraction(text.strip())


def parse_date(text: str) -> date:
    return date.fromisoformat(text.strip())


@dataclass(frozen=True)
class RawRow:
    """One CSV record. `line` is the CSV line number, so the first activity is line 2.

    `fields` is keyed by the spec's names: the date is under `effective_date` whichever column it
    came from, and a column the file lacks is empty. `date_column` is the file's own name for the
    date, for a `cell` refusal.
    """

    line: int
    fields: dict[str, str]
    date_column: str = "effective_date"


def _missing(column: str) -> Refusal:
    return Refusal("column", {"column": column}, f"Missing column {column}.")


def _skipped(record: list[str]) -> bool:
    """A blank line, a line of empty cells, and the export's closing "As of" line."""
    if record and record[0].strip().startswith("As of"):
        return True
    return all(not cell.strip() for cell in record)


def _activity_lines(data: bytes) -> list[str]:
    # Even a bad byte on the last line takes precedence over a missing column.
    lines = []
    for row, line in enumerate(data.splitlines(keepends=True), 1):
        try:
            lines.append(line.decode("utf-8-sig" if row == 1 else "utf-8"))
        except UnicodeDecodeError as exc:
            raise Refusal("encoding", {"row": row}, f"Line {row} is not UTF-8 text.") from exc
    return lines


def read_activities(path: str) -> list[RawRow]:
    with open(path, "rb") as handle:
        reader = csv.reader(_activity_lines(handle.read()))
        header = next(reader, None)
        if header is None:
            raise _missing(DATE_COLUMNS[0])
        index: dict[str, int] = {}
        for position, name in enumerate(header):
            index.setdefault(name.strip(), position)
        date_column = next((name for name in DATE_COLUMNS if name in index), None)
        if date_column is None:
            raise _missing(DATE_COLUMNS[0])
        for column in REQUIRED_COLUMNS:
            if column not in index:
                raise _missing(column)
        wanted = {DATE_COLUMNS[0]: date_column}
        for column in OPTIONAL_COLUMNS + REQUIRED_COLUMNS:
            wanted[column] = column

        rows: list[RawRow] = []
        previous_line = reader.line_num
        for record in reader:
            # A quoted field can span lines, so the record starts after the previous record ended.
            start = previous_line + 1
            previous_line = reader.line_num
            if _skipped(record):
                continue
            values = {}
            for name, column in wanted.items():
                position = index.get(column)
                inside = position is not None and position < len(record)
                values[name] = record[position].strip() if inside else ""
            rows.append(RawRow(start, values, date_column))
        return rows


def read_account(path: str) -> str | None:
    """The account `account.json` names, or None when the case has none."""
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8-sig") as handle:
        account = json.load(handle)["account"]
    if not isinstance(account, str):
        raise ValueError(f"account.json needs account as text: {path}")
    return account


def choose_account(rows: list[RawRow], account: str | None) -> list[RawRow]:
    """The chosen account's rows, before any row is read. Without a choice, a second account
    refuses, naming its first line and every account id in the order each first appears."""
    if account is not None:
        return [row for row in rows if row.fields["account_id"] == account]
    accounts: list[str] = []
    second_line = 0
    for row in rows:
        if row.fields["account_id"] not in accounts:
            accounts.append(row.fields["account_id"])
            if len(accounts) == 2:
                second_line = row.line
    if len(accounts) > 1:
        raise Refusal(
            "account", {"row": second_line, "accounts": accounts}, "Second account present."
        )
    return rows


@dataclass(frozen=True)
class Series:
    dates: tuple[date, ...]
    closes: tuple[Fraction, ...]
    currency: str = ""  # blank means the activities' currency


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
    currencies: dict[str, str] = {}
    with open(path, newline="", encoding="utf-8-sig") as handle:
        for record in csv.DictReader(handle):
            symbol = record["symbol"].strip()
            currency = (record.get("currency") or "").strip()
            if currencies.setdefault(symbol, currency) != currency:
                raise ValueError(f"prices.csv needs one currency per symbol: {symbol}")
            by_symbol.setdefault(symbol, {})[parse_date(record["date"])] = parse_number(
                record["close"]
            )
    series = {}
    for symbol, closes in by_symbol.items():
        days = sorted(closes)
        series[symbol] = Series(tuple(days), tuple(closes[day] for day in days), currencies[symbol])
    return PriceBook(series)


def read_rates(path: str) -> dict[tuple[str, date], Fraction]:
    """One unit of the named currency, in the activities' currency on that date."""
    if not os.path.exists(path):
        return {}
    with open(path, newline="", encoding="utf-8-sig") as handle:
        return {
            (record["currency"].strip(), parse_date(record["date"])): parse_number(record["rate"])
            for record in csv.DictReader(handle)
        }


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
class Split:
    """On `day`, every `old` shares of `symbol` became `new` shares."""

    symbol: str
    day: date
    new: int
    old: int

    def ratio(self) -> Fraction:
        return Fraction(self.new, self.old)


def _count(text: str, path: str) -> int:
    if not text.strip().isdigit() or int(text) <= 0:
        raise ValueError(f"splits.csv needs whole share counts above zero: {path}")
    return int(text)


def read_splits(path: str) -> list[Split]:
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        return [
            Split(
                record["symbol"].strip(),
                parse_date(record["date"]),
                _count(record["new_shares"], path),
                _count(record["old_shares"], path),
            )
            for record in csv.DictReader(handle)
        ]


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
