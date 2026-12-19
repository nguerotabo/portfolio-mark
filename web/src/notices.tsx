import type { Failure } from "./api";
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
    "Splits and consolidations are read, but another corporate action, such as a merger or a symbol change, changes your shares in a way this version cannot replay yet.",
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
  encoding: ({ row }) => ({
    explain: `Line ${row} is not UTF-8 text, the encoding Wealthsimple's export uses. That usually means a spreadsheet saved the file in another encoding, so a letter such as é became a byte the comparison cannot read safely.`,
    title: "The file is not in the export's text encoding",
    todo: `${UNCHANGED} If you must edit it in a spreadsheet, save it as "CSV UTF-8".`,
  }),
  "missing-close": ({ date, symbol }) => ({
    explain: `There is no close for ${symbol} within 7 days of ${date}, and the page never makes one up.`,
    title: "A price is missing",
    todo: "If it is the comparison fund, check the symbol you typed, and pick one that trades in your account's currency. A stock that was renamed or delisted cannot be priced.",
  }),
  "missing-rate": ({ currency, date }) => ({
    explain: `A stock you hold trades in ${currency}, so its close on ${date} is converted into your account's currency. The price source has no ${currency} rate on that day or in the 7 days before it, and the page never makes one up.`,
    title: "An exchange rate is missing",
    todo: "Try again later, or pick another as-of date.",
  }),
  oversell: ({ date, symbol }) => ({
    explain: `On ${date}, the file sells more ${symbol} than it holds. Usually the file starts after those shares were bought.`,
    title: "The file sells shares it never bought",
    todo: FROM_THE_START,
  }),
  "price-jump": ({ date, previousDate, symbol }) => ({
    explain: `${symbol} closed on ${date} more than 20% away from its close on ${previousDate}. That is usually earnings or other news. The comparison used those closes as they are, and still ran.`,
    title: "A price jumped",
  }),
  type: ({ row, subType, type }) => ({
    explain: `Line ${row} is a ${type === "" ? "(blank)" : type} row with the sub-type ${subType === "" ? "(blank)" : subType}. ${WHY_TYPE[String(type)] ?? "This version does not know that kind of row."}`,
    title: "A kind of row this version cannot read yet",
    todo: "This version reads buys, sales, money moving in or out by any route (EFT, Interac e-Transfer, AFT, wire, or a transfer of cash), bonuses such as cashback, dividends, returns of capital, interest, tax, fees, splits, and consolidations. It cannot yet read another row that changes your shares without a trade, so a file holding one cannot be compared.",
  }),
  "unmatched-split": ({ date, row, symbol }) => ({
    explain: `Line ${row} starts a split or consolidation of ${symbol} on ${date}, but the price source has no split of ${symbol} within 7 days of that date that turns the shares before into the shares after. Without it, the shares and the closes before that date cannot be lined up with the ones after.`,
    title: "A split the price source does not know",
    todo: "Check that the symbol is the one the price source uses. If the source is missing the split, this file cannot be compared yet.",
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
  row: "Line in your CSV",
  shortfall: "Shortfall",
  subType: "Sub-type",
  symbol: "Symbol",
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

/** One folded group per warning code, in the order the report first gives each code. */
export function Warnings({ warnings }: { warnings: Notice[] }) {
  if (warnings.length === 0) {
    return null;
  }
  const groups = new Map<string, Notice[]>();
  for (const warning of warnings) {
    groups.set(warning.code, [...(groups.get(warning.code) ?? []), warning]);
  }
  return (
    <section className="card caution">
      <p className="kicker">
        {warnings.length === 1 ? "1 warning" : `${warnings.length} warnings`}.
        The comparison still ran.
      </p>
      {[...groups].map(([code, notices]) => (
        <details className="fold" key={code} open={warnings.length === 1}>
          <summary>
            {HELP[code]?.(notices[0].fields).title ?? notices[0].message} (
            {notices.length})
          </summary>
          {notices.map((warning, index) => (
            <div className="notice" key={index}>
              <Words help={HELP[code]?.(warning.fields)} notice={warning} />
            </div>
          ))}
        </details>
      ))}
    </section>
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

/** In the order Java wrote them, which is the order the spec lists each code's keys. */
function Fields({ fields }: { fields: Fields }) {
  return (
    <dl className="fields">
      {Object.entries(fields).map(([name, value]) => (
        <Fragment key={name}>
          <dt>{LABELS[name] ?? name}</dt>
          <dd>{Array.isArray(value) ? value.join(", ") : String(value)}</dd>
        </Fragment>
      ))}
    </dl>
  );
}
