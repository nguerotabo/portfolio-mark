"""The replay: four paths, three steps, the headline, the picks.

Everything is an exact Fraction in dollars until a lot is rounded once, to whole cents, half to
even. `round()` on a Fraction does exactly that.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date, timedelta
from fractions import Fraction
from typing import Any

from .activities import Activity, dollars_json, normalize
from .errors import Refusal
from .reader import (
    PriceBook,
    RawRow,
    Run,
    Split,
    choose_account,
    read_account,
    read_activities,
    read_distributions,
    read_prices,
    read_rates,
    read_run,
    read_splits,
)

WINDOW = 7  # days: next close for a trade, last close for a valuation, last rate for a close
JUMP = Fraction(1, 5)  # 20%


def cents(value: Fraction) -> int:
    """Dollars to whole cents, rounded once, half to even."""
    return round(value * 100)


@dataclass
class Lot:
    """Shares bought on one date, and what has happened to them since.

    Only fund lots use `start` and `sales` for distributions. On those lots, `start` is the
    purchase's fill date and `sales` holds each sale's fill date and the fraction it sold.
    """

    shares0: Fraction
    start: date
    shares: Fraction
    proceeds: Fraction = Fraction(0)
    sales: list[tuple[date, Fraction]] = field(default_factory=list)

    def held_before(self, ex_date: date) -> Fraction:
        """Shares held at the end of the day before `ex_date`."""
        if self.start >= ex_date:
            return Fraction(0)
        held = self.shares0
        for sale_date, fraction in self.sales:
            if sale_date < ex_date:
                held *= 1 - fraction
        return held


@dataclass
class Withdrawal:
    """One withdrawal's fund sale on the contribution paths."""

    day: date  # the row's date, which a shortfall warning names
    fill_date: date
    close: Fraction
    dollars: Fraction
    short_on_your_dates: bool


def sell_fund(lots: list[Lot], wanted: Fraction, close: Fraction, fill_date: date) -> bool:
    """Sell `wanted` fund shares at `close`, the same fraction from every lot, taking effect on
    `fill_date`. Proceeds stay inside each lot. When the lots hold fewer shares, sell them all and
    return False."""
    held = sum((lot.shares for lot in lots), Fraction(0))
    enough = wanted <= held
    if not held:
        return enough
    fraction = wanted / held if enough else Fraction(1)
    for lot in lots:
        sold = lot.shares * fraction
        lot.proceeds += sold * close
        lot.shares -= sold
        lot.sales.append((fill_date, fraction))
    return enough


