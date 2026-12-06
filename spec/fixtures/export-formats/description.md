The `sale-quantity-sign` case, written the way a current export can arrive, so its report is the same as that fixture's. One deposit, so it is the only contribution. No dividend and no distribution. No `distributions.csv`. Commission is 0 on the trades. Times are empty. Currency is CAD. Account id is DEMO.

Fund is FUND. As-of date is 2026-06-22.

Fund closes: 2026-06-01 is 10, 2026-06-15 is 12, 2026-06-22 is 12. No two closes 7 days or fewer apart differ by more than 20%, so there is no `price-jump` warning.

Stock close on the as-of date: Stock A is 55.

What differs from `sale-quantity-sign`, and none of it changes a number:

- The file starts with a byte-order mark, before the header.
- The header has an extra column, `account_name`, after `account_id`. Every row holds `Demo account` there. The column is ignored.
- Line 5 is blank.
- Line 6 is the closing line, `"As of 2026-06-22 18:40 GMT-04:00"`, which is skipped.

The rows keep their lines, 2 to 4, so the source rows are the same.

Rows:

- 2026-06-01: MoneyMovement EFT, no symbol, quantity 1000.0000, cash 1000.
- 2026-06-01: Trade BUY Stock A, 10 shares at 50, cash -500. It comes after the deposit in the file.
- 2026-06-15: Trade SELL Stock A, quantity -4 at 60, cash 240.
