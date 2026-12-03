import type { Failure, Fallback, Prices, Split } from "./api";
import { formatCents } from "./money";
import {
  type Activity,
  type FullReport,
  isFull,
  isRefusal,
  type Notice,
  type Report,
  type ReportPick,
} from "./report";
import { Fragment, type ReactNode } from "react";

type ReportViewProps = {
  closes: ReactNode;
  prices: Prices | null;
  report: Report;
};

/** One report, exactly as Java wrote it. Every number here is a field of the report. */
export function ReportView({ closes, prices, report }: ReportViewProps) {
  if (isRefusal(report)) {
    return <Refused notice={report.error} />;
  }
  return (
    <>
      {isFull(report) ? (
        <>
          <Headline closes={closes} report={report} />
          <Bridge report={report} />
          <Picks report={report} />
        </>
      ) : (
        <section>
          <h2>Headline, bridge, and pick impacts</h2>
          <p className="quiet">
            Empty until you type a comparison fund and an as-of date.
          </p>
        </section>
      )}
      <Warnings warnings={report.warnings} />
      <Transactions activities={report.activities} />
      {prices !== null && <Sources prices={prices} />}
      <details className="raw">
        <summary>The report Java wrote</summary>
        <pre>{JSON.stringify(report, null, 2)}</pre>
      </details>
    </>
  );
}

/** A refusal shows its message and the fields it names, and nothing else. */
export function Refused({
  notice,
}: {
  notice: Pick<Notice, "fields" | "message">;
}) {
  return (
    <section className="refusal" role="alert">
      <h2>Refused</h2>
      <p>{notice.message}</p>
      <Fields fields={notice.fields} />
    </section>
  );
}

export function SplitRefusals({ splits }: { splits: Split[] }) {
  return (
    <>
      {splits.map((split) => (
        <Refused
          key={`${split.symbol} ${split.date}`}
          notice={{
            fields: {
              date: split.date,
              ratio: split.ratio,
              symbol: split.symbol,
              ticker: split.ticker,
            },
            message: `${split.symbol} split inside the dates, and splits are not supported. Nothing was compared.`,
          }}
        />
      ))}
    </>
  );
}

export function Failed({ failure }: { failure: Failure }) {
  return (
    <section className="refusal" role="alert">
      <h2>Could not finish</h2>
      <p>{failure.problem}</p>
      {failure.detail ? <pre>{failure.detail}</pre> : null}
    </section>
  );
}

