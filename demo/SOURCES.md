# Sources

Downloaded once by `scripts/fetch-prices` on 2026-12-01, with yfinance
1.8.0, for 2021-12-31 to 2026-11-27.

- `XEQT`: Yahoo Finance `XEQT.TO`
- `XIU`: Yahoo Finance `XIU.TO`
- `VFV`: Yahoo Finance `VFV.TO`

`prices.csv` holds 3699 raw closes (`auto_adjust=False`, so not adjusted for
distributions), rounded to 4 decimals. `distributions.csv` holds 58 cash
distributions by ex-date, per share, rounded to 6 decimals. No split fell inside the dates.

# The four stocks

Downloaded once by `scripts/fetch-prices` on 2026-12-17, with yfinance
1.8.0, for 2022-01-04 to 2026-11-27, through the page's `--upload` mode. Only these four
symbols' rows were kept.

- `BCE`: Yahoo Finance `BCE.TO`
- `CNR`: Yahoo Finance `CNR.TO`
- `DOL`: Yahoo Finance `DOL.TO`
- `RY`: Yahoo Finance `RY.TO`

`prices.csv` holds 4928 more raw closes for them, rounded to 4 decimals, and
`distributions.csv` holds 78 more cash distributions, per share, rounded to 6 decimals. Yahoo
Finance adjusts both for splits, so each was multiplied by the ratios of the ticker's later
splits, including splits after the dates, before rounding. No split fell inside the dates.
