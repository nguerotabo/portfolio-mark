Two deposits of the new sub-types, so each is a contribution on its date. No dividend and no distribution. No `distributions.csv`. Commission is 0 on the trade. Times are empty. Currency is CAD. Account id is DEMO.

Fund is FUND. As-of date is 2026-06-22.

Fund closes: 2026-06-01 is 10, 2026-06-08 is 10, 2026-06-15 is 10, 2026-06-22 is 11. No two closes 7 days or fewer apart differ by more than 20%, so there is no `price-jump` warning.

Stock close on the as-of date: Stock A is 55.

The `MoneyMovement` `E_TRFIN` row is an Interac e-Transfer in. The `BonusPayment` `CASHBACK` row is a cashback reward. Both have positive cash, so both are deposits, and the report lists both as `deposit`. Their quantity columns copy the cash. They are not share counts. Cash never goes below zero at the end of a day.

Rows:

- 2026-06-01: MoneyMovement E_TRFIN, no symbol, quantity 500.0000, cash 500.
- 2026-06-08: BonusPayment CASHBACK, no symbol, quantity 20.0000, cash 20.
- 2026-06-15: Trade BUY Stock A, 10 shares at 50, cash -500.
