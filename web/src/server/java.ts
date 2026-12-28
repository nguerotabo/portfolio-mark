import type { Failure } from "../api";
import type { Report } from "../report";
import { execute, tail } from "./exec";
import { existsSync } from "node:fs";
import path from "node:path";

export const repo = path.resolve(process.cwd(), "..");
const jar = path.join(repo, "java", "build", "libs", "mark.jar");

/** One case folder in, Java's report out. A refusal is a report. Only a Java that cannot run is a failure. */
export async function runJava(
  caseFolder: string,
): Promise<Failure | { report: Report }> {
  if (!existsSync(jar)) {
    return {
      problem: "No jar. Run ./gradlew jar in java/ first.",
      unavailable: true,
    };
  }
  const java = process.env.JAVA_HOME
    ? path.join(process.env.JAVA_HOME, "bin", "java")
    : "java";
  const run = await execute(java, ["-jar", jar, caseFolder], 120_000);
  if (run === null) {
    return {
      problem: "Java is not installed. Install JDK 21, or set JAVA_HOME.",
      unavailable: true,
    };
  }
  if (run.code !== 0) {
    return {
      detail: tail(run.stderr),
      problem: "Java stopped without writing a report.",
    };
  }
  try {
    return { report: JSON.parse(run.stdout) as Report };
  } catch {
    return {
      detail: tail(run.stdout),
      problem: "Java printed something that is not a report.",
    };
  }
}
