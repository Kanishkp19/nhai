"use client";

import { Card, Loading, Notice, PageHeader } from "@/components/ui";
import { useApi } from "@/lib/api";
import type { Summary } from "@/lib/types";

const FORMATS = [
  { ext: "xlsx", name: "Excel workbook", use: "One row per observation with evidence columns, for sorting and filtering." },
  { ext: "html", name: "HTML report", use: "A single self-contained page that opens in any browser and prints cleanly." },
  { ext: "pdf", name: "PDF report", use: "A fixed-layout copy for circulation to the appraisal committee." },
];

export default function ExportPage() {
  const { data, loading } = useApi<Summary>("/api/summary");
  return (
    <>
      <PageHeader title="Export" lede="Reports are generated from the latest run, including your accept and dismiss decisions and notes." />
      {loading && <Loading what="run" />}
      {data && !data.run_id && <Notice>Run the pipeline first.</Notice>}
      {data?.run_id && (
        <>
          <p className="mb-4 text-muted">Run <span className="font-mono">{data.run_id}</span> · {data.total} observations</p>
          <div className="grid max-w-4xl gap-5 md:grid-cols-3">
            {FORMATS.map((f) => (
              <Card key={f.ext}>
                <div className="p-5">
                  <div className="font-mono text-[12px] uppercase tracking-widest text-saffron">.{f.ext}</div>
                  <h2 className="mt-1 font-semibold">{f.name}</h2>
                  <p className="mt-1 min-h-16 text-[13px] text-muted">{f.use}</p>
                  <a href={`/api/export/${f.ext}`} className="mt-3 inline-block rounded bg-brand px-3 py-1.5 text-[13px] font-medium text-white hover:bg-[#0b4a73]">
                    Download
                  </a>
                </div>
              </Card>
            ))}
          </div>
          <p className="mt-6 max-w-3xl text-[12px] text-muted">
            Reports built from the confidential NHAI sample contain that material. Share them with NHAI only.
          </p>
        </>
      )}
    </>
  );
}
