import type { Compared, Failure } from "../../../api";
import { isFull, isRefusal } from "../../../report";
import {
  caseFolder,
  clearRun,
  readUpload,
  writeRun,
} from "../../../server/cases";
import { committed, copyDemoPrices } from "../../../server/demo";
import { runJava } from "../../../server/java";
import { downloadPrices } from "../../../server/prices";
import { saveReport, withFallback } from "../../../server/saved";

const DATE = /^\d{4}-\d{2}-\d{2}$/;
const FUND = /^[A-Z0-9][A-Z0-9.-]{0,19}$/;
// Before the download there are no closes and no splits.csv.
const NEEDS_DOWNLOAD = ["missing-close", "unmatched-split"];

type Body = {
  asOf?: unknown;
  caseId?: unknown;
  fund?: unknown;
};

/**
 * Downloads closes for an upload's symbols and the chosen fund, writes run.json, and returns
 * Java's report. The demo history copies demo/'s committed closes instead, when they cover the
 * fund through the as-of date. Java makes every refusal. A full report is saved, and shown only
 * when Java cannot start.
 */
export async function POST(request: Request): Promise<Response> {
  const body = (await request.json().catch(() => null)) as Body | null;
  const folder = caseFolder(String(body?.caseId ?? ""));
  if (folder === null) {
    return failed(
      { problem: "That upload is gone. Upload the file again." },
      404,
    );
  }
  const fund = String(body?.fund ?? "")
    .trim()
    .toUpperCase();
  if (!FUND.test(fund)) {
    return failed({ problem: "Type the comparison fund's symbol." }, 400);
  }
  const asOf = String(body?.asOf ?? "");
  if (!isCalendarDate(asOf)) {
    return failed({ problem: "Pick an as-of date." }, 400);
  }
  if (asOf >= today()) {
    return failed(
      {
        problem:
          "Pick an as-of date before today. A close for today may not be final.",
      },
      400,
    );
  }

  await clearRun(folder);
  const read = await runJava(folder);
  if ("problem" in read) {
    return failed(await withFallback(read, folder), 500);
  }
  if (isRefusal(read.report)) {
    return respond({ report: read.report });
  }
  const { activities } = read.report;
  if (activities.length === 0) {
    return failed({ problem: "The file has no activities to compare." }, 400);
  }

  // A refusal other than these two does not depend on the download, such as an as-of date
  // before the last activity. Java says so before anything is downloaded.
  await writeRun(folder, asOf, fund);
  const unpriced = await runJava(folder);
  if ("problem" in unpriced) {
    return failed(await withFallback(unpriced, folder), 500);
  }
  if (
    isRefusal(unpriced.report) &&
    !NEEDS_DOWNLOAD.includes(unpriced.report.error.code)
  ) {
    return respond({ report: unpriced.report });
  }

  const symbols = new Set<string>();
  for (const row of activities) {
    if (row.symbol !== null) {
      symbols.add(row.symbol);
    }
  }
  symbols.add(fund);
  const cover = (await readUpload(folder)).demo ? await committed() : null;
  const download =
    cover !== null && cover.funds.includes(fund) && asOf <= cover.through
      ? await copyDemoPrices(folder, [...symbols])
      : await downloadPrices(folder, [...symbols], activities[0].date, asOf);
  if ("problem" in download) {
    await clearRun(folder);
    return failed(download, 502);
  }
  const java = await runJava(folder);
  if ("problem" in java) {
    return failed(await withFallback(java, folder), 500);
  }
  if (isFull(java.report)) {
    // A report that could not be saved is still shown.
    await saveReport(folder, download.prices, java.report).catch(() => {});
  }
  return respond({ prices: download.prices, report: java.report });
}

function respond(compared: Compared): Response {
  return Response.json(compared);
}

function failed(failure: Failure, status: number): Response {
  return Response.json(failure, { status });
}

function isCalendarDate(text: string): boolean {
  const time = Date.parse(`${text}T00:00:00Z`);
  return (
    DATE.test(text) &&
    !Number.isNaN(time) &&
    new Date(time).toISOString().startsWith(text)
  );
}

/** Today on this machine's clock, as YYYY-MM-DD. */
function today(): string {
  const now = new Date();
  return [now.getFullYear(), now.getMonth() + 1, now.getDate()]
    .map((part) => String(part).padStart(2, "0"))
    .join("-");
}
