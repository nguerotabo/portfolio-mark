# Analytics

Portfolio Mark reads a case: an activities file, a price file, a distributions file, and a `run.json` with a fund and an as-of date. It answers the bridge and the pick impacts. Replacement replay and an assistant are out of this version.

# Inputs

A run reads the files in the case folder.

`activities.csv` is a Wealthsimple activities export. The current export's header is:

`effective_date,effective_time,settlement_date,account_id,account_type,activity_type,activity_sub_type,description,direction,symbol,name,currency,quantity,unit_price,commission,net_cash_amount`

Columns are read by name, in any order: the date, `effective_time`, `account_id`, `activity_type`, `activity_sub_type`, `symbol`, `currency`, `quantity`, `unit_price`, `commission`, and `net_cash_amount`. Every other column is ignored, so an export with more columns, such as `account_name`, reads the same. The date is `effective_date`. An older export that has `transaction_date` and no `effective_date` uses `transaction_date`. Without an `effective_time` column, no row has a time. Without a `commission` column, every commission is zero. Any other read column that is missing refuses and names it. A file with neither date column names `effective_date`.

The file is UTF-8 text, as the export writes it. A line ends at a line feed, a carriage return, or a carriage return followed by a line feed. A line that is not UTF-8 refuses with `encoding` and names the line. That happens when a spreadsheet saves the file in another encoding, and the run does not guess which one.

Header names are matched after trimming spaces, and a byte-order mark before the header is ignored. A blank line, a line whose cells are all empty, and a line whose first cell starts with `As of`, the export's closing timestamp line, are skipped. Skipped lines still count, so a row's source row is its line in the file.

`prices.csv` is `symbol,date,close`, with raw closes: the price the symbol traded at that day, adjusted for nothing. An adjusted close already folds in distributions, and the fund paths add distributions separately. A split-adjusted close is on a later day's share basis, and your share counts are on the trade day's. So the file holds raw closes. It may also have a `currency` column, the currency each close is in. Without that column, or where the cell is blank, a close is in the activities' currency. One symbol's rows all hold the same currency cell.

`distributions.csv` is `symbol,ex_date,amount_per_share`, for the comparison funds, per share held on the ex-date. The file is present when a fund pays one.

`splits.csv` is `symbol,date,new_shares,old_shares`. On `date`, every `old_shares` shares of `symbol` became `new_shares` shares, so `2,1` is a 2-for-1 split and `1,10` is a 1-for-10 consolidation. Both counts are whole numbers above zero. Closes dated on or after `date` are on the new basis. The file is present when a symbol split.

`rates.csv` is `currency,date,rate`. On `date`, one unit of `currency` was worth `rate` in the activities' currency, so `USD,2026-06-12,1.3725` turns one US dollar into $1.3725 when the activities are in Canadian dollars. The file is present when a close is in another currency (see Other currencies).

`run.json` holds `asOf` and `fund`.

One account and one currency per run. The account is chosen before any row is read. When the case has `account.json`, only that account's rows are read. Every other row is skipped: no reading rule applies to it, it keeps its line number, and it is not in the report. Without `account.json`, a file whose rows hold more than one account id refuses with `account`. The error names the first line, in file order, whose account id differs from the first activity line's, and lists every account id in the file in the order each first appears, so a person can pick one. The first row in sort order sets the currency, and a later row with a different currency refuses. The demo is Canadian dollars. The account id in a committed fixture is `DEMO`.

# Case

A case is a folder: `activities.csv`, `prices.csv`, `distributions.csv` when a fund pays one, and `run.json`, which holds the comparison fund and the as-of date, for example `{"asOf": "2021-12-01", "fund": "FUND"}`. A fixture is a case plus `expected.json`. Java, Python, compare, the generator, and the page all use this one format. Without `run.json`, a case only reads: the report holds `activities` and `warnings`, or a reader refusal. The page uses that to show the transaction table before a fund is chosen. If a fund pays nothing, `distributions.csv` is not present in the folder, if no symbol split, `splits.csv` is not present, and if every close is in the activities' currency, `rates.csv` is not present. A case may also hold `account.json`, which names the one account to read, for example `{"account": "DEMO"}`. The page writes it when a person picks an account from an `account` refusal.

