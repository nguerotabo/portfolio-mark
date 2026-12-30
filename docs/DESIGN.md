# Design

Portfolio Mark answers one question about a real brokerage history: did your choices beat simply buying a fund you pick, on your own dates, and which choices made the difference?

[`spec/ANALYTICS.md`](../spec/ANALYTICS.md) is the contract: the inputs, the reading rules, the four paths, refusals, the report's shape, and the fixtures. This document covers scope, architecture, and how the numbers are checked. The [README](../README.md) says how to run it.

## What it does

A person uploads one Wealthsimple activities CSV, picks one comparison fund, and picks an as-of date. Java replays the history four ways and produces every number. The page shows one bridge. Each step is the gap between two neighbouring paths, so the steps add up.

The four paths, all valued on the as-of date:

1. **All on day one.** Every contribution dollar buys the fund on the first contribution date and is held. Each withdrawal sells its dollars of the fund on its own date.
2. **Fund on your dates.** Each contribution buys the fund on its own date and is held. Each withdrawal sells its dollars of the fund on its own date.
3. **Benchmark.** Each purchase's dollars buy the fund that day. Each sale sells the same fraction of the matching fund shares. Proceeds are cash. Each withdrawal comes out of cash.
4. **Your account.** What happened: shares from the CSV valued at the as-of close, plus all cash.

The three steps:

1. **When the money arrived.** Fund on your dates minus all on day one.
2. **Cash and sales.** Benchmark minus fund on your dates.
3. **Stock selection.** Your account minus the benchmark. This equals the sum of the pick impacts.

The **headline** is cash and sales plus stock selection: your choices versus the fund on your dates. A **pick impact** is one holding's real path minus the same dollars in the fund.

## What it does not do

- It reads the activities export only. The holdings report is not an input.
- It is not a live balance. It values the history on the as-of date you chose, with downloaded closes, so it will not match the broker's app.
- It does not fill in a partial history. When the file has deposits and your cash goes below zero, earlier history is missing, and the run refuses.
- It does not guess where a withdrawal's money came from. A withdrawal in a file with no deposits refuses the run.
- It has no database, and it is not deployed. The page runs on your machine, because it accepts brokerage files.

## Stack

| Layer | Choice |
| --- | --- |
| Engine | Java 21, Gradle, JUnit 5. Package `mark`. Produces every number. The page runs the jar. Path math uses an exact rational type, never `BigDecimal` or `double`. |
| Check | Python 3 in `python/verifier/`, with `fractions`, pytest, and Hypothesis. Same fixtures, then generated ledgers. Never serves the page. Never imports Java. |
| Page | React and TypeScript on Next.js. No formula in the page. `web/src/money.ts` is the only file that formats cents. |
| Prices | `prices.csv` and `distributions.csv`, raw closes. Fixtures and `demo/` commit theirs. An upload downloads its own into its temporary case, with a `SOURCES.md` beside them. |
| CI | GitHub Actions. Every push runs the format and lint checks, the tests, compare, and 200 generated ledgers. A pull request that touches the money path also runs 2,000 generated ledgers. |
| Format | Spotless with google-java-format for Java. Ruff for Python. ESLint and Prettier for the page. CI fails on unformatted code. |

## Architecture

Java produces every number. Python is a second engine written from the spec. There is no database. The page calls the Java program and displays its JSON report. It does no arithmetic.

A Next.js route runs the jar with `execFile` and reads the JSON from stdout. Java is not an HTTP server.

A **case** is a folder: `activities.csv`, `prices.csv`, `distributions.csv` when a fund pays one, `splits.csv` when a symbol split, `rates.csv` when a held stock's closes are in another currency, `account.json` when a file holds several accounts and one was picked, and `run.json`, which holds the comparison fund and the as-of date, for example `{"asOf": "2021-12-01", "fund": "FUND"}`. A **fixture** is a case plus `expected.json`. Java, Python, compare, the generator, and the page all use this one format. Without `run.json`, a case only reads: the report holds `activities` and `warnings`, or a reader refusal. The page uses that to show the transaction table before a fund is chosen.

```text
                         case folder
   activities.csv, prices.csv, distributions.csv, run.json
              |                               |
              v                               v
         Java engine                    Python engine
              |                               |
         JSON report                     JSON report
           |     |                            |
           v     +---------> compare <--------+
          page       (fixtures, generated ledgers, a real export)
```

Compare is not on the path to the page.

The as-of date is never earlier than the last activity. The fund is a symbol the person picks. There is no default fund and no default date.

