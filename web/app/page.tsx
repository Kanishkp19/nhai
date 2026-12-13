"use client";

import Link from "next/link";
import { Loading, Notice, PageHeader, Card, SEV_COLOR } from "@/components/ui";
import { RunPanel } from "@/components/RunPanel";
import { useApi } from "@/lib/api";
import { SEVERITIES, type Summary } from "@/lib/types";

function SeverityBar({ s }: { s: Summary }) {
  return (
    <div>
      <div className="flex h-2.5 overflow-hidden rounded-sm bg-line-soft" role="img" aria-label="Findings by severity">
        {SEVERITIES.map((k) => (
          <div key={k} style={{ width: `${(s.severity[k] / Math.max(s.total, 1)) * 100}%`, background: SEV_COLOR[k] }} />
        ))}
      </div>
      <dl className="mt-4 grid grid-cols-4 gap-4">
        {SEVERITIES.map((k) => (
          <Link key={k} href={`/findings?severity=${k}`} className="group block border-l-2 pl-3" style={{ borderColor: SEV_COLOR[k] }}>
            <dt className="text-[12px] font-medium text-muted group-hover:text-ink">{k}</dt>
            <dd className="tabular text-[30px] font-semibold leading-none">{s.severity[k]}</dd>
          </Link>
        ))}
      </dl>
    </div>
  );
}

function Bars({ data }: { data: Record<string, number> }) {
  const rows = Object.entries(data).sort((a, b) => b[1] - a[1]);
  const max = Math.max(...rows.map((r) => r[1]), 1);
  return (
    <ul className="space-y-2 p-4">
      {rows.map(([k, v]) => (
        <li key={k} className="grid grid-cols-[minmax(6rem,9rem)_1fr_2.5rem] items-center gap-3 text-[13px]">
          <span className="truncate text-muted" title={k}>{k}</span>
          <span className="block h-2 rounded-sm bg-line-soft">
            <span className="block h-2 rounded-sm bg-navy-soft" style={{ width: `${(v / max) * 100}%` }} />
          </span>
          <span className="tabular text-right font-medium">{v}</span>
        </li>
      ))}
    </ul>
  );
}

function RunFacts({ s }: { s: Summary }) {
  const decided = (s.status.accepted ?? 0) + (s.status.dismissed ?? 0);
  const facts: [string, string][] = [
    ["Run", s.run_id ?? "-"],
    ["Documents", String(s.documents.length)],
    ["Reviewed by officer", `${decided} of ${s.total}`],
    ["Rules awaiting approval", String((s.requirements.verified ?? 0) + (s.requirements.unverified ?? 0))],
    ["AI calls / cache hits", s.run ? `${s.run.llm_calls ?? 0} / ${s.run.cache_hits ?? 0}` : "-"],
    ["Dropped as ungrounded", String(s.stats.dropped_ungrounded ?? 0)],
  ];
  return (
    <dl className="grid grid-cols-2 gap-x-6 gap-y-3 p-4">
      {facts.map(([k, v]) => (
        <div key={k}>
          <dt className="text-[12px] text-muted">{k}</dt>
          <dd className="tabular truncate font-medium" title={v}>{v}</dd>
        </div>
      ))}
    </dl>
  );
}

export default function Overview() {
  const { data, error, loading, reload } = useApi<Summary>("/api/summary");
  return (
    <>
      <PageHeader title="Overview" lede="Cross-checks across the whole DPR package. Every observation links to its source page or cell." />
      {error && <Notice tone="error">Could not reach the API ({error}). Start it with <code className="font-mono">python -m dpr.api</code>.</Notice>}
      {loading && <Loading what="summary" />}
      <div className="grid items-start gap-6 xl:grid-cols-[1fr_20rem]">
        <div className="space-y-6">
          {data && data.run_id ? (
            <>
              <Card title="Observations by severity"><div className="p-4"><SeverityBar s={data} /></div></Card>
              <div className="grid gap-6 lg:grid-cols-2">
                <Card title="By category"><Bars data={data.categories} /></Card>
                <Card title="By check"><Bars data={data.checks} /></Card>
              </div>
              <Card title="Documents in this run">
                <table className="w-full text-[13px]">
                  <thead className="text-left text-[12px] text-muted">
                    <tr><th className="px-4 py-2 font-medium">Name</th><th className="px-4 py-2 font-medium">Category</th><th className="px-4 py-2 text-right font-medium">Pages</th></tr>
                  </thead>
                  <tbody>
                    {data.documents.map((d) => (
                      <tr key={d.doc_id} className="border-t border-line-soft">
                        <td className="px-4 py-2">{d.name}</td>
                        <td className="px-4 py-2 text-muted">{d.category}</td>
                        <td className="tabular px-4 py-2 text-right">{d.pages}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            </>
          ) : (
            !loading && !error && <Notice>No run yet. Point the pipeline at a document folder to begin.</Notice>
          )}
        </div>
        <div className="space-y-6">
          <RunPanel onDone={reload} />
          {data && data.run_id && <Card title="This run"><RunFacts s={data} /></Card>}
        </div>
      </div>
    </>
  );
}
