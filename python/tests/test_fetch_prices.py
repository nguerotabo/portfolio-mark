"""Which ticker an upload keeps. No price site is called."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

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
    def __init__(
        self,
        rows: list[tuple[dt.date, float]],
        currency: str,
        asked: dict[str, dict[str, object]],
        name: str,
    ) -> None:
        self._rows = rows
        self._asked = asked
        self._name = name
        self.history_metadata = {"currency": currency}
        self.splits: dict[object, float] = {}

    def history(self, **kwargs: object) -> History:
        self._asked[self._name] = kwargs
        return History(self._rows)


class Yahoo:
    """A Toronto listing is in CAD and any other in USD, as on Yahoo Finance."""

    __version__ = "fake"

    def __init__(self, by_ticker: dict[str, list[tuple[dt.date, float]]]) -> None:
        self._by_ticker = by_ticker
        self.asked: dict[str, dict[str, object]] = {}

    def Ticker(self, ticker: str) -> Ticker:
        currency = "CAD" if ticker.endswith(".TO") else "USD"
        return Ticker(self._by_ticker.get(ticker, []), currency, self.asked, ticker)


def test_a_listing_that_starts_later_loses() -> None:
    yahoo = Yahoo(
        {
            "MSTZ.TO": [(dt.date(2026, 2, 5), 21.64)],
            "MSTZ": [(dt.date(2024, 12, 2), 1.44)],
        }
    )
    ticker, _history, _currencies = fetch.first_with_rows(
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
    ticker, _history, _currencies = fetch.first_with_rows(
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
    kept, _history, _currencies = fetch.first_with_rows(
        on_time, ["A.TO", "A"], anchor, anchor, anchor
    )
    assert kept == "A.TO"
    kept, _history, _currencies = fetch.first_with_rows(late, ["A.TO", "A"], anchor, anchor, anchor)
    assert kept == "A"


def test_a_blank_close_does_not_cover() -> None:
    anchor = dt.date(2024, 12, 2)
    yahoo = Yahoo(
        {
            "A.TO": [(anchor, float("nan")), (anchor + dt.timedelta(days=8), 1.0)],
            "A": [(anchor, 2.0)],
        }
    )
    ticker, _history, _currencies = fetch.first_with_rows(
        yahoo, ["A.TO", "A"], anchor, anchor, anchor
    )
    assert ticker == "A"


def test_a_listing_in_another_currency_is_skipped() -> None:
    day = dt.date(2024, 12, 2)
    yahoo = Yahoo({"RY.TO": [(day, 150.0)], "RY": [(day, 110.0)]})
    usd, _history, currencies = fetch.first_with_rows(yahoo, ["RY.TO", "RY"], day, day, day, "USD")
    assert usd == "RY"
    assert currencies == {"RY.TO": "CAD", "RY": "USD"}
    cad, _history, _currencies = fetch.first_with_rows(yahoo, ["RY.TO", "RY"], day, day, day, "CAD")
    assert cad == "RY.TO"


def test_a_fund_that_only_trades_in_another_currency_stops_the_download() -> None:
    day = dt.date(2024, 12, 2)
    yahoo = Yahoo({"SPY": [(day, 600.0)]})
    ticker, _history, currencies = fetch.first_with_rows(
        yahoo, ["SPY.TO", "SPY"], day, day, day, "CAD"
    )
    assert ticker is None
    problem = fetch.other_currency("SPY", "CAD", currencies)
    assert problem is not None
    assert "SPY in USD" in problem
    assert fetch.other_currency("SPY", "CAD", {}) is None
    assert fetch.other_currency("XEQT", "CAD", {"XEQT.TO": "CAD"}) is None


def test_a_held_stock_that_only_trades_in_another_currency_keeps_that_listing() -> None:
    day = dt.date(2024, 12, 2)
    yahoo = Yahoo({"USST": [(day, 11.0)]})
    kept, _history, currencies = fetch.first_with_rows(
        yahoo, ["USST.TO", "USST"], day, day, day, "CAD", convert=True
    )
    assert kept == "USST"
    assert currencies == {"USST": "USD"}
    fund, _history, _currencies = fetch.first_with_rows(
        yahoo, ["USST.TO", "USST"], day, day, day, "CAD"
    )
    assert fund is None


def test_converting_still_prefers_a_listing_in_the_activities_currency_that_covers() -> None:
    day = dt.date(2024, 12, 2)
    both = Yahoo({"BOTH.TO": [(day, 150.0)], "BOTH": [(day, 110.0)]})
    kept, _history, _currencies = fetch.first_with_rows(
        both, ["BOTH.TO", "BOTH"], day, day, day, "CAD", convert=True
    )
    assert kept == "BOTH.TO"
    late = Yahoo({"BOTH.TO": [(day + dt.timedelta(days=8), 150.0)], "BOTH": [(day, 110.0)]})
    kept, _history, _currencies = fetch.first_with_rows(
        late, ["BOTH.TO", "BOTH"], day, day, day, "CAD", convert=True
    )
    assert kept == "BOTH"


def test_rates_start_seven_days_early_and_leave_out_a_blank_or_later_rate() -> None:
    day = dt.date(2026, 6, 12)
    yahoo = Yahoo(
        {
            "USDCAD=X": [
                (day, 1.3725000143051147),
                (day, float("nan")),
                (day + dt.timedelta(days=1), 1.5),
            ]
        }
    )
    ticker, rows = fetch.rate_rows(yahoo, "USD", "CAD", dt.date(2026, 3, 2), day)
    assert ticker == "USDCAD=X"
    assert rows == [("USD", "2026-06-12", "1.372500")]
    assert yahoo.asked["USDCAD=X"]["start"] == "2026-02-23"
    assert yahoo.asked["USDCAD=X"]["end"] == "2026-06-13"


def _upload(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    yahoo: Yahoo,
) -> dict[str, object]:
    (tmp_path / "activities.csv").write_text(
        "effective_date,account_id,activity_type,symbol,currency\n2026-03-02,DEMO,Trade,USST,CAD\n",
        encoding="utf-8",
    )
    (tmp_path / "run.json").write_text(json.dumps({"asOf": "2026-06-12", "fund": "FUND"}) + "\n")
    (tmp_path / "account.json").write_text(json.dumps({"account": "DEMO"}) + "\n")
    monkeypatch.setitem(sys.modules, "yfinance", yahoo)
    monkeypatch.setattr(
        sys,
        "argv",
        ["fetch-prices", "--upload", "--start", "2026-03-02", "--end", "2026-06-12"]
        + ["--out", str(tmp_path), "USST", "FUND"],
    )
    fetch.main()
    return json.loads(capsys.readouterr().out.splitlines()[-1])


_START = dt.datetime(2026, 3, 2)
_END = dt.datetime(2026, 6, 12)


def test_an_upload_writes_a_held_stocks_currency_and_the_rates_that_convert_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    yahoo = Yahoo(
        {
            "FUND.TO": [(_START, 50.0), (_END, 56.0)],
            "FUND": [(_START, 36.0), (_END, 41.0)],
            "USST": [(_START, 10.3), (_END, 11.0)],
            "USDCAD=X": [(_END, 1.3725000143051147)],
        }
    )
    summary = _upload(tmp_path, monkeypatch, capsys, yahoo)
    assert (tmp_path / "prices.csv").read_text() == (
        "symbol,date,close,currency\n"
        "FUND,2026-03-02,50.0000,\n"
        "FUND,2026-06-12,56.0000,\n"
        "USST,2026-03-02,10.3000,USD\n"
        "USST,2026-06-12,11.0000,USD\n"
    )
    assert (tmp_path / "rates.csv").read_text() == "currency,date,rate\nUSD,2026-06-12,1.372500\n"
    assert summary["rates"] == [{"currency": "USD", "ticker": "USDCAD=X"}]
    assert summary["tickers"] == [
        {"currency": "USD", "symbol": "USST", "ticker": "USST"},
        {"currency": "CAD", "symbol": "FUND", "ticker": "FUND.TO"},
    ]
    sources = (tmp_path / "SOURCES.md").read_text()
    assert "- `USST`: Yahoo Finance `USST`, in USD, converted to CAD with `USDCAD=X`" in sources
    assert "`rates.csv` holds 1 daily rates into CAD" in sources


def test_without_a_converted_close_prices_keep_three_columns_and_old_rates_go(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "rates.csv").write_text("currency,date,rate\nUSD,2026-06-12,1.3725\n")
    yahoo = Yahoo(
        {
            "FUND.TO": [(_START, 50.0), (_END, 56.0)],
            "USST.TO": [(_START, 14.0), (_END, 15.0)],
            "USST": [(_START, 10.3), (_END, 11.0)],
        }
    )
    summary = _upload(tmp_path, monkeypatch, capsys, yahoo)
    assert (tmp_path / "prices.csv").read_text().splitlines()[0] == "symbol,date,close"
    assert not (tmp_path / "rates.csv").exists()
    assert summary["rates"] == []
    assert "USDCAD=X" not in yahoo.asked


def test_the_currency_is_the_chosen_accounts_and_a_split_row_does_not_set_it(
    tmp_path: Path,
) -> None:
    activities = tmp_path / "activities.csv"
    activities.write_text(
        "\ufeffeffective_date,account_id,activity_type,symbol,currency\n"
        "2024-12-02,OTHER,Trade,RY,USD\n"
        "2024-12-03,DEMO,CorporateAction,RY,USD\n"
        "2024-12-04,DEMO,Trade,RY,CAD\n",
        encoding="utf-8",
    )
    assert fetch.account_currency(activities, "DEMO") == "CAD"
    assert fetch.account_currency(activities, None) == "USD"


def test_a_close_before_the_anchor_does_not_cover() -> None:
    anchor = dt.date(2024, 12, 2)
    assert fetch.covers([anchor - dt.timedelta(days=1)], anchor) is False
    assert fetch.covers([anchor], anchor) is True


def test_without_an_anchor_the_first_ticker_with_any_row_wins() -> None:
    yahoo = Yahoo({"A.TO": [(dt.date(2026, 2, 5), 1.0)], "A": [(dt.date(2024, 12, 2), 2.0)]})
    ticker, _history, _currencies = fetch.first_with_rows(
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
