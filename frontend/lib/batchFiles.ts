/** RUN T17: the state of each file of a running batch. */
import type { JobStatus } from "./api";

const WORDS = { done: "done", check: "done, values to check", attention: "done, something is missing", failed: "could not be read" } as const;

export interface FileLine { name: string; text: string; failed: boolean }

export function fileLines(job?: Pick<JobStatus, "files"> | null): FileLine[] {
  return (job?.files ?? []).map(f => ({ name: f.name, text: WORDS[f.state] ?? "done", failed: f.state === "failed" }));
}

/** "3 of 12 files done, 9 to go"; empty for a single file. */
export function batchText(job?: Pick<JobStatus, "files" | "total_docs"> | null): string {
  const total = job?.total_docs ?? 0;
  const done = Math.min(job?.files?.length ?? 0, total);
  return total > 1 ? `${done} of ${total} files done${done < total ? `, ${total - done} to go` : ""}` : "";
}
