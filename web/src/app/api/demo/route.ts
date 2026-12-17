import type { Failure, Uploaded } from "../../../api";
import { newCase } from "../../../server/cases";
import { committed, DEMO_FILE, demoActivities } from "../../../server/demo";
import { runJava } from "../../../server/java";
import { withFallback } from "../../../server/saved";

/** Copies the committed demo history into a new temporary case, as an upload, and returns Java's read-only report. */
export async function POST(): Promise<Response> {
  const { caseId, folder } = await newCase(
    await demoActivities(),
    DEMO_FILE,
    true,
  );
  const java = await runJava(folder);
  if ("problem" in java) {
    return failed(await withFallback(java, folder), 500);
  }
  const uploaded: Uploaded = {
    caseId,
    demo: await committed(),
    fileName: DEMO_FILE,
    report: java.report,
  };
  return Response.json(uploaded);
}

function failed(failure: Failure, status: number): Response {
  return Response.json(failure, { status });
}
