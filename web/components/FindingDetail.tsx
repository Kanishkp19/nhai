"use client";

import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/api";
import type { Evidence, Finding, FindingStatus } from "@/lib/types";
import { Button, SeverityTag, StatusPill } from "./ui";

function where(e: Evidence): string {
  const cell = e.sheet ? ` · ${e.sheet.trim()}${e.cell_ref ? `!${e.cell_ref}` : ""}` : "";
  return `${e.doc_name} · p.${e.page_no}${cell}`;
}

function EvidenceCard({ e }: { e: Evidence }) {
  const q = new URLSearchParams({ doc: e.doc_id, page: String(e.page_no), quote: e.quote });
  return (
    <li className="rounded border border-line bg-paper">
      <div className="flex items-start justify-between gap-3 border-b border-line-soft px-3 py-2">
        <span className="text-[12px] font-medium">{where(e)}</span>
        <span className={`shrink-0 text-[11px] font-medium ${e.quote_verified ? "text-ok" : "text-major"}`}>
          {e.quote_verified ? "Quote re-verified" : "Not re-verified"}
        </span>
      </div>
      <blockquote className="whitespace-pre-wrap px-3 py-2 font-mono text-[12.5px] leading-relaxed">{e.quote}</blockquote>
      <div className="border-t border-line-soft px-3 py-1.5">
        <Link href={`/evidence?${q}`} className="text-[12px] font-medium text-brand hover:underline">
          Open source page →
        </Link>
      </div>
    </li>
  );
}

function Comparison({ f }: { f: Finding }) {
  if (!f.expected && !f.observed) return null;
  const cells: [string, string | null][] = [["Expected", f.expected], ["Observed", f.observed], ["Difference", f.delta]];
  return (
    <dl className="grid grid-cols-3 divide-x divide-line rounded border border-line bg-surface">
      {cells.map(([k, v]) => (
        <div key={k} className="px-3 py-2">
          <dt className="text-[11px] font-semibold uppercase tracking-wider text-muted">{k}</dt>
          <dd className="tabular mt-0.5 break-words font-medium">{v ?? "-"}</dd>
        </div>
      ))}
    </dl>
  );
}

export function FindingDetail({ f, onChanged }: { f: Finding; onChanged: (id: string, s: FindingStatus, note: string) => void }) {
  const [note, setNote] = useState(f.officer_note ?? "");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const decide = async (status: FindingStatus) => {
    setBusy(true);
    setErr(null);
    try {
      await api.send("PATCH", `/api/findings/${f.finding_id}`, { status, note });
      onChanged(f.finding_id, status, note);
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const r = f.requirement;
  return (
    <article className="space-y-5">
      <header>
        <div className="flex items-center gap-3 text-[12px]">
          <SeverityTag severity={f.severity} />
          <span className="font-mono text-muted">{f.check_id}</span>
          <span className="text-muted">{f.category}</span>
          <StatusPill status={f.status} />
        </div>
        <h2 className="mt-2 text-[19px] font-semibold leading-snug">{f.title}</h2>
        <p className="mt-2 text-ink/85">{f.description}</p>
      </header>
      <Comparison f={f} />
      <section>
        <h3 className="mb-1 text-[12px] font-semibold uppercase tracking-wider text-muted">Suggested action</h3>
        <p>{f.suggested_action}</p>
      </section>
      <section>
        <h3 className="mb-2 text-[12px] font-semibold uppercase tracking-wider text-muted">Evidence ({f.evidence.length})</h3>
        <ul className="space-y-2">{f.evidence.map((e, i) => <EvidenceCard key={i} e={e} />)}</ul>
      </section>
      {r && (
        <section>
          <h3 className="mb-1 text-[12px] font-semibold uppercase tracking-wider text-muted">Requirement relied on</h3>
          <p className="rounded border border-line bg-paper px-3 py-2 text-[13px]">
            <span className="font-medium">{r.parameter} {r.operator} {String(r.value)} {r.unit ?? ""}</span>
            <span className="text-muted"> · {r.code_name ?? "source document"} p.{r.page_no}{r.clause_ref ? ` cl. ${r.clause_ref}` : ""} · </span>
            <StatusPill status={r.status} />
            <span className="mt-1 block text-muted">{r.clause_text}</span>
          </p>
        </section>
      )}
      <section className="border-t border-line pt-4">
        <label className="block">
          <span className="mb-1 block text-[12px] font-semibold uppercase tracking-wider text-muted">Officer note</span>
          <textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            rows={2}
            className="w-full rounded border border-line bg-surface px-3 py-2 text-[13px]"
            placeholder="Optional. Recorded with your decision."
          />
        </label>
        <div className="mt-3 flex items-center gap-2">
          <Button tone="primary" disabled={busy || f.status === "accepted"} onClick={() => decide("accepted")}>Accept observation</Button>
          <Button disabled={busy || f.status === "dismissed"} onClick={() => decide("dismissed")}>Dismiss</Button>
          {f.status !== "open" && <Button disabled={busy} onClick={() => decide("open")}>Reopen</Button>}
          {err && <span className="text-[13px] text-critical">{err}</span>}
          <span className="ml-auto text-[11px] text-faint">{f.wording_source === "llm" ? "Wording: AI, from verified facts" : "Wording: template"}</span>
        </div>
      </section>
    </article>
  );
}
