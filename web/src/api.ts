// What the page and its routes send each other. None of this is part of Java's report.

import type { FullReport, Report } from "./report";

/** Java or the download could not run at all. A refusal is not a failure: it is a report. */
export type Failure = {
  detail?: string;
  fallback?: Fallback;
  problem: string;
  /** Java could not start: there is no jar, or no Java. A Java that started and then failed is not unavailable. */
  unavailable?: boolean;
};

/** Sent only when Java could not start: the last saved report, and whether it came from this request's file. */
export type Fallback = {
  sameFile: boolean;
  saved: Saved;
};

/** The report of the last green run, with the upload it came from. */
export type Saved = {
  fileName: string;
  fingerprint: string;
  prices: Prices;
  report: FullReport;
  savedAt: string;
  uploadedAt: string;
};

/** `currency` is the listing's. When it differs from the activities', Java converts the close. */
export type Ticker = {
  currency?: string | null;
  symbol: string;
  ticker: string | null;
};

/** The daily rate of `currency` into the activities' currency, from the source's `ticker`. */
export type Rate = {
  currency: string;
  ticker: string;
};

/**
 * What scripts/fetch-prices wrote into the case. A null ticker had no listing that could be used.
 * A report saved before splits has no `splits`, one saved before currencies has no `currency`,
 * and one saved before conversion has no `rates`.
 */
export type Prices = {
  closes: number;
  /** The closes were copied from demo/, not downloaded for this report. */
  committed?: boolean;
  currency?: string | null;
  distributions: number;
  downloaded: string;
  rates?: Rate[];
  source: string;
  splits?: Split[];
  tickers: Ticker[];
};

/** A split inside the dates, written to splits.csv: every `oldShares` became `newShares`. */
export type Split = {
  date: string;
  newShares: number;
  oldShares: number;
  symbol: string;
};

/** The funds whose closes demo/ commits, and the last date they cover. */
export type Committed = {
  funds: string[];
  through: string;
};

/**
 * `account` and `accounts` are set once a person has picked one account from a file that holds several.
 * `demo` is set for the demo history.
 */
export type Uploaded = {
  account?: string;
  accounts?: string[];
  caseId: string;
  demo?: Committed;
  fileName: string;
  report: Report;
};

export type Compared = { prices: Prices; report: Report } | { report: Report };

export type Fixture = {
  report: Report;
};