The as-of date is never earlier than the last activity. The fund is a symbol the person picks. There is no default fund.

# Normalized row

The normalized row is date, time, type, symbol, currency, quantity, unit price, cash, and the source row number. Cash is `net_cash_amount` in signed whole cents. A buy is negative. `net_cash_amount` is in dollars, so it is multiplied by 100 to give cents. Symbol is empty on a pure cash row. A deposit, a withdrawal, and a symbol-less interest, tax, or fee row are pure cash rows. A dividend that names a symbol is not one. The reading rules decide which of those rows is a deposit, a withdrawal, interest, tax, or a fee. The source row is the CSV line number. The header is line 1, so the first activity is line 2.

On a `MoneyMovement` row and a `BonusPayment` row the quantity column is not a share count. The share count is zero. Cash is `net_cash_amount`.

# Reading the file

A row's `activity_type` and `activity_sub_type` choose how it is read.

| `activity_type` | `activity_sub_type` | Read as |
| --- | --- | --- |
| `Trade` | `BUY` | A buy |
| `Trade` | `SELL` | A sale |
| `MoneyMovement` | Any | A deposit when cash is positive, a withdrawal when cash is negative |
| `BonusPayment` | Any | A deposit when cash is positive, a withdrawal when cash is negative |
| `Dividend`, `ReturnOfCapital` | Any | A dividend |
| `Interest` | Any | Interest |
| `Tax`, `NonResidentTax` | Any | Tax |
| `Fee`, `Refund` | Any | A fee |
| `CorporateAction` | `SPLIT`, `CONSOLIDATION` | A split row |

A `MoneyMovement` is money moving between this account and somewhere outside it, whatever its sub-type calls the route: `EFT`, `E_TRFIN` and `E_TRFOUT` for Interac e-Transfers, `AFT_IN` and `AFT_OUT`, `TRFIN` and `TRFOUT`, and others. Its cash alone says which way the money went, even when it goes against the sub-type's name: an `E_TRFOUT` with positive cash is a transfer that came back, and it is a deposit.

A `MoneyMovement` or a `BonusPayment` whose cash is zero moves nothing. It is skipped: it keeps its line number and is not in the report.

A `BonusPayment`, such as `CASHBACK` or a referral bonus, is money from outside the account, not a return on what the account holds, so the contribution paths invest it on its date like any other deposit. A `BonusPayment` with negative cash is a bonus taken back, and it is a withdrawal.

`MoneyMovement` and `BonusPayment` rows are pure cash. One that names a symbol moves shares, not cash, for example shares transferred in from another institution, and causes a `type` refusal.

A withdrawal in a file with no deposits refuses the run, and the error names the row: without deposits, nothing in the file shows where the withdrawn money came from.

A dividend names a symbol; a dividend row with an empty symbol refuses the run, and the error names the row. A return of capital is cash a holding paid out, so it is read as that symbol's dividend. Its source row says which it was.

A fee is cash the account was charged. A `Refund` is a fee given back, with positive cash. Interest, tax, and fees may name a symbol or not.

On dividend, interest, tax, and fee rows the quantity column is ignored.

A split row records a split or a consolidation the way the export writes it: two rows for one symbol on one date, one whose quantity is the shares held after it, and one whose quantity is minus the shares held before it. A split row needs its symbol, or it causes a `type` refusal, and its quantity, a number, or it refuses with `cell`. Its cash is blank or zero; any other cash refuses with `cell`. Its currency and price are not read, and the currency check skips it. A split row moves no cash and no shares in the replay. `splits.csv` does that, and the split rows are checked against it (see Splits).

Any other type, and a `Trade` with any sub-type but `BUY` or `SELL`, causes a `type` refusal that names the type and the sub-type. That covers any other `CorporateAction`, an `InternalSecurityTransfer`, an `FxExchange`, options, and crypto: each changes shares or currency without a trade this version can replay. A blank type is an unknown type. A blank cash cell on such a row is still that `type` refusal.

