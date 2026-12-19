import { existsSync } from "node:fs";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";

const PREFIX = "portfolio-mark-";
// mkdtemp adds six letters and digits to the prefix.
const CASE_ID = /^portfolio-mark-[A-Za-z0-9]{6}$/;
const ACCOUNT_FILE = "account.json";
const RUN_FILES = [
  "run.json",
  "prices.csv",
  "distributions.csv",
  "splits.csv",
  "rates.csv",
  "SOURCES.md",
];
const UPLOAD_FILE = "upload.json";

/** Which file a case came from, and when. `demo` marks the committed demo history. Java does not read it. */
export type Upload = {
  demo?: boolean;
  fileName: string;
  uploadedAt: string;
};

/** A new case folder in the system's temporary directory, never inside the repository. */
export async function newCase(
  activities: Uint8Array,
  fileName: string,
  demo = false,
): Promise<{ caseId: string; folder: string }> {
  const folder = await mkdtemp(path.join(os.tmpdir(), PREFIX));
  await writeFile(path.join(folder, "activities.csv"), activities);
  const upload: Upload = {
    ...(demo ? { demo } : {}),
    fileName,
    uploadedAt: new Date().toISOString(),
  };
  await writeFile(
    path.join(folder, UPLOAD_FILE),
    `${JSON.stringify(upload)}\n`,
  );
  return { caseId: path.basename(folder), folder };
}

export async function readUpload(folder: string): Promise<Upload> {
  const text = await readFile(path.join(folder, UPLOAD_FILE), "utf8");
  return JSON.parse(text) as Upload;
}

/** The folder of an upload this page made, or null for any other id. */
export function caseFolder(caseId: string): string | null {
  if (!CASE_ID.test(caseId)) {
    return null;
  }
  const folder = path.join(os.tmpdir(), caseId);
  return existsSync(path.join(folder, "activities.csv")) ? folder : null;
}

/** Back to activities.csv alone, so closes from an earlier window never sit beside a new run.json. */
export async function clearRun(folder: string): Promise<void> {
  for (const name of RUN_FILES) {
    await rm(path.join(folder, name), { force: true });
  }
}

/** The one account Java reads from the file, or every account when `account` is null. */
export async function writeAccount(
  folder: string,
  account: string | null,
): Promise<void> {
  const file = path.join(folder, ACCOUNT_FILE);
  if (account === null) {
    await rm(file, { force: true });
  } else {
    await writeFile(file, `${JSON.stringify({ account })}\n`);
  }
}

export async function writeRun(
  folder: string,
  asOf: string,
  fund: string,
): Promise<void> {
  await writeFile(
    path.join(folder, "run.json"),
    `${JSON.stringify({ asOf, fund })}\n`,
  );
}
