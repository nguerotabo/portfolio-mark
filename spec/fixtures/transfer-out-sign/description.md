One deposit, then an Interac e-Transfer out, `MoneyMovement` `E_TRFOUT`, with positive cash. Account id is DEMO. Currency is CAD. Times are empty.

Fund is FUND. As-of date is 2026-06-02. Fund closes are 10 on both days.

A `MoneyMovement` sub-type that ends in `OUT` must have negative cash. This one brings 50 in, so the row contradicts itself, and the run refuses with `type`, naming the type, the sub-type, and line 3.

Rows:

- 2026-06-01: MoneyMovement EFT, no symbol, quantity 100.0000, cash 100.
- 2026-06-02: MoneyMovement E_TRFOUT, no symbol, quantity 50.0000, cash 50.
