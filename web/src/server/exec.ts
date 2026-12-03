import { execFile } from "node:child_process";

// A long activities file makes a long report. execFile's default limit is 1 MB.
const MAX_OUTPUT_BYTES = 64 * 1024 * 1024;

export type Finished = {
  code: number;
  stderr: string;
  stdout: string;
};

/** Runs a program with no shell, so no argument is ever parsed as a command. Null when it is not installed. */
export function execute(
  file: string,
  args: string[],
  timeoutMs: number,
): Promise<Finished | null> {
  return new Promise((resolve) => {
    execFile(
      file,
      args,
      { maxBuffer: MAX_OUTPUT_BYTES, timeout: timeoutMs },
      (error, stdout, stderr) => {
        if (!error) {
          resolve({ code: 0, stderr, stdout });
          return;
        }
        if (error.code === "ENOENT") {
          resolve(null);
          return;
        }
        const reason = error.killed
          ? "It took too long and was stopped."
          : error.code === "ERR_CHILD_PROCESS_STDIO_MAXBUFFER"
            ? "It printed more than the page reads."
            : "";
        resolve({
          code: typeof error.code === "number" ? error.code : 1,
          stderr: [stderr, reason].filter(Boolean).join("\n"),
          stdout,
        });
      },
    );
  });
}

/** The end of a program's error output, which is where the reason usually is. */
export function tail(text: string): string {
  return text.trim().split("\n").slice(-12).join("\n");
}
