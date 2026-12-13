"use client";

import { useMemo, useState } from "react";
import { Button, Card, Loading, Notice, PageHeader, StatusPill } from "@/components/ui";
import { api, useApi } from "@/lib/api";
import type { RuleGroup, RuleStatus } from "@/lib/types";

const STATUSES: RuleStatus[] = ["verified", "unverified", "approved", "rejected"];

function RuleRow({ g, act }: { g: RuleGroup; act: (body: object) => Promise<void> }) {
  const [open, setOpen] = useState(false);
  const [nv, setNv] = useState("");
  const r = g.rule;
  return (
    <li className="border-t border-line-soft first:border-t-0">
      <div className="grid grid-cols-[6rem_1fr_9rem_auto] items-center gap-4 px-4 py-2.5">
        <StatusPill status={r.status} />
        <button onClick={() => setOpen(!open)} aria-expanded={open} className="text-left">
          <span className="font-medium">{r.parameter} {r.operator} {String(r.value)} {r.unit ?? ""}</span>
          {g.count > 1 && <span className="ml-2 text-[12px] text-faint">×{g.count} in source</span>}
          <span className="block truncate text-[12px] text-muted">{r.subject}</span>
        </button>
        <span className="truncate text-[12px] text-muted" title={g.document}>{g.document} · p.{r.page_no}</span>
        <span className="flex gap-1.5">
          <Button disabled={r.status === "approved"} onClick={() => act({ action: "approve", ids: g.ids })}>Approve</Button>
          <Button tone="danger" disabled={r.status === "rejected"} onClick={() => act({ action: "reject", ids: g.ids })}>Reject</Button>
        </span>
      </div>
      {open && (
        <div className="space-y-3 bg-paper px-4 py-3 text-[13px]">
          <blockquote className="border-l-2 border-line pl-3 text-ink/85">{r.clause_text}</blockquote>
          <p className="text-muted">{r.code_name ?? "Source document"}{r.clause_ref ? ` · clause ${r.clause_ref}` : ""}{r.note ? ` · ${r.note}` : ""}</p>
          <div className="grid grid-cols-2 gap-3 font-mono text-[11.5px]">
            <div><div className="mb-1 font-sans text-[11px] font-semibold uppercase tracking-wider text-muted">Pass A (clause first)</div><pre className="overflow-auto rounded border border-line bg-surface p-2">{JSON.stringify(r.pass_a, null, 1)}</pre></div>
            <div><div className="mb-1 font-sans text-[11px] font-semibold uppercase tracking-wider text-muted">Pass B (parameter first)</div><pre className="overflow-auto rounded border border-line bg-surface p-2">{r.pass_b ? JSON.stringify(r.pass_b, null, 1) : "No agreeing second-pass item"}</pre></div>
          </div>
          <div className="flex items-center gap-2">
            <input value={nv} onChange={(e) => setNv(e.target.value)} placeholder="Correct value" aria-label="Correct value" className="w-40 rounded border border-line bg-surface px-2 py-1" />
            <Button disabled={!nv} onClick={() => act({ action: "edit", req_id: r.req_id, value: nv, unit: r.unit }).then(() => setNv(""))}>Save value and approve</Button>
          </div>
        </div>
      )}
    </li>
  );
}

export default function RulesPage() {
  const [status, setStatus] = useState<Set<RuleStatus>>(new Set(["verified", "unverified"]));
  const [doc, setDoc] = useState("");
  const query = `/api/rules?${[...status].map((s) => `status=${s}`).join("&")}`;
  const { data, error, loading, reload } = useApi<{ before_dedupe: number; groups: RuleGroup[] }>(query);
  const [err, setErr] = useState<string | null>(null);

  const act = async (body: object) => {
    try {
      setErr(null);
      await api.send("POST", "/api/rules", body);
      await reload();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };
  const docs = useMemo(() => [...new Set((data?.groups ?? []).map((g) => g.document))].sort(), [data]);
  const shown = (data?.groups ?? []).filter((g) => !doc || g.document === doc);
  const verified = shown.filter((g) => g.rule.status === "verified");

  return (
    <>
      <PageHeader title="Learned rules" lede="Requirements read from the project's own schedules by two independent passes. Findings that rely on a rule stay at Advisory until you approve it." />
      {error && <Notice tone="error">{error}</Notice>}
      {err && <Notice tone="error">{err}</Notice>}
      {loading && <Loading what="rules" />}
      {data && (
        <>
          <div className="mb-4 flex flex-wrap items-center gap-3">
            {STATUSES.map((s) => {
              const on = status.has(s);
              return (
                <button key={s} aria-pressed={on} onClick={() => { const n = new Set(status); if (on) n.delete(s); else n.add(s); setStatus(n); }}
                  className={`rounded-full border px-2.5 py-0.5 text-[12px] font-medium capitalize ${on ? "border-navy bg-navy text-white" : "border-line bg-surface text-muted"}`}>
                  {s}
                </button>
              );
            })}
            <select value={doc} onChange={(e) => setDoc(e.target.value)} aria-label="Document" className="rounded border border-line bg-surface px-2 py-1 text-[13px]">
              <option value="">All documents</option>
              {docs.map((d) => <option key={d}>{d}</option>)}
            </select>
            <span className="tabular text-[13px] text-muted">{shown.length} distinct rules from {data.before_dedupe} extracted</span>
            {verified.length > 0 && (
              <Button tone="primary" className="ml-auto" onClick={() => act({ action: "approve", ids: verified.flatMap((g) => g.ids) })}>
                Approve all {verified.length} verified
              </Button>
            )}
          </div>
          <Card>
            {shown.length === 0 ? <p className="p-8 text-center text-muted">No rules in this view. Rules appear after a run with AI stages on.</p>
              : <ul>{shown.map((g) => <RuleRow key={g.ids[0]} g={g} act={act} />)}</ul>}
          </Card>
        </>
      )}
    </>
  );
}
