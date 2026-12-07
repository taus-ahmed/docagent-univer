"use client";

// RUN T16: the three ways to start a template, and the preview of an uploaded
// Excel file. Nothing is saved here: each way ends in the editor.
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { extractApi, templatesApi } from "@/lib/api";
import { apiErrorText } from "@/lib/demo-error";
import { useAuthStore } from "@/lib/auth-store";
import { answerGap, listed, notSo, saveDraft, type Draft, type Finding, type TemplateImport } from "@/lib/templateGrid";

const WRONG: Partial<Record<Finding["kind"], string>> = {
  table: "This is not a table", field: "Do not fill this in", example: "Keep these as fixed text" };

export default function NewTemplate() {
  const router = useRouter();
  const user = useAuthStore(s => s.user);
  const isDemo = user?.is_demo === true;
  const excel = useRef<HTMLInputElement>(null), sample = useRef<HTMLInputElement>(null);
  const alive = useRef(true);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [found, setFound] = useState<TemplateImport | null>(null);
  const [gaps, setGaps] = useState<Record<number, "one" | "two">>({});
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  const open = (d: Draft) => { saveDraft(d); router.push("/templates/new?draft=1"); };

  async function fromExcel(f: File) {
    setError(""); setFound(null); setGaps({}); setBusy(`Reading ${f.name}…`);
    try { setFound(await templatesApi.importFile(f)); }
    catch (e) { setError(apiErrorText(e, { isDemo, fallback: "This file could not be read." })); }
    finally { setBusy(""); }
  }

  /** The grid changed: the server says again what it will do. */
  async function change(grid: any) {
    setBusy("Checking…"); setError("");
    try {
      const findings = await templatesApi.preview(grid);
      setFound(p => p && { ...p, grid, findings });
    } catch (e) { setError(apiErrorText(e, { isDemo, fallback: "That change could not be checked. Nothing was changed." })); }
    finally { setBusy(""); }
  }

  async function fromSample(f: File) {
    setError(""); setFound(null); setBusy(`Reading ${f.name}. This can take a minute…`);
    try {
      const job = await extractApi.upload([f], user?.client_id ?? "");
      for (let i = 0; i < 300; i++) {
        await new Promise(r => setTimeout(r, 2000));
        if (!alive.current) return;
        const s = await extractApi.getJob(job.job_id);
        if (s.status === "pending" || s.status === "processing") continue;
        const got = (await templatesApi.inferred(job.job_id))[0]?.template;
        if (!got) { setError("No template could be made from this document. Try another one, or start blank."); return; }
        open({ name: got.name, document_type: got.document_type, grid: { ...JSON.parse(got.description), readTables: 2 } });
        return;
      }
      setError("This document is taking a long time. It will appear in History when it is done.");
    } catch (e) { if (alive.current) setError(apiErrorText(e, { isDemo, fallback: "This document could not be read." })); }
    finally { if (alive.current) setBusy(""); }
  }

  const card: React.CSSProperties = { flex: "1 1 220px", textAlign: "left", padding: 14, borderRadius: 10, border: "1px solid var(--border)",
    background: "var(--surface)", cursor: busy ? "wait" : "pointer", fontFamily: "inherit", color: "var(--text1)" };
  const sub: React.CSSProperties = { display: "block", fontSize: 12, color: "var(--text3)", marginTop: 4, fontWeight: 400 };
  const many = new Set(found?.findings.map(f => f.sheet)).size > 1;

  return (
    <section aria-label="New template" style={{ marginBottom: 24 }}>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
        <button style={card} disabled={!!busy} onClick={() => excel.current?.click()}>
          <strong>Upload my Excel file</strong>
          <span style={sub}>Use the spreadsheet you already have (.xlsx or .csv). Your headings, colours and formulas are kept.</span>
        </button>
        <button style={card} disabled={!!busy} onClick={() => sample.current?.click()}>
          <strong>Start from a sample document</strong>
          <span style={sub}>Upload one PDF or picture. DocAgent suggests a template from what is on it.</span>
        </button>
        <button style={card} disabled={!!busy} onClick={() => router.push("/templates/new")}>
          <strong>Start blank</strong>
          <span style={sub}>Type your own headings in an empty sheet.</span>
        </button>
      </div>
      <input ref={excel} type="file" hidden accept=".xlsx,.xlsm,.xltx,.xltm,.csv" aria-label="Excel file"
        onChange={e => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void fromExcel(f); }} />
      <input ref={sample} type="file" hidden accept=".pdf,.png,.jpg,.jpeg,.webp,.tif,.tiff,.bmp" aria-label="Sample document"
        onChange={e => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void fromSample(f); }} />
      {busy && <p role="status" style={{ fontSize: 13, color: "var(--text2)", marginTop: 10 }}>{busy}</p>}
      {error && <p role="alert" style={{ fontSize: 13, color: "var(--red)", marginTop: 10 }}>{error}</p>}

      {found && (
        <div className="card" role="region" aria-label="What was found in your file" style={{ padding: 16, marginTop: 12 }}>
          <h2 style={{ fontSize: 15, fontWeight: 600, marginBottom: 4 }}>{found.name}: this is what DocAgent will do</h2>
          <p style={{ fontSize: 12, color: "var(--text3)", marginBottom: 10 }}>Change anything that is wrong. Nothing is saved yet.</p>
          {found.questions.map((q, i) => (
            <fieldset key={i} style={{ border: "1px solid #bfdbfe", background: "#eff6ff", borderRadius: 8, padding: 10, marginBottom: 10, fontSize: 13 }}>
              <legend style={{ fontWeight: 600, padding: "0 4px" }}>{q.text}</legend>
              {(["one", "two"] as const).map(h => (
                <label key={h} style={{ display: "block", margin: "4px 0" }}>
                  <input type="radio" name={`gap${i}`} disabled={!!busy} checked={(gaps[i] ?? "two") === h}
                    onChange={() => { setGaps(p => ({ ...p, [i]: h })); void change(answerGap(found.grid, q, h)); }} />{" "}
                  {h === "one" ? `One table: ${listed(q.columns.flat(), 12)}` : `Two tables: ${q.columns.map(c => listed(c)).join("; and ")}`}
                </label>
              ))}
            </fieldset>
          ))}
          <ul style={{ listStyle: "none", padding: 0, margin: 0, maxHeight: 320, overflow: "auto" }}>
            {found.findings.map((f, i) => (
              <li key={i} style={{ display: "flex", gap: 10, alignItems: "center", padding: "5px 0", borderBottom: "1px solid var(--border)", fontSize: 13 }}>
                <span style={{ flex: 1 }}>{many && f.sheetName ? <strong>{f.sheetName}: </strong> : null}{f.text}</span>
                {WRONG[f.kind] && <button className="btn btn-ghost btn-sm" disabled={!!busy} onClick={() => void change(notSo(found.grid, f))}>{WRONG[f.kind]}</button>}
              </li>
            ))}
          </ul>
          {found.warnings.map((w, i) => <p key={i} style={{ fontSize: 12, color: "#92400e", margin: "8px 0 0" }}>{w}</p>)}
          <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
            <button className="btn btn-primary" disabled={!!busy} onClick={() => open({ name: found.name, grid: found.grid })}>Looks right, continue</button>
            <button className="btn btn-ghost" onClick={() => setFound(null)}>Cancel</button>
          </div>
        </div>
      )}
    </section>
  );
}
