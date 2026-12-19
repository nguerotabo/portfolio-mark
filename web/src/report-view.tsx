import type { Fallback, Prices } from "./api";
import { formatCents } from "./money";
import { Refused, Warnings } from "./notices";
import {
  type Activity,
  type FullReport,
  isFull,
  isRefusal,
  type ReadReport,
  type Report,
  type ReportPick,
} from "./report";
import type { CSSProperties, ReactNode } from "react";

type ReportViewProps = {
  closes: ReactNode;
  prices: Prices | null;
  report: Report;
};

/** One report. Every amount shown is a field of it: the page places and words them, never computes them. */
export function ReportView({ closes, prices, report }: ReportViewProps) {
  if (isRefusal(report)) {
    return <Refused notice={report.error} />;
  }
  if (!isFull(report)) {
    return (
      <>
        <Warnings warnings={report.warnings} />
        <section className="card">
          <Transactions activities={report.activities} />
        </section>
      </>
    );
  }
  return (
    <>
      <Answer closes={closes} report={report} />
      <Bridge report={report} />
      <Picks report={report} />
      <Warnings warnings={report.warnings} />
      <More prices={prices} report={report} />
    </>
  );
}

/** What the upload step shows once Java has read a file. */
export function ReadSummary({ report }: { report: ReadReport }) {
  const { activities } = report;
  const first = activities[0];
  const last = activities.at(-1);
  return (
    <>
      <p className="lead">
        {first === undefined || last === undefined
          ? "The file has no activities."
          : `Read ${count(activities.length, "activity", "activities")}, from ${first.date} to ${last.date}.`}
      </p>
      <details className="fold">
        <summary>See every activity</summary>
        <Transactions activities={activities} />
      </details>
      <Warnings warnings={report.warnings} />
    </>
  );
}

/** Only when Java cannot run. It names the upload it came from, so it is never read as a new report. */
export function SavedReport({ fallback }: { fallback: Fallback }) {
  const { sameFile, saved } = fallback;
  return (
    <>
      <section className="card caution">
        <p className="kicker">Not a new report</p>
        <h2>The last saved report</h2>
        <p>
          Java could not run, so this is the last report saved from a green run.
          It came from <strong>{saved.fileName}</strong>, uploaded{" "}
          {localTime(saved.uploadedAt)} (file <code>{saved.fingerprint}</code>
          ), compared with {saved.report.fund} as of {saved.report.asOf}, and
          saved {localTime(saved.savedAt)}.
        </p>
        <p>
          <strong>
            {sameFile
              ? "That is the file you just chose, but the fund and the as-of date are the saved ones above, not what you just typed."
              : "That is not the file you just chose. Nothing below describes the file you just chose."}
          </strong>
        </p>
      </section>
      <ReportView
        closes={`Its closes were downloaded on ${saved.prices.downloaded} for that run, so it will not match the Wealthsimple app.`}
        prices={saved.prices}
        report={saved.report}
      />
    </>
  );
}

function Answer({ closes, report }: { closes: ReactNode; report: FullReport }) {
  const { asOf, fund, headline, steps } = report;
  const sameMoney = `the same money had gone into ${fund} on the same dates and been held`;
  return (
    <section className="card answer">
      <p className="kicker">The answer</p>
      <h2 className="verdict">
        {headline === 0 ? (
          <>Your account is worth exactly what it would be if {sameMoney}.</>
        ) : (
          <>
            Your account is worth{" "}
            <span className={tone(headline)}>
              {formatCents(Math.abs(headline))} {headline > 0 ? "more" : "less"}
            </span>{" "}
            than if {sameMoney}.
          </>
        )}
      </h2>
      <p className="muted">
        Valued on {asOf}. {closes}
      </p>
      <div className="parts">
        <Part label="Cash and sales" value={steps.cashAndSales}>
          Waiting to invest, holding cash, and selling, compared with keeping
          every dollar in {fund} from the day it arrived.
        </Part>
        <Part label="Stock selection" value={steps.stockSelection}>
          Your stocks, compared with buying {fund} with the same dollars on the
          same days. Your picks below add up to this.
        </Part>
      </div>
      <p className="small muted">
        These two add up to the answer. The answer compares your choices with
        the money you had, when you had it, so the timing of your deposits (
        {formatCents(steps.whenMoneyArrived, { signed: true })}) is left out and
        shown in the bridge.
      </p>
    </section>
  );
}

