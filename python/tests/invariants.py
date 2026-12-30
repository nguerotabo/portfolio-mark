"""The invariant sentences from Checks in docs/DESIGN.md, as code.

Each docstring is one of those sentences. The body checks that sentence and nothing past it.
"""

from __future__ import annotations

from typing import Any

PATHS = ("allOnDayOne", "fundOnYourDates", "benchmark", "account")
STEPS = ("whenMoneyArrived", "cashAndSales", "stockSelection")


def _sentence(function: Any) -> str:
    return " ".join((function.__doc__ or "").split())


class InvariantBreak(AssertionError):
    """A generated report broke one sentence. Both engines had already agreed, or the two
    variants of one engine had."""

    def __init__(self, sentence: str, detail: str) -> None:
        super().__init__(f"{sentence} {detail}")
        self.sentence = sentence


def pick_impacts_sum_to_stock_selection(report: dict[str, Any]) -> None:
    """The pick impacts sum to stock selection, exactly."""
    impacts = sum(pick["impact"] for pick in report["picks"])
    stock_selection = report["steps"]["stockSelection"]
    if impacts != stock_selection:
        raise InvariantBreak(
            _sentence(pick_impacts_sum_to_stock_selection),
            f"pick impacts sum to {impacts}, stock selection is {stock_selection}",
        )


def bridge_sums_to_the_account(report: dict[str, Any]) -> None:
    """All on day one plus the three steps equals your account, exactly."""
    total = report["paths"]["allOnDayOne"] + sum(report["steps"][name] for name in STEPS)
    account = report["paths"]["account"]
    if total != account:
        raise InvariantBreak(
            _sentence(bridge_sums_to_the_account),
            f"all on day one plus the three steps is {total}, the account is {account}",
        )


def twin_has_zero_impact(report: dict[str, Any], symbol: str) -> None:
    """A stock that trades, closes, and pays exactly like the fund has zero impact, exactly,
    when the generator uses whole shares so the cash is exact."""
    impacts = [pick["impact"] for pick in report["picks"] if pick["symbol"] == symbol]
    if impacts != [0]:
        raise InvariantBreak(
            _sentence(twin_has_zero_impact),
            f"{symbol} impact is {impacts}",
        )


def flat_fund_leaves_timing_and_cash_at_zero(report: dict[str, Any]) -> None:
    """With a fund whose close never changes and that pays nothing, "when the money arrived"
    and "cash and sales" are both zero, exactly."""
    timing = report["steps"]["whenMoneyArrived"]
    cash = report["steps"]["cashAndSales"]
    if timing != 0 or cash != 0:
        raise InvariantBreak(
            _sentence(flat_fund_leaves_timing_and_cash_at_zero),
            f"when the money arrived is {timing}, cash and sales is {cash}",
        )


def split_buy_moves_each_path_by_at_most_one_cent_per_extra_lot(
    before: dict[str, Any], after: dict[str, Any], extra_lots: int
) -> None:
    """Splitting a buy into two same-day buys at the same price moves no path value by more
    than a cent per extra lot."""
    limit = extra_lots
    for name in PATHS:
        moved = abs(after["paths"][name] - before["paths"][name])
        if moved > limit:
            raise InvariantBreak(
                _sentence(split_buy_moves_each_path_by_at_most_one_cent_per_extra_lot),
                f"{name} moved {moved} cents, and the extra lots allow {limit}",
            )


