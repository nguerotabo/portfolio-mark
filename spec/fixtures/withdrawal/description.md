Two deposits, so each deposit is a contribution on its date. No dividend and no distribution. No `distributions.csv`. Commission is 0 on the trades. Times are empty. Currency is CAD. Account id is DEMO.

Fund is FUND. As-of date is 2026-06-29.

Fund closes: 2026-06-01 is 10, 2026-06-08 is 11, 2026-06-15 is 12, 2026-06-22 is 10, 2026-06-29 is 11. No two closes 7 days or fewer apart differ by more than 20%, so there is no `price-jump` warning.

Stock close on the as-of date: Stock A is 26.

The withdrawal is on Monday 2026-06-22, a day with a fund close, so it fills at that close. It is paid partly from the sale's proceeds. Cash never goes below zero at the end of a day. Neither contribution path is short on the withdrawal.

The deposit and withdrawal quantities copy the cash. They are not share counts.

Rows:

- 2026-06-01: MoneyMovement EFT, no symbol, quantity 1000.0000, cash 1000.
- 2026-06-01: Trade BUY Stock A, 50 shares at 20, cash -1000. It comes after the deposit in the file.
- 2026-06-08: MoneyMovement EFT, no symbol, quantity 550.0000, cash 550.
- 2026-06-15: Trade SELL Stock A, 25 shares at 24, cash 600. The other 25 shares are held to the as-of date.
- 2026-06-22: MoneyMovement EFT, no symbol, quantity -800.0000, cash -800.
