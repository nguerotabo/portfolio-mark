# A stock that trades in another currency

## Context

A Canadian-dollar account can buy a stock that trades only in New York. The broker converts the cash on each trade, so the export writes every row in Canadian dollars, with the price already converted. The stock's closes are in US dollars. The replay values a stock you hold at its as-of close, so it needs that close in the activities' currency.

The download first took the New York listing and used its US-dollar close as if it were Canadian dollars, which undervalued the stock by the exchange rate without a word. Then it kept only listings in the activities' currency, so such a stock got no closes and the run refused with `missing-close`, which is honest but refuses the files people actually have.

## Decision

Convert the one price that needs it. A held stock's valuation close in another currency is multiplied by that currency's rate on the close's own date, or the last rate in the 7 days before it, never a later one. The rate comes from the same source as the closes, Yahoo Finance's daily rate such as `USDCAD=X`, and is saved into the case as `rates.csv`. The product stays exact and goes into the lot's single rounding. No rate within 7 days refuses with `missing-rate`.

Purchases, sales, and dividends are not converted, because the export already has them in the account's currency: the broker's cash is the truth. The comparison fund is still priced only in the activities' currency.

## Alternatives

Keeping the refusal lost. Most Canadian accounts that hold US stocks hold them this way.

Reading the US-dollar close as Canadian dollars lost. That is the old bug.

The rate on the as-of date lost to the rate on the close's date. On a weekend as-of date the close is Friday's, and a Saturday rate would pair a price and a rate that were never seen together.

Converting the fund paths too lost for this version. A fund in another currency would need a rate on every contribution, sale, withdrawal, and distribution, each a new place for the two engines to disagree. A fund in your own currency avoids all of it.

The Bank of Canada's daily rate lost only because it is a second source and a second download.

## Cost

The rate is a market rate, not the one the broker gave you. The broker's conversion fee is inside each purchase's Canadian cost, and a sale would pay it again, so a converted stock is valued at what it is worth, not at what selling it would put in the account. Yahoo Finance's rate is not the Bank of Canada's, and it is not observed at the same minute as the close.

A symbol that trades in Toronto as a depositary receipt and in New York as the share itself is priced from the Toronto listing whenever that listing covers its first activity, so a file holding the New York share under that symbol would be priced as the receipt.
