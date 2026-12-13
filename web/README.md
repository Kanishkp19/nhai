# DPR Review Assistant: web UI

Next.js 16 front end for the review tool. It reads and writes the same SQLite store as the pipeline, through the local API in `dpr/api.py`.

```bash
.venv/bin/python -m dpr.api          # from the project root: API on 127.0.0.1:8787
cd web && npm install && npm run dev # UI on http://localhost:3000
```

Set `DPR_API_URL` if the API runs elsewhere. Pages: Overview (run + KPIs), Findings (filter, evidence, accept/dismiss with note),
Evidence (stored page text with the quote highlighted, rendered PDF region), Learned rules (approve, reject, edit), Export (XLSX, HTML, PDF).
