# Mistakes

One short postmortem per surprise: what happened, how it was caught, the root cause, and what now prevents it. The question is what let it through, not who.

## A held fund's distribution counted twice

**What happened.** When your account held the comparison fund, the spec paid those shares the fund's distribution from `distributions.csv`, and it also added the CSV's dividend rows to your account. A real export records that distribution as a dividend row, so the account got it twice. The `self-holding` case plus the $10 dividend row its 20 shares would really get reported your account at $1,120 instead of the spec's $1,110, and the headline and the fund's pick each showed $10 of skill that was not there.

**How it was caught.** A project review added that dividend row to the `self-holding` input and ran both engines.

**Root cause.** The `self-holding` fixture had no dividend row, so the rule was written and checked against a file no broker produces. Both engines followed the spec, and every invariant still held, so neither compare nor the generator could see it.

**What prevents it now.** The spec says `distributions.csv` never pays your account: a held fund's dividend rows are what it was paid, as for any symbol, so `account` is its shares at the as-of close plus `cash`, apart from each lot's cent rounding. `self-holding` now holds the broker's dividend row, its cents were recomputed by hand before either engine changed, and it pins `cash`. A Python test checks the held fund before its dividend row arrives, when the impact is minus the distribution, and after, when it is zero.

## Prices in another currency than the account

**What happened.** For an upload, `scripts/fetch-prices` tried `SYMBOL.TO`, then `SYMBOL`, and kept the first listing with a close. A fund typed as SPY for a CAD account got US-dollar closes, and RY in a USD account got Toronto's CAD closes. The report compared cash in one currency with prices in another, off by the exchange rate, with no warning.

**How it was caught.** A project review, then confirmed through the page with a made-up CAD file and a made-up USD file.

**Root cause.** `prices.csv` has no currency column, and the listing choice checked only that a close existed, never its currency. The engines cannot see the mismatch, because the files they read do not carry it.

**What prevents it now.** A listing in the activities file's currency comes first, and the fund counts only such a listing. A fund with none stops the download and names the listings it found. A held stock whose only listing is in another currency keeps it, and its valuation close is converted with that day's rate, as [OTHER-CURRENCY.md](decisions/OTHER-CURRENCY.md) says. `SOURCES.md` and the page name each ticker's currency, and `test_fetch_prices.py` covers the skip, the stop, and the kept listing.

## CI never linted the two scripts

**What happened.** CI ran `ruff check . ../scripts`. Ruff walked the folder and checked nothing, because `compare` and `fetch-prices` have no `.py` extension. A too-long docstring line in a change to `fetch-prices` passed that command.

**How it was caught.** Running ruff with the two files named, with the project's settings, while checking that change.

**Root cause.** Ruff picks files by extension when it walks a folder. A file without one is checked only when it is named.

**What prevents it now.** The CI step names `../scripts/compare` and `../scripts/fetch-prices`. Both were clean on `main`, so nothing earlier slipped through.

## A Java crash showed another file's report

**What happened.** Any Java failure attached the last saved report. A file that made Java crash showed a different file's report under a banner saying Java could not run. The banner did say it was not the file just chosen, but the reason it gave was false, and the real problem, the file, was hidden.

**How it was caught.** A project review, reading the fallback against the design: a saved report is only a fallback when Java cannot run.

**Root cause.** A failure did not say whether Java had started. A missing jar and a crash on a bad file looked the same to `withFallback`.

**What prevents it now.** Only the two failures where Java cannot start, no jar or no Java, are marked `unavailable`, and only those carry the saved report. No automated test covers `withFallback` yet.

## A file re-saved by a spreadsheet crashed both engines

**What happened.** A spreadsheet that saves in Windows-1252 writes é as the single byte 0xE9, which is not UTF-8. Java threw `UncheckedIOException` (`MalformedInputException`) from `CsvReader.readLines`, and Python raised `UnicodeDecodeError`. The page showed a crash instead of a refusal, and, through the entry above, another file's report.

**How it was caught.** A project review fed both engines a file with one such byte.

**Root cause.** The spec did not say what bytes a file holds or where a line ends, so each engine used its default decoder, and a decoding error was not a refusal.

**What prevents it now.** The spec says the file is UTF-8, a line ends at LF, CR, or CRLF, and the first line that is not UTF-8 refuses with `encoding` and its `row`, before the columns are read. The `refuse-encoding` fixture and a unit test in each engine pin it.

## Refusal fields in a different order on each run

**What happened.** Java built each refusal's and warning's fields with `Map.of`, which iterates in an order chosen when the JVM starts. The same case could print `symbol` before `date` on one run and after it on the next, so the page sorted the fields to look stable.

**How it was caught.** A project review, from the page's sort.

**Root cause.** `Map.of` promises no order. JSON objects compare equal in any order, so compare and the tests never noticed.

**What prevents it now.** `Fields.of` keeps the keys in the order the spec lists them, and the page shows them in the order Java wrote them. No test pins that order.