function Part({
  children,
  label,
  value,
}: {
  children: ReactNode;
  label: string;
  value: number;
}) {
  return (
    <div className="part">
      <p className="part-label">{label}</p>
      <p className={`part-value money ${tone(value)}`}>
        {formatCents(value, { signed: true })}
      </p>
      <p className="small muted">{children}</p>
    </div>
  );
}

type BridgeRow = {
  from: number;
  kind: "path" | "step";
  label: string;
  meaning: string;
  to: number;
  value: number;
};

function Bridge({ report }: { report: FullReport }) {
  const { asOf, cash, fund, paths, steps } = report;
  const rows: BridgeRow[] = [
    {
      from: 0,
      kind: "path",
      label: "All on day one",
      meaning: `If every dollar you put in had bought ${fund} on the first day you put money in.`,
      to: paths.allOnDayOne,
      value: paths.allOnDayOne,
    },
    {
      from: paths.allOnDayOne,
      kind: "step",
      label: "When the money arrived",
      meaning:
        "Your money arriving over time instead of all at once. It depends on when you had money, not on what you did with it.",
      to: paths.fundOnYourDates,
      value: steps.whenMoneyArrived,
    },
    {
      from: 0,
      kind: "path",
      label: "Fund on your dates",
      meaning: `If each dollar had bought ${fund} the day you put it in, and been held.`,
      to: paths.fundOnYourDates,
      value: paths.fundOnYourDates,
    },
    {
      from: paths.fundOnYourDates,
      kind: "step",
      label: "Cash and sales",
      meaning: "Waiting to invest, holding cash, and selling.",
      to: paths.benchmark,
      value: steps.cashAndSales,
    },
    {
      from: 0,
      kind: "path",
      label: `Your trades, in ${fund}`,
      meaning: `The benchmark: your own trades, made in ${fund} instead. Each purchase buys ${fund} that day, and each sale sells the same share of it.`,
      to: paths.benchmark,
      value: paths.benchmark,
    },
    {
      from: paths.benchmark,
      kind: "step",
      label: "Stock selection",
      meaning: `Your stocks against the same trades in ${fund}. Your picks add up to this.`,
      to: paths.account,
      value: steps.stockSelection,
    },
    {
      from: 0,
      kind: "path",
      label: "Your account",
      meaning: `What you actually have: your shares at the ${asOf} close, plus ${formatCents(cash)} of cash.`,
      to: paths.account,
      value: paths.account,
    },
  ];
  const place = placer([
    paths.allOnDayOne,
    paths.fundOnYourDates,
    paths.benchmark,
    paths.account,
  ]);
  return (
    <section className="card">
      <p className="kicker">The bridge</p>
      <h2>From the simplest plan to what you have</h2>
      <details className="fold">
        <summary>How to read this</summary>
        <p>
          The four bold rows are what your money would be worth on {asOf}, from
          the simplest plan, everything into {fund} on day one, down to what
          really happened. Each row between two of them is the gap between those
          two, so the gaps add up: all on day one plus the three gaps is your
          account.
        </p>
      </details>
      <ol className="bridge">
        {rows.map((row) => (
          <li
            className={`bridge-row ${row.kind === "step" ? "gap" : "path"}`}
            key={row.label}
          >
            <div className="bridge-name">
              <span className="bridge-label">{row.label}</span>
              <span className="small muted">{row.meaning}</span>
            </div>
            <div aria-hidden="true" className="track">
              <span
                className={`bar ${row.kind === "step" ? tone(row.value) : "path"}`}
                style={place(row.from, row.to)}
              />
            </div>
            <span
              className={`money bridge-value ${row.kind === "step" ? tone(row.value) : ""}`}
            >
              {formatCents(row.value, { signed: row.kind === "step" })}
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}

/** Bar positions as percentages of the widest path. Layout only: no amount on the page comes from here. */
function placer(paths: number[]) {
  const low = Math.min(0, ...paths);
  const range = Math.max(0, ...paths) - low || 1;
  return (from: number, to: number): CSSProperties => {
    const left = ((Math.min(from, to) - low) / range) * 100;
    const right = ((Math.max(from, to) - low) / range) * 100;
    return { left: `${left}%`, width: `${Math.max(right - left, 0.6)}%` };
  };
}

function Picks({ report }: { report: FullReport }) {
  const { activities, bestPick, fund, largestDrag, picks } = report;
  if (picks.length === 0) {
    return (
      <section className="card">
        <p className="kicker">Your picks</p>
        <h2>No stocks to compare</h2>
      </section>
    );
  }
  const ranked = [...picks].sort(byImpact);
  const widest = Math.max(...picks.map((pick) => Math.abs(pick.impact)), 1);
  return (
    <section className="card">
      <p className="kicker">Your picks</p>
      <h2>Which picks made the difference</h2>
      <p className="muted">
        Each stock against the same dollars put into {fund} on the same dates,
        sold in the same share whenever you sold. Together they are your stock
        selection. Open one to see how it adds up.
      </p>
      <div className="tiles">
        <Extreme
          empty="No pick gained."
          label="Best pick"
          picks={picks}
          symbol={bestPick}
        />
        <Extreme
          empty="No pick lost."
          label="Largest drag"
          picks={picks}
          symbol={largestDrag}
        />
      </div>
      <ul className="picks">
        {ranked.map((pick) => (
          <li key={pick.symbol}>
            <Trace
              activities={activities}
              fund={fund}
              pick={pick}
              widest={widest}
            />
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Largest impact first. Ties keep ASCII order, like the report. */
function byImpact(a: ReportPick, b: ReportPick): number {
  if (a.impact !== b.impact) {
    return a.impact > b.impact ? -1 : 1;
  }
  return a.symbol < b.symbol ? -1 : 1;
}

function Extreme({
  empty,
  label,
  picks,
  symbol,
}: {
  empty: string;
  label: string;
  picks: ReportPick[];
  symbol: string | null;
}) {
  const pick = picks.find((candidate) => candidate.symbol === symbol);
  return (
    <div className="tile">
      <p className="part-label">{label}</p>
      <p className="tile-symbol">{symbol ?? "None"}</p>
      {symbol === null && <p className="small muted">{empty}</p>}
      {pick !== undefined && (
        <p className={`money ${tone(pick.impact)}`}>
          {formatCents(pick.impact, { signed: true })}
        </p>
      )}
    </div>
  );
}

/** Opening a symbol lists its lots on both paths, then its dividends. Those lines sum to its impact. */
function Trace({
  activities,
  fund,
  pick,
  widest,
}: {
  activities: Activity[];
  fund: string;
  pick: ReportPick;
  widest: number;
}) {
  const buys = activities.filter(
    (row) => row.type === "buy" && row.symbol === pick.symbol,
  );
  const share = (Math.abs(pick.impact) / widest) * 50;
  const fill: CSSProperties =
    pick.impact >= 0
      ? { left: "50%", width: `${share}%` }
      : { right: "50%", width: `${share}%` };
  return (
    <details className="trace">
      <summary>
        <span className="symbol">{pick.symbol}</span>
        <span aria-hidden="true" className="meter">
          <span className={`fill ${tone(pick.impact)}`} style={fill} />
        </span>
        <span className={`money ${tone(pick.impact)}`}>
          {formatCents(pick.impact, { signed: true })}
        </span>
      </summary>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Line</th>
              <th className="money">Your stock</th>
              <th className="money">Same dollars in {fund}</th>
            </tr>
          </thead>
          <tbody>
            {pick.lots.map((lot, index) => (
              <tr key={index}>
                <td>
                  {lotName(buys, pick.lots.length, index)}
                  {soldLater(activities, buys, pick.lots.length, index) && (
                    <span className="small muted lot-note">
                      Includes cash from a later sale
                    </span>
                  )}
                </td>
                <td className="money">{formatCents(lot.account)}</td>
                <td className="money">{formatCents(lot.fund)}</td>
              </tr>
            ))}
            <tr>
              <td>Dividends</td>
              <td className="money">{formatCents(pick.dividends)}</td>
              <td />
            </tr>
          </tbody>
          <tfoot>
            <tr>
              <th scope="row">Impact</th>
              <td className={`money ${tone(pick.impact)}`} colSpan={2}>
                {formatCents(pick.impact, { signed: true })}
              </td>
            </tr>
          </tfoot>
        </table>
      </div>
      <p className="small muted">
        Your stock minus the same dollars in {fund} on every lot, plus the
        dividends, is the impact. A lot is worth its shares still held, at the
        as-of close, plus its part of the cash from any later sale. The {fund}{" "}
        column sold the same share of its fund on the same days, and also holds
        the distributions {fund} paid those shares.
      </p>
    </details>
  );
}

/** Lots go by purchase, so a symbol's lots line up with its buys in report order. */
function lotName(buys: Activity[], lotCount: number, index: number): string {
  const buy = buys[index];
  if (buys.length !== lotCount || buy === undefined) {
    return `Lot ${index + 1}`;
  }
  return `Bought ${buy.date}: ${buy.quantity} at ${buy.unitPrice}`;
}

/** A sale sells part of every lot of its stock bought before it, so that lot's value holds some of the sale's cash. */
function soldLater(
  activities: Activity[],
  buys: Activity[],
  lotCount: number,
  index: number,
): boolean {
  const buy = buys[index];
  if (buys.length !== lotCount || buy === undefined) {
    return false;
  }
  const bought = activities.indexOf(buy);
  return activities.some(
    (row, at) =>
      at > bought && row.type === "sale" && row.symbol === buy.symbol,
  );
}

function More({
  prices,
  report,
}: {
  prices: Prices | null;
  report: FullReport;
}) {
  return (
    <section className="card more">
      <details className="fold">
        <summary>
          All {count(report.activities.length, "activity", "activities")}
        </summary>
        <Transactions activities={report.activities} />
      </details>
      {prices !== null && (
        <details className="fold">
          <summary>Prices and where they came from</summary>
          <Sources prices={prices} />
        </details>
      )}
      <details className="fold">
        <summary>The raw report Java wrote</summary>
        <p className="small muted">
          Every amount on this page is a field of this report. The page places
          and words them, and never computes one.
        </p>
        <pre>{JSON.stringify(report, null, 2)}</pre>
      </details>
    </section>
  );
}

function Transactions({ activities }: { activities: Activity[] }) {
  return (
    <>
      <p className="small muted">
        Every activity read from your file, in the order the comparison replays
        them. Line is the line in your CSV.
      </p>
      <div className="scroll">
        <table className="activities">
          <thead>
            <tr>
              <th>Line</th>
              <th>Date</th>
              <th>Time</th>
              <th>Type</th>
              <th>Symbol</th>
              <th className="money">Quantity</th>
              <th className="money">Unit price</th>
              <th className="money">Cash</th>
            </tr>
          </thead>
          <tbody>
            {activities.map((row) => (
              <tr key={row.sourceRow}>
                <td>{row.sourceRow}</td>
                <td>{row.date}</td>
                <td>{row.time ?? ""}</td>
                <td className="type">{row.type}</td>
                <td>{row.symbol ?? ""}</td>
                <td className="money">{row.quantity ?? ""}</td>
                <td className="money">{row.unitPrice ?? ""}</td>
                <td className="money">{formatCents(row.cash)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function Sources({ prices }: { prices: Prices }) {
  const rates = prices.rates ?? [];
  const converted = (currency: string | null | undefined): boolean =>
    Boolean(currency && prices.currency && currency !== prices.currency);
  return (
    <>
      <p className="small muted">
        {count(prices.closes, "raw close")} and{" "}
        {count(prices.distributions, "cash distribution")} from {prices.source}
        {prices.currency && rates.length === 0
          ? `, all in ${prices.currency} like your activities`
          : ""}
        , downloaded {prices.downloaded}{" "}
        {prices.committed ? "and committed in demo/" : "for this report"}.
      </p>
      {rates.length > 0 ? (
        <p className="small muted">
          A stock you hold that trades only in another currency is valued at its
          close times that day&apos;s rate into {prices.currency}, from{" "}
          {prices.source}{" "}
          {rates
            .map(({ currency, ticker }) => `${ticker} for ${currency}`)
            .join(", ")}
          . That is the market rate, not the rate your broker converts at, which
          includes its fee. The comparison fund is always priced in{" "}
          {prices.currency}.
        </p>
      ) : null}
      {prices.splits && prices.splits.length > 0 ? (
        <p className="small muted">
          The source adjusts for splits, so its closes and distributions were
          put back as they traded. Splits inside the dates, which line up your
          shares before and after:{" "}
          {prices.splits
            .map(
              ({ date, newShares, oldShares, symbol }) =>
                `${symbol} ${newShares}-for-${oldShares} on ${date}`,
            )
            .join(", ")}
          .
        </p>
      ) : null}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Symbol</th>
              <th>Ticker used</th>
            </tr>
          </thead>
          <tbody>
            {prices.tickers.map(({ currency, symbol, ticker }) => (
              <tr key={symbol}>
                <td>{symbol}</td>
                <td>
                  {ticker === null
                    ? "No usable listing, so no closes"
                    : converted(currency)
                      ? `${ticker}, in ${currency}, converted to ${prices.currency}`
                      : ticker}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function tone(cents: number): string {
  if (cents > 0) {
    return "gain";
  }
  return cents < 0 ? "loss" : "even";
}

function count(amount: number, one: string, many = `${one}s`): string {
  return `${amount} ${amount === 1 ? one : many}`;
}

function localTime(iso: string): string {
  return new Date(iso).toLocaleString();
}
