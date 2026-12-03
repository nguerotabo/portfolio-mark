import { existsSync } from "node:fs";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";

const PREFIX = "portfolio-mark-";
// mkdtemp adds six letters and digits to the prefix.
const CASE_ID = /^portfolio-mark-[A-Za-z0-9]{6}$/;
const RUN_FILES = ["run.json", "prices.csv", "distributions.csv", "SOURCES.md"];

/** A new case folder in the system's temporary directory, never inside the repository. */
export async function newCase(
  activities: Uint8Array,
): Promise<{ caseId: string; folder: string }> {
  const folder = await mkdtemp(path.join(os.tmpdir(), PREFIX));
  await writeFile(path.join(folder, "activities.csv"), activities);
  return { caseId: path.basename(folder), folder };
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
