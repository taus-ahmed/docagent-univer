// Run: node --test lib/folderFiles.test.ts
// Folder upload: a picked or dropped folder is read to any depth, only PDFs
// and images are kept, and every skipped file says why.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  type EntryLike, collectEntries, droppedEntriesWithFolder, fromDirectoryInput, isSupported,
  partitionFound, readAllEntries, scanEntries, skipSummary,
} from "./folderFiles.ts";

type F = { name: string };

function file(fullPath: string): EntryLike<F> {
  const name = fullPath.split("/").pop()!;
  return { isFile: true, isDirectory: false, name, fullPath,
           file: ok => ok({ name }) };
}

/** A directory whose reader hands out entries `batch` at a time, as Chrome
 *  does (100 per call), then an empty list. */
function dir(fullPath: string, children: EntryLike<F>[], batch = 2): EntryLike<F> {
  return {
    isFile: false, isDirectory: true, name: fullPath.split("/").pop()!, fullPath,
    createReader() {
      let i = 0;
      return { readEntries(ok) { const b = children.slice(i, i + batch); i += b.length; ok(b); } };
    },
  };
}

const tree = dir("/scans", [
  file("/scans/a.pdf"),
  file("/scans/notes.txt"),
  file("/scans/.DS_Store"),
  dir("/scans/2024", [
    file("/scans/2024/b.PNG"),
    file("/scans/2024/c.jpg"),
    file("/scans/2024/d.docx"),
    dir("/scans/2024/q4", [file("/scans/2024/q4/e.tiff"), file("/scans/2024/q4/f.pdf"),
                           file("/scans/2024/q4/g.pdf")], 1),
  ]),
]);

test("readEntries is called until it returns an empty list", async () => {
  const kids = Array.from({ length: 7 }, (_, i) => file(`/x/${i}.pdf`));
  const all = await readAllEntries(dir("/x", kids, 3) as any);
  assert.equal(all.length, 7);
});

test("folder recursion collects nested files and skips unsupported ones", async () => {
  const scan = await scanEntries([tree]);
  assert.deepEqual(scan.files.map(f => f.path).sort(), [
    "scans/2024/b.PNG", "scans/2024/c.jpg", "scans/2024/q4/e.tiff",
    "scans/2024/q4/f.pdf", "scans/2024/q4/g.pdf", "scans/a.pdf",
  ]);
  assert.deepEqual(scan.skipped.map(s => [s.path, s.reason]).sort(), [
    ["scans/.DS_Store", "hidden or system file"],
    ["scans/2024/d.docx", "not a PDF or image"],
    ["scans/notes.txt", "not a PDF or image"],
  ]);
  assert.equal(skipSummary(scan.skipped), "2 not a PDF or image · 1 hidden or system file");
});

test("a name already in the upload list, or twice in the folder, is skipped out loud", async () => {
  const scan = await scanEntries([dir("/d", [file("/d/a.pdf"), dir("/d/sub", [file("/d/sub/a.pdf"), file("/d/sub/b.pdf")])])],
                                 ["b.pdf"]);
  assert.deepEqual(scan.files.map(f => f.path), ["d/a.pdf"]);
  assert.deepEqual(scan.skipped.map(s => s.reason), ["same name already listed", "same name already listed"]);
});

test("a file that cannot be read is reported, and the rest still arrive", async () => {
  const broken: EntryLike<F> = { isFile: true, isDirectory: false, name: "bad.pdf", fullPath: "/d/bad.pdf",
                                 file: (_ok, fail) => fail?.(new Error("gone")) };
  const { found, unreadable } = await collectEntries([dir("/d", [broken, file("/d/ok.pdf")])]);
  assert.deepEqual(found.map(f => f.path), ["d/ok.pdf"]);
  assert.deepEqual(unreadable, [{ path: "d/bad.pdf", reason: "could not be read" }]);
});

test("an input with webkitdirectory: paths come from webkitRelativePath", () => {
  const picked = [{ name: "a.pdf", webkitRelativePath: "top/a.pdf" },
                  { name: "x.exe", webkitRelativePath: "top/deep/x.exe" },
                  { name: "y.heic", webkitRelativePath: "top/deep/y.heic" }];
  const scan = partitionFound(fromDirectoryInput(picked));
  assert.deepEqual(scan.files.map(f => f.path), ["top/a.pdf", "top/deep/y.heic"]);
  assert.deepEqual(scan.skipped, [{ path: "top/deep/x.exe", reason: "not a PDF or image" }]);
});

test("a drop with no folder in it is left to the drop zone", () => {
  const fileItem = { kind: "file", webkitGetAsEntry: () => file("/a.pdf") };
  const dirItem = { kind: "file", webkitGetAsEntry: () => dir("/d", []) };
  assert.equal(droppedEntriesWithFolder([fileItem]), null);
  assert.equal(droppedEntriesWithFolder([{ kind: "string" }]), null);
  assert.equal(droppedEntriesWithFolder(null), null);
  assert.equal(droppedEntriesWithFolder([fileItem, dirItem])?.length, 2);
});

test("supported types match the drop zone's accept list", () => {
  for (const n of ["a.pdf", "B.JPEG", "c.tif", "d.webp", "e.avif", "f.gif", "g.bmp"]) assert.ok(isSupported(n), n);
  for (const n of ["a.txt", "b.docx", "c.pdf.zip", "pdf"]) assert.ok(!isSupported(n), n);
  const page = readFileSync(new URL("../app/extract/page.tsx", import.meta.url), "utf8");
  const accept = page.slice(page.indexOf("accept: {"), page.indexOf("multiple: true"));
  for (const ext of accept.match(/\.[a-z]+/g) ?? []) assert.ok(isSupported(`x${ext}`), ext);
});

test("the page: Choose folder and folder drop, confirmed before anything is added", () => {
  const page = readFileSync(new URL("../app/extract/page.tsx", import.meta.url), "utf8");
  const ui = readFileSync(new URL("../components/extract/FolderUpload.tsx", import.meta.url), "utf8");
  assert.match(ui, /setAttribute\("webkitdirectory", ""\)/);
  assert.match(page, /getFilesFromEvent,/);
  assert.match(page, /droppedEntriesWithFolder\(dt\.items\)/);
  // the scan only goes to the confirm panel; files join the list on Add
  assert.match(page, /setFolderScan\(scan\)/);
  assert.match(page, /onConfirm=\{\(\) => \{\s*const add = folderScan\.files/);
  // the typed path did nothing and is gone
  assert.doesNotMatch(page, /folderPath/);
  assert.doesNotMatch(page, /"folder"/);
});
