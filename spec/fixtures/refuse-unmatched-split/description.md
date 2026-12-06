The `split` fixture's activities, with no `splits.csv`. Times are empty. Account id is DEMO.

Fund is FUND. As-of date is 2026-06-22, after the last activity, so the as-of check passes. Fund closes: 2026-06-01 is 10, 2026-06-15 is 12, 2026-06-22 is 12. Stock A closes at 550 on the as-of date. No distribution.

The export writes a 1-for-10 consolidation of Stock A on 2026-06-10 as two rows, quantity 1 on line 4 and quantity -10 on line 5. With no `splits.csv`, no split of Stock A is within 7 days of that date, so the rows match nothing. The run refuses with `unmatched-split`, naming Stock A, 2026-06-10, and line 4, the first of the two rows.

Rows:

- 2026-06-01: MoneyMovement EFT, no symbol, quantity 1000.0000, cash 1000.
- 2026-06-01: Trade BUY Stock A, 10 shares at 50, cash -500.
- 2026-06-10: CorporateAction CONSOLIDATION Stock A, quantity 1, no currency, price, or cash.
- 2026-06-10: CorporateAction CONSOLIDATION Stock A, quantity -10, no currency, price, or cash.
- 2026-06-15: Trade SELL Stock A, quantity -0.4 at 600, cash 240.
