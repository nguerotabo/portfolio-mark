One deposit, so it is the only contribution. No buys, so there are no picks. No stock dividend. Times are empty. Currency is CAD. Account id is DEMO.

Fund is FUND. As-of date is 2026-06-22.

Fund closes: 2026-06-01 is 10, 2026-06-15 is 12, 2026-06-22 is 12. The price file has no close on Sunday 2026-06-14. No two closes 7 days or fewer apart differ by more than 20%, so there is no `price-jump` warning.

`distributions.csv` has a fund distribution: FUND, ex-date Monday 2026-06-15, 0.5 per share.

The deposit fills at the 2026-06-01 close, before the ex-date. The withdrawal is on Sunday 2026-06-14, so it fills at the next close, Monday 2026-06-15, the same day as the ex-date. A fund sale takes effect on its fill date, so this fixture checks which shares are held at the end of 2026-06-14, the day before the ex-date. Cash never goes below zero at the end of a day. Neither contribution path is short on the withdrawal.

The deposit and withdrawal quantities copy the cash. They are not share counts.

Rows:

- 2026-06-01: MoneyMovement EFT, no symbol, quantity 1000.0000, cash 1000.
- 2026-06-14: MoneyMovement EFT, no symbol, quantity -300.0000, cash -300.