/** Only when Java cannot run. It names the upload it came from, so it is never read as a new report. */
export function SavedReport({ fallback }: { fallback: Fallback }) {
  const { sameFile, saved } = fallback;
  return (
    <>
      <section className="saved">
        <h2>The last saved report, not a new one</h2>
        <p>
          Java could not run, so this is the last report saved from a green run.
          It came from <strong>{saved.fileName}</strong>, uploaded{" "}
          {localTime(saved.uploadedAt)} (file <code>{saved.fingerprint}</code>
          ), compared with {saved.report.fund} as of {saved.report.asOf}, and
          saved {localTime(saved.savedAt)}.
        </p>
        <p>
          {sameFile
            ? "That is the file you just chose, but the fund and the as-of date are the saved ones above, not what you just typed."
            : "That is not the file you just chose. Nothing below describes the file you just chose."}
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

function Headline({
  closes,
  report,
}: {
  closes: ReactNode;
  report: FullReport;
}) {
  return (
    <section>
      <h2>Your choices versus {report.fund} on your dates</h2>
      <p className="headline money">
        {formatCents(report.headline, { signed: true })}
      </p>
      <p>
        Cash and sales plus stock selection, valued on {report.asOf}. {closes}
      </p>
    </section>
  );
}

type BridgeRow = {
  label: string;
  meaning: string;
  step: boolean;
  value: number;
};

function Bridge({ report }: { report: FullReport }) {
  const { fund, paths, steps } = report;
  const rows: BridgeRow[] = [
    {
      label: "All on day one",
      meaning: `Every contribution buys ${fund} on the first contribution date and is held.`,
      step: false,
      value: paths.allOnDayOne,
    },
    {
      label: "When the money arrived",
      meaning: "Fund on your dates minus all on day one.",
      step: true,
      value: steps.whenMoneyArrived,
    },
    {
      label: "Fund on your dates",
      meaning: `Each contribution buys ${fund} on its own date and is held.`,
      step: false,
      value: paths.fundOnYourDates,
    },
    {
      label: "Cash and sales",
      meaning: "Benchmark minus fund on your dates.",
      step: true,
      value: steps.cashAndSales,
    },
    {
      label: "Benchmark",
      meaning: `Each purchase's dollars buy ${fund} that day. Each sale sells the same fraction of the matching ${fund} shares. Proceeds are cash.`,
      step: false,
      value: paths.benchmark,
    },
    {
      label: "Stock selection",
      meaning:
        "Your account minus the benchmark. The pick impacts below sum to it.",
      step: true,
      value: steps.stockSelection,
    },
    {
      label: "Your account",
      meaning: "What happened: your shares at the as-of close, plus all cash.",
      step: false,
      value: paths.account,
    },
  ];
  return (
    <section>
      <h2>The bridge</h2>
      <p>
        Each step is the gap between the two paths around it, so all on day one
        plus the three steps is your account.
      </p>
      <table className="bridge">
        <tbody>
          {rows.map((row) => (
            <tr className={row.step ? "step" : "path"} key={row.label}>
              <th scope="row">{row.label}</th>
              <td className="money">
                {formatCents(row.value, { signed: row.step })}
              </td>
              <td className="quiet">{row.meaning}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function Picks({ report }: { report: FullReport }) {
  const { activities, bestPick, fund, largestDrag, picks } = report;
  return (
    <section>
      <h2>Pick impacts</h2>
      <p>
        Each holding&apos;s real path minus the same dollars in {fund}. Open a
        symbol for its trace.
      </p>
      <dl className="fields">
        <dt>Best pick</dt>
        <dd>
          <Extreme picks={picks} symbol={bestPick} />
        </dd>
        <dt>Largest drag</dt>
        <dd>
          <Extreme picks={picks} symbol={largestDrag} />
        </dd>
      </dl>
      {picks.length === 0 ? (
        <p className="quiet">No holdings.</p>
      ) : (
        picks.map((pick) => (
          <Trace
            activities={activities}
            fund={fund}
            key={pick.symbol}
            pick={pick}
          />
        ))
      )}
    </section>
  );
}

function Extreme({
  picks,
  symbol,
}: {
  picks: ReportPick[];
  symbol: string | null;
}) {
  if (symbol === null) {
    return <>None</>;
  }
  const pick = picks.find((candidate) => candidate.symbol === symbol);
  return (
    <>
      {symbol}
      {pick === undefined
        ? null
        : `, ${formatCents(pick.impact, { signed: true })}`}
    </>
  );
}

/** Opening a symbol lists its lots on both paths, then its dividends. Those lines sum to its impact. */
function Trace({
  activities,
  fund,
  pick,
}: {
  activities: Activity[];
  fund: string;
  pick: ReportPick;
}) {
  const buys = activities.filter(
    (row) => row.type === "buy" && row.symbol === pick.symbol,
  );
  return (
    <details className="trace">
      <summary>
        <span className="symbol">{pick.symbol}</span>{" "}
        <span className="money">
          {formatCents(pick.impact, { signed: true })}
        </span>
      </summary>
      <table>
        <thead>
          <tr>
            <th>Line</th>
            <th className="money">Your path</th>
            <th className="money">{fund} path</th>
          </tr>
        </thead>
        <tbody>
          {pick.lots.map((lot, index) => (
            <tr key={index}>
              <td>{lotName(buys, pick.lots.length, index)}</td>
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
            <td className="money" colSpan={2}>
              {formatCents(pick.impact, { signed: true })}
            </td>
          </tr>
        </tfoot>
      </table>
      <p className="quiet">
        Your path minus the {fund} path on every lot, plus the dividends, is the
        impact.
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

function Warnings({ warnings }: { warnings: Notice[] }) {
  if (warnings.length === 0) {
    return null;
  }
  return (
    <section>
      <h2>Warnings</h2>
      <ul>
        {warnings.map((warning, index) => (
          <li key={index}>
            {warning.message}
            <Fields fields={warning.fields} />
          </li>
        ))}
      </ul>
    </section>
  );
}

function Transactions({ activities }: { activities: Activity[] }) {
  return (
    <section>
      <h2>Transactions</h2>
      <p className="quiet">
        Every activity Java read, in the order it replays them. Row is the line
        in the CSV.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Row</th>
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
                <td>{row.type}</td>
                <td>{row.symbol ?? ""}</td>
                <td className="money">{row.quantity ?? ""}</td>
                <td className="money">{row.unitPrice ?? ""}</td>
                <td className="money">{formatCents(row.cash)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Sources({ prices }: { prices: Prices }) {
  return (
    <section>
      <h2>Prices</h2>
      <p className="quiet">
        {count(prices.closes, "raw close")} and{" "}
        {count(prices.distributions, "cash distribution")} from {prices.source},
        downloaded {prices.downloaded} for this report.
      </p>
      <table>
        <thead>
          <tr>
            <th>Symbol</th>
            <th>Ticker used</th>
          </tr>
        </thead>
        <tbody>
          {prices.tickers.map(({ symbol, ticker }) => (
            <tr key={symbol}>
              <td>{symbol}</td>
              <td>{ticker ?? "No rows, so no closes"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function count(amount: number, noun: string): string {
  return `${amount} ${noun}${amount === 1 ? "" : "s"}`;
}

function localTime(iso: string): string {
  return new Date(iso).toLocaleString();
}

/** Java does not keep its fields in one order, so they are listed in ASCII order. */
function Fields({ fields }: { fields: Notice["fields"] }) {
  return (
    <dl className="fields">
      {Object.keys(fields)
        .sort()
        .map((name) => (
          <Fragment key={name}>
            <dt>{name}</dt>
            <dd>{String(fields[name])}</dd>
          </Fragment>
        ))}
    </dl>
  );
}
