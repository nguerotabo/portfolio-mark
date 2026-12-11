"""Which ticker an upload keeps. No price site is called."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
from importlib.machinery import SourceFileLoader
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "scripts" / "fetch-prices"
_LOADER = SourceFileLoader("fetch_prices", str(_PATH))
_SPEC = importlib.util.spec_from_loader("fetch_prices", _LOADER)
fetch = importlib.util.module_from_spec(_SPEC)
_LOADER.exec_module(fetch)


class History:
    def __init__(self, rows: list[tuple[dt.date, float]]) -> None:
        self._rows = rows

    @property
    def empty(self) -> bool:
        return not self._rows

    def iterrows(self):
        for day, close in self._rows:
            yield day, {"Close": close, "Dividends": 0}


class Ticker:
    def __init__(self, rows: list[tuple[dt.date, float]]) -> None:
        self._rows = rows

    def history(self, **_kwargs: object) -> History:
        return History(self._rows)


class Yahoo:
    def __init__(self, by_ticker: dict[str, list[tuple[dt.date, float]]]) -> None:
        self._by_ticker = by_ticker

    def Ticker(self, ticker: str) -> Ticker:
        return Ticker(self._by_ticker.get(ticker, []))


def test_a_listing_that_starts_later_loses() -> None:
    yahoo = Yahoo(
        {
            "MSTZ.TO": [(dt.date(2026, 2, 5), 21.64)],
            "MSTZ": [(dt.date(2024, 12, 2), 1.44)],
        }
    )
    ticker, _history = fetch.first_with_rows(
        yahoo,
        ["MSTZ.TO", "MSTZ"],
        dt.date(2024, 11, 22),
        dt.date(2026, 12, 7),
        dt.date(2024, 12, 2),
    )
    assert ticker == "MSTZ"


def test_toronto_listing_that_covers_the_first_activity_wins() -> None:
    yahoo = Yahoo(
        {
            "VFV.TO": [(dt.date(2024, 12, 2), 100.0)],
            "VFV": [(dt.date(2024, 12, 2), 50.0)],
        }
    )
    ticker, _history = fetch.first_with_rows(
        yahoo,
        ["VFV.TO", "VFV"],
        dt.date(2024, 11, 22),
        dt.date(2026, 12, 7),
        dt.date(2024, 12, 2),
    )
    assert ticker == "VFV.TO"


def test_a_close_on_the_seventh_day_counts_and_the_eighth_does_not() -> None:
    anchor = dt.date(2024, 12, 2)
    on_time = Yahoo({"A.TO": [(anchor + dt.timedelta(days=7), 1.0)]})
    late = Yahoo(
        {
            "A.TO": [(anchor + dt.timedelta(days=8), 1.0)],
            "A": [(anchor, 2.0)],
        }
    )
    kept, _history = fetch.first_with_rows(on_time, ["A.TO", "A"], anchor, anchor, anchor)
    assert kept == "A.TO"
    kept, _history = fetch.first_with_rows(late, ["A.TO", "A"], anchor, anchor, anchor)
    assert kept == "A"


def test_a_blank_close_does_not_cover() -> None:
    anchor = dt.date(2024, 12, 2)
    yahoo = Yahoo(
        {
            "A.TO": [(anchor, float("nan")), (anchor + dt.timedelta(days=8), 1.0)],
            "A": [(anchor, 2.0)],
        }
    )
    ticker, _history = fetch.first_with_rows(yahoo, ["A.TO", "A"], anchor, anchor, anchor)
    assert ticker == "A"


def test_a_close_before_the_anchor_does_not_cover() -> None:
    anchor = dt.date(2024, 12, 2)
    assert fetch.covers([anchor - dt.timedelta(days=1)], anchor) is False
    assert fetch.covers([anchor], anchor) is True


def test_without_an_anchor_the_first_ticker_with_any_row_wins() -> None:
    yahoo = Yahoo({"A.TO": [(dt.date(2026, 2, 5), 1.0)], "A": [(dt.date(2024, 12, 2), 2.0)]})
    ticker, _history = fetch.first_with_rows(
        yahoo, ["A.TO", "A"], dt.date(2024, 11, 22), dt.date(2026, 12, 7)
    )
    assert ticker == "A.TO"


def test_first_activity_is_the_earliest_row_for_the_chosen_account(tmp_path: Path) -> None:
    activities = tmp_path / "activities.csv"
    activities.write_text(
        "\ufeffeffective_date,account_id,symbol,description\n"
        "2024-12-16,DEMO,MSTZ,split\n"
        '2024-12-02,DEMO,MSTZ,"Bought, then held"\n'
        "2020-01-01,OTHER,MSTZ,other account\n"
        "2024-11-22,DEMO,,deposit\n"
        "As of 2026-12-08\n",
        encoding="utf-8",
    )
    assert fetch.first_activity_dates(activities, "DEMO") == {"MSTZ": dt.date(2024, 12, 2)}


def test_an_older_export_uses_transaction_date(tmp_path: Path) -> None:
    activities = tmp_path / "activities.csv"
    activities.write_text(
        "transaction_date,account_id,symbol\n2024-12-02,DEMO,MSTZ\n",
        encoding="utf-8",
    )
    assert fetch.first_activity_dates(activities, None) == {"MSTZ": dt.date(2024, 12, 2)}


def test_the_fund_uses_the_file_start_even_when_it_is_held(tmp_path: Path) -> None:
    (tmp_path / "activities.csv").write_text(
        "effective_date,account_id,symbol\n"
        "2024-11-22,DEMO,\n"
        "2025-06-01,DEMO,VFV\n"
        "2024-12-02,DEMO,MSTZ\n",
        encoding="utf-8",
    )
    (tmp_path / "run.json").write_text(json.dumps({"asOf": "2026-12-07", "fund": "VFV"}) + "\n")
    (tmp_path / "account.json").write_text(json.dumps({"account": "DEMO"}) + "\n")
    anchors = fetch.upload_anchors(tmp_path, dt.date(2024, 11, 22), ["MSTZ", "VFV", "XEQT"])
    assert anchors == {
        "MSTZ": dt.date(2024, 12, 2),
        "VFV": dt.date(2024, 11, 22),
        "XEQT": dt.date(2024, 11, 22),
    }