class Replay:
    def __init__(
        self,
        run: Run,
        prices: PriceBook,
        distributions: dict[date, Fraction],
        splits: list[Split],
        has_deposit: bool,
        currency: str | None,
        rates: dict[tuple[str, date], Fraction],
    ) -> None:
        self.run = run
        self.fund = run.fund
        self.as_of = run.as_of
        self.prices = prices
        self.foreign = {
            symbol: series.currency
            for symbol, series in prices.series.items()
            if series.currency and series.currency != currency
        }
        if self.fund in self.foreign:
            # Neither fills nor valuations may use this listing. Keep the raw book for warnings.
            self.prices = PriceBook(prices.series.copy())
            del self.prices.series[self.fund]
        self.rates = rates
        self.splits = splits
        self.distributions = sorted(
            (ex_date, amount / self.factor(run.fund, ex_date))
            for ex_date, amount in distributions.items()
            if ex_date <= run.as_of
        )
        self.has_deposit = has_deposit
        self._valuations: dict[str, Fraction] = {}

        self.account_lots: dict[str, list[Lot]] = {}
        self.bench_lots: dict[str, list[Lot]] = {}
        self.day_by_day: list[Lot] = []  # fund on your dates
        self.contributions: list[Fraction] = []
        self.first_fill: tuple[date, Fraction] | None = None
        self.dividends: dict[str, int] = {}
        self.interest_and_tax = 0
        self.deposited = 0
        self.spent = 0
        self.withdrawn = 0
        self.withdrawals: list[Withdrawal] = []

    # --- market lookups ---

    def factor(self, symbol: str, day: date) -> Fraction:
        """New shares per share held on `day`, counting the splits after it, up to the as-of
        date. Shares times this, and closes divided by it, are on the as-of date's basis."""
        result = Fraction(1)
        for split in self.splits:
            if split.symbol == symbol and day < split.day <= self.as_of:
                result *= split.ratio()
        return result

    def rate(self, currency: str, day: date) -> Fraction:
        """Look back from the close's own date, never from the as-of date."""
        for offset in range(WINDOW + 1):
            rate = self.rates.get((currency, day - timedelta(days=offset)))
            if rate is not None:
                return rate
        raise Refusal(
            "missing-rate",
            {"currency": currency, "date": day.isoformat()},
            f"No {currency} rate within {WINDOW} days of {day.isoformat()}.",
        )

    def valuation(self, symbol: str) -> Fraction:
        """The close on the as-of date, or the last close in the 7 days before it."""
        if symbol not in self._valuations:
            found = self.prices.last_on_or_before(symbol, self.as_of)
            if found is None or (self.as_of - found[0]).days > WINDOW:
                raise Refusal(
                    "missing-close",
                    {"symbol": symbol, "date": self.as_of.isoformat()},
                    f"No close for {symbol} within {WINDOW} days of {self.as_of.isoformat()}.",
                )
            day, close = found
            close /= self.factor(symbol, day)
            if symbol in self.foreign:
                close *= self.rate(self.foreign[symbol], day)
            self._valuations[symbol] = close
        return self._valuations[symbol]

    def fill(self, symbol: str, day: date) -> tuple[date, Fraction]:
        """Where a trade on `day` lands: that day's close or the next within 7 days. When that next
        close is after the as-of date, the trade lands on the valuation close instead."""
        found = self.prices.first_on_or_after(symbol, day)
        if found is None or (found[0] - day).days > WINDOW:
            raise Refusal(
                "missing-close",
                {"symbol": symbol, "date": day.isoformat()},
                f"No close for {symbol} within {WINDOW} days of {day.isoformat()}.",
            )
        if found[0] > self.as_of:
            return self.as_of, self.valuation(symbol)
        return found[0], found[1] / self.factor(symbol, found[0])

    # --- the walk ---

    def walk(self, activities: list[Activity]) -> None:
        # Only lots still held need a valuation. Find the first such purchase for each symbol
        # so its close and rate can refuse before the fund's closes, in purchase order.
        held: dict[str, Fraction] = {}
        first_buy: dict[str, int] = {}
        for act in activities:
            if act.kind not in ("buy", "sale"):
                continue
            shares = act.shares * self.factor(act.symbol, act.day)
            if act.kind == "buy" and shares:
                first_buy.setdefault(act.symbol, act.row)
            change = shares if act.kind == "buy" else -shares
            held[act.symbol] = held.get(act.symbol, Fraction(0)) + change
            if held[act.symbol] < 0:
                break  # the walk will refuse this sale
            if not held[act.symbol]:
                first_buy.pop(act.symbol, None)
        for act in activities:
            needs_valuation = first_buy.get(act.symbol) == act.row
            if needs_valuation:
                self.valuation(act.symbol)
            self.apply(act)
            if needs_valuation and act.cash:
                self.valuation(self.fund)

    def apply(self, act: Activity) -> None:
        if act.kind == "buy":
            self._buy(act)
        elif act.kind == "sale":
            self._sale(act)
        elif act.kind == "deposit":
            self.deposited += act.cash
            self._contribute(act.day, Fraction(act.cash, 100))
        elif act.kind == "withdrawal":
            self._withdraw(act)
        elif act.kind == "dividend":
            self.dividends[act.symbol] = self.dividends.get(act.symbol, 0) + act.cash
        elif act.kind == "split":
            pass  # the factor already puts every share count on the as-of basis
        else:  # interest, tax, and fees land on every path, named symbol or not
            self.interest_and_tax += act.cash

    def _contribute(self, day: date, amount: Fraction) -> None:
        fill_date, close = self.fill(self.fund, day)
        if self.first_fill is None:
            self.first_fill = (fill_date, close)
        self.contributions.append(amount)
        self.day_by_day.append(Lot(amount / close, fill_date, amount / close))

    def _withdraw(self, act: Activity) -> None:
        # Your account and the benchmark only lose the cash. Fund on your dates also sells now, from
        # the lots it holds so far. All on day one sells in report(), once every lot is known.
        fill_date, close = self.fill(self.fund, act.day)
        dollars = Fraction(-act.cash, 100)
        self.withdrawn += -act.cash
        enough = sell_fund(self.day_by_day, dollars / close, close, fill_date)
        self.withdrawals.append(Withdrawal(act.day, fill_date, close, dollars, not enough))

    def _buy(self, act: Activity) -> None:
        spent = Fraction(-act.cash, 100)
        fill_date, close = self.fill(self.fund, act.day)
        self.spent += -act.cash
        shares = act.shares * self.factor(act.symbol, act.day)
        self.account_lots.setdefault(act.symbol, []).append(Lot(shares, act.day, shares))
        fund_shares = spent / close
        self.bench_lots.setdefault(act.symbol, []).append(Lot(fund_shares, fill_date, fund_shares))
        if not self.has_deposit:
            # With no deposits, each purchase is a contribution on its own date.
            self._contribute(act.day, spent)

    def _sale(self, act: Activity) -> None:
        lots = self.account_lots.get(act.symbol, [])
        held = sum((lot.shares for lot in lots), Fraction(0))
        shares = act.shares * self.factor(act.symbol, act.day)
        if shares > held:
            raise Refusal(
                "oversell",
                {"symbol": act.symbol, "date": act.day.isoformat()},
                "Oversell identified.",
            )
        fraction = shares / held if held else Fraction(0)
        fill_date, close = self.fill(self.fund, act.day)
        proceeds = Fraction(act.cash, 100)
        for lot in lots:
            sold = lot.shares * fraction
            if shares:
                lot.proceeds += proceeds * sold / shares
            lot.shares -= sold
        for lot in self.bench_lots.get(act.symbol, []):
            sold = lot.shares * fraction
            lot.proceeds += sold * close
            lot.shares -= sold
            lot.sales.append((fill_date, fraction))

    # --- values ---

    def _distribution_cash(self, lot: Lot) -> Fraction:
        return sum((lot.held_before(ex) * amount for ex, amount in self.distributions), Fraction(0))

    def _fund_lot_value(self, lot: Lot) -> Fraction:
        value = lot.proceeds + self._distribution_cash(lot)
        if lot.shares:
            value += lot.shares * self.valuation(self.fund)
        return value

    def _account_lot_value(self, symbol: str, lot: Lot) -> Fraction:
        value = lot.proceeds
        if lot.shares:
            value += lot.shares * self.valuation(symbol)
        return value

    def report(self, cash: int) -> dict[str, Any]:
        symbols = sorted(set(self.account_lots) | set(self.dividends))
        picks = []
        account_total = 0
        bench_total = 0
        for symbol in symbols:
            account_values = [
                cents(self._account_lot_value(symbol, lot))
                for lot in self.account_lots.get(symbol, [])
            ]
            fund_values = [
                cents(self._fund_lot_value(lot)) for lot in self.bench_lots.get(symbol, [])
            ]
            dividends = self.dividends.get(symbol, 0)
            account_total += sum(account_values)
            bench_total += sum(fund_values)
            picks.append(
                {
                    "symbol": symbol,
                    "impact": sum(account_values) + dividends - sum(fund_values),
                    "dividends": dividends,
                    "lots": [
                        {"account": mine, "fund": fund_path}
                        for mine, fund_path in zip(account_values, fund_values, strict=True)
                    ],
                }
            )

        day_by_day = sum(cents(self._fund_lot_value(lot)) for lot in self.day_by_day)
        all_on_day_one = 0
        shortfalls = []
        if self.first_fill is not None:
            first_date, first_close = self.first_fill
            # Every lot was bought on the first contribution date, so each withdrawal sells from all
            # of them, even the lots of contributions that came after it.
            day_one = [
                Lot(a / first_close, first_date, a / first_close) for a in self.contributions
            ]
            for withdrawal in self.withdrawals:
                wanted = withdrawal.dollars / withdrawal.close
                if not sell_fund(day_one, wanted, withdrawal.close, withdrawal.fill_date):
                    shortfalls.append(shortfall_warning(withdrawal.day, "allOnDayOne"))
                if withdrawal.short_on_your_dates:
                    shortfalls.append(shortfall_warning(withdrawal.day, "fundOnYourDates"))
            all_on_day_one = sum(cents(self._fund_lot_value(lot)) for lot in day_one)

        # Cash outside any lot. With deposits, the unspent deposits stay cash on your account and on
        # the benchmark. Without, every purchase is its own contribution, so that cash nets to zero.
        # Interest, tax, fees, and withdrawals are the same cash on every path.
        unspent = self.deposited - self.spent if self.has_deposit else 0
        every_path = self.interest_and_tax - self.withdrawn
        total_dividends = sum(self.dividends.values())

        all_on_day_one += every_path
        day_by_day += every_path
        benchmark = bench_total + unspent + every_path
        account = account_total + unspent + every_path + total_dividends

        when_money_arrived = day_by_day - all_on_day_one
        cash_and_sales = benchmark - day_by_day
        stock_selection = account - benchmark

        best = None
        for pick in picks:
            if pick["impact"] > 0 and (best is None or pick["impact"] > best["impact"]):
                best = pick
        drag = None
        for pick in picks:
            if pick["impact"] < 0 and (drag is None or pick["impact"] < drag["impact"]):
                drag = pick

        return {
            "asOf": self.run.as_of_text,
            "fund": self.fund,
            "paths": {
                "allOnDayOne": all_on_day_one,
                "fundOnYourDates": day_by_day,
                "benchmark": benchmark,
                "account": account,
            },
            "cash": cash,
            "steps": {
                "whenMoneyArrived": when_money_arrived,
                "cashAndSales": cash_and_sales,
                "stockSelection": stock_selection,
            },
            "headline": cash_and_sales + stock_selection,
            "picks": picks,
            "bestPick": best["symbol"] if best else None,
            "largestDrag": drag["symbol"] if drag else None,
            "shortfalls": shortfalls,
        }


