The `sale-quantity-sign` case with another account's rows between its lines, and an `account.json` that names DEMO. Times are empty.

Fund is FUND. As-of date is 2026-06-22. Fund closes: 2026-06-01 is 10, 2026-06-15 is 12, 2026-06-22 is 12. Stock A closes at 55 on the as-of date.

Line 3 is a USD deposit in account OTHER, and line 5 is a consolidation in account OTHER with a blank currency and blank cash. Read on their own, they would refuse with `account`, and the consolidation would refuse with `type`. Because `account.json` names DEMO, both lines are skipped before any reading rule applies. The DEMO rows keep their line numbers: 2, 4, and 6.

Everything else, and every cent, is `sale-quantity-sign`'s.

Rows:

- 2026-06-01: DEMO, MoneyMovement EFT, no symbol, quantity 1000.0000, cash 1000, CAD.
- 2026-06-01: OTHER, MoneyMovement EFT, no symbol, quantity 500.0000, cash 500, USD.
- 2026-06-01: DEMO, Trade BUY Stock A, 10 shares at 50, commission 0, cash -500, CAD.
- 2026-06-02: OTHER, CorporateAction CONSOLIDATION, Stock B, quantity 0.5, blank currency, blank cash.
- 2026-06-15: DEMO, Trade SELL Stock A, quantity -4 at 60, commission 0, cash 240, CAD.
