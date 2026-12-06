The `sale-quantity-sign` case under the older export's header, so its report is the same as that fixture's. One deposit, so it is the only contribution. No dividend and no distribution. No `distributions.csv`. Commission is 0 on the trades. Currency is CAD. Account id is DEMO.

Fund is FUND. As-of date is 2026-06-22.

Fund closes: 2026-06-01 is 10, 2026-06-15 is 12, 2026-06-22 is 12. No two closes 7 days or fewer apart differ by more than 20%, so there is no `price-jump` warning.

Stock close on the as-of date: Stock A is 55.

The older header is `transaction_date,settlement_date,account_id,account_type,activity_type,activity_sub_type,direction,symbol,name,currency,quantity,unit_price,commission,net_cash_amount`. It has no `effective_date`, so the date is `transaction_date`. It has no `effective_time`, so no row has a time, and the two rows on 2026-06-01 keep file order.

Rows:

- 2026-06-01: MoneyMovement EFT, no symbol, quantity 1000.0000, cash 1000.
- 2026-06-01: Trade BUY Stock A, 10 shares at 50, cash -500. It comes after the deposit in the file.
- 2026-06-15: Trade SELL Stock A, quantity -4 at 60, cash 240.