def shortfall_warning(day: date, path: str) -> dict[str, Any]:
    name = "All on day one" if path == "allOnDayOne" else "Fund on your dates"
    day_text = day.isoformat()
    return {
        "code": "withdrawal-shortfall",
        "fields": {"date": day_text, "path": path},
        "message": f"{name} held fewer fund shares than the withdrawal on {day_text} needed.",
    }


def price_warnings(prices: PriceBook, splits: list[Split]) -> list[dict[str, Any]]:
    """A close more than 20% from the same symbol's previous close, when that close is at most 7
    days earlier. A split between the two closes is taken out of the previous one first."""
    warnings = []
    for symbol in sorted(prices.series):
        series = prices.series[symbol]
        for index in range(1, len(series.dates)):
            previous, current = series.closes[index - 1], series.closes[index]
            for split in splits:
                if (
                    split.symbol == symbol
                    and series.dates[index - 1] < split.day <= series.dates[index]
                ):
                    previous /= split.ratio()
            days = (series.dates[index] - series.dates[index - 1]).days
            if days <= WINDOW and previous != 0 and abs(current - previous) / previous > JUMP:
                day = series.dates[index].isoformat()
                before = series.dates[index - 1].isoformat()
                warnings.append(
                    {
                        "code": "price-jump",
                        "fields": {"symbol": symbol, "date": day, "previousDate": before},
                        "message": f"Close for {symbol} on {day} is more than 20% from {before}.",
                    }
                )
    return warnings


