A file a spreadsheet saved in Windows-1252 instead of UTF-8. Currency is CAD. Account id is DEMO. Commission is 0. Times are empty.

Fund is FUND. As-of date is 2026-06-02. Fund and Stock A close at 10 on both days.

Lines 3 and 4 have `Café Corp` in the `name` column, which the reader otherwise ignores. Windows-1252 writes the é as the single byte 0xE9, which is not UTF-8 on its own. Line 3 is the first line that is not UTF-8, so the run refuses with `encoding` and names line 3, before it reads the header's columns or any row.

Rows:

- 2026-06-01: MoneyMovement EFT, cash 100.
- 2026-06-01: Trade BUY Stock A, 1 share at 10, cash -10. Line 3.
- 2026-06-02: Trade SELL Stock A, 1 share at 10, cash 10. Line 4.
