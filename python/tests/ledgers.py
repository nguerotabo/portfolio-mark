"""Hypothesis draws a ledger. The harness writes it as a case folder.

One to five symbols, sometimes the comparison fund itself. Deposits (EFT, Interac e-Transfer in,
other routes, and cashback), buys, sales no larger than the shares held, dividends, interest,
fees, and withdrawals. Some files arrive the way an export can: a byte-order mark, an extra
column, the closing line, and other type and sub-type names that read the same.
Some ledgers price one held stock in USD, with a daily rate into CAD.
The fund has distributions, and a close on every date the ledger needs. When the ledger has
deposits, purchases and withdrawals never take cash below zero. A ledger without deposits has no
withdrawal. Some withdrawals take all the cash they can, so a contribution path can come up short.
Some share counts and prices are chosen so a lot's value lands on a half cent: random prices
almost never do.

Nothing here is an expected cent. The two engines have to agree, and the invariant sentences
check the report.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal

from hypothesis import strategies as st

FUND = "FUND"
TWIN = "COPY"
ACCOUNT = "DEMO"
CURRENCY = "CAD"
HEADER = (
    "effective_date,effective_time,settlement_date,account_id,account_type,"
    "activity_type,activity_sub_type,description,direction,symbol,name,currency,"
    "quantity,unit_price,commission,net_cash_amount"
)
# 1, 2, 5, and 10 divide $0.005 into at most four decimal places, so a lot can sit on a half cent.
HALF_CENT_SHARES = (1, 2, 5, 10)
# EFT in, Interac e-Transfer in, and cashback. All three are contributions.
DEPOSIT_KINDS = ("deposit", "transfer", "cashback")
STYLES = ("plain", "export")
# (activity_type, activity_sub_type) for each row kind, in each style.
TYPES = {
    "plain": {
        "deposit": ("MoneyMovement", "EFT"),
        "transfer": ("MoneyMovement", "E_TRFIN"),
        "cashback": ("BonusPayment", "CASHBACK"),
        "withdrawal": ("MoneyMovement", "EFT"),
        "buy": ("Trade", "BUY"),
        "sell": ("Trade", "SELL"),
        "dividend": ("Dividend", "-"),
        "interest": ("Interest", "-"),
        "tax": ("Tax", "NRT"),
        "fee": ("Fee", "FEE"),
        "split": ("CorporateAction", "SPLIT"),
    },
    "export": {
        "deposit": ("MoneyMovement", "AFT_IN"),
        "transfer": ("MoneyMovement", "TRFIN"),
        "cashback": ("BonusPayment", "REFER"),
        "withdrawal": ("MoneyMovement", "E_TRFOUT"),
        "buy": ("Trade", "BUY"),
        "sell": ("Trade", "SELL"),
        "dividend": ("ReturnOfCapital", "-"),
        "interest": ("Interest", "FPLINT"),
        "tax": ("NonResidentTax", "-"),
        "fee": ("Fee", "DCTFEE"),
        "split": ("CorporateAction", "SPLIT"),
    },
}
EXTRA_COLUMN = ("account_name", "Demo account")
CLOSING_LINE = '"As of 2024-01-20 18:40 GMT-05:00"'
# Another account's row the readers would refuse, which account.json makes them skip.
OTHER_ACCOUNT_ROW = "2024-01-08,,,OTHER,,CorporateAction,MERGER,,,Stock X,,,0.5,,,"
START = date(2024, 1, 8)


def trading_days(count: int = 8) -> tuple[date, ...]:
    """Weekdays from 8 January 2024. Every activity and the as-of date is one of these."""
    found: list[date] = []
    day = START
    while len(found) < count:
        if day.weekday() < 5:
            found.append(day)
        day += timedelta(days=1)
    return tuple(found)


def plain(value: Decimal) -> str:
    """Decimal text with no exponent and no trailing zeros. Parsers read the text, never a float."""
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def half_cent_close(shares: int, dollars: int) -> Decimal:
    """A close where `shares` at this price is an exact half cent, before the one rounding.

    `shares` is 1, 2, 5, or 10. Those divide $0.005 into four decimal places or fewer.
    """
    if shares not in HALF_CENT_SHARES:
        raise ValueError(f"half-cent share count must be one of {HALF_CENT_SHARES}")
    return Decimal(dollars) + (Decimal("0.005") / Decimal(shares))


def whole_cents(amount: Decimal) -> bool:
    scaled = amount * 100
    return scaled == scaled.to_integral_value()


@dataclass(frozen=True)
class Row:
    day: int
    time: str
    kind: str  # deposit, transfer, cashback, withdrawal, buy, sell, dividend, interest, tax, fee,
    # split
    symbol: str
    shares: Decimal  # signed on a split row: the shares after, or minus the shares before
    price: Decimal
    cash: Decimal


@dataclass(frozen=True)
class Ledger:
    days: tuple[date, ...]
    as_of: int
    closes: tuple[tuple[str, tuple[Decimal, ...]], ...]
    distribution_day: int | None
    distribution: Decimal | None
    rows: tuple[Row, ...]
    # "plain" is the current header. "export" adds a byte-order mark, an extra column, a blank line
    # and the closing line, and writes other type and sub-type names that read the same.
    style: str = "plain"
    # (symbol, day): a 2-for-1 split, written to splits.csv.
    splits: tuple[tuple[str, int], ...] = ()
    # One held stock's symbol and the USD rates in day order. Trades are still in CAD.
    usd: tuple[str, tuple[Decimal, ...]] | None = None

    def close_on(self, symbol: str) -> tuple[Decimal, ...]:
        for name, series in self.closes:
            if name == symbol:
                return series
        raise KeyError(symbol)


@dataclass(frozen=True)
class Drawn:
    """One ledger and which of the pair-wise sentences apply to it."""

    ledger: Ledger
    split_index: int | None
    swap: tuple[int, int] | None
    single_contribution: bool
    flat_fund: bool
    twin_symbol: str | None
    # The day and dollars of a withdrawal the withdrawal sentences add. None without deposits.
    extra_withdrawal: tuple[int, Decimal] | None = None
    # The symbol and day of the 2-for-1 split the split sentence adds.
    stock_split: tuple[str, int] | None = None


def _walk(draw: st.DrawFn, count: int, *, flat: bool, falling: bool = False) -> tuple[Decimal, ...]:
    """Closes in cents. A step is at most 10 percent, so a 7-day move is not a price-jump warning.
    The warning fires above 20 percent. `falling` never steps up."""
    cents = draw(st.integers(1_000, 5_000))
    prices: list[Decimal] = []
    for _ in range(count):
        prices.append(Decimal(cents) / Decimal(100))
        if flat:
            continue
        room = max(1, cents // 10)
        step = draw(st.integers(-room, 0 if falling else room))
        cents = min(20_000, max(1_000, cents + step))
    return tuple(prices)


def _dollar_walk(draw: st.DrawFn, count: int) -> tuple[Decimal, ...]:
    """Whole-dollar closes. A one-dollar step from $12 is under 10 percent."""
    price = draw(st.integers(15, 40))
    series: list[Decimal] = []
    for _ in range(count):
        series.append(Decimal(price))
        price = min(60, max(12, price + draw(st.integers(-1, 1))))
    return tuple(series)


def _buy(day: int, time: str, symbol: str, shares: Decimal, price: Decimal) -> Row:
    cash = -(shares * price)
    if not whole_cents(cash):
        raise ValueError(f"buy cash {cash} is not whole cents")
    return Row(day, time, "buy", symbol, shares, price, cash)


def _sell(day: int, symbol: str, shares: Decimal, price: Decimal) -> Row:
    cash = shares * price
    if not whole_cents(cash):
        raise ValueError(f"sale cash {cash} is not whole cents")
    return Row(day, "11:00:00", "sell", symbol, shares, price, cash)


def _cash_row(day: int, time: str, kind: str, symbol: str, amount: Decimal) -> Row:
    if not whole_cents(amount):
        raise ValueError(f"{kind} cash {amount} is not whole cents")
    return Row(day, time, kind, symbol, Decimal(0), Decimal(0), amount)


def draw_book(
    draw: st.DrawFn,
    days: tuple[date, ...],
    *,
    flat: bool,
    deposits: bool,
    later_buy: bool,
    half: bool,
    second_deposit: bool = False,
    falling: bool = False,
) -> Drawn:
    """The ordinary ledger. `flat` freezes the fund and pays nothing. `half` puts one unsold lot
    on a half-cent close. `deposits` makes that one deposit the only contribution, unless
    `second_deposit` adds an e-Transfer or cashback later. A ledger with deposits may withdraw.
    `falling` only lets the fund go down, sells every share on day 3, and withdraws all the cash
    on a later day, so a contribution path can come up short."""
    count = len(days)
    fund_prices = _walk(draw, count, flat=flat, falling=falling)
    symbol_count = draw(st.integers(1, 4 if half else 5))
    symbols = [f"S{index}" for index in range(1, symbol_count + 1)]
    if draw(st.booleans()):
        symbols.append(FUND)
    closes: dict[str, tuple[Decimal, ...]] = {FUND: fund_prices}
    for symbol in symbols:
        if symbol != FUND:
            closes[symbol] = _walk(draw, count, flat=False)

    half_shares = 0
    if half:
        half_shares = draw(st.sampled_from(HALF_CENT_SHARES))
        dollars = draw(st.integers(10, 40))
        closes["S1"] = tuple(half_cent_close(half_shares, dollars) for _ in range(count))

    def price_of(symbol: str, day: int) -> Decimal:
        return closes[symbol if symbol != FUND else FUND][day]

    same_time = "10:00:00"
    if half:
        left_shares = Decimal(half_shares)
        left_price = Decimal(draw(st.integers(10, 40)))
    else:
        left_shares = Decimal(draw(st.integers(2, 12)) * 2)
        left_price = price_of(symbols[0], 1)
    right_symbol = symbols[1] if len(symbols) > 1 else symbols[0]
    if half and right_symbol == "S1":
        right_shares = Decimal(draw(st.integers(1, 6)))
        right_price = Decimal(draw(st.integers(10, 40)))
    else:
        right_shares = Decimal(draw(st.integers(1, 10)))
        right_price = price_of(right_symbol, 1)
    rows = [
        _buy(1, same_time, symbols[0], left_shares, left_price),
        _buy(1, same_time, right_symbol, right_shares, right_price),
    ]
    held = {symbol: Decimal(0) for symbol in symbols}
    held[symbols[0]] += left_shares
    held[right_symbol] += right_shares

    # A sale no larger than the shares held. The half-cent lot is not sold, so its value stays
    # shares times the as-of close. Under a falling fund every share is sold, so the account has
    # more cash than the contribution paths have fund.
    sale_symbol = None
    for symbol in symbols:
        if half and symbol == "S1":
            continue
        if held[symbol] >= 2:
            sale_symbol = symbol
            break
    if falling:
        for symbol in symbols:
            if held[symbol] > 0:
                rows.append(_sell(3, symbol, held[symbol], price_of(symbol, 3)))
                held[symbol] = Decimal(0)
    elif sale_symbol is not None:
        sold = Decimal(draw(st.integers(1, int(held[sale_symbol]))))
        rows.append(_sell(3, sale_symbol, sold, price_of(sale_symbol, 3)))
        held[sale_symbol] -= sold

    if later_buy:
        symbol = symbols[draw(st.integers(0, len(symbols) - 1))]
        if not (half and symbol == "S1"):
            shares = Decimal(draw(st.integers(1, 8)))
            buy_price = price_of(symbol, 4) if not (half and symbol == "S1") else left_price
            rows.append(_buy(4, "10:30:00", symbol, shares, buy_price))
            held[symbol] += shares

    dividend_symbol = next((symbol for symbol, shares in held.items() if shares > 0), None)
    if dividend_symbol is not None:
        dividend = Decimal(draw(st.integers(1, 20)))
        rows.append(_cash_row(5, "12:00:00", "dividend", dividend_symbol, dividend))
    rows.append(_cash_row(6, "13:00:00", "interest", "", Decimal(draw(st.integers(1, 5)))))

    if deposits:
        cost = sum((-row.cash for row in rows if row.kind == "buy"), Decimal(0))
        deposit = cost + Decimal(50)
        rows.insert(0, _cash_row(0, "", draw(st.sampled_from(DEPOSIT_KINDS)), "", deposit))
    if deposits and second_deposit:
        kind = draw(st.sampled_from(("transfer", "cashback")))
        amount = Decimal(draw(st.integers(1, 30)))
        rows.append(_cash_row(draw(st.integers(1, 6)), "09:00:00", kind, "", amount))

    distribution_day = None if flat else 5
    distribution = None if flat else Decimal("0.50")
    usd = None
    stocks = [symbol for symbol, shares in held.items() if shares and symbol != FUND]
    if stocks and not half and draw(st.booleans()):
        symbol = draw(st.sampled_from(stocks))
        rates = tuple(Decimal(draw(st.integers(12_000, 15_000))) / 10_000 for _ in days)
        usd = (symbol, rates)
    ledger = Ledger(
        days,
        len(days) - 1,
        tuple(sorted(closes.items())),
        distribution_day,
        distribution,
        tuple(rows),
        draw(st.sampled_from(STYLES)),
        usd=usd,
    )
    extra_withdrawal = None
    if deposits:
        if second_deposit or draw(st.booleans()):
            day = draw(st.integers(3 if falling else 1, ledger.as_of))
            room = withdrawal_room(ledger, day)
            all_of_it = falling or draw(st.booleans())
            amount = room if all_of_it else min(room, Decimal(draw(st.integers(1, 50))))
            if amount > 0:
                ledger = add_withdrawal(ledger, day, amount)
        day = draw(st.integers(1, ledger.as_of))
        amount = min(withdrawal_room(ledger, day), Decimal(draw(st.integers(1, 50))))
        if amount > 0:
            extra_withdrawal = (day, amount)
    split_index = next(index for index, row in enumerate(ledger.rows) if row.kind == "buy")
    if ledger.rows[split_index].shares < 2:
        split_at = None
    else:
        split_at = split_index
    same_time_buys = [
        index
        for index, row in enumerate(ledger.rows)
        if row.kind == "buy" and row.time == same_time
    ]
    first, second = same_time_buys
    return Drawn(
        ledger=ledger,
        split_index=split_at,
        swap=(first, second),
        single_contribution=deposits and not second_deposit,
        flat_fund=flat,
        twin_symbol=None,
        extra_withdrawal=extra_withdrawal,
    )


def draw_twin(draw: st.DrawFn, days: tuple[date, ...]) -> Drawn:
    """COPY trades, closes, and pays exactly as FUND does. Whole shares, so the cash is exact."""
    count = len(days)
    prices = _dollar_walk(draw, count)
    closes = ((FUND, prices), (TWIN, prices))
    buy_price = prices[1]
    sale_price = prices[3]
    rows = (
        _buy(1, "10:00:00", TWIN, Decimal(4), buy_price),
        _buy(1, "10:00:00", TWIN, Decimal(6), buy_price),
        _sell(3, TWIN, Decimal(4), sale_price),
        _cash_row(5, "12:00:00", "dividend", TWIN, Decimal("3")),
    )
    ledger = Ledger(
        days, len(days) - 1, closes, 5, Decimal("0.50"), rows, draw(st.sampled_from(STYLES))
    )
    return Drawn(
        ledger=ledger,
        split_index=0,
        swap=(0, 1),
        single_contribution=False,
        flat_fund=False,
        twin_symbol=TWIN,
    )


@st.composite
def ledgers(draw: st.DrawFn) -> Drawn:
    """The Checks strategy. Each kind is a shape one of the sentences talks about, and every kind
    is something both engines have to agree on."""
    drawn = draw(_drawn_book())
    symbols = [symbol for symbol, _series in drawn.ledger.closes]
    split = (draw(st.sampled_from(symbols)), draw(st.integers(1, drawn.ledger.as_of)))
    return replace(drawn, stock_split=split)


@st.composite
def _drawn_book(draw: st.DrawFn) -> Drawn:
    days = trading_days(8)
    kinds = ("moving", "moving", "flat", "single", "twin", "half", "withdrawing")
    kind = draw(st.sampled_from(kinds))
    if kind == "twin":
        return draw_twin(draw, days)
    if kind == "withdrawing":
        return draw_book(
            draw,
            days,
            flat=False,
            deposits=True,
            later_buy=True,
            half=False,
            second_deposit=True,
            falling=draw(st.booleans()),
        )
    if kind == "half":
        return draw_book(draw, days, flat=False, deposits=True, later_buy=False, half=True)
    if kind == "flat":
        return draw_book(draw, days, flat=True, deposits=True, later_buy=False, half=False)
    if kind == "single":
        return draw_book(draw, days, flat=False, deposits=True, later_buy=True, half=False)
    return draw_book(draw, days, flat=False, deposits=False, later_buy=True, half=False)


def split_buy(ledger: Ledger, index: int) -> Ledger:
    """One buy becomes two same-day buys at the same price. That is one extra lot."""
    row = ledger.rows[index]
    if row.kind != "buy" or row.shares < 2:
        raise ValueError("only a buy of at least two shares can be split")
    left = (row.shares // 2).to_integral_value()
    right = row.shares - left
    rows = list(ledger.rows)
    rows[index : index + 1] = [
        _buy(row.day, row.time, row.symbol, left, row.price),
        _buy(row.day, row.time, row.symbol, right, row.price),
    ]
    return replace(ledger, rows=tuple(rows))


def stock_split(ledger: Ledger, symbol: str, day: int) -> Ledger:
    """`symbol` splits 2-for-1 on `day`. From that day, its trades have twice the shares at half the
    price, so the same cash, and its closes and distributions are halved. The export's two rows
    record the shares held the day before, and none are written when there were none."""
    held = Decimal(0)
    rows: list[Row] = []
    for row in ledger.rows:
        trade = row.kind in ("buy", "sell") and row.symbol == symbol
        if trade and row.day < day:
            held += row.shares if row.kind == "buy" else -row.shares
        if trade and row.day >= day:
            row = replace(row, shares=row.shares * 2, price=row.price / 2)
        rows.append(row)
    if held:
        rows += [
            Row(day, "", "split", symbol, held * 2, Decimal(0), Decimal(0)),
            Row(day, "", "split", symbol, -held, Decimal(0), Decimal(0)),
        ]
    closes = []
    for name, series in ledger.closes:
        if name == symbol:
            series = tuple(
                close / 2 if index >= day else close for index, close in enumerate(series)
            )
        closes.append((name, series))
    distribution = ledger.distribution
    paid_after = ledger.distribution_day is not None and ledger.distribution_day >= day
    if distribution is not None and symbol == FUND and paid_after:
        distribution /= 2
    return replace(
        ledger,
        closes=tuple(closes),
        distribution=distribution,
        rows=tuple(rows),
        splits=ledger.splits + ((symbol, day),),
    )


def swap_rows(ledger: Ledger, first: int, second: int) -> Ledger:
    """File order of two buys that already share a timestamp. The reader keeps that order."""
    rows = list(ledger.rows)
    left, right = rows[first], rows[second]
    same_buy = left.kind == "buy" and right.kind == "buy"
    same_stamp = left.day == right.day and left.time == right.time
    if not same_buy or not same_stamp:
        raise ValueError("the two rows do not share a buy timestamp")
    rows[first], rows[second] = right, left
    return replace(ledger, rows=tuple(rows))


def add_cash_row(ledger: Ledger, kind: str, amount: Decimal) -> Ledger:
    """An interest, tax, or fee row on the as-of date, after every other row."""
    row = _cash_row(ledger.as_of, "23:59:59", kind, "", amount)
    return replace(ledger, rows=ledger.rows + (row,))


def withdrawal_room(ledger: Ledger, day: int) -> Decimal:
    """The most a withdrawal on `day` can take with every end of day from then on still zero or
    more."""
    ends = [
        sum((row.cash for row in ledger.rows if row.day <= index), Decimal(0))
        for index in range(day, len(ledger.days))
    ]
    return max(Decimal(0), min(ends))


def add_withdrawal(ledger: Ledger, day: int, amount: Decimal) -> Ledger:
    """A withdrawal of `amount` dollars on `day`, after that day's buys, sale, dividend, and
    interest."""
    row = _cash_row(day, "14:00:00", "withdrawal", "", -amount)
    return replace(ledger, rows=ledger.rows + (row,))


def end_of_day_cash_stays_non_negative(ledger: Ledger) -> bool:
    """The deposit rule: when the file has a deposit, the running sum is zero or more at the end
    of every day. A file with no deposit does not have that rule."""
    if not any(row.kind in DEPOSIT_KINDS for row in ledger.rows):
        return True
    ordered = sorted(
        enumerate(ledger.rows),
        key=lambda item: (ledger.days[item[1].day], item[1].time, item[0]),
    )
    running = Decimal(0)
    current: date | None = None
    for _, row in ordered:
        day = ledger.days[row.day]
        if current is not None and day != current and running < 0:
            return False
        current = day
        running += row.cash
    return running >= 0


def render(ledger: Ledger) -> dict[str, str]:
    """The case files. `distributions.csv` is absent when the fund pays nothing."""
    files = {
        "activities.csv": _activities(ledger),
        "prices.csv": _prices(ledger),
        "run.json": (
            '{"asOf": "' + ledger.days[ledger.as_of].isoformat() + '", "fund": "' + FUND + '"}\n'
        ),
    }
    if ledger.distribution is not None and ledger.distribution_day is not None:
        ex_date = ledger.days[ledger.distribution_day].isoformat()
        files["distributions.csv"] = (
            f"symbol,ex_date,amount_per_share\n{FUND},{ex_date},{plain(ledger.distribution)}\n"
        )
    if ledger.splits:
        lines = ["symbol,date,new_shares,old_shares"]
        lines += [f"{symbol},{ledger.days[day].isoformat()},2,1" for symbol, day in ledger.splits]
        files["splits.csv"] = "\n".join(lines) + "\n"
    if ledger.usd is not None:
        _, rates = ledger.usd
        lines = ["currency,date,rate"]
        for day, rate in zip(ledger.days, rates, strict=True):
            lines.append(f"USD,{day.isoformat()},{plain(rate)}")
        files["rates.csv"] = "\n".join(lines) + "\n"
    if ledger.style == "export":
        files["account.json"] = '{"account": "' + ACCOUNT + '"}\n'
    return files


def spreadsheet(value: Decimal) -> str:
    """Money the way a spreadsheet re-saves it, `-$1,234.5`, quoted when it holds a comma."""
    sign = "-" if value < 0 else ""
    whole, _, cents = plain(abs(value)).partition(".")
    text = sign + "$" + f"{int(whole):,}" + ("." + cents if cents else "")
    return f'"{text}"' if "," in text else text


def case_text(ledger: Ledger) -> str:
    return "\n".join(f"----- {name}\n{body.rstrip()}" for name, body in render(ledger).items())


def _activities(ledger: Ledger) -> str:
    export = ledger.style == "export"
    header = HEADER.split(",")
    if export:
        # A byte-order mark, and an extra column after account_id that both readers ignore.
        header.insert(header.index("account_id") + 1, EXTRA_COLUMN[0])
        header[0] = "\ufeff" + header[0]
    lines = [",".join(header)]
    if export:
        other = OTHER_ACCOUNT_ROW.split(",")
        other.insert(HEADER.split(",").index("account_id") + 1, "Other account")
        lines.append(",".join(other))
    for row in ledger.rows:
        fields = _activity(ledger, row)
        if export:
            fields.insert(HEADER.split(",").index("account_id") + 1, EXTRA_COLUMN[1])
        lines.append(",".join(fields))
    if export:
        lines += ["", CLOSING_LINE]
    return "\n".join(lines) + "\n"


def _activity(ledger: Ledger, row: Row) -> list[str]:
    kind = TYPES[ledger.style][row.kind]
    money = spreadsheet if ledger.style == "export" else plain
    quantity = ""
    price = ""
    commission = ""
    if row.kind in ("buy", "sell"):
        # The real export prints a sale's quantity with a minus.
        quantity = plain(-row.shares if row.kind == "sell" else row.shares)
        price = money(row.price)
        commission = "0"
    elif row.kind in ("dividend", "transfer", "cashback", "withdrawal"):
        # The quantity column copies the cash and is ignored.
        quantity = plain(row.cash)
    elif row.kind == "split":
        # The export prints no currency and no cash on a split row.
        return [
            ledger.days[row.day].isoformat(),
            row.time,
            "",
            ACCOUNT,
            "",
            kind[0],
            kind[1],
            "",
            "",
            row.symbol,
            "",
            "",
            plain(row.shares),
            "",
            "",
            "",
        ]
    fields = [
        ledger.days[row.day].isoformat(),
        row.time,
        "",
        ACCOUNT,
        "",
        kind[0],
        kind[1],
        "",
        "",
        row.symbol,
        "",
        CURRENCY,
        quantity,
        price,
        commission,
        money(row.cash),
    ]
    return fields


def _prices(ledger: Ledger) -> str:
    lines = ["symbol,date,close" + (",currency" if ledger.usd else "")]
    for symbol, series in ledger.closes:
        if len(series) != len(ledger.days):
            raise ValueError(f"{symbol} needs a close on every date")
        currency = ""
        if ledger.usd is not None:
            currency = ",USD" if symbol == ledger.usd[0] else ","
        for day, close in zip(ledger.days, series, strict=True):
            lines.append(f"{symbol},{day.isoformat()},{plain(close)}{currency}")
    return "\n".join(lines) + "\n"
