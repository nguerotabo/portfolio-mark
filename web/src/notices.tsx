import type { Failure, Split } from "./api";
import type { Notice } from "./report";
import { Fragment, type ReactNode } from "react";

type Fields = Notice["fields"];

/** Plain words for a code. Java's own message and fields are always shown under them. */
type Help = {
  explain: string;
  title: string;
  todo?: string;
};

const FROM_THE_START =
  "Export your activities from the day the account opened, and upload that file.";
const UNCHANGED =
  "Upload the activities export exactly as Wealthsimple wrote it.";
const PLANS: Record<string, string> = {
  allOnDayOne: "All on day one",
  fundOnYourDates: "Fund on your dates",
};
const WHY_TYPE: Record<string, string> = {
  BonusPayment:
    "A bonus that names a stock pays in shares, not cash, and this version cannot replay that yet.",
  CorporateAction:
    "A corporate action, such as a consolidation or a split, changes how many shares you hold without a trade, and this version cannot replay that yet.",
  MoneyMovement:
    "A money movement that names a stock moves shares, not cash, for example shares transferred in from another institution.",
};

const HELP: Record<string, (fields: Fields) => Help> = {
  account: ({ accounts, row }) => ({
    explain: `Line ${row} belongs to a different account than the first line, and one comparison reads one account. The file holds ${Array.isArray(accounts) ? accounts.length : "several"} accounts.`,
    title: "The file holds more than one account",
    todo: "Pick the account to compare. The other accounts' lines are skipped, and the line numbers stay your file's.",
  }),
  "as-of": ({ lastActivity }) => ({
    explain: `Your last activity is on ${lastActivity}, so nothing can be valued before then.`,
    title: "The as-of date is before your last activity",
    todo: `Pick an as-of date on or after ${lastActivity}.`,
  }),
  cash: ({ row }) => ({
    explain: `On line ${row}, the cash does not match the shares times the price and the commission, by more than rounding allows.`,
    title: "A trade's cash does not add up",
    todo: UNCHANGED,
  }),
  "cash-below-zero": ({ date }) => ({
    explain: `By the end of ${date}, more money has gone out of the account than came in. That almost always means the file starts after money was already in the account, and the comparison cannot know when that money arrived.`,
    title: "Your cash goes below zero",
    todo: FROM_THE_START,
  }),
  cell: ({ column, row }) => ({
    explain: `On line ${row}, the ${column} cell is blank or is not written the way the export writes it, so the row cannot be read.`,
    title: "A cell in your file cannot be read",
    todo: UNCHANGED,
  }),
  column: ({ column }) => ({
    explain: `The column ${column} is missing or not one the export has.`,
    title: "The columns do not match Wealthsimple's activities export",
    todo: UNCHANGED,
  }),
  currency: ({ currency, row }) => ({
    explain: `Line ${row} is in ${currency === "" ? "no currency" : currency}, but the first line set the currency, and one comparison reads one currency.`,
    title: "The file holds a second currency",
    todo: "Upload an account that holds one currency.",
  }),
  "dividend-symbol": ({ row }) => ({
    explain: `The dividend on line ${row} does not say which stock paid it.`,
    title: "A dividend has no stock",
    todo: UNCHANGED,
  }),
  "missing-close": ({ date, symbol }) => ({
    explain: `There is no close for ${symbol} within 7 days of ${date}, and the page never makes one up.`,
    title: "A price is missing",
    todo: "If it is the comparison fund, check the symbol you typed. A stock that was renamed or delisted cannot be priced.",
  }),
  oversell: ({ date, symbol }) => ({
    explain: `On ${date}, the file sells more ${symbol} than it holds. Usually the file starts after those shares were bought.`,
    title: "The file sells shares it never bought",
    todo: FROM_THE_START,
  }),
  "price-jump": ({ date, previousDate, symbol }) => ({
    explain: `${symbol} closed on ${date} more than 20% away from its close on ${previousDate}. The comparison still ran.`,
    title: "A price jumped",
    todo: "Check that the move is real.",
  }),
  split: ({ date, ratio, symbol, ticker }) => ({
    explain: `${symbol} (${ticker}) split on ${date}, ratio ${ratio}. This version does not handle splits, so nothing was compared.`,
    title: "A stock split inside your dates",
    todo: `If all your activity is before ${date}, an as-of date before it avoids the split.`,
  }),
  type: ({ row, subType, type }) => ({
    explain: `Line ${row} is a ${type === "" ? "(blank)" : type} row with the sub-type ${subType === "" ? "(blank)" : subType}. ${WHY_TYPE[String(type)] ?? "This version does not know that kind of row."}`,
    title: "A kind of row this version cannot read yet",
    todo: "This version reads buys, sales, money moving in or out by any route (EFT, Interac e-Transfer, AFT, wire, or a transfer of cash), bonuses such as cashback, dividends, returns of capital, interest, tax, and fees. It cannot yet read a row that changes your shares without a trade, so a file holding one cannot be compared.",
  }),
  withdrawal: ({ row }) => ({
    explain: `Line ${row} takes money out of the account, but the file has no deposits, so nothing in it shows where that money came from.`,
    title: "A withdrawal in a file with no deposits",
    todo: FROM_THE_START,
  }),
  "withdrawal-shortfall": ({ date, path }) => ({
    explain: `On ${date}, the withdrawal was more than the fund in the "${PLANS[String(path)] ?? path}" plan was worth. That plan sold all of its fund, and the rest still came out of its cash, so its line can end below zero. Your account had the money, so your file is fine. The comparison still ran.`,
    title: "A withdrawal was larger than a fund plan held",
  }),
};