def _check_end_of_day(day: date, running: int) -> None:
    if running < 0:
        raise Refusal(
            "cash-below-zero",
            {"date": day.isoformat(), "shortfall": dollars_json(Fraction(-running, 100))},
            "Cash is below zero.",
        )


def _check_splits(activities: list[Activity], splits: list[Split]) -> None:
    """The split rows of one symbol on one date are one split, and it must match one in
    splits.csv: same symbol, within 7 days, the old count times the ratio within a share of the new
    count."""
    groups: dict[tuple[str, date], list[Activity]] = {}
    for act in activities:
        if act.kind == "split":
            groups.setdefault((act.symbol, act.day), []).append(act)
    for (symbol, day), rows in groups.items():
        new = sum((row.shares for row in rows if row.shares > 0), Fraction(0))
        old = -sum((row.shares for row in rows if row.shares < 0), Fraction(0))
        matched = new > 0 and any(
            split.symbol == symbol
            and abs((split.day - day).days) <= WINDOW
            and abs(old * split.ratio() - new) <= 1
            for split in splits
        )
        if not matched or old == 0:
            raise Refusal(
                "unmatched-split",
                {"symbol": symbol, "date": day.isoformat(), "row": rows[0].row},
                f"The split of {symbol} on {day.isoformat()} matches no split in splits.csv.",
            )