A cell the row needs must hold a value of its kind, or the run refuses with `cell` and names the row and the column. Every row needs its date, written `YYYY-MM-DD`, and its cash, except a split row, whose cash may be blank. A time, when there is one, is `HH:MM:SS` or `HH:MM`; a blank time is no time. A trade also needs its quantity and its unit price. A blank commission is zero. A number is an optional minus sign, an optional `$`, digits, and an optional point followed by digits. The digits before the point may be grouped in threes by commas, as a spreadsheet writes them, so `-$1,000.00` is minus one thousand. `1e3`, `1,00`, and `$-5` are not numbers. Cash must be whole cents. A date written any other way, such as `12/05/2026`, is not read, because it could be the 12th of May or the 5th of December.

Every number is parsed from its text into an exact value. `185.8904` never passes through a float or a double.

The trade date is `effective_date`. Ignore `settlement_date`. Ignore an executed-at phrase in the description.

Sort by `effective_date`, then `effective_time`. A row with no time sorts before the timed rows on its date. Rows with the same timestamp keep file order. Lots are not merged.

Cash is always `net_cash_amount`. It is what moved, so it is never recomputed. On a trade, the share count is the size of the quantity. A sale whose quantity is printed as `-1` is stored and replayed as `1`. The cash column keeps its own sign. A buy's cash should equal minus the sum of shares times price and the commission, and a sale's cash should equal shares times price minus the commission. Quantities and prices both print to four decimals, so the tolerance is `0.00005 × price` plus `0.00005 × shares` plus half a cent. The tolerance and the gap are both in dollars, the CSV's unit, before `net_cash_amount` is multiplied by 100. The gap is the absolute difference between `net_cash_amount` and the expected cash. Half a cent in that sum is `$0.005`. Every trade in the real export falls inside that tolerance, and the worst gap is under half a cent. Outside the tolerance, the run refuses.

When the file has deposits, your cash, the running sum of `net_cash_amount`, must be zero or more at the end of every day. Below zero means the file is missing an earlier deposit or transfer, and the run refuses. A withdrawal counts in that sum like any other row, so a withdrawal of money the file never deposited refuses here. The real export's whole file does this on one day. The slice in `exports/activities-slice.csv` stops before that day, and that slice is the real export's later run. This is a note about that one file. A run reads the case folder it was given.

# Money

Shares and prices stay exactly as printed. `3.9152` stays `3.9152`. Path values stay exact fractions and are not rounded along the way. In Java that is a small rational type over `BigInteger`. A `BigDecimal` with a fixed precision can land a hair off an exact half cent and round the wrong way, which Python's `Fraction` never does.

A lot's value on a path is its shares still held, at the as-of close, plus its share of sale proceeds, plus, on a fund path, the distributions it was paid. On your path, a sale's cash is split across that symbol's lots in proportion to the shares each lot sold. A lot's value stays exact until it is rounded once, to whole cents, half to even. `12.5¢` becomes `12¢`. `13.5¢` becomes `14¢`. `-12.5¢` becomes `-12¢`. `-13.5¢` becomes `-14¢`.

Every total, step, and impact is a sum of those cents plus cash that was already whole cents. The impacts sum to stock selection exactly, and the bridge adds up exactly. The account total can sit up to half a cent per lot away from the exact value. That is accepted.

# Dates and prices

A fund purchase or sale uses the fund's close that day, or the next close within 7 days (a close on the 7th day counts). A close on the 8th day is marked as a `missing-close` refusal. A deposit on Sunday 14 June 2026 buys at the Monday 15 June close. If that next close falls after the as-of date, the trade uses the valuation close instead, so the money neither gains nor loses. A stock still held uses the close on the as-of date, or the last close in the 7 days before it. A valuation close is never taken from a day after the as-of date.

Valuation uses the close on the as-of date, or the last close in the 7 days before it. The as-of date is an input.

A close the replay needs that is not within those 7 days counts as missing. A missing close refuses the run and names the symbol and the date it was needed for. No close is invented, and no close further away is used.

Each downloaded price file is saved once, with a `SOURCES.md` beside it that says where it came from and when. A price site that adjusts its closes and distributions for splits has them un-adjusted before they are written, using every split it knows, including splits after the as-of date, and the splits inside the dates are written to `splits.csv`. A close in another currency is written with its currency, and the rates that convert it are written to `rates.csv`, from the same source.

