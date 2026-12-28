// The report Java writes, in the shape spec/ANALYTICS.md defines. Money is integer cents.
// Quantities and prices stay the strings the CSV printed. The page reads this and never computes.

export type Activity = {
  cash: number;
  currency: string;
  date: string;
  quantity: string | null;
  sourceRow: number;
  symbol: string | null;
  time: string | null;
  type: string;
  unitPrice: string | null;
};

/** An error or a warning. Its fields are whatever its code names in the spec. */
export type Notice = {
  code: string;
  fields: Record<string, number | string | string[]>;
  message: string;
};

export type Lot = {
  account: number;
  fund: number;
};

export type ReportPick = {
  dividends: number;
  impact: number;
  lots: Lot[];
  symbol: string;
};

/** A case without run.json only reads. */
export type ReadReport = {
  activities: Activity[];
  warnings: Notice[];
};

export type FullReport = ReadReport & {
  asOf: string;
  bestPick: string | null;
  cash: number;
  fund: string;
  headline: number;
  largestDrag: string | null;
  paths: {
    account: number;
    allOnDayOne: number;
    benchmark: number;
    fundOnYourDates: number;
  };
  picks: ReportPick[];
  steps: {
    cashAndSales: number;
    stockSelection: number;
    whenMoneyArrived: number;
  };
};

export type Refusal = {
  error: Notice;
};

export type Report = FullReport | ReadReport | Refusal;

export function isRefusal(report: Report): report is Refusal {
  return "error" in report;
}

export function isFull(report: Report): report is FullReport {
  return "paths" in report;
}
