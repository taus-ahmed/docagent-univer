/**
 * Files from a folder: a folder picked with "Choose folder" (an input with
 * `webkitdirectory`) or a folder dropped on the drop zone
 * (`DataTransferItem.webkitGetAsEntry()`, read recursively).
 *
 * Nothing here uploads anything. The result is a list the person confirms on
 * the page; only then do the files join the upload list, and only the Extract
 * button sends them.
 *
 * The entry types are written out as small interfaces (not the DOM's
 * FileSystemEntry) so the recursion can be tested in node with plain objects.
 */

/** The file types the drop zone accepts (kept in step with its `accept`). */
export const SUPPORTED_EXTENSIONS = [
  ".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp", ".webp",
  ".heic", ".heif", ".gif", ".avif",
] as const;

export type SkipReason = "not a PDF or image" | "hidden or system file" | "same name already listed"
  | "could not be read";

export interface FoundFile<F = File> {
  file: F;
  /** where it sits in the folder, e.g. "invoices/2024/a.pdf" */
  path: string;
}

export interface Skipped {
  path: string;
  reason: SkipReason;
}

export interface FolderScan<F = File> {
  files: FoundFile<F>[];
  skipped: Skipped[];
}

function baseName(path: string): string {
  const parts = path.split("/");
  return parts[parts.length - 1] ?? path;
}

export function isSupported(name: string): boolean {
  const n = name.toLowerCase();
  return SUPPORTED_EXTENSIONS.some(ext => n.endsWith(ext));
}

/** ".DS_Store", "Thumbs.db", "~$draft.pdf", or anything inside a hidden folder. */
export function isHidden(path: string): boolean {
  return path.split("/").some(seg => seg.startsWith(".") || seg.startsWith("~$"))
    || /^(thumbs\.db|desktop\.ini)$/i.test(baseName(path));
}

/**
 * Split found files into the ones to offer and the ones skipped, with a
 * reason each. `alreadyListed` are names already in the upload list: the list
 * keeps one entry per name, so a second file of the same name is skipped
 * here, out loud, rather than dropped without a word later.
 */
export function partitionFound<F extends { name: string }>(
  found: FoundFile<F>[], alreadyListed: Iterable<string> = [],
): FolderScan<F> {
  const names = new Set(alreadyListed);
  const files: FoundFile<F>[] = [];
  const skipped: Skipped[] = [];
  for (const f of found) {
    if (isHidden(f.path)) { skipped.push({ path: f.path, reason: "hidden or system file" }); continue; }
    if (!isSupported(f.file.name)) { skipped.push({ path: f.path, reason: "not a PDF or image" }); continue; }
    if (names.has(f.file.name)) { skipped.push({ path: f.path, reason: "same name already listed" }); continue; }
    names.add(f.file.name);
    files.push(f);
  }
  return { files, skipped };
}

/** Skipped entries counted by reason, for one short line on the page. */
export function skipSummary(skipped: Skipped[]): string {
  const by = new Map<SkipReason, number>();
  for (const s of skipped) by.set(s.reason, (by.get(s.reason) ?? 0) + 1);
  return [...by].map(([reason, n]) => `${n} ${reason}`).join(" · ");
}

// ── an <input webkitdirectory> ──────────────────────────────────────────────

/** The files an input with `webkitdirectory` returned, with their paths. */
export function fromDirectoryInput<F extends { name: string; webkitRelativePath?: string }>(
  list: ArrayLike<F>,
): FoundFile<F>[] {
  return Array.from(list, f => ({ file: f, path: f.webkitRelativePath || f.name }));
}

// ── a dropped folder ────────────────────────────────────────────────────────

export interface FileEntryLike<F> {
  isFile: true; isDirectory: false; name: string; fullPath?: string;
  file(ok: (f: F) => void, fail?: (e: unknown) => void): void;
}
export interface DirectoryReaderLike<F> {
  readEntries(ok: (entries: EntryLike<F>[]) => void, fail?: (e: unknown) => void): void;
}
export interface DirEntryLike<F> {
  isFile: false; isDirectory: true; name: string; fullPath?: string;
  createReader(): DirectoryReaderLike<F>;
}
export type EntryLike<F> = FileEntryLike<F> | DirEntryLike<F>;

function pathOf(entry: { name: string; fullPath?: string }, parent: string): string {
  if (entry.fullPath) return entry.fullPath.replace(/^\/+/, "");
  return parent ? `${parent}/${entry.name}` : entry.name;
}

/** Every entry in a directory. `readEntries` returns at most a batch at a
 *  time (100 in Chrome), so it is called again until it returns nothing. */
export async function readAllEntries<F>(dir: DirEntryLike<F>): Promise<EntryLike<F>[]> {
  const reader = dir.createReader();
  const all: EntryLike<F>[] = [];
  for (;;) {
    const batch = await new Promise<EntryLike<F>[]>((ok, fail) => reader.readEntries(ok, fail));
    if (!batch.length) return all;
    all.push(...batch);
  }
}

/**
 * Walk dropped entries (files and folders, any depth) and return every file
 * with its path. A file or folder that cannot be read is reported, not lost.
 */
export async function collectEntries<F>(entries: EntryLike<F>[]): Promise<{
  found: FoundFile<F>[]; unreadable: Skipped[];
}> {
  const found: FoundFile<F>[] = [];
  const unreadable: Skipped[] = [];
  async function walk(entry: EntryLike<F>, parent: string): Promise<void> {
    const path = pathOf(entry, parent);
    try {
      if (entry.isDirectory) {
        for (const child of await readAllEntries(entry)) await walk(child, path);
      } else {
        const file = await new Promise<F>((ok, fail) => entry.file(ok, fail));
        found.push({ file, path });
      }
    } catch {
      unreadable.push({ path, reason: "could not be read" });
    }
  }
  for (const e of entries) await walk(e, "");
  return { found, unreadable };
}

/** Dropped entries → the files to offer and the skipped ones, in one step. */
export async function scanEntries<F extends { name: string }>(
  entries: EntryLike<F>[], alreadyListed: Iterable<string> = [],
): Promise<FolderScan<F>> {
  const { found, unreadable } = await collectEntries(entries);
  const scan = partitionFound(found, alreadyListed);
  return { files: scan.files, skipped: [...unreadable, ...scan.skipped] };
}

/**
 * The entries of a drop, read SYNCHRONOUSLY (a DataTransfer is emptied once
 * the event handler returns). `null` when nothing in the drop is a folder, so
 * an ordinary file drop keeps going through the drop zone as before.
 */
export function droppedEntriesWithFolder(items: ArrayLike<{
  kind: string; webkitGetAsEntry?: () => unknown;
}> | null | undefined): EntryLike<File>[] | null {
  if (!items) return null;
  const entries: EntryLike<File>[] = [];
  for (const item of Array.from(items)) {
    if (item.kind !== "file" || typeof item.webkitGetAsEntry !== "function") continue;
    const e = item.webkitGetAsEntry() as EntryLike<File> | null;
    if (e) entries.push(e);
  }
  return entries.some(e => e.isDirectory) ? entries : null;
}
