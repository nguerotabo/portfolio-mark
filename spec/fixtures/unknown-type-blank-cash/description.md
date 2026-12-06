One deposit, then a `CorporateAction` `MERGER` row with a quantity of -10 and blank currency, unit price, commission, and cash, the shape the real export prints for a corporate action. Account id is DEMO. Times are empty.

Fund is FUND. As-of date is 2026-06-02.

`MERGER` is not a `CorporateAction` sub-type the reader knows, so the run refuses with `type`, naming the type, the sub-type, and the row, line 3. The blank cash cell does not stop the reader before that refusal.

Rows:

- 2026-06-01: MoneyMovement EFT, no symbol, quantity 100.0000, cash 100, currency CAD.
- 2026-06-02: CorporateAction MERGER, Stock A, quantity -10, no currency, no price, no commission, no cash.
