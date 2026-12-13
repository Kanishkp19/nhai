"use client";

import { Suspense, useMemo } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Button, Card, Loading, Notice, PageHeader } from "@/components/ui";
import { useApi } from "@/lib/api";
import type { EvidencePage, Summary } from "@/lib/types";

/** Split page text around the first whitespace-tolerant match of the quote. */
function highlight(text: string, quote: string): [string, string, string] | null {
  const words = quote.split(/\s+/).filter(Boolean).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (!words.length) return null;
  const m = new RegExp(words.join("\\s+")).exec(text);
  return m ? [text.slice(0, m.index), m[0], text.slice(m.index + m[0].length)] : null;
}

function EvidenceView() {
  const router = useRouter();
  const sp = useSearchParams();
  const doc = sp.get("doc");
  const page = Number(sp.get("page") ?? 1);
  const quote = sp.get("quote") ?? "";
  const docs = useApi<Summary>("/api/summary");
  const path = doc ? `/api/evidence?doc_id=${encodeURIComponent(doc)}&page_no=${page}` : null;
  const { data, error, loading } = useApi<EvidencePage>(path);
  const parts = useMemo(() => (data ? highlight(data.text, quote) : null), [data, quote]);

  const go = (d: string, p: number) => {
    const q = new URLSearchParams({ doc: d, page: String(p) });
    if (quote && d === doc) q.set("quote", quote);
    router.replace(`/evidence?${q}`);
  };
  const snippet = doc && data?.doc_type === "pdf"
    ? `/api/snippet?doc_id=${encodeURIComponent(doc)}&page_no=${page}&quote=${encodeURIComponent(quote.slice(0, 120))}`
    : null;

  return (
    <>
      <PageHeader title="Evidence viewer" lede="The stored text of the cited page, with the quoted passage highlighted, beside the rendered source." />
      <div className="mb-4 flex items-center gap-3">
        <select
          value={doc ?? ""}
          onChange={(e) => e.target.value && go(e.target.value, 1)}
          aria-label="Document"
          className="max-w-md rounded border border-line bg-surface px-2 py-1.5 text-[13px]"
        >
          <option value="">Choose a document…</option>
          {docs.data?.documents.map((d) => <option key={d.doc_id} value={d.doc_id}>{d.name}</option>)}
        </select>
        {data && (
          <>
            <Button disabled={page <= 1} onClick={() => go(data.doc_id, page - 1)}>← Previous</Button>
            <span className="tabular text-[13px] text-muted">Page {page} of {data.n_pages}</span>
            <Button disabled={page >= data.n_pages} onClick={() => go(data.doc_id, page + 1)}>Next →</Button>
          </>
        )}
      </div>
      {!doc && <Notice>Open a finding and choose “Open source page”, or pick a document above.</Notice>}
      {loading && doc && <Loading what="page" />}
      {error && <Notice tone="error">{error}</Notice>}
      {data && (
        <div className="grid items-start gap-5 xl:grid-cols-2">
          <Card title={`Extracted text${data.sheet ? ` · ${data.sheet.trim()}` : ""}`}>
            <pre className="max-h-[calc(100vh-17rem)] overflow-auto whitespace-pre-wrap p-4 font-mono text-[12.5px] leading-relaxed">
              {parts ? <>{parts[0]}<mark>{parts[1]}</mark>{parts[2]}</> : data.text}
            </pre>
            {quote && !parts && <p className="border-t border-line-soft px-4 py-2 text-[12px] text-muted">The quote is not a contiguous match on this page (table cells can reorder).</p>}
          </Card>
          <Card title="Rendered source">
            {snippet ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={snippet} alt={`Rendered region of ${data.doc_name}, page ${page}`} className="w-full" />
            ) : (
              <p className="p-4 text-muted">Rendered view is available for PDF pages. This document is a spreadsheet, slide deck or map file.</p>
            )}
          </Card>
        </div>
      )}
    </>
  );
}

export default function EvidencePageRoute() {
  return <Suspense fallback={<Loading what="evidence" />}><EvidenceView /></Suspense>;
}
