One deposit, so it is the only contribution. No dividend and no distribution. No `distributions.csv`. Commission is 0 on the trades. Times are empty. Currency is CAD. Account id is DEMO.

Fund is FUND. As-of date is 2026-06-29.

Fund closes: 2026-06-01 is 10, 2026-06-15 is 9, 2026-06-22 is 8, 2026-06-29 is 7. No two closes 7 days or fewer apart differ by more than 20%, so there is no `price-jump` warning. The as-of close differs from the withdrawal's close, so a contribution path that sold every share is worth a different amount from one that kept them.

Stock close on the as-of date: Stock A is 18. Stock A is all sold before the as-of date, so the spec does not need this close. It is in the price file so that this fixture tests withdrawals only.

Stock A rose from 10 to 18 and was all sold, while the fund fell from 10 to 8 by the withdrawal and to 7 by the as-of date. The withdrawal is paid from the sale's proceeds. It needs more fund shares at the 2026-06-22 close than either contribution path holds, so both contribution paths are short on it. Cash never goes below zero at the end of a day.

The deposit and withdrawal quantities copy the cash. They are not share counts.

Rows:

- 2026-06-01: MoneyMovement EFT, no symbol, quantity 1000.0000, cash 1000.
- 2026-06-01: Trade BUY Stock A, 100 shares at 10, cash -1000. It comes after the deposit in the file.
- 2026-06-15: Trade SELL Stock A, 100 shares at 18, cash 1800.
- 2026-06-22: MoneyMovement EFT, no symbol, quantity -1500.0000, cash -1500.
