import type { Failure, Uploaded } from "../../../api";
import { isRefusal } from "../../../report";
import {
  caseFolder,
  clearRun,
  readUpload,
  writeAccount,
} from "../../../server/cases";
import { runJava } from "../../../server/java";
import { withFallback } from "../../../server/saved";

type Body = {
  account?: unknown;
  caseId?: unknown;
};

/**
 * Picks one account from an upload that holds several. Java reads the whole file first, and the
 * account must be one its `account` refusal lists. Then account.json names it, and Java's
 * read-only report for that account comes back.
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
  const account = String(body?.account ?? "");

  await clearRun(folder);
  await writeAccount(folder, null);
  const whole = await runJava(folder);
  if ("problem" in whole) {
    return failed(await withFallback(whole, folder), 500);
  }
  const listed =
    isRefusal(whole.report) && whole.report.error.code === "account"
      ? whole.report.error.fields.accounts
      : undefined;
  if (!Array.isArray(listed) || !listed.includes(account)) {
    return failed({ problem: "That account is not in the file." }, 400);
  }

  await writeAccount(folder, account);
  const java = await runJava(folder);
  if ("problem" in java) {
    return failed(await withFallback(java, folder), 500);
  }
  const { fileName } = await readUpload(folder);
  const uploaded: Uploaded = {
    account,
    accounts: listed,
    caseId: String(body?.caseId),
    fileName,
    report: java.report,
  };
  return Response.json(uploaded);
}

function failed(failure: Failure, status: number): Response {
  return Response.json(failure, { status });
}