A close more than 20% away from the same symbol's previous close prints a warning, when that previous close is at most 7 days earlier. A split between the two closes is taken out first: the previous close is multiplied by `old_shares / new_shares` for each split of that symbol dated after the previous close and on or before the current one. Hand-made fixture prices are often months apart, and the 7-day limit keeps them quiet. A warning does not stop the run.

# Splits

A split changes a share count without a trade, so the replay puts every share and every price on one basis: the shares as they stand on the as-of date. The factor of a symbol on a date is the product of `new_shares / old_shares` over that symbol's splits dated after that date and on or before the as-of date. With no such split it is 1.

- A close the replay uses, for a fill or for a valuation, is divided by its symbol's factor on the close's own date. So a trade that fills at a close after a split uses that close's basis.
- A distribution's amount per share is divided by the fund's factor on its ex-date.
- A buy's and a sale's share count is multiplied by its symbol's factor on the trade date. The report still shows the quantity as the CSV printed it.

Everything else in the replay is unchanged. A share count times its close is the same dollars on either basis, a sale fraction is the same fraction, and a distribution is paid on the same dollars, so a split moves no value on any path. A split dated after the as-of date is in no factor, so it changes nothing.

The split rows of one symbol on one date are one split: the new count is the sum of their positive quantities, and the old count is minus the sum of their negative quantities. Each such split must match a split in `splits.csv` of the same symbol, dated at most 7 days before or after the rows' date, where the old count times `new_shares / old_shares` is within one share of the new count. The export rounds a consolidation's new count to whole shares, so one share is the tolerance. A split that matches none, or whose new or old count is zero, refuses with `unmatched-split`, naming the symbol, the rows' date, and the first of those rows in sort order. A split in `splits.csv` with no split rows needs none: the export writes nothing when the account held no shares that day.

# Other currencies

A Canadian-dollar account can hold a stock that trades only in US dollars. The broker converts the cash, so every row of the activities is in the account's currency, but the stock's closes are not. Such a close is converted into the activities' currency before it is used.

A close is in another currency when its currency cell is not blank and differs from the activities' currency. A stock you hold whose valuation close is in another currency is valued at that close times that currency's rate on the close's own date, or the last rate in the 7 days before it. A rate dated after the close is never used. The close is first put on the as-of date's share basis, as Splits says. The product stays exact and goes into the lot's single rounding. With no rate within those 7 days, the run refuses with `missing-rate`, naming the currency and the close's date.

Nothing else is converted. A purchase, a sale, and a dividend are already in the activities' currency, because their cash is what moved. The valuation close is the only price of a stock the replay uses. The price-jump warning compares one symbol's closes with each other, in their own currency.

The comparison fund is priced only in the activities' currency. A fund close in another currency is not used, so a fund with no close in the activities' currency within the 7 days is a missing close. Converting the fund would put a rate into every contribution, sale, withdrawal, and distribution of every fund path.

# Paths

All four paths are valued on the as-of date.

1. **All on day one.** Every contribution dollar buys the fund on the first contribution date and is held. Each withdrawal sells its dollars of the fund on its own date.
2. **Fund on your dates.** Each contribution buys the fund on its own date and is held. Each withdrawal sells its dollars of the fund on its own date.
3. **Benchmark.** Each purchase's dollars buy the fund that day. Each sale sells the same fraction of the matching fund shares. Proceeds are cash. Each withdrawal comes out of cash.
4. **Your account.** What happened: shares from the CSV valued at the as-of close, plus all cash.

The three steps are the gaps between neighbouring paths, so the steps add up.

1. **When the money arrived.** Fund on your dates minus all on day one.
2. **Cash and sales.** Benchmark minus fund on your dates.
3. **Stock selection.** Your account minus the benchmark. This equals the sum of the pick impacts.

The headline is cash and sales plus stock selection: your choices versus the fund on your dates. A pick impact is one holding's real path minus the same dollars in the fund.

The bridge is the three steps. All on day one plus the three steps equals your account.

Contributions are the deposits when the file has any. Otherwise each purchase is a contribution on its own date.

