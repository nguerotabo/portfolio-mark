# Portfolio Mark

Portfolio Mark answers one question about a brokerage history: did your choices beat simply buying a fund you pick, on your own dates, and which choices made the difference?

You upload one Wealthsimple activities file, pick one comparison fund, and pick an as-of date. A Java program replays the history and writes a report in cents. The page shows that report.

## What you see

The same money is valued four ways, all on the date you picked:

1. **All on day one.** Every contribution buys the fund on the first contribution date and is held.
2. **Fund on your dates.** Each contribution buys the fund on the day it arrived and is held.
3. **Your trades, in the fund** (the benchmark). Each purchase's dollars buy the fund that day. Each sale sells the same fraction of those fund shares. Cash from a sale stays cash.
4. **Your account.** What the file shows: your shares at the as-of close, plus cash.

The page is one bridge. Each step is the gap between two neighbouring paths, and the steps add up:

1. **When the money arrived.** Fund on your dates minus all on day one.
2. **Cash and sales.** Benchmark minus fund on your dates.
3. **Stock selection.** Your account minus the benchmark. This equals the sum of each holding's impact.

The **headline** is cash and sales plus stock selection: your choices versus buying the fund on your own dates. Opening a symbol shows that holding's lots on both paths, plus dividends. Those lines add up to its impact.

## How the numbers stay checkable

- Java produces every number. Python is a second implementation of the same written spec, written without reading the Java.
- Small cases have answers computed by hand. Both programs have to match those cents.
- A generator builds many ledgers nobody wrote by hand. The two programs have to agree, and a few rules have to hold on every one: the steps add up, and the pick impacts sum to stock selection. They also have to agree on the demo history.
- Closes and distributions are downloaded once and saved with their source and date. A run reads those files.
- The result will differ from the live Wealthsimple app. The page values the file on the date you chose, using saved closes.

## Stack

Java 21 (Gradle, JUnit) computes the report. A Next.js page runs the Java program and displays its report; it does no arithmetic of its own. Python checks the same cases. GitHub Actions runs the tests and the comparison.

The rules live in [spec/ANALYTICS.md](spec/ANALYTICS.md). Scope, architecture, and the checks are in [docs/DESIGN.md](docs/DESIGN.md). Each choice a reviewer could question has a record in [docs/decisions/](docs/decisions/), and what broke along the way is in [docs/mistakes.md](docs/mistakes.md).

## Run it locally

You need JDK 21 and Node 22.18 or later. To download closes for your own file, you also need [uv](https://docs.astral.sh/uv/), or Python 3.11 or later with `yfinance` installed.

```sh
cd java && ./gradlew jar         # builds java/build/libs/mark.jar
cd ../web && nvm use && npm ci && npm run dev
```

Then open <http://localhost:3000>.

- **No file?** Choose _Try the demo history_. It opens `demo/activities.csv`, a made-up account that holds four Canadian stocks. Pick XEQT, XIU, or VFV and an as-of date on or before 2026-11-27, and the page uses the closes committed in `demo/`, with no download. Any other fund, or a later date, downloads the way an upload does.
- **Your own file.** Export your activities from Wealthsimple as a CSV and drop it on the page. It is copied into the system's temporary directory, never into the repository. To compare, the page runs `scripts/fetch-prices`. It sends Yahoo Finance ticker names and a date range, never the file, and saves raw closes and distributions into that temporary case, with their source and date. Pick a fund that trades in your account's currency. A stock you hold that trades only in another currency, such as a New York stock in a Canadian-dollar account, is valued at its close times that day's market rate (`USDCAD=X`), which the download saves beside the closes.
- **A fixture.** <http://localhost:3000/?case=walkthrough> shows a committed fixture with its own prices, and nothing is downloaded. Any folder name in `spec/fixtures/` works.
- If Java cannot start (there is no jar, or no Java), the page shows the last report saved from a green run instead. It says which file, fund, and as-of date that report came from, and whether it is the file you just chose.

Java can also run on its own. It prints one JSON report per case:

```sh
java -jar java/build/libs/mark.jar demo
```

The checks CI runs, from the repository root:

```sh
(cd java && ./gradlew spotlessCheck test)    # Java format, unit tests, and every fixture
(cd python && pip install -e ".[dev]" \
  && ruff check . ../scripts/compare ../scripts/fetch-prices \
  && ruff format --check . ../scripts/compare ../scripts/fetch-prices \
  && MARK_LEDGERS=200 pytest)                # the verifier, the fixtures, 200 generated ledgers
MARK_JAVA="java -jar java/build/libs/mark.jar" python3 scripts/compare spec/fixtures demo
(cd web && npm ci && npx prettier --check . && npx eslint . && npm run typecheck && npm test)
```

`scripts/compare` runs both programs on each case and reports the first field where they differ, or where either differs from the case's `expected.json`. `MARK_LEDGERS` is how many generated ledgers pytest draws: 10 by default, 200 in CI on every push, and 2,000 on a pull request that touches the money path.

## This version

One page, on your machine, because it reads brokerage files. A file with several accounts asks which one to compare. The program refuses rather than guesses. The run stops, and names the row or the date, for any of these:

- a second currency
- a row it cannot replay, such as shares transferred in from another institution, options, or crypto
- cash that goes below zero
- a withdrawal in a file with no deposits
- a missing close
- a missing exchange rate for a stock that trades in another currency
- a file that is not UTF-8 text

There is no database.
