No deposit and no stock dividend. Currency is CAD. Account id is DEMO. Commission is 0 on the trade and empty on the dividend. Times are empty.

Fund is FUND. The buy is a buy of FUND itself, filled at that day's close. As-of date is 2026-06-19.

Fund closes: 2026-06-01 is 50, 2026-06-19 is 55.

`distributions.csv` has one row: FUND, ex-date 2026-06-15, 0.50 per share. The ex-date is after the buy and on or before the as-of date.

The broker pays that distribution on the 20 shares and records it as a dividend row, as a real export does. Its quantity column copies the cash.

Rows:

- 2026-06-01: Trade BUY FUND, 20 shares at 50, cash -1000.
- 2026-06-17: Dividend `-`, symbol FUND, quantity 10.0000, cash 10.