Each contribution is its own fund lot on both contribution paths. All on day one buys every one of those lots on the first contribution date. It treats later cash as if it had already existed then.

Neither contribution path sells because a stock was sold. They sell only for a withdrawal.

Each purchase is its own lot on your path and its own fund lot on the benchmark.

Your path and your account are the same path: what happened. A symbol's real path is that symbol's lots and dividends inside your account.

Every path starts with no cash, and a contribution adds its cash on its date. With no deposits, each purchase is its own contribution, so it brings exactly the cash it spends, even when an earlier sale's proceeds could have paid for it. A path's value is its lots' cents plus its cash outside any lot: the contributions, minus what its purchases spent, minus the withdrawals, plus interest, tax, and fees, plus, on your account, the dividends. Sale proceeds stay inside the lot that sold, so they are never counted twice. That is why the cash outside any lot can go below zero when proceeds pay for a later purchase or a withdrawal, while your cash in the refusal rule above cannot.

A sale's fraction is the shares sold divided by the shares held just before the sale, in sort order. Every lot of that symbol sells that fraction, and so does every fund lot that came from it, each at its own price. Proceeds are cash and earn nothing. Selling more shares than are held refuses the run. A sale never consumes one chosen lot.

A withdrawal takes the same dollars out of every path on its date. Its dollars are the row's cash without the minus sign, so they are whole cents. Every path's cash outside any lot drops by those dollars on its date.

On your account and the benchmark, that is all. A withdrawal is not a trade, so the benchmark sells no fund. When you sold a stock to pay for it, that sale already sold the matching fund shares.

On both contribution paths, the withdrawal also sells fund shares worth exactly its dollars. The fill is a fund sale's close: that day's close, the next close within 7 days, or the valuation close when the next close falls after the as-of date. The shares sold are the dollars divided by that close, kept exact. Every fund lot on the path sells the same fraction: the shares sold divided by the shares the path holds just before the withdrawal, in sort order. Each lot keeps its share of the proceeds inside the lot, as a sale's proceeds stay inside the lot that sold. The proceeds and the cash taken out cancel, so the path loses only the fund shares it no longer holds. The sale takes effect on its fill date, as any fund sale does for distributions. Both contribution paths sell the same number of shares at the same close, so a withdrawal does not move when the money arrived, apart from each lot's cent rounding, unless one of them is short.

A contribution path is short when it holds fewer fund shares than its withdrawal needs. It sells every share it holds, and its cash outside any lot still drops by the full dollars, so the path's value can go below zero. The run warns with `withdrawal-shortfall`, naming the date and the path. The contribution paths are measurements, like the benchmark, not portfolios you could have held.

A withdrawal sells no stock on your path and no fund on any pick's fund path, so it moves no pick, and stock selection still equals the sum of the pick impacts.

A pick impact is one symbol's real path minus its fund path. The real path is that symbol's lots and dividends. The fund path is the same dollars on the same dates, with the same sale fractions, plus the distributions those fund lots were paid.

A symbol's dividends from the CSV are cash on its real path and one trace line under that symbol, outside any lot. That trace line is the pick's `dividends` integer. The report has no separate trace object.

Every fund path is paid the fund's distributions, and neither side reinvests. For each ex-date on or before the as-of date, a fund lot gets its shares held at the end of the day before the ex-date, times the amount, as cash, inside that lot's single rounding.

A fund lot holds its shares from its fill date, the date of the close it was bought at, so it is paid only for an ex-date after that date. A fund sale takes effect on its own fill date the same way. A deposit on Sunday 14 June 2026 fills at the Monday 15 June close: it is not paid a distribution with a Monday ex-date, and it is paid one with a Tuesday ex-date. Monday's close already has that payment taken out, so paying it on top would count the same cash twice. When a fund trade uses the valuation close because the next close falls after the as-of date, the lot is paid no distribution, so that money neither gains nor loses. Your account is not a fund path, and `distributions.csv` never pays it. When it holds the comparison fund, that fund's dividend rows in the CSV are what it was paid, as for any symbol. The broker's cash is the truth, and paying those shares from `distributions.csv` as well would count the same cash twice.

