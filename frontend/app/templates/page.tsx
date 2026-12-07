"use client";

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import AppLayout from "@/components/layout/AppLayout";
import { templatesApi, type ColumnTemplate } from "@/lib/api";
import { useRouter } from "next/navigation";
import toast from "react-hot-toast";
import { useAuthStore } from "@/lib/auth-store";
import { can } from "@/lib/permissions";
import NewTemplate from "@/components/templates/NewTemplate";
import { usedText } from "@/lib/templateGrid";

const DOC_TYPE_COLORS: Record<string, string> = {
  invoice:        "#6366f1",
  receipt:        "#10b981",
  purchase_order: "#f59e0b",
  bank_statement: "#3b82f6",
  contract:       "#8b5cf6",
  other:          "#6b7280",
};

const checks = (t: ColumnTemplate) => [...(t.shape?.coverage?.blocking ?? []), ...(t.shape?.coverage?.skipped ?? []), ...(t.shape?.coverage?.warnings ?? []), ...(t.shape?.template_warnings ?? [])];

export default function TemplatesPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const user = useAuthStore(s => s.user);
  const mayEdit = can(user, "template.create");

  const { data: templates = [], isLoading } = useQuery<ColumnTemplate[]>({
    queryKey: ["templates"],
    staleTime: 0,
    refetchOnMount: true,
    refetchOnWindowFocus: true,
    queryFn: () => templatesApi.list(),
  });

  // A7: duplicate a template — the copy is a new template the user owns,
  // named so it can never be mistaken for the original.
  const duplicateMutation = useMutation({
    mutationFn: async (t: ColumnTemplate) => {
      const names = new Set(templates.map(x => x.name.toLowerCase()));
      let name = `Copy of ${t.name}`;
      for (let i = 2; names.has(name.toLowerCase()); i++) name = `Copy of ${t.name} (${i})`;
      return templatesApi.create({ name, document_type: t.document_type, columns: t.columns,
                                   description: t.description ?? undefined });
    },
    onSuccess: (t) => { qc.invalidateQueries({ queryKey: ["templates"] }); toast.success(`Created "${t.name}"`); },
    onError: () => toast.error("Could not duplicate the template"),
  });

  const renameMutation = useMutation({
    mutationFn: ({ t, name }: { t: ColumnTemplate; name: string }) => templatesApi.update(t.id, { name }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["templates"] }); toast.success("Renamed"); },
    onError: () => toast.error("Could not rename the template"),
  });
  const rename = (t: ColumnTemplate) => {
    const name = window.prompt("New name", t.name)?.trim();
    if (!name || name === t.name) return;
    if (name.length > 120) { toast.error("Keep the name under 120 characters."); return; }
    if (templates.some(x => x.id !== t.id && x.name.toLowerCase() === name.toLowerCase())) {
      toast.error("Another template already has this name."); return;
    }
    renameMutation.mutate({ t, name });
  };

  const deleteMutation = useMutation({
    mutationFn: (id: number) => templatesApi.delete(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["templates"] }); toast.success("Deleted"); },
    onError: () => toast.error("Delete failed"),
  });

  const filtered = search.trim()
    ? templates.filter(t =>
        t.name.toLowerCase().includes(search.toLowerCase()) ||
        t.document_type.toLowerCase().includes(search.toLowerCase())
      )
    : templates;

  const grouped = filtered.reduce<Record<string, ColumnTemplate[]>>((acc, t) => {
    if (!acc[t.document_type]) acc[t.document_type] = [];
    acc[t.document_type].push(t);
    return acc;
  }, {});

  return (
    <AppLayout>
      <style>{`
        .tpl-page-header { display: flex; align-items: flex-start; justify-content: space-between; margin-bottom: 24px; }
        .tpl-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 10px; margin-bottom: 28px; }
        .tpl-card {
          background: var(--surface); border: 1px solid var(--border);
          border-radius: 10px; padding: 14px; cursor: pointer;
          transition: border-color 0.12s, box-shadow 0.12s; position: relative;
        }
        .tpl-card:hover { border-color: var(--border2); box-shadow: 0 2px 8px rgba(0,0,0,0.04); }
        .tpl-card-top { display: flex; align-items: flex-start; gap: 10px; margin-bottom: 10px; }
        .tpl-card-icon { width: 32px; height: 32px; border-radius: 7px; display: grid; place-items: center; flex-shrink: 0; }
        .tpl-card-name { font-size: 13.5px; font-weight: 600; color: var(--text1); margin-bottom: 2px; }
        .tpl-card-meta { font-size: 11px; color: var(--text3); }
        .tpl-card-cols { display: flex; flex-wrap: wrap; gap: 4px; }
        .tpl-col-pill { padding: 2px 6px; background: var(--bg); border: 1px solid var(--border); border-radius: 4px; font-size: 10px; color: var(--text3); }
        .tpl-card-actions { display: flex; gap: 4px; margin-top: 10px; padding-top: 8px; border-top: 1px solid var(--border); }
        .tpl-group-label { display: flex; align-items: center; gap: 7px; font-size: 11px; font-weight: 600; letter-spacing: 0.07em; text-transform: uppercase; color: var(--text3); margin-bottom: 10px; }
        .tpl-empty { padding: 52px 32px; text-align: center; }
      `}</style>

      <div className="tpl-page-header">
        <div>
          <h1 className="page-title">Templates</h1>
          <p className="page-sub">How your Excel files should look</p>
        </div>
      </div>
      {mayEdit && <NewTemplate />}

      {templates.length > 0 && (
        <div style={{ position: "relative", marginBottom: 22, maxWidth: 360 }}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--text3)" strokeWidth="2"
            style={{ position: "absolute", left: 10, top: "50%", transform: "translateY(-50%)", pointerEvents: "none" }}>
            <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
          </svg>
          <input
            type="text"
            placeholder="Search templates by name or type…"
            value={search}
            onChange={e => setSearch(e.target.value)}
            style={{
              width: "100%", boxSizing: "border-box",
              padding: "8px 32px 8px 32px",
              border: "1px solid var(--border)", borderRadius: 8,
              background: "var(--surface)", color: "var(--text1)",
              fontSize: 13, outline: "none",
            }}
          />
          {search && (
            <button
              onClick={() => setSearch("")}
              style={{ position: "absolute", right: 10, top: "50%", transform: "translateY(-50%)", background: "none", border: "none", cursor: "pointer", color: "var(--text3)", padding: 2 }}
            >
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          )}
        </div>
      )}

      {isLoading ? (
        <p style={{ color: "var(--text3)", fontSize: 13 }}>Loading…</p>
      ) : templates.length === 0 ? (
        <div className="card tpl-empty">
          <div style={{ width: 44, height: 44, borderRadius: 11, background: "var(--surface2)", display: "flex", alignItems: "center", justifyContent: "center", margin: "0 auto 14px" }}>
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--text3)" strokeWidth="1.5"><rect x="3" y="3" width="18" height="18" rx="2"/><line x1="3" y1="9" x2="21" y2="9"/><line x1="9" y1="21" x2="9" y2="9"/></svg>
          </div>
          <p style={{ fontWeight: 600, color: "var(--text1)", marginBottom: 6 }}>No templates yet</p>
          <p style={{ fontSize: 12, color: "var(--text3)", marginBottom: 16 }}>A template is your Excel layout. DocAgent fills it in from each document.</p>
        </div>
      ) : filtered.length === 0 ? (
        <div style={{ padding: "40px 0", textAlign: "center" }}>
          <p style={{ fontSize: 13, color: "var(--text3)" }}>No templates match <strong>"{search}"</strong></p>
          <button className="btn btn-ghost btn-sm" style={{ marginTop: 10 }} onClick={() => setSearch("")}>Clear search</button>
        </div>
      ) : (
        Object.entries(grouped).map(([docType, items]) => {
          const color = DOC_TYPE_COLORS[docType] ?? "#6b7280";
          return (
            <div key={docType} style={{ marginBottom: 28 }}>
              <div className="tpl-group-label">
                <span style={{ width: 7, height: 7, borderRadius: "50%", background: color, display: "inline-block" }} />
                {docType.replace(/_/g, " ")}
                <span style={{ color: "var(--text4)", fontWeight: 400, textTransform: "none", letterSpacing: 0 }}>({items.length})</span>
              </div>
              <div className="tpl-grid">
                {items.map(t => (
                  <div
                    key={t.id}
                    className="tpl-card"
                    role="link" tabIndex={0}
                    aria-label={`Open template ${t.name}`}
                    onClick={() => router.push(`/templates/edit?id=${t.id}`)}
                    onKeyDown={e => { if (e.key === "Enter" && e.target === e.currentTarget) router.push(`/templates/edit?id=${t.id}`); }}
                  >
                    <div className="tpl-card-top">
                      <div className="tpl-card-icon" style={{ background: `${color}15` }}>
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="2"><rect x="3" y="3" width="18" height="18" rx="2"/><line x1="3" y1="9" x2="21" y2="9"/><line x1="9" y1="21" x2="9" y2="9"/></svg>
                      </div>
                      <div>
                        <div className="tpl-card-name">{t.name}</div>
                        <div className="tpl-card-meta">{t.columns.length} column{t.columns.length !== 1 ? "s" : ""}{t.is_shared ? " · shared" : ""}</div>
                        <div className="tpl-card-meta">{usedText(t.used_count, t.last_used_at)}</div>
                      </div>
                    </div>
                    <div className="tpl-card-cols">
                      {t.columns.slice(0, 5).map(c => <span key={c.name} className="tpl-col-pill">{c.name}</span>)}
                      {t.columns.length > 5 && <span className="tpl-col-pill">+{t.columns.length - 5}</span>}
                    </div>
                    {checks(t).length > 0 && (
                      <div className="tpl-card-meta" style={{ color: "#92400e", marginTop: 8 }} title={checks(t).join("\n")}>
                        ⚠ {checks(t).length} thing{checks(t).length === 1 ? "" : "s"} to check
                      </div>
                    )}
                    {mayEdit && <div className="tpl-card-actions">
                      <button
                        className="btn btn-ghost btn-sm"
                        aria-label={`Rename template ${t.name}`}
                        onClick={e => { e.stopPropagation(); rename(t); }}
                      >Rename</button>
                      <button
                        className="btn btn-ghost btn-sm"
                        aria-label={`Duplicate template ${t.name}`}
                        title="Duplicate"
                        onClick={e => { e.stopPropagation(); duplicateMutation.mutate(t); }}
                      >Duplicate</button>
                      <button
                        className="btn btn-ghost btn-sm btn-icon"
                        aria-label={`Delete template ${t.name}`}
                        title="Delete"
                        onClick={e => { e.stopPropagation(); if (confirm(`Delete the template "${t.name}"? This cannot be undone.`)) deleteMutation.mutate(t.id); }}
                      >
                        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/></svg>
                      </button>
                    </div>}
                  </div>
                ))}
              </div>
            </div>
          );
        })
      )}
    </AppLayout>
  );
}
