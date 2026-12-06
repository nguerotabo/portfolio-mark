"""The sentence functions accept a matching report and reject one that breaks the sentence.

The numbers here are not engine results. They only check the function against its sentence.
"""

from __future__ import annotations

import pytest
from invariants import (
    bridge_sums_to_the_account,
    cash_row_moves_every_path_by_the_same_cents,
    flat_fund_leaves_timing_and_cash_at_zero,
    flat_fund_withdrawal_moves_no_step,
    pick_impacts_sum_to_stock_selection,
    reordering_same_timestamp_buys_changes_nothing,
    single_contribution_has_no_timing_gap,
    split_buy_moves_each_path_by_at_most_one_cent_per_extra_lot,
    twin_has_zero_impact,
    two_for_one_split_changes_nothing,
    withdrawal_moves_account_and_benchmark_by_the_same_cents_and_no_pick,
)


def _report(
    paths: tuple[int, int, int, int],
    steps: tuple[int, int, int],
    picks: list[dict] | None = None,
) -> dict:
    return {
        "paths": {
            "allOnDayOne": paths[0],
            "fundOnYourDates": paths[1],
            "benchmark": paths[2],
            "account": paths[3],
        },
        "steps": {
            "whenMoneyArrived": steps[0],
            "cashAndSales": steps[1],
            "stockSelection": steps[2],
        },
        "picks": picks
        if picks is not None
        else [{"symbol": "S1", "impact": steps[2], "dividends": 0, "lots": []}],
    }


def test_pick_impacts_sum_to_stock_selection() -> None:
    picks = [{"symbol": "A", "impact": 2}, {"symbol": "B", "impact": 3}]
    pick_impacts_sum_to_stock_selection(_report((0, 0, 0, 0), (0, 0, 5), picks))
    with pytest.raises(AssertionError, match="stock selection"):
        pick_impacts_sum_to_stock_selection(_report((0, 0, 0, 0), (0, 0, 4), picks))


def test_the_bridge_sums_to_the_account() -> None:
    # 10 + 1 + 2 + 3 = 16
    bridge_sums_to_the_account(_report((10, 11, 13, 16), (1, 2, 3)))
    with pytest.raises(AssertionError, match="account"):
        bridge_sums_to_the_account(_report((10, 11, 13, 15), (1, 2, 3)))


def test_a_fund_twin_has_zero_impact() -> None:
    report = _report((0, 0, 0, 0), (0, 0, 0), [{"symbol": "COPY", "impact": 0}])
    twin_has_zero_impact(report, "COPY")
    report["picks"][0]["impact"] = 1
    with pytest.raises(AssertionError, match="COPY"):
        twin_has_zero_impact(report, "COPY")


def test_a_flat_fund_leaves_both_steps_at_zero() -> None:
    flat_fund_leaves_timing_and_cash_at_zero(_report((5, 5, 5, 9), (0, 0, 4)))
    with pytest.raises(AssertionError, match="cash and sales"):
        flat_fund_leaves_timing_and_cash_at_zero(_report((5, 5, 6, 9), (0, 1, 3)))


def test_splitting_a_buy_allows_one_cent_per_extra_lot() -> None:
    before = _report((100, 100, 100, 100), (0, 0, 0))
    moved = _report((101, 99, 100, 101), (0, 0, 0))
    split_buy_moves_each_path_by_at_most_one_cent_per_extra_lot(before, moved, 1)
    too_far = _report((102, 100, 100, 100), (0, 0, 0))
    with pytest.raises(AssertionError, match="allOnDayOne"):
        split_buy_moves_each_path_by_at_most_one_cent_per_extra_lot(before, too_far, 1)


def test_reordering_same_timestamp_buys_changes_no_path_step_or_impact() -> None:
    before = _report(
        (1, 2, 3, 6), (1, 1, 3), [{"symbol": "B", "impact": 1}, {"symbol": "A", "impact": 2}]
    )
    after = _report(
        (1, 2, 3, 6), (1, 1, 3), [{"symbol": "A", "impact": 2}, {"symbol": "B", "impact": 1}]
    )
    reordering_same_timestamp_buys_changes_nothing(before, after)
    changed = _report(
        (1, 2, 3, 6), (1, 4, 3), [{"symbol": "A", "impact": 2}, {"symbol": "B", "impact": 1}]
    )
    with pytest.raises(AssertionError, match="cashAndSales"):
        reordering_same_timestamp_buys_changes_nothing(before, changed)


def test_one_contribution_has_no_timing_gap() -> None:
    single_contribution_has_no_timing_gap(_report((8, 8, 3, 4), (0, -5, 1)))
    with pytest.raises(AssertionError, match="when the money arrived"):
        single_contribution_has_no_timing_gap(_report((8, 9, 3, 4), (1, -6, 1)))


def test_a_cash_row_moves_every_path_equally_and_no_step() -> None:
    before = _report((10, 20, 30, 40), (10, 10, 10))
    after = _report((310, 320, 330, 340), (10, 10, 10))
    cash_row_moves_every_path_by_the_same_cents(before, after, 300)
    uneven = _report((310, 320, 330, 341), (10, 10, 10))
    with pytest.raises(AssertionError, match="account"):
        cash_row_moves_every_path_by_the_same_cents(before, uneven, 300)
    stepped = _report((310, 320, 330, 340), (10, 11, 10))
    with pytest.raises(AssertionError, match="cashAndSales"):
        cash_row_moves_every_path_by_the_same_cents(before, stepped, 300)


def test_a_withdrawal_moves_account_and_benchmark_equally_and_no_pick() -> None:
    before = _report((10, 20, 30, 40), (10, 10, 10))
    after = _report((5, 12, 25, 35), (7, 13, 10))
    withdrawal_moves_account_and_benchmark_by_the_same_cents_and_no_pick(before, after, -5)
    uneven = _report((5, 12, 25, 36), (7, 13, 11))
    with pytest.raises(AssertionError, match="account"):
        withdrawal_moves_account_and_benchmark_by_the_same_cents_and_no_pick(before, uneven, -5)
    picked = _report((5, 12, 25, 35), (7, 13, 10), [{"symbol": "S1", "impact": 9}])
    with pytest.raises(AssertionError, match="impacts"):
        withdrawal_moves_account_and_benchmark_by_the_same_cents_and_no_pick(before, picked, -5)


def test_a_two_for_one_split_changes_nothing() -> None:
    def full(account: int, warnings: list[dict]) -> dict:
        report = _report((10, 10, 10, account), (0, 0, account - 10))
        extra = {"bestPick": None, "headline": account - 10, "largestDrag": None}
        return {**report, **extra, "warnings": warnings}

    before = full(14, [])
    two_for_one_split_changes_nothing(before, full(14, []))
    with pytest.raises(AssertionError, match="paths"):
        two_for_one_split_changes_nothing(before, full(15, []))
    jump = {"code": "price-jump", "fields": {}}
    with pytest.raises(AssertionError, match="warnings"):
        two_for_one_split_changes_nothing(before, full(14, [jump]))


def test_a_flat_fund_withdrawal_moves_no_step() -> None:
    before = _report((10, 10, 10, 14), (0, 0, 4))
    flat_fund_withdrawal_moves_no_step(before, _report((5, 5, 5, 9), (0, 0, 4)))
    with pytest.raises(AssertionError, match="cashAndSales"):
        flat_fund_withdrawal_moves_no_step(before, _report((5, 5, 6, 9), (0, 1, 3)))