Interest, tax, and fees land on every path, whether or not the row names a symbol, so they never move a step. A fee is charged to the account, and any of the paths would have paid it. That cash stays out of every pick. A pick is the symbol's lots plus its dividends.

Deposited cash that is never spent stays cash on your account and the benchmark. The contribution paths invest all of it, so it shows up in cash and sales. A withdrawal comes out of cash on your account and the benchmark, and out of the fund on the contribution paths, so that gap shows up in cash and sales too.

When sale proceeds pay for a later purchase or a withdrawal, the benchmark's cash can go below zero. That is allowed. The benchmark is a measurement, not a portfolio you could have held.

Holding the comparison fund itself has an impact of zero, apart from the gap between the fill and that day's close, the cent rounding of the trade's cash, and any difference between the dividend rows the broker recorded and the distributions its fund lot was paid. The fill is the trade's `unit_price`. The gap is that price minus the fund's close on the trade date. A distribution whose ex-date is on or before the as-of date, but whose dividend row is not in the file yet, is paid on the fund path and not on your account, so until the row arrives the impact is minus that distribution.

`bestPick` is the most positive impact. `largestDrag` is the most negative. The report says none when no impact has that sign. None is `null`. Ties go to the symbol that sorts first in plain ASCII order.

# Worked example

Made-up history. No deposits, so each purchase is a contribution on its date. No dividend and no distribution. Trade prices come from the CSV. Closes come from the price file. The dates are in 2021, when all four dates were weekdays.

Fund closes: 15 Jan $100, 1 Mar $125, 1 Jun $120, 1 Dec $150.

- 15 Jan: spend $4,000 on Stock A at $40, which is 100 shares. The same $4,000 buys 40 fund shares.
- 1 Mar: spend $2,000 on Stock B at $20, which is 100 shares. The same $2,000 buys 16 fund shares.
- 1 Jun: sell 50 shares of Stock A at $60, which sets aside $3,000. That is half, so the benchmark sells 20 of the 40 fund shares at $120, which sets aside $2,400. Stock B is not sold.
- 1 Dec is the as-of date. Stock A is $70. Stock B is $25. The fund is $150.

| Path | Value on 1 Dec |
| --- | --- |
| All on day one | $6,000 buys 60 fund shares at $100. 60 × $150 = $9,000 |
| Fund on your dates | 40 + 16 = 56 fund shares. 56 × $150 = $8,400 |
| Benchmark | The 20 fund shares still held from Stock A are $3,000, plus $2,400 of cash, plus the 16 from Stock B at $2,400. Total $7,800 |
| Your account | 50 × $70 = $3,500, plus $3,000 of cash, plus 100 × $25 = $2,500. Total $9,000 |

| Line | Arithmetic | Result |
| --- | --- | --- |
| When the money arrived | $8,400 minus $9,000 | a loss of $600 |
| Cash and sales | $7,800 minus $8,400 | a loss of $600 |
| Stock selection | $9,000 minus $7,800 | a gain of $1,200 |
| Headline | cash and sales plus stock selection | a gain of $600 |

Stock A ends at $6,500 against a fund path of $5,400: a gain of $1,100. Stock B ends at $2,500 against $2,400: a gain of $100. Together they are the $1,200 of stock selection.

The second $2,000 went in on 1 March, after the fund had risen from $100 to $125, which cost $600. Selling half of Stock A on 1 June cost another $600 measured in the fund, because the 20 fund shares sold at $120 would have been worth $150 each. Picking the two stocks instead of the fund earned $1,200.

Small sale, fund path only. $4,000 when the fund is $20 buys 200 shares. Selling 100 when the fund is $40 sets aside $4,000. The other 100, at $40 on the as-of date, are worth $4,000. The path ends at $8,000. The pick is the real ending wealth minus $8,000.

Self-holding check. $1,000 of the comparison fund, filled at the $50 close, is 20 shares. The fund pays $0.50 a share and then closes at $55. The ex-date is after the buy and on or before the as-of date, so the 20 shares were held at the end of the day before the ex-date, and the fund lot is paid $10. The broker records the same $10 as a dividend row after the ex-date and on or before the as-of date. Your path is 20 × $55 plus that $10 dividend, which is $1,110. The fund path is 20 × $55 plus the $10 distribution, the same $1,110. The impact is zero.

