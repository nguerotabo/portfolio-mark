# Sources

Downloaded once by `scripts/fetch-prices` on 2026-12-01, with yfinance
1.8.0, for 2021-12-31 to 2026-11-27.

- `XEQT`: Yahoo Finance `XEQT.TO`
- `XIU`: Yahoo Finance `XIU.TO`
- `VFV`: Yahoo Finance `VFV.TO`

`prices.csv` holds 3699 raw closes (`auto_adjust=False`, so not adjusted for
distributions), rounded to 4 decimals. `distributions.csv` holds 58 cash
distributions by ex-date, per share, rounded to 6 decimals. No split fell inside the dates.
