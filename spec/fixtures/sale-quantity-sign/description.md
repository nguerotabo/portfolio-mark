One deposit, so it is the only contribution. No dividend and no distribution. No `distributions.csv`. Commission is 0 on the trades. Times are empty. Currency is CAD. Account id is DEMO.

Fund is FUND. As-of date is 2026-06-22.

Fund closes: 2026-06-01 is 10, 2026-06-15 is 12, 2026-06-22 is 12. No two closes 7 days or fewer apart differ by more than 20%, so there is no `price-jump` warning.

Stock close on the as-of date: Stock A is 55.

The sale's quantity is printed as -4, the way the real export prints a sale. Its share count is 4, and the report's activities list it as `4`. Its cash, 240, keeps its own sign. Read as -4 shares, the cash check would expect -240 and refuse.

The deposit quantity copies the cash. It is not a share count.

Rows:

- 2026-06-01: MoneyMovement EFT, no symbol, quantity 1000.0000, cash 1000.
- 2026-06-01: Trade BUY Stock A, 10 shares at 50, cash -500. It comes after the deposit in the file.
- 2026-06-15: Trade SELL Stock A, quantity -4 at 60, cash 240.