const LABELS: Record<string, string> = {
  accounts: "Accounts in the file",
  asOf: "As-of date",
  column: "Column",
  currency: "Currency",
  date: "Date",
  gap: "Gap",
  lastActivity: "Last activity",
  path: "Plan",
  previousDate: "Previous close",
  ratio: "Ratio",
  row: "Line in your CSV",
  shortfall: "Shortfall",
  subType: "Sub-type",
  symbol: "Symbol",
  ticker: "Ticker",
  type: "Type",
};

/** A refusal: its plain words, then the message and the fields Java gave, and nothing else. */
export function Refused({
  children,
  notice,
}: {
  children?: ReactNode;
  notice: Notice;
}) {
  const help = HELP[notice.code]?.(notice.fields);
  return (
    <section className="card alert" role="alert">
      <p className="kicker">Refused, so nothing was compared</p>
      <h2>{help?.title ?? notice.message}</h2>
      <Words help={help} notice={notice} />
      {children}
    </section>
  );
}

/** One button per account in the file. The chosen one is pressed. */
export function AccountChoice({
  accounts,
  chosen,
  disabled,
  onChoose,
}: {
  accounts: string[];
  chosen: string | null;
  disabled: boolean;
  onChoose: (account: string) => void;
}) {
  return (
    <div aria-label="Account to compare" className="accounts" role="group">
      <span className="small muted">Account to compare:</span>
      {accounts.map((account) => (
        <button
          aria-pressed={account === chosen}
          disabled={disabled}
          key={account}
          onClick={() => onChoose(account)}
          type="button"
        >
          {account}
        </button>
      ))}
    </div>
  );
}

export function Warnings({ warnings }: { warnings: Notice[] }) {
  if (warnings.length === 0) {
    return null;
  }
  return (
    <section className="card caution">
      <p className="kicker">
        {warnings.length === 1 ? "1 warning" : `${warnings.length} warnings`}
      </p>
      {warnings.map((warning, index) => {
        const help = HELP[warning.code]?.(warning.fields);
        return (
          <div className="notice" key={index}>
            <h3>{help?.title ?? warning.message}</h3>
            <Words help={help} notice={warning} />
          </div>
        );
      })}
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
            code: "split",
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
    <section className="card alert" role="alert">
      <p className="kicker">Could not finish</p>
      <p className="lead">{failure.problem}</p>
      {failure.detail ? (
        <details className="fold">
          <summary>Technical details</summary>
          <pre>{failure.detail}</pre>
        </details>
      ) : null}
    </section>
  );
}

function Words({ help, notice }: { help: Help | undefined; notice: Notice }) {
  return (
    <>
      {help && <p>{help.explain}</p>}
      {help?.todo && (
        <p className="todo">
          <strong>What you can do.</strong> {help.todo}
        </p>
      )}
      <div className="reported">
        <p>
          Reported as <code>{notice.code}</code>: {notice.message}
        </p>
        <Fields fields={notice.fields} />
      </div>
    </>
  );
}

/** Java does not keep its fields in one order, so they are listed in ASCII order of their names. */
function Fields({ fields }: { fields: Fields }) {
  return (
    <dl className="fields">
      {Object.keys(fields)
        .sort()
        .map((name) => {
          const value = fields[name];
          return (
            <Fragment key={name}>
              <dt>{LABELS[name] ?? name}</dt>
              <dd>{Array.isArray(value) ? value.join(", ") : String(value)}</dd>
            </Fragment>
          );
        })}
    </dl>
  );
}
