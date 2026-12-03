import type { Failure, Uploaded } from "../../../api";
import { newCase } from "../../../server/cases";
import { runJava } from "../../../server/java";
import { withFallback } from "../../../server/saved";

const MAX_UPLOAD_BYTES = 10_000_000;

/** Copies one activities CSV into a new temporary case, and returns Java's read-only report. */
export async function POST(request: Request): Promise<Response> {
  const form = await request.formData().catch(() => null);
  const file = form?.get("file");
  if (!file || typeof file === "string") {
    return failed({ problem: "Choose an activities CSV." }, 400);
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return failed({ problem: "That file is over 10 MB." }, 413);
  }
  const { caseId, folder } = await newCase(
    new Uint8Array(await file.arrayBuffer()),
    file.name,
  );
  const java = await runJava(folder);
  if ("problem" in java) {
    return failed(await withFallback(java, folder), 500);
  }
  const uploaded: Uploaded = {
    caseId,
    fileName: file.name,
    report: java.report,
  };
  return Response.json(uploaded);
}

function failed(failure: Failure, status: number): Response {
  return Response.json(failure, { status });
}
