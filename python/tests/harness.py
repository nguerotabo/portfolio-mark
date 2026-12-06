"""Write each ledger as a case, run both engines, compare every field, and check the sentences."""

from __future__ import annotations

import json
import subprocess
from decimal import Decimal
from pathlib import Path

from invariants import (
    InvariantBreak,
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
from ledgers import (
    Drawn,
    Ledger,
    add_cash_row,
    add_withdrawal,
    case_text,
    end_of_day_cash_stays_non_negative,
    render,
    split_buy,
    stock_split,
    swap_rows,
)

from verifier import run_case
from verifier.compare import check_same

ROOT = Path(__file__).resolve().parents[2]
JAR = ROOT / "java" / "build" / "libs" / "mark.jar"
_BUILT = False


def ensure_jar() -> list[str]:
    """The fat jar. One build per process, then each batch is one JVM start."""
    global _BUILT
    if not _BUILT:
        subprocess.run(
            ["./gradlew", "jar", "-q"],
            cwd=ROOT / "java",
            check=True,
        )
        _BUILT = True
    return ["java", "-jar", str(JAR)]


def write_cases(root: Path, cases: list[tuple[str, Ledger]]) -> None:
    for name, ledger in cases:
        folder = root / name
        folder.mkdir(parents=True)
        for filename, body in render(ledger).items():
            (folder / filename).write_text(body, encoding="utf-8")


def run_java(java: list[str], root: Path, count: int) -> list[dict]:
    done = subprocess.run(
        [*java, str(root)],
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )
    lines = [line for line in done.stdout.splitlines() if line.strip()]
    if done.returncode != 0 or len(lines) != count:
        detail = done.stderr.strip() or f"exit {done.returncode}, {len(lines)} lines"
        raise RuntimeError(detail)
    return [json.loads(line) for line in lines]


def _fail(ledger: Ledger, message: str) -> None:
    raise AssertionError(f"{message}\n\n{case_text(ledger)}")


def _variants(drawn: Drawn) -> list[tuple[str, Ledger, str]]:
    """(folder name, ledger, role). Role says which sentence uses this case."""
    found: list[tuple[str, Ledger, str]] = [("00-base", drawn.ledger, "base")]
    if drawn.split_index is not None:
        found.append(("01-split", split_buy(drawn.ledger, drawn.split_index), "split"))
    if drawn.swap is not None:
        found.append(("02-swap", swap_rows(drawn.ledger, *drawn.swap), "swap"))
    found.append(("03-interest", add_cash_row(drawn.ledger, "interest", Decimal("3")), "interest"))
    taxed = add_cash_row(drawn.ledger, "tax", Decimal("-1"))
    if end_of_day_cash_stays_non_negative(taxed):
        found.append(("04-tax", taxed, "tax"))
    if drawn.extra_withdrawal is not None:
        withdrawn = add_withdrawal(drawn.ledger, *drawn.extra_withdrawal)
        found.append(("05-withdrawal", withdrawn, "withdrawal"))
    # Java reports the folders in name order, so the list keeps that order too.
    charged = add_cash_row(drawn.ledger, "fee", Decimal("-2"))
    if end_of_day_cash_stays_non_negative(charged):
        found.append(("06-fee", charged, "fee"))
    if drawn.stock_split is not None:
        found.append(
            ("07-stock-split", stock_split(drawn.ledger, *drawn.stock_split), "stock-split")
        )
    return found


def _short(report: dict) -> bool:
    return any(warning["code"] == "withdrawal-shortfall" for warning in report["warnings"])


def _require_report(ledger: Ledger, name: str, engine: str, report: dict) -> None:
    if "error" in report:
        error = report["error"]
        _fail(ledger, f"{name}: {engine} refused {error.get('code')} {error.get('fields')}")
    if "paths" not in report:
        _fail(ledger, f"{name}: {engine} report has no paths")


def check_drawn(drawn: Drawn) -> None:
    """One ledger, its variants, both engines, every field, then the sentences that apply."""
    java = ensure_jar()
    variants = _variants(drawn)
    root_text = subprocess.check_output(["mktemp", "-d"], text=True).strip()
    root = Path(root_text)
    try:
        write_cases(root, [(name, ledger) for name, ledger, _role in variants])
        python_reports = []
        for name, ledger, _role in variants:
            try:
                python_reports.append(run_case(str(root / name)))
            except Exception as problem:
                _fail(ledger, f"{name}: python failed: {problem}")
        try:
            java_reports = run_java(java, root, len(variants))
        except (RuntimeError, OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as problem:
            _fail(drawn.ledger, f"java failed: {problem}")
        by_role: dict[str, dict] = {}
        for (name, ledger, role), python_report, java_report in zip(
            variants, python_reports, java_reports, strict=True
        ):
            difference = check_same(java_report, python_report)
            if difference:
                _fail(ledger, f"{name}: java vs python: {difference}")
            _require_report(ledger, name, "java", java_report)
            _require_report(ledger, name, "python", python_report)
            try:
                pick_impacts_sum_to_stock_selection(java_report)
                bridge_sums_to_the_account(java_report)
            except InvariantBreak as problem:
                _fail(ledger, str(problem))
            by_role[role] = java_report
        base = by_role["base"]
        try:
            if drawn.single_contribution:
                single_contribution_has_no_timing_gap(base)
            if drawn.flat_fund:
                flat_fund_leaves_timing_and_cash_at_zero(base)
            if drawn.twin_symbol is not None:
                twin_has_zero_impact(base, drawn.twin_symbol)
            if "split" in by_role:
                split_buy_moves_each_path_by_at_most_one_cent_per_extra_lot(
                    base, by_role["split"], 1
                )
            if "swap" in by_role:
                reordering_same_timestamp_buys_changes_nothing(base, by_role["swap"])
            cash_row_moves_every_path_by_the_same_cents(base, by_role["interest"], 300)
            if "tax" in by_role:
                cash_row_moves_every_path_by_the_same_cents(base, by_role["tax"], -100)
            if "fee" in by_role:
                cash_row_moves_every_path_by_the_same_cents(base, by_role["fee"], -200)
            if "withdrawal" in by_role and drawn.extra_withdrawal is not None:
                withdrawn = by_role["withdrawal"]
                cents = -int(drawn.extra_withdrawal[1] * 100)
                withdrawal_moves_account_and_benchmark_by_the_same_cents_and_no_pick(
                    base, withdrawn, cents
                )
                if drawn.flat_fund and not _short(withdrawn):
                    flat_fund_withdrawal_moves_no_step(base, withdrawn)
            if "stock-split" in by_role:
                two_for_one_split_changes_nothing(base, by_role["stock-split"])
        except InvariantBreak as problem:
            _fail(drawn.ledger, str(problem))
    finally:
        subprocess.run(["rm", "-rf", str(root)], check=False)
