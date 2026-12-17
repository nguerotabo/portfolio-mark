# The demo history

A made-up account, so the page can be shown without anyone's real export and without a network.
`activities.csv` is a TFSA with the account id `DEMO`, in Canadian dollars: a deposit every
January from 2023 to 2026, buys of four Canadian stocks (BCE, CNR, DOL, and RY), one sale of half
the DOL position on 2024-07-04, and the dividends those shares were paid, through 2026-10-26.

Only the trades and the deposits were chosen. Everything else follows from `prices.csv` and
`distributions.csv`, so any row can be checked by hand:

- A trade's `unit_price` is that day's raw close, its commission is 0, and its cash is the shares
  times that close.
- A dividend row is dated on the stock's ex-date, a simplification: a real export dates it on the
  day it is paid. Its quantity is the shares held at the end of the day before the ex-date, and
  its cash is that times the amount per share, rounded to the cent.

`prices.csv` and `distributions.csv` hold raw closes and cash distributions for the four stocks
and for the three comparison funds, XEQT, XIU, and VFV. `SOURCES.md` says where and when each was
downloaded.

The page's "Try the demo history" link copies `activities.csv` into a temporary case, like an
upload. When the fund is one of the three and the as-of date is on or before 2026-11-27, it
copies these closes instead of downloading. Any other fund or date downloads, as an upload would.

`run.json` makes the folder a case of its own, for `scripts/compare demo` and for CI, which
check that Java and Python agree on it. The page does not read it, so the person still picks the
fund and the date. No `expected.json` is here: the demo's cents are not computed by hand.
