import type { Failure, Fixture } from "../../../api";
import { repo, runJava } from "../../../server/java";
import { existsSync } from "node:fs";
import path from "node:path";

export const dynamic = "force-dynamic";

// Only a fixture folder name, so a request cannot point Java at another path.
const CASE_NAME = /^[a-z0-9-]+$/;

/** One committed fixture, with its own prices. Nothing is downloaded. */
export async function GET(request: Request): Promise<Response> {
  const name = new URL(request.url).searchParams.get("case") ?? "";
  const folder = path.join(repo, "spec", "fixtures", name);
  if (
    !CASE_NAME.test(name) ||
    !existsSync(path.join(folder, "activities.csv"))
  ) {
    const failure: Failure = { problem: `No fixture named ${name}` };
    return Response.json(failure, { status: 404 });
  }
  const java = await runJava(folder);
  if ("problem" in java) {
    return Response.json(java, { status: 500 });
  }
  const fixture: Fixture = { report: java.report };
  return Response.json(fixture);
}
