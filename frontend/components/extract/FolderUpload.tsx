"use client";

// "Choose folder" and the list a folder produced, waiting for the person to
// confirm it. Nothing here uploads: confirming only adds the files to the
// upload list, and the Extract button is still what sends them.
// The rules (which files are kept, why others are skipped, reading a dropped
// folder to any depth) are in lib/folderFiles.ts.

import { useState } from "react";
import { fromDirectoryInput, partitionFound, skipSummary, type FolderScan } from "@/lib/folderFiles";

export function ChooseFolderButton({ alreadyListed, onScan, disabled }: {
  alreadyListed: string[];
  onScan: (scan: FolderScan) => void;
  disabled?: boolean;
}) {
  return (
    <label className={`btn btn-secondary btn-sm${disabled ? " disabled" : ""}`}
           style={{ cursor: disabled ? "not-allowed" : "pointer", display: "inline-flex", gap: 6, alignItems: "center" }}>
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>
      Choose folder
      {/* webkitdirectory opens the folder dialog; it is not in React's
          typings, so it is set on the element */}
      <input type="file" multiple disabled={disabled} aria-label="Choose folder"
             ref={el => { if (el) { el.setAttribute("webkitdirectory", ""); el.setAttribute("directory", ""); } }}
             onChange={e => {
               const list = e.currentTarget.files;
               if (list && list.length) onScan(partitionFound(fromDirectoryInput(list), alreadyListed));
               e.currentTarget.value = "";        // the same folder can be picked again
             }}
             style={{ display: "none" }}/>
    </label>
  );
}

export function FolderScanReview({ scan, onConfirm, onCancel }: {
  scan: FolderScan;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const [showSkipped, setShowSkipped] = useState(false);
  const n = scan.files.length;
  const m = scan.skipped.length;
  return (
    <div role="region" aria-label="Files found in the folder"
         style={{ border: "1px solid var(--border)", borderRadius: 6, padding: 10, marginTop: 10,
                  background: "var(--surface2)" }}>
      <div style={{ fontSize: 12.5, fontWeight: 600, color: "var(--text1)" }}>
        {n} file{n === 1 ? "" : "s"} found{m ? ` · ${m} skipped` : ""}
      </div>
      {m > 0 && (
        <div style={{ fontSize: 11, color: "var(--text3)", marginTop: 2 }}>
          Skipped: {skipSummary(scan.skipped)}{" "}
          <button type="button" onClick={() => setShowSkipped(s => !s)}
                  style={{ background: "none", border: "none", padding: 0, color: "var(--accent)",
                           cursor: "pointer", fontSize: 11 }}>
            {showSkipped ? "hide" : "show"}
          </button>
        </div>
      )}
      {n > 0 && (
        <ul style={{ margin: "6px 0 0", paddingLeft: 16, maxHeight: 140, overflow: "auto", fontSize: 11,
                     color: "var(--text2)" }}>
          {scan.files.map(f => <li key={f.path}>{f.path}</li>)}
        </ul>
      )}
      {showSkipped && m > 0 && (
        <ul style={{ margin: "6px 0 0", paddingLeft: 16, maxHeight: 120, overflow: "auto", fontSize: 11,
                     color: "var(--text3)" }}>
          {scan.skipped.map(s => <li key={`${s.path}:${s.reason}`}>{s.path} — {s.reason}</li>)}
        </ul>
      )}
      <p style={{ fontSize: 11, color: "var(--text3)", margin: "6px 0" }}>
        Nothing is uploaded until you press Extract.
      </p>
      <div style={{ display: "flex", gap: 6 }}>
        <button type="button" className="btn btn-primary btn-sm" disabled={!n} onClick={onConfirm}>
          Add {n} file{n === 1 ? "" : "s"}
        </button>
        <button type="button" className="btn btn-secondary btn-sm" onClick={onCancel}>Cancel</button>
      </div>
    </div>
  );
}