| Path | What it holds |
| --- | --- |
| `spec/ANALYTICS.md` | The contract: inputs, rules, paths, refusals, the report's shape, and the measured cash tolerance |
| `spec/fixtures/<case>/` | One case plus `expected.json`, computed by hand |
| `spec/fixtures/pending.txt` | Fixture fields the runner skips while their part is unbuilt. Empty |
| `java/src/main/java/mark/ledger/` | `Activity`, a sealed interface with one record per type, and the CSV reader |
| `java/src/main/java/mark/market/` | Closes, distributions, splits, and rates, with the lookup rules |
| `java/src/main/java/mark/analytics/` | The four paths, the steps, the picks, and exact arithmetic |
| `java/src/main/java/mark/Main.java` | One case folder in, its report as JSON on stdout. Given a folder of case folders, one report per line |
| `java/src/test/java/mark/` | One test that runs every fixture folder, and unit tests |
| `python/verifier/` | The second engine, written from the spec, with no Java imported |
| `python/tests/` | pytest over the fixtures, the generated-ledger harness, and the invariants |
| `scripts/compare` | On a fixture, checks both engines against `expected.json` and against each other. On any other case, checks the two engines against each other. Prints the case and the first field that differs |
| `scripts/fetch-prices` | Downloads closes and distributions. Run by hand for a committed price file, and by the page for an upload. Java, Python, compare, and CI never run it |
| `demo/` | A made-up history as a case, with its price and distribution files and their sources |
| `web/` | The page |
| `docs/decisions/` | One record per design choice: the context, the decision, the alternatives, and the cost |
| `docs/mistakes.md` | One short postmortem per surprise: what happened, how it was caught, the root cause, and what now prevents it |
| `.github/` | The CI workflows, the labeler's money-path globs, and the pull request template |

The report fields are `asOf`, `fund`, `paths` (`allOnDayOne`, `fundOnYourDates`, `benchmark`, `account`), `cash`, `steps` (`whenMoneyArrived`, `cashAndSales`, `stockSelection`), `headline`, `picks`, `bestPick`, `largestDrag`, `activities`, `warnings`, and `error`. Every money field is whole cents. `error` is present instead of the rest when the run refuses. Errors and warnings are compared by code and fields, never by wording. The spec defines the full shape.

## Prices

Java, Python, compare, the fixtures, and CI never call the network. They read the case's price files.

An upload is the one place prices are downloaded. Once a fund and an as-of date are chosen, the page runs `scripts/fetch-prices` for every symbol in the activities file and for that fund, from the first activity through the as-of date. It sends ticker names and dates, never the file.

- A symbol that contains a dot is the Yahoo Finance ticker. Otherwise it tries `SYMBOL.TO`, then the bare symbol, and keeps the first listing that has a close on the date that symbol is first priced, or within 7 days after it.
- A listing in the account's currency comes first, so a stock listed in Toronto and New York is priced where the account trades it. A stock you hold whose only listing is in another currency keeps that listing: its closes are written with their currency, and that currency's daily rate into the account's currency, such as `USDCAD=X`, goes into `rates.csv`. Java converts the valuation close, so a close is never compared with cash in another currency. [A stock that trades in another currency](decisions/OTHER-CURRENCY.md) explains the rule.
- The comparison fund keeps only a listing in the account's currency. A fund with none stops the download and names the listings it found.
- Closes are raw: not adjusted for distributions. Yahoo Finance adjusts for splits, so the download multiplies them back, and writes the splits inside the dates to `splits.csv`.
- No close is invented. A symbol that cannot be priced gets no closes, and Java refuses with `missing-close` if it needs one.

The demo history skips the download when the fund is one of the demo's three and the as-of date is covered by the closes committed in `demo/`.

## Page

The page runs Java and displays the report, in three steps.

1. Upload one activities CSV. The page copies it into a new case folder in the system's temporary directory, never inside the repository. Java reads it without `run.json`, and the transaction table lists every activity. A file with several accounts asks which one to compare.
2. Type a comparison fund and an as-of date. The page downloads prices into the case, writes `run.json`, and runs Java again. It shows the headline, the bridge, and the pick impacts. A refusal shows plain words for its code, then the message and the fields Java gave.
3. Open a symbol to see its lots on both paths, plus its dividends. Those lines sum to its impact.

A saved report is only a fallback when Java cannot start: no jar, or no Java. It says which upload it came from, so an old as-of date is never shown as if it belonged to the file just chosen.