def reordering_same_timestamp_buys_changes_nothing(
    before: dict[str, Any], after: dict[str, Any]
) -> None:
    """Reordering buys that share a timestamp changes no path, step, or impact."""
    for name in PATHS:
        if after["paths"][name] != before["paths"][name]:
            raise InvariantBreak(
                _sentence(reordering_same_timestamp_buys_changes_nothing),
                f"path {name} changed from {before['paths'][name]} to {after['paths'][name]}",
            )
    for name in STEPS:
        if after["steps"][name] != before["steps"][name]:
            raise InvariantBreak(
                _sentence(reordering_same_timestamp_buys_changes_nothing),
                f"step {name} changed from {before['steps'][name]} to {after['steps'][name]}",
            )
    before_impacts = {pick["symbol"]: pick["impact"] for pick in before["picks"]}
    after_impacts = {pick["symbol"]: pick["impact"] for pick in after["picks"]}
    if before_impacts != after_impacts:
        raise InvariantBreak(
            _sentence(reordering_same_timestamp_buys_changes_nothing),
            f"impacts changed from {before_impacts} to {after_impacts}",
        )


def single_contribution_has_no_timing_gap(report: dict[str, Any]) -> None:
    """A ledger with a single contribution has "when the money arrived" equal to zero."""
    timing = report["steps"]["whenMoneyArrived"]
    if timing != 0:
        raise InvariantBreak(
            _sentence(single_contribution_has_no_timing_gap),
            f"when the money arrived is {timing}",
        )


def cash_row_moves_every_path_by_the_same_cents(
    before: dict[str, Any], after: dict[str, Any], cents: int
) -> None:
    """Adding an interest, tax, or fee row moves all four paths by the same cents, and no step."""
    for name in PATHS:
        moved = after["paths"][name] - before["paths"][name]
        if moved != cents:
            raise InvariantBreak(
                _sentence(cash_row_moves_every_path_by_the_same_cents),
                f"{name} moved {moved} cents, and the row is {cents}",
            )
    for name in STEPS:
        if after["steps"][name] != before["steps"][name]:
            raise InvariantBreak(
                _sentence(cash_row_moves_every_path_by_the_same_cents),
                f"step {name} changed from {before['steps'][name]} to {after['steps'][name]}",
            )


def withdrawal_moves_account_and_benchmark_by_the_same_cents_and_no_pick(
    before: dict[str, Any], after: dict[str, Any], cents: int
) -> None:
    """Adding a withdrawal moves your account and the benchmark by the same cents, and no pick."""
    for name in ("benchmark", "account"):
        moved = after["paths"][name] - before["paths"][name]
        if moved != cents:
            raise InvariantBreak(
                _sentence(withdrawal_moves_account_and_benchmark_by_the_same_cents_and_no_pick),
                f"{name} moved {moved} cents, and the withdrawal is {cents}",
            )
    before_impacts = {pick["symbol"]: pick["impact"] for pick in before["picks"]}
    after_impacts = {pick["symbol"]: pick["impact"] for pick in after["picks"]}
    if before_impacts != after_impacts:
        raise InvariantBreak(
            _sentence(withdrawal_moves_account_and_benchmark_by_the_same_cents_and_no_pick),
            f"impacts changed from {before_impacts} to {after_impacts}",
        )


def two_for_one_split_changes_nothing(before: dict[str, Any], after: dict[str, Any]) -> None:
    """Splitting one symbol 2-for-1 partway through, with its later quantities doubled and its
    later prices, closes, and distributions halved, changes no path, step, pick, or warning,
    exactly."""
    for name in ("paths", "steps", "headline", "picks", "bestPick", "largestDrag", "warnings"):
        if after[name] != before[name]:
            raise InvariantBreak(
                _sentence(two_for_one_split_changes_nothing),
                f"{name} changed from {before[name]} to {after[name]}",
            )


def flat_fund_withdrawal_moves_no_step(before: dict[str, Any], after: dict[str, Any]) -> None:
    """With a fund whose close never changes and that pays nothing, a withdrawal that no
    contribution path is short on moves no step."""
    for name in STEPS:
        if after["steps"][name] != before["steps"][name]:
            raise InvariantBreak(
                _sentence(flat_fund_withdrawal_moves_no_step),
                f"step {name} changed from {before['steps'][name]} to {after['steps'][name]}",
            )
