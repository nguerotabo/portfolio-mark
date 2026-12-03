import type { Failure, Prices, Split } from "../api";
import { execute, tail } from "./exec";
import { repo } from "./java";
import path from "node:path";

const script = path.join(repo, "scripts", "fetch-prices");
// scripts/fetch-prices exits with 3 when a split falls inside the dates.
const SPLIT_EXIT = 3;
// The first run under uv also installs Python and yfinance.
const TIMEOUT_MS = 300_000;

/**
 * Raw closes and cash distributions for every symbol, from start through end, written into the
 * case folder by scripts/fetch-prices: the same download as the hand one, in its --upload mode.
 */
export async function downloadPrices(
  folder: string,
  symbols: string[],
  start: string,
  end: string,
): Promise<Failure | { prices: Prices } | { splits: Split[] }> {
  const args = [
    script,
    "--upload",
    "--start",
    start,
    "--end",
    end,
    "--out",
    folder,
    "--",
    ...symbols,
  ];
  const run =
    (await execute(
      "uv",
      ["run", "--quiet", "--script", ...args],
      TIMEOUT_MS,
    )) ?? (await execute("python3", args, TIMEOUT_MS));
  if (run === null) {
    return {
      problem:
        "Downloading closes needs uv, or python3 with yfinance installed.",
    };
  }
  const summary = lastLine(run.stdout);
  if (run.code === 0 && summary !== null && "tickers" in summary) {
    return { prices: summary as Prices };
  }
  if (run.code === SPLIT_EXIT && summary !== null && "splits" in summary) {
    return { splits: summary.splits as Split[] };
  }
  return {
    detail: tail(run.stderr),
    problem: "The closes could not be downloaded.",
  };
}

/** The script's JSON summary is its last line on stdout. A library may print above it. */
function lastLine(stdout: string): Record<string, unknown> | null {
  const line = stdout.trim().split("\n").pop() ?? "";
  try {
    const value: unknown = JSON.parse(line);
    return typeof value === "object" && value !== null
      ? (value as Record<string, unknown>)
      : null;
  } catch {
    return null;
  }
}
