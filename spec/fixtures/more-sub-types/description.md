Every row type the reader gained when it started reading by type, in one file. Two deposits, an `AFT_IN` and a referral bonus, so each is a contribution on its date. No distribution. No `distributions.csv`. Commission is 0 on the trade. Currency is CAD. Account id is DEMO.

Fund is FUND. As-of date is 2026-06-15.

Fund closes: 2026-06-01, 2026-06-03, 2026-06-12, and 2026-06-15 are all 10. The fund never moves and pays nothing. There is no `price-jump` warning.

Stock close on the as-of date: Stock A is 55.

How each row reads:

- The `AFT_IN` row is a `MoneyMovement` with positive cash, and its sub-type ends in `IN`, so it is a deposit. Its time is written `09:30`, and the report writes it `09:30:00`.
- The `REFER` row is a `BonusPayment` with positive cash, so it is a deposit.
- The `ReturnOfCapital` row names Stock A, so it is Stock A's dividend, and the report lists it as `dividend`.
- The `Fee` row is a fee of 2, and the `Refund` row gives 1 back. Both are `fee` in the report. Their quantity and price are blank.
- The `Interest` `FPLINT` row is interest. The `NonResidentTax` row is tax, and it names Stock A, which does not put it in Stock A's pick.
- The `E_TRFOUT` row is a `MoneyMovement` with negative cash, and its sub-type ends in `OUT`, so it is a withdrawal of 100.

Cash at the end of each day: 500 on 2026-06-01, then 525, 530, 528, 529, 532, 531, and 431 on 2026-06-12. It never goes below zero.

The answer, in dollars:

- Interest, tax, and fees land on every path: 3 - 1 - 2 + 1 = 1. The withdrawal takes 100 out of every path. So every path's cash outside any lot moves by 1 - 100 = -99.
- All on day one buys 1025 / 10 = 102.5 fund shares on 2026-06-01: a lot of 100 shares and a lot of 2.5. The withdrawal sells 100 / 10 = 10 shares at 10, the same fraction of each lot, and the proceeds stay in each lot. The fund never moves, so the lots are still worth 1000 and 25. 1025 - 99 = 926.
- Fund on your dates buys 100 shares on 2026-06-01 and 2.5 on 2026-06-03, all at 10. The same withdrawal leaves them at 1000 and 25. 1025 - 99 = 926. When the money arrived is 0.
- The benchmark buys 500 / 10 = 50 fund shares with the purchase, worth 500. The unspent deposits are 1025 - 500 = 525. 500 + 525 - 99 = 926. Cash and sales is 0.
- Your account holds 10 Stock A at 55, which is 550, plus the 525 unspent, plus the 5 return of capital, minus 99. 550 + 525 + 5 - 99 = 981. Stock selection is 981 - 926 = 55.
- Stock A's real path is its lot, 550, plus its dividends, 5, which is 555. Its fund path is the 50 fund shares, 500. The impact is 55, which equals stock selection. The headline is 0 + 55 = 55.

Rows:

- 2026-06-01 09:30: MoneyMovement AFT_IN, no symbol, quantity 1000.0000, cash 1000.
- 2026-06-01 10:00:00: Trade BUY Stock A, 10 shares at 50, cash -500.
- 2026-06-03: BonusPayment REFER, no symbol, quantity 25.0000, cash 25.
- 2026-06-05: ReturnOfCapital `-`, Stock A, quantity 5.0000, cash 5.
- 2026-06-08: Fee FEE, no symbol, no quantity, cash -2.
- 2026-06-09: Refund `-`, no symbol, no quantity, cash 1.
- 2026-06-10: Interest FPLINT, no symbol, quantity 3.0000, cash 3.
- 2026-06-11: NonResidentTax `-`, Stock A, quantity -1.0000, cash -1.
- 2026-06-12: MoneyMovement E_TRFOUT, no symbol, quantity -100.0000, cash -100.
