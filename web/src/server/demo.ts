import type { Committed, Prices } from "../api";
import { repo } from "./java";
import { copyFile, readFile, writeFile } from "node:fs/promises";
import path from "node:path";

const DEMO = path.join(repo, "demo");
// The demo's three comparison funds. demo/prices.csv holds their closes beside the four stocks'.
const FUNDS = ["VFV", "XEQT", "XIU"];

export const DEMO_FILE = "demo/activities.csv";

export function demoActivities(): Promise<Buffer> {
  return readFile(path.join(repo, DEMO_FILE));
}

/** The funds the committed closes cover, through the earliest of their last closes. */
export async function committed(): Promise<Committed> {
  const last = new Map<string, string>();
  for (const [symbol, date] of await rows("prices.csv")) {
    if (FUNDS.includes(symbol) && date > (last.get(symbol) ?? "")) {
      last.set(symbol, date);
    }
  }
  return { funds: FUNDS, through: [...last.values()].sort()[0] ?? "" };
}

/** Writes the committed closes and distributions of these symbols into the case, as a download would. */
export async function copyDemoPrices(
  folder: string,
  symbols: string[],
): Promise<{ prices: Prices }> {
  const wanted = new Set(symbols);
  const closes = await copyRows("prices.csv", folder, wanted);
  const distributions = await copyRows("distributions.csv", folder, wanted);
  await copyFile(
    path.join(DEMO, "SOURCES.md"),
    path.join(folder, "SOURCES.md"),
  );
  const sources = await readFile(path.join(DEMO, "SOURCES.md"), "utf8");
  const tickers = new Map(
    [...sources.matchAll(/^- `([^`]+)`: Yahoo Finance `([^`]+)`/gm)].map(
      ([, symbol, ticker]) => [symbol, ticker],
    ),
  );
  const days = sources.matchAll(/on (\d{4}-\d{2}-\d{2}), with yfinance/g);
  return {
    prices: {
      closes,
      committed: true,
      currency: "CAD",
      distributions,
      downloaded: [...new Set([...days].map(([, day]) => day))].join(" and "),
      source: "Yahoo Finance",
      splits: [],
      tickers: symbols.map((symbol) => ({
        symbol,
        ticker: tickers.get(symbol) ?? null,
      })),
    },
  };
}

/** A committed CSV's rows, split into cells. Symbols and dates hold no commas or quotes. */
async function rows(name: string): Promise<string[][]> {
  const text = await readFile(path.join(DEMO, name), "utf8");
  return text
    .trim()
    .split("\n")
    .slice(1)
    .map((line) => line.split(","));
}

/** Copies the header and the wanted symbols' rows, and returns how many rows. None writes no file. */
async function copyRows(
  name: string,
  folder: string,
  wanted: Set<string>,
): Promise<number> {
  const text = await readFile(path.join(DEMO, name), "utf8");
  const [header, ...lines] = text.trim().split("\n");
  const kept = lines.filter((line) => wanted.has(line.split(",")[0]));
  if (kept.length > 0) {
    await writeFile(
      path.join(folder, name),
      `${[header, ...kept].join("\n")}\n`,
    );
  }
  return kept.length;
}
