import type { Failure, Fallback, Prices, Saved } from "../api";
import type { FullReport } from "../report";
import { readUpload } from "./cases";
import { createHash } from "node:crypto";
import { readFile, rename, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";

// Beside the upload cases, never inside the repository, because it holds an upload's activities.
const SAVED_FILE = path.join(os.tmpdir(), "portfolio-mark-saved-report.json");

/** Keeps the report of a green run, with the upload it came from, for when Java cannot run. */
export async function saveReport(
  folder: string,
  prices: Prices,
  report: FullReport,
): Promise<void> {
  const upload = await readUpload(folder);
  const saved: Saved = {
    fileName: upload.fileName,
    fingerprint: await fingerprint(folder),
    prices,
    report,
    savedAt: new Date().toISOString(),
    uploadedAt: upload.uploadedAt,
  };
  // Renamed into place, so a failure never reads half a report.
  const partial = `${SAVED_FILE}.${process.pid}`;
  await writeFile(partial, JSON.stringify(saved), { mode: 0o600 });
  await rename(partial, SAVED_FILE);
}

/** A Java failure, carrying the last saved report when Java could not start and there is one. */
export async function withFallback(
  failure: Failure,
  folder: string,
): Promise<Failure> {
  if (failure.unavailable !== true) {
    return failure;
  }
  const saved = await readSaved();
  if (saved === null) {
    return failure;
  }
  const fallback: Fallback = {
    sameFile: saved.fingerprint === (await fingerprint(folder)),
    saved,
  };
  return { ...failure, fallback };
}

async function readSaved(): Promise<Saved | null> {
  try {
    const saved = JSON.parse(await readFile(SAVED_FILE, "utf8")) as Saved;
    // A report saved before the report had cash is a shape the page no longer reads.
    return typeof saved.fingerprint === "string" &&
      typeof saved.report.cash === "number"
      ? saved
      : null;
  } catch {
    return null;
  }
}

/** The start of the file's SHA-256, enough to tell two uploads apart. */
async function fingerprint(folder: string): Promise<string> {
  const bytes = await readFile(path.join(folder, "activities.csv"));
  return createHash("sha256").update(bytes).digest("hex").slice(0, 12);
}
