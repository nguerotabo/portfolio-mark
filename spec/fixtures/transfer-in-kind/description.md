One deposit, then a `MoneyMovement` `TRFIN` row that names Stock A, with a quantity of 10 and blank cash, the shape of shares transferred in from another institution. Account id is DEMO. Currency is CAD. Times are empty.

Fund is FUND. As-of date is 2026-06-02. Fund closes are 10 on both days.

A `MoneyMovement` is pure cash. One that names a symbol moves shares, which this version cannot replay, so the run refuses with `type`, naming the type, the sub-type, and line 3. That refusal comes before the blank cash cell.

Rows:

- 2026-06-01: MoneyMovement EFT, no symbol, quantity 100.0000, cash 100.
- 2026-06-02: MoneyMovement TRFIN, Stock A, quantity 10, no price, no commission, no cash.