def _walk(case_dir: str) -> dict[str, Any]:
    raws: list[RawRow] = read_activities(os.path.join(case_dir, "activities.csv"))
    raws = choose_account(raws, read_account(os.path.join(case_dir, "account.json")))
    run = read_run(os.path.join(case_dir, "run.json"))
    prices = read_prices(os.path.join(case_dir, "prices.csv"))
    splits = read_splits(os.path.join(case_dir, "splits.csv"))

    # Each row's own reading rules come first, in file order, before any check across rows.
    read = (normalize(raw) for raw in raws)
    activities = sorted((act for act in read if act is not None), key=Activity.sort_key)
    has_deposit = any(act.kind == "deposit" for act in activities)
    last_activity = activities[-1].day if activities else None

    currency = None
    running = 0
    current_day = None
    for act in activities:
        if current_day is not None and act.day != current_day and has_deposit:
            _check_end_of_day(current_day, running)
        current_day = act.day

        if act.kind == "withdrawal" and not has_deposit:
            raise Refusal("withdrawal", {"row": act.row}, "Withdrawal in a file with no deposits.")
        if act.kind == "split":
            continue
        # The first row in sort order sets the currency.
        if currency is None:
            currency = act.currency
        if act.currency != currency:
            raise Refusal(
                "currency",
                {"currency": act.currency, "row": act.row},
                "Second currency present.",
            )
        if has_deposit or act.kind != "buy":
            running += act.cash
    if current_day is not None and has_deposit:
        _check_end_of_day(current_day, running)

    rows = [act.to_dict() for act in activities]
    if run is None:
        return {"activities": rows, "warnings": price_warnings(prices, splits)}

    if last_activity is not None and last_activity > run.as_of:
        raise Refusal(
            "as-of",
            {"asOf": run.as_of.isoformat(), "lastActivity": last_activity.isoformat()},
            "As of date is before last activity.",
        )
    _check_splits(activities, splits)
    by_symbol = read_distributions(os.path.join(case_dir, "distributions.csv"))
    rates = read_rates(os.path.join(case_dir, "rates.csv"))
    replay = Replay(run, prices, by_symbol.get(run.fund, {}), splits, has_deposit, currency, rates)
    replay.walk(activities)
    warnings = price_warnings(prices, splits)
    report = replay.report(cash=running)
    shortfalls = report.pop("shortfalls")
    report["activities"] = rows
    report["warnings"] = warnings + shortfalls
    return report


def run_case(case_dir: str) -> dict[str, Any]:
    """One case folder in, one report out. A refusal returns only the error."""
    try:
        return _walk(case_dir)
    except Refusal as refusal:
        return {"error": refusal.to_dict()}
