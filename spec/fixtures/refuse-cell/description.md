One deposit, then a buy whose unit price is blank. Account id is DEMO. Currency is CAD. Times are empty.

Fund is FUND. As-of date is 2026-06-02. Fund closes are 10 on both days.

A trade needs its unit price, so the run refuses with `cell`, naming line 3 and the column `unit_price`. The reader does not fail while parsing the blank cell.

Rows:

- 2026-06-01: MoneyMovement EFT, no symbol, quantity 100.0000, cash 100.
- 2026-06-02: Trade BUY Stock A, quantity 1, no unit price, commission 0, cash -10.
