Money that moves and comes back, written the way a spreadsheet re-saves numbers. No dividend and no distribution. No `distributions.csv`. Times are empty. Currency is CAD. Account id is DEMO.

Fund is FUND. As-of date is 2026-06-08, a Monday. Fund closes are 10 on 2026-06-01, 06-02, 06-03, 06-04, 06-05, and 06-08. Stock A closes at 55 on the as-of date.

The deposit's quantity is `1,000.0000` and its cash is `$1,000.00`, so its cash is 1000 and the report's quantity is `1000.0000`. The purchase prints its price as `$50.00`, its commission as `$0.00`, and its cash as `-$500.00`. Its share count is `10`, and the report's price is `50.00`.

The cashback on 06-02 is a deposit of 20. The cashback taken back on 06-03, cash -20, is a withdrawal of 20. The e-Transfer out on 06-04, cash -100, is a withdrawal of 100. The same e-Transfer coming back on 06-05 is still `E_TRFOUT`, but its cash is +100, so it is a deposit of 100. The `EFT` row on 06-08 has zero cash, so it is skipped and is not in the report.

Contributions are 1000 + 20 + 100 = 1120. Withdrawals are 20 + 100 = 120. Cash at the end of each day: 500, 520, 500, 400, 500, 500. It never goes below zero.

The fund is flat at 10, so each contribution path ends at what went in minus what came out: 1120 - 120 = 1000 on both paths. When the money arrived costs nothing.

The purchase buys 50 fund shares on the benchmark, worth 500 on the as-of date. The 500 of cash that never bought a stock is the same on the benchmark and in the account. So the benchmark is 500 + 500 = 1000, and cash and sales is 0. The account holds 10 shares of Stock A at 55, which is 550, plus the 500 of cash, so 1050. Stock selection is 50, and so is the headline. Stock A is the best pick and there is no drag.

Rows:

- 2026-06-01: MoneyMovement EFT, no symbol, quantity `1,000.0000`, cash `$1,000.00`.
- 2026-06-01: Trade BUY Stock A, 10 shares at `$50.00`, commission `$0.00`, cash `-$500.00`. It comes after the deposit in the file.
- 2026-06-02: BonusPayment CASHBACK, no symbol, quantity 20.0000, cash 20.
- 2026-06-03: BonusPayment CASHBACK, no symbol, quantity -20.0000, cash -20.
- 2026-06-04: MoneyMovement E_TRFOUT, no symbol, quantity -100.0000, cash -100.
- 2026-06-05: MoneyMovement E_TRFOUT, no symbol, quantity 100.0000, cash 100.
- 2026-06-08: MoneyMovement EFT, no symbol, quantity 0.0000, cash 0.
