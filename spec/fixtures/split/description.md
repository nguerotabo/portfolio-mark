The `sale-quantity-sign` case after a 1-for-10 consolidation of the stock and a 2-for-1 split of the fund, with a fund distribution before the fund's split. One deposit, so it is the only contribution. No dividend. Commission is 0 on the trades. Times are empty. Currency is CAD on every row but the two consolidation rows, which have no currency. Account id is DEMO.

Fund is FUND. As-of date is 2026-06-22.

`splits.csv`: Stock A, 2026-06-10, 1 new share for 10 old. FUND, 2026-06-12, 2 new shares for 1 old.

Fund closes: 2026-06-01 is 10, 2026-06-12 is 6, 2026-06-15 is 6, 2026-06-22 is 6. The fund pays 0.2 per share with ex-date 2026-06-05, before its split.

Stock A closes: 2026-06-09 is 50, 2026-06-10 is 500, 2026-06-22 is 550. The jump from 50 to 500 is one day long, but the consolidation is between those closes: 50 × 10 is 500, and 500 × 1 is 500, so there is no `price-jump` warning. No other two closes are 7 days or fewer apart with a move over 20%.

The export writes the consolidation as two rows on 2026-06-10: quantity 1, the shares held after, and quantity -10, minus the shares held before. Cash, currency, and price are blank. 10 × 1/10 is 1, so the rows match the split in `splits.csv`. The sale on 2026-06-15 is after the consolidation, so its 0.4 shares at 600 are new shares, and its cash is 240.

On the as-of basis, Stock A's factor before 2026-06-10 is 1/10, and the fund's factor before 2026-06-12 is 2.

- Contribution paths: the 1000 deposit fills at the 2026-06-01 close, 10 ÷ 2 = 5, so 200 shares. They are worth 200 × 6 = 1200. The distribution is 0.2 ÷ 2 = 0.1 per share on 200 shares held the day before the ex-date, so 20. Both paths are 1220.
- Your lot: 10 shares × 1/10 = 1 share. The sale of 0.4 sells 0.4 of it. 0.6 × 550 = 330, plus the 240 of proceeds, is 570.
- Its fund lot: 500 ÷ 5 = 100 fund shares. The sale sells 0.4 of them, 40 shares at the 2026-06-15 close of 6, for 240. 60 × 6 = 360, plus 240, plus the distribution on the 100 shares held before the ex-date, 100 × 0.1 = 10, is 610.
- 500 of the deposit was never spent, so it is cash on your account and on the benchmark. Your account is 570 + 500 = 1070. The benchmark is 610 + 500 = 1110.
- When the money arrived is 1220 - 1220 = 0. Cash and sales is 1110 - 1220 = -110. Stock selection is 1070 - 1110 = -40. The headline is -150. Stock A's impact is 570 - 610 = -40, so it is the largest drag and there is no best pick.

Rows:

- 2026-06-01: MoneyMovement EFT, no symbol, quantity 1000.0000, cash 1000.
- 2026-06-01: Trade BUY Stock A, 10 shares at 50, cash -500. It comes after the deposit in the file.
- 2026-06-10: CorporateAction CONSOLIDATION Stock A, quantity 1, no currency, price, or cash.
- 2026-06-10: CorporateAction CONSOLIDATION Stock A, quantity -10, no currency, price, or cash.
- 2026-06-15: Trade SELL Stock A, quantity -0.4 at 600, cash 240.