## Checks

Five layers. Hand fixtures catch wrong arithmetic on cases someone thought of. The self-holding and half-cent fixtures catch a rule both engines get wrong the same way. Invariants catch whole classes of bugs on any input. Generated ledgers catch disagreements on inputs nobody wrote by hand. CI keeps a red `main` from moving forward.

Both engines' reports are checked against these invariants on every generated ledger:

- The pick impacts sum to stock selection, exactly.
- All on day one plus the three steps equals your account, exactly.
- A stock that trades, closes, and pays exactly like the fund has zero impact, exactly, when the generator uses whole shares so the cash is exact.
- With a fund whose close never changes and that pays nothing, "when the money arrived" and "cash and sales" are both zero, exactly.
- Splitting a buy into two same-day buys at the same price moves no path value by more than a cent per extra lot.
- Reordering buys that share a timestamp changes no path, step, or impact.
- A ledger with a single contribution has "when the money arrived" equal to zero.
- Adding an interest, tax, or fee row moves all four paths by the same cents, and no step.
- Adding a withdrawal moves your account and the benchmark by the same cents, and no pick.
- With a fund whose close never changes and that pays nothing, a withdrawal that no contribution path is short on moves no step.
- Splitting one symbol 2-for-1 partway through, with its later quantities doubled and its later prices, closes, and distributions halved, changes no path, step, pick, or warning, exactly.

Hypothesis draws a ledger: one to five symbols, sometimes including the comparison fund itself; deposits, some written as e-Transfers, other routes, or cashback; withdrawals; buys, sales no larger than the shares held, dividends, interest, and fees; sometimes an extra column, a byte-order mark, and the closing line; sometimes one held stock priced in US dollars, with a daily rate; and a fund with distributions, with a close on every date the ledger needs. When the ledger has deposits, purchases and withdrawals never take cash below zero. A ledger without deposits has no withdrawal. Some share counts and prices are chosen so that a lot's value lands exactly on a half cent, because random values almost never do. The harness writes each ledger as a case, runs both engines, compares every field, and checks every invariant. On a failure, Hypothesis shrinks the ledger. That small ledger is saved as a fixture, its answer is computed on paper, the engine that is wrong is fixed, and the failure gets an entry in `docs/mistakes.md`.

A real export can run through both engines with `scripts/compare`. It has no expected file, so agreement is the check. Real exports are never committed and never run in CI.

`money-path` applies when the diff touches `spec/**`, `java/src/main/**`, `java/src/test/**`, `python/verifier/**`, `python/tests/**`, `scripts/compare`, `demo/**`, or `web/src/money.ts`. Editing an expected file rewrites the answer key, and weakening a test, the runner, or compare does the same thing quietly. The README, `docs/`, and the rest of `web/` are not money-path.

The long generated run triggers from a `paths` filter on the same globs, not from the label: a label added during a run is not part of that run's event.

## Two engines

Java is the product. Python is a second implementation of the spec, written from the spec and the fixtures without reading the Java, by a different AI model from the one that helped write the Java. Two implementations written by the same model from the same spec tend to make the same mistake, and then compare agrees on the wrong answer. The hand-computed fixtures are the one check neither engine produced. [Compare the engines on generated ledgers](decisions/GENERATED-LEDGERS.md) explains the choice.

## Changing a rule

1. Change this document if the scope changed.
2. Change `spec/ANALYTICS.md` if a formula, a refusal, a fixture, or an expected cent changed. A new invariant is added to Checks before its code.
3. Recompute the affected `expected.json` by hand.
4. Change Java. Then change Python from the spec change, not from the Java diff.
5. The fixture tests and `scripts/compare` must be green before the change is done.
6. An expected cent is never edited to match a result that was not recomputed on paper.

Every change lands through a pull request with What changed, Why, How I tested, and Risk, and CI must pass before it merges.

## Decisions

- [The broker's cash is the truth](decisions/CASH.md)
- [The same fraction of every lot](decisions/SAME-FRACTION.md)
- [One bridge](decisions/ONE-BRIDGE.md)
- [Exact fractions instead of `BigDecimal`](decisions/EXACT-FRACTIONS.md)
- [Compare the engines on generated ledgers](decisions/GENERATED-LEDGERS.md)
- [The same dollars out of every path](decisions/SAME-DOLLARS.md)
- [A stock that trades in another currency](decisions/OTHER-CURRENCY.md)

What broke along the way, and what now prevents it, is in [mistakes.md](mistakes.md).
