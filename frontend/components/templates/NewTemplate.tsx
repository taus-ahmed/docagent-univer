"use client";

// RUN T16: the three ways to start a template, and the preview of an uploaded
// Excel file. Nothing is saved here: each way ends in the editor.
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { adminApi, extractApi, templatesApi } from "@/lib/api";
import { apiErrorText } from "@/lib/demo-error";
import { useAuthStore } from "@/lib/auth-store";
import { answerGap, emptiedCells, keepTyped, listed, notSo, saveDraft, withoutEmptied, type Draft, type Finding, type TemplateImport } from "@/lib/templateGrid";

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
  const [file, setFile] = useState<File | null>(null);
  const [keep, setKeep] = useState(false);          // the cells of the file stay as they are typed
  const [list, setList] = useState(false);
  // a super-admin belongs to no client: one has to be chosen for the sample
  const asks = !!user && user.role === "admin" && !user.client_id;
  const [client, setClient] = useState("");
  const { data: clients = [] } = useQuery({ queryKey: ["tenants"], queryFn: adminApi.tenants, enabled: asks });
  const forClient = user?.client_id || client || (clients.length === 1 ? clients[0].client_id : "");
  const [gaps, setGaps] = useState<Record<number, "one" | "two">>({});
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  const open = (d: Draft) => { saveDraft(d); router.push("/templates/new?draft=1"); };
  const taken = found ? emptiedCells(found.grid) : [];

  async function fromExcel(f: File, asTyped = false) {
    setError(""); setFound(null); setGaps({}); setFile(f); setKeep(asTyped); setList(false); setBusy(`Reading ${f.name}…`);
    try { setFound(await templatesApi.importFile(f, asTyped)); }
    catch (e) { setError(apiErrorText(e, { isDemo, fallback: "This file could not be read." })); }
    finally { setBusy(""); }
  }

  /** The grid changed: the server says again what it will do. */
  async function change(grid: any, emptied = 0) {
    setBusy("Checking…"); setError("");
    try {
      const findings = await templatesApi.preview(grid);
      setFound(p => p && { ...p, grid, findings, emptied: (p.emptied ?? 0) + emptied });
    } catch (e) { setError(apiErrorText(e, { isDemo, fallback: "That change could not be checked. Nothing was changed." })); }
    finally { setBusy(""); }
  }

  async function fromSample(f: File) {
    setError(""); setFound(null); setBusy(`Reading ${f.name}. This can take a minute…`);
    try {
      const job = await extractApi.upload([f], forClient);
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
        <button style={card} disabled={!!busy} onClick={() => {
          if (asks && !forClient) { setError("Choose which client the sample document is for, then try again."); return; }
          setError(""); sample.current?.click();
        }}>
          <strong>Start from a sample document</strong>
          <span style={sub}>Upload one PDF or picture. DocAgent suggests a template from what is on it.</span>
        </button>
        <button style={card} disabled={!!busy} onClick={() => router.push("/templates/new")}>
          <strong>Start blank</strong>
          <span style={sub}>Type your own headings in an empty sheet.</span>
        </button>
      </div>
      {asks && (
        <label style={{ display: "block", fontSize: 13, color: "var(--text2)", marginTop: 10 }}>Client for the sample document:{" "}
          <select aria-label="Client" value={forClient} disabled={!!busy} onChange={e => { setClient(e.target.value); setError(""); }}>
            <option value="">Choose a client…</option>
            {clients.map(c => <option key={c.client_id} value={c.client_id}>{c.client_name || c.client_id}</option>)}
          </select>
        </label>
      )}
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
          {found.hadData && (
            <div role="status" aria-label="Data in your file" style={{ border: "1px solid #bfdbfe", background: "#eff6ff", borderRadius: 8, padding: 10, marginBottom: 10, fontSize: 13 }}>
              {keep ? <p style={{ margin: 0 }}>Every cell stays as it is typed, and is copied into every Excel you make with this template.</p> : (
                <p style={{ margin: 0 }}>
                  Your file had data in it. I kept the labels and headings and emptied {found.emptied ?? 0} cell{found.emptied === 1 ? "" : "s"} that looked like data;
                  rows and columns that only held data were taken out.{" "}
                  {taken.length > 0 && <button className="btn btn-ghost btn-sm" aria-expanded={list} onClick={() => setList(x => !x)}>{list ? "Hide them" : "Show them"}</button>}{" "}
                  <button className="btn btn-ghost btn-sm" disabled={!!busy} onClick={() => file && void fromExcel(file, true)}>Undo</button>
                </p>
              )}
              {!keep && list && (
                <ul aria-label="Emptied cells" style={{ listStyle: "none", padding: 0, margin: "8px 0 0", maxHeight: 220, overflow: "auto" }}>
                  {taken.map(e => (
                    <li key={`${e.sheet}:${e.key}`} style={{ display: "flex", gap: 10, alignItems: "center", padding: "3px 0" }}>
                      <span style={{ flex: 1 }}>{Array.isArray(found.grid?.sheets) ? `${e.sheetName} ` : ""}{e.cell}: {e.text}</span>
                      <button className="btn btn-ghost btn-sm" disabled={!!busy} aria-label={`Keep ${e.text} as typed`}
                        onClick={() => void change(keepTyped(found.grid, e), -1)}>Keep as typed</button>
                    </li>
                  ))}
                </ul>
              )}
              <label style={{ display: "block", marginTop: 8 }}>
                <input type="checkbox" checked={keep} disabled={!!busy} onChange={e => file && void fromExcel(file, e.target.checked)} />{" "}
                Keep my cell contents as typed
              </label>
            </div>
          )}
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
            <button className="btn btn-primary" disabled={!!busy} onClick={() => open({ name: found.name, grid: withoutEmptied(found.grid) })}>Looks right, continue</button>
            <button className="btn btn-ghost" onClick={() => setFound(null)}>Cancel</button>
          </div>
        </div>
      )}
    </section>
  );
}