# Refusals

A refusal stops the whole run and returns one error: a code, the fields its row names, and a message for people. There is no partial report. Each code is its fixture's name without `refuse-`, for example `missing-close`. When two rules fail, the run returns the first one in this order, and then stops. First, the file's text: the first line that is not UTF-8, in file order. Then the header's columns. Then the account, before any row is read. Then each row is read on its own, in file order: its type and whether a cash-only type names a symbol, then its cells, then a dividend's symbol, then a trade's cash. Then the rows are walked in sort order: at each new date, the previous day's cash below zero; then, on each row, a withdrawal in a file with no deposits and a second currency; after the last row, that day's cash below zero. Then the as-of date. Then the split rows, in sort order of their first rows. Then the replay. On a purchase, the stock's valuation close comes first, then its rate, then the fund's closes. So a row the reader does not know refuses with `type` even when its currency is blank.

| Refusal | Code | The error names |
| --- | --- | --- |
| A line that is not UTF-8 | `encoding` | The row |
| An unknown or missing column | `column` | The column |
| A second currency | `currency` | The currency and the row |
| A second account, without `account.json` | `account` | The row and every account id |
| An unknown type or sub-type | `type` | The type, the sub-type, and the row |
| A needed cell that is blank or not of its kind | `cell` | The row and the column |
| A dividend with an empty symbol | `dividend-symbol` | The row |
| A withdrawal in a file with no deposits | `withdrawal` | The row |
| Cash outside the tolerance | `cash` | The row and the size of the gap |
| Cash below zero, when the file has deposits | `cash-below-zero` | The date and the shortfall |
| An as-of date before the last activity | `as-of` | Both dates |
| Split rows that match no split in `splits.csv` | `unmatched-split` | The symbol, the rows' date, and the first row |
| A sale larger than the shares held | `oversell` | The symbol and the date |
| A missing close | `missing-close` | The symbol and the date it was needed for |
| A missing rate for a close in another currency | `missing-rate` | The currency and the close's date |

`fields` is an object. Its keys for each code:

| Code | Keys |
| --- | --- |
| `encoding` | `row` |
| `column` | `column` |
| `currency` | `currency`, `row` |
| `account` | `row`, `accounts` |
| `type` | `type`, `subType`, `row` |
| `cell` | `row`, `column` |
| `dividend-symbol` | `row` |
| `withdrawal` | `row` |
| `cash` | `row`, `gap` |
| `cash-below-zero` | `date`, `shortfall` |
| `as-of` | `asOf`, `lastActivity` |
| `unmatched-split` | `symbol`, `date`, `row` |
| `oversell` | `symbol`, `date` |
| `missing-close` | `symbol`, `date` |
| `missing-rate` | `currency`, `date` |
| `price-jump` | `symbol`, `date`, `previousDate` |
| `withdrawal-shortfall` | `date`, `path` |

`gap` and `shortfall` are dollars, the CSV's unit, kept exact. A whole number of dollars is an integer. Anything else is a string holding the exact decimal with no trailing zeros, for example `"0.25"`, so the refusal is still a report.

## Warnings

`warnings` is an array. Each warning has `code`, `fields`, and `message`. A warning does not stop the run.

| Warning | Code | The warning names |
| --- | --- | --- |
| A close more than 20% from the previous close, at most 7 days earlier | `price-jump` | The symbol and the two dates |
| A contribution path holds fewer fund shares than a withdrawal needs | `withdrawal-shortfall` | The withdrawal's date and the path |

In a `withdrawal-shortfall` warning, `date` is the withdrawal row's date, and `path` is `allOnDayOne` or `fundOnYourDates`. When both paths are short on one withdrawal, there are two warnings, `allOnDayOne` first. `withdrawal-shortfall` warnings come after every `price-jump` warning, in the sort order of their withdrawals.


# Report

Money fields are integer cents. Quantities and prices are strings, never JSON numbers. A price is as the CSV printed it, and so is a quantity, without any `$` or comma. On a trade the quantity is the share count, so it also drops a leading minus: a sale printed as `-4` is `4`, and a price printed as `$1,250.00` is `1250.00`. Dates are `YYYY-MM-DD`. Activities keep their sort order. Picks go by symbol in ASCII order, and lots by purchase. None is `null`.

