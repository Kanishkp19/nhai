"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { FindingDetail } from "@/components/FindingDetail";
import { Loading, Notice, PageHeader, SeverityTag, StatusPill, SEV_COLOR } from "@/components/ui";
import { useApi } from "@/lib/api";
import { SEVERITIES, type Finding, type FindingStatus, type Severity } from "@/lib/types";

const STATUSES: FindingStatus[] = ["open", "accepted", "dismissed"];

function Chip({ on, onClick, children, color }: { on: boolean; onClick: () => void; children: React.ReactNode; color?: string }) {
  return (
    <button
      onClick={onClick}
      aria-pressed={on}
      className={`rounded-full border px-2.5 py-0.5 text-[12px] font-medium transition-colors ${
        on ? "border-navy bg-navy text-white" : "border-line bg-surface text-muted hover:text-ink"
      }`}
      style={on && color ? { background: color, borderColor: color } : undefined}
    >
      {children}
    </button>
  );
}

function toggle<T>(set: Set<T>, v: T): Set<T> {
  const n = new Set(set);
  if (n.has(v)) n.delete(v);
  else n.add(v);
  return n;
}

function FindingsView() {
  const params = useSearchParams();
  const { data, error, loading, setData } = useApi<Finding[]>("/api/findings");
  const initial = params.get("severity") as Severity | null;
  const [sev, setSev] = useState<Set<Severity>>(new Set(initial ? [initial] : SEVERITIES));
  const [stat, setStat] = useState<Set<FindingStatus>>(new Set(STATUSES));
  const [cat, setCat] = useState("");
  const [q, setQ] = useState("");
  const [sel, setSel] = useState<string | null>(null);

  const cats = useMemo(() => [...new Set((data ?? []).map((f) => f.category))].sort(), [data]);
  const view = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return [...(data ?? [])].sort((a, b) => SEVERITIES.indexOf(a.severity) - SEVERITIES.indexOf(b.severity)).filter(
      (f) =>
        sev.has(f.severity) && stat.has(f.status) && (!cat || f.category === cat) &&
        (!needle || `${f.title} ${f.check_id} ${f.description}`.toLowerCase().includes(needle)),
    );
  }, [data, sev, stat, cat, q]);
  const current = view.find((f) => f.finding_id === sel) ?? view[0] ?? null;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (["INPUT", "TEXTAREA", "SELECT"].includes(t.tagName) || !current) return;
      const i = view.indexOf(current);
      if (e.key === "j" && view[i + 1]) setSel(view[i + 1].finding_id);
      if (e.key === "k" && view[i - 1]) setSel(view[i - 1].finding_id);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [view, current]);

  const onChanged = (id: string, status: FindingStatus, note: string) =>
    setData((d) => d && d.map((f) => (f.finding_id === id ? { ...f, status, officer_note: note } : f)));

  return (
    <>
      <PageHeader title="Findings" lede="Select an observation to see its evidence. Use j and k to move through the list." />
      {error && <Notice tone="error">{error}</Notice>}
      {loading && <Loading what="findings" />}
      {data && (
        <>
          <div className="mb-4 flex flex-wrap items-center gap-x-5 gap-y-2">
            <div className="flex items-center gap-1.5" role="group" aria-label="Severity">
              {SEVERITIES.map((s) => <Chip key={s} on={sev.has(s)} color={SEV_COLOR[s]} onClick={() => setSev(toggle(sev, s))}>{s}</Chip>)}
            </div>
            <div className="flex items-center gap-1.5" role="group" aria-label="Status">
              {STATUSES.map((s) => <Chip key={s} on={stat.has(s)} onClick={() => setStat(toggle(stat, s))}><span className="capitalize">{s}</span></Chip>)}
            </div>
            <select value={cat} onChange={(e) => setCat(e.target.value)} aria-label="Category" className="rounded border border-line bg-surface px-2 py-1 text-[13px]">
              <option value="">All categories</option>
              {cats.map((c) => <option key={c}>{c}</option>)}
            </select>
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search title or check id" aria-label="Search" className="w-64 rounded border border-line bg-surface px-3 py-1 text-[13px]" />
            <span className="tabular ml-auto text-[13px] text-muted">{view.length} of {data.length}</span>
          </div>
          <div className="grid items-start gap-5 xl:grid-cols-[26rem_1fr]">
            <ul className="max-h-80 xl:max-h-[calc(100vh-14rem)] divide-y divide-line-soft overflow-y-auto rounded-md border border-line bg-surface">
              {view.map((f) => {
                const on = f.finding_id === current?.finding_id;
                return (
                  <li key={f.finding_id}>
                    <button
                      onClick={() => setSel(f.finding_id)}
                      aria-current={on}
                      className={`block w-full border-l-[3px] px-4 py-3 text-left transition-colors ${on ? "bg-paper" : "hover:bg-paper/60"}`}
                      style={{ borderLeftColor: on ? SEV_COLOR[f.severity] : "transparent" }}
                    >
                      <span className="flex items-center justify-between text-[12px]">
                        <SeverityTag severity={f.severity} />
                        <span className="font-mono text-faint">{f.check_id}</span>
                      </span>
                      <span className="mt-1 line-clamp-2 block font-medium leading-snug">{f.title}</span>
                      {f.status !== "open" && <span className="mt-1 block"><StatusPill status={f.status} /></span>}
                    </button>
                  </li>
                );
              })}
              {view.length === 0 && <li className="p-6 text-center text-muted">No findings match these filters.</li>}
            </ul>
            <div className="rounded-md border border-line bg-surface p-6">
              {current ? <FindingDetail key={current.finding_id} f={current} onChanged={onChanged} /> : <p className="text-muted">Nothing selected.</p>}
            </div>
          </div>
        </>
      )}
    </>
  );
}

export default function FindingsPage() {
  return <Suspense fallback={<Loading what="findings" />}><FindingsView /></Suspense>;
}
