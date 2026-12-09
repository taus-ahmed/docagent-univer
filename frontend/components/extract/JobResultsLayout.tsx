"use client";

import { useEffect, useState, type ReactNode } from "react";
import { Download } from "lucide-react";
import toast from "react-hot-toast";
import { exportApi, type ColumnTemplate, type JobStatus } from "@/lib/api";
import { confirmExport } from "@/lib/confirm-export";
import { plainStatus } from "@/lib/jobModel";
import { templateUsedLabel } from "@/lib/jobTemplate";
import {
  REGISTER_NOTE, SHEETS_HELP, SHEETS_LABEL, loadSheets, saveSheets, showSheetsSwitch, type Sheets,
} from "@/lib/pagePicker";
import NewExtractionButton from "./NewExtractionButton";

type DownloadKind = "organized" | "regular" | "audit" | "zip";

interface Props {
  job: JobStatus;
  template: ColumnTemplate | null;
  templateLoading: boolean;
  documentCount: number;
  canDownload?: boolean;
  onNew?: () => void;
  children: ReactNode;
}

export default function JobResultsLayout({ job, template, templateLoading, documentCount, canDownload = true, onNew, children }: Props) {
  const [busy, setBusy] = useState<DownloadKind | null>(null);
  const [organizedUnavailable, setOrganizedUnavailable] = useState<string | null>(null);
  const [pageLayout, setPageLayout] = useState<"organized" | "as_printed">("organized");
  // RUN T19: the one-sheet / own-sheet switch. Off by default; remembered for
  // the browser, never stored on the job; read at download time, so flipping
  // it costs nothing and needs no new extraction.
  const [sheets, setSheets] = useState<Sheets>("combined");
  useEffect(() => { setSheets(loadSheets(typeof window === "undefined" ? null : window.localStorage)); }, []);
  const partial = job.status === "partial";
  const status = plainStatus(job);
  const several = showSheetsSwitch(job, documentCount);
  const register = job.register_template === true;
  // A job of one document has no switch and sends none (the server's default
  // gives it the one-document file either way).
  const sheetsParam = several ? sheets : undefined;

  function flipSheets(on: boolean) {
    const next: Sheets = on ? "per_document" : "combined";
    setSheets(next);
    saveSheets(typeof window === "undefined" ? null : window.localStorage, next);
  }

  async function download(kind: DownloadKind) {
    setBusy(kind);
    if (kind === "organized") setOrganizedUnavailable(null);
    try {
      if (!await confirmExport(job.id)) return;
      let blob: Blob;
      let suffix: string;
      if (kind === "organized") {
        blob = await exportApi.organizedExport(job.id, pageLayout, sheetsParam);
        suffix = pageLayout === "as_printed" ? "as_printed.xlsx" : "organized.xlsx";
      } else if (kind === "zip") {
        blob = await exportApi.zipExport(job.id, false);
        suffix = "documents.zip";
      } else {
        blob = await exportApi.templateExport(job.id, kind === "audit", sheetsParam);
        suffix = kind === "audit" ? "results_audit.xlsx" : "results.xlsx";
      }
      exportApi.downloadBlob(blob, `job_${job.id}_${suffix}`);
      toast.success("Downloaded");
    } catch (e) {
      if (kind === "organized") setOrganizedUnavailable(e instanceof Error && e.message ? e.message : "Organized layout isn't available. Use Download Excel.");
      else toast.error("Export failed");
    } finally {
      setBusy(null);
    }
  }

  function downloadButton(kind: DownloadKind, label: string) {
    return <button type="button" className={`btn btn-full ${kind === "regular" ? "btn-primary" : "btn-secondary"}`}
      disabled={busy !== null} onClick={() => download(kind)}>
      <Download size={15} aria-hidden="true" /> {busy === kind ? "Preparing download…" : label}
    </button>;
  }

  return (
    <div className="job-results-layout">
      <aside className="job-results-sidebar" aria-label="Job details and downloads">
        <section className="card job-result-info">
          <h2 className="label">Template used</h2>
          <p>{templateUsedLabel(job, template, templateLoading)}</p>
        </section>
        <section className="card job-result-info">
          <h2 className="label">Status</h2>
          <p>{job.status === "completed" ? `Extraction complete · ${status}` : status}</p>
          <p className="job-result-counts">
            {job.successful} of {job.total_docs} {job.total_docs === 1 ? "document" : "documents"} extracted
            {partial && ` · ${job.failed} failed`}
            {` · ${job.total_time_sec.toFixed(1)}s`}
          </p>
          {job.pages_total != null && <p className="job-result-counts">{job.pages_processed} of {job.pages_total} pages processed</p>}
          {job.page_choice_text && <p className="job-result-counts" data-testid="page-choice">Read {job.page_choice_text}</p>}
          {(job.needs_attention ?? 0) > 0 && <p className="job-result-counts">{job.needs_attention} need attention</p>}
        </section>
        {canDownload && (
          <>
            {several && (
              <div className="card job-result-info sheets-switch" data-testid="sheets-switch">
                <label className="sheets-switch-row">
                  <input type="checkbox" role="switch" checked={sheets === "per_document"}
                    aria-checked={sheets === "per_document"} disabled={busy !== null || register}
                    onChange={e => flipSheets(e.target.checked)} />
                  <span>{SHEETS_LABEL}</span>
                </label>
                <p className="job-result-counts">{SHEETS_HELP}</p>
                {register && <p className="job-result-counts" data-testid="register-note">{REGISTER_NOTE}</p>}
              </div>
            )}
            <div className="card job-result-action">
              <label className="label" htmlFor={`page-layout-${job.id}`}>Layout</label>
              <select id={`page-layout-${job.id}`} className="input" value={pageLayout}
                disabled={busy !== null}
                onChange={e => setPageLayout(e.target.value === "as_printed" ? "as_printed" : "organized")}>
                <option value="organized">Regular</option>
                <option value="as_printed">As Printed</option>
              </select>
              {downloadButton("organized", "Download Organized")}
              {organizedUnavailable && <p className="job-result-error" role="alert">
                {organizedUnavailable}
              </p>}
            </div>
            <div className="card job-result-action">{downloadButton("regular", "Download Excel")}</div>
            <div className="card job-result-action"><NewExtractionButton onNew={onNew} /></div>
            <div className="card job-result-action">{downloadButton("audit", "Download with audit columns")}</div>
            {Math.max(job.total_docs, documentCount) > 1 && (
              <div className="card job-result-action">{downloadButton("zip", "Download ZIP")}</div>
            )}
          </>
        )}
      </aside>
      <div className="job-results-content">{children}</div>
    </div>
  );
}