`asOf` is a date. `fund` is a string.

`paths` holds `allOnDayOne`, `fundOnYourDates`, `benchmark`, and `account`, each an integer number of cents.

`cash` is an integer number of cents: your account's cash on the as-of date, the sum of every row's cash. In a file with no deposits, each purchase is its own contribution and brings exactly the cash it spends, so purchases are left out of that sum. It lets a person match `account` against the cash balance their broker shows.

`steps` holds `whenMoneyArrived`, `cashAndSales`, and `stockSelection`, each an integer number of cents.

`headline` is an integer number of cents.

`picks` is an array. Each pick has `symbol` (string), `impact` (integer cents), `dividends` (integer cents), and `lots`. Each lot has `account` and `fund`, the lot's value on your path and on its fund path, in integer cents.

`bestPick` and `largestDrag` are a symbol string, or `null` when no impact has that sign.

`activities` is an array of normalized rows: `date`, `time` (`HH:MM:SS` or `null`), `type`, `symbol` (string or `null`), `currency`, `quantity` (string or `null`), `unitPrice` (string or `null`), `cash` (integer cents), and `sourceRow` (integer).

`type` is `buy` for a buy, `sale` for a sale, `deposit` for a deposit, `withdrawal` for a withdrawal, `dividend` for a dividend or a return of capital, `interest` for interest, `tax` for tax, `fee` for a fee or a refund, and `split` for a split row. A split row's quantity keeps its sign, its currency is as printed, often empty, and its cash is 0. Every `MoneyMovement` or `BonusPayment` deposit is `deposit`, and every `MoneyMovement` or `BonusPayment` withdrawal is `withdrawal`; its source row says which kind it was.

`warnings` is an array. Each warning has `code`, `fields`, and `message`. A warning does not stop the run.

`error` is present instead of the rest when the run refuses. It has `code`, `fields`, and `message`. The message is for people. Compare checks the code and the fields, not the wording.

An `expected.json` holds only the fields its case checks, in this shape.

This is the worked example, in cents. Both picks are gains, so `largestDrag` is `null`. There is no warning.

```json
{
  "asOf": "2021-12-01",
  "fund": "FUND",
  "paths": {
    "allOnDayOne": 900000,
    "fundOnYourDates": 840000,
    "benchmark": 780000,
    "account": 900000
  },
  "steps": {
    "whenMoneyArrived": -60000,
    "cashAndSales": -60000,
    "stockSelection": 120000
  },
  "headline": 60000,
  "picks": [
    {
      "symbol": "Stock A",
      "impact": 110000,
      "dividends": 0,
      "lots": [{ "account": 650000, "fund": 540000 }]
    },
    {
      "symbol": "Stock B",
      "impact": 10000,
      "dividends": 0,
      "lots": [{ "account": 250000, "fund": 240000 }]
    }
  ],
  "bestPick": "Stock A",
  "largestDrag": null,
  "activities": [
    {
      "date": "2021-01-15",
      "time": null,
      "type": "buy",
      "symbol": "Stock A",
      "currency": "CAD",
      "quantity": "100",
      "unitPrice": "40",
      "cash": -400000,
      "sourceRow": 2
    },
    {
      "date": "2021-03-01",
      "time": null,
      "type": "buy",
      "symbol": "Stock B",
      "currency": "CAD",
      "quantity": "100",
      "unitPrice": "20",
      "cash": -200000,
      "sourceRow": 3
    },
    {
      "date": "2021-06-01",
      "time": null,
      "type": "sale",
      "symbol": "Stock A",
      "currency": "CAD",
      "quantity": "50",
      "unitPrice": "60",
      "cash": 300000,
      "sourceRow": 4
    }
  ],
  "warnings": []
}
```

A missing close returns only the error:

```json
{
  "error": {
    "code": "missing-close",
    "fields": { "symbol": "FUND", "date": "2021-01-15" },
    "message": "No close for FUND within 7 days of 2021-01-15."
  }
}
```
