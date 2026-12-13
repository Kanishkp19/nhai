"""Local JSON API for the Next.js review UI: ``python -m dpr.api`` (stdlib only, port 8787).

Reads and writes the same SQLite store the pipeline fills. All officer decisions go through ``Store`` / ``rule_store``.
"""
from __future__ import annotations

import argparse
import json
import threading
from collections import Counter
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from config.settings import DEFAULT_DB, OUT_DIR
from dpr.db.store import Store
from dpr.export.excel import export_findings_xlsx
from dpr.export.report import export_html, export_pdf
from dpr.ingest.pdf_reader import render_snippet
from dpr.log import get_logger
from dpr.models import DocType
from dpr.pipeline import run
from dpr.rules.rule_store import approve, dedupe, edit_value, reject

log = get_logger("api")
DEFAULT_PORT = 8787
SEVERITIES = ("Critical", "Major", "Minor", "Advisory")
MIME = {"xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "html": "text/html; charset=utf-8", "pdf": "application/pdf"}
RUN_STATE: dict = {"state": "idle", "message": "", "summary": None}
RUN_LOCK = threading.Lock()


class ApiError(Exception):
    """A request problem that maps to an HTTP status."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def _store() -> Store:
    return Store(DEFAULT_DB)


def summary(store: Store) -> dict:
    """KPI payload for the dashboard."""
    rid = store.latest_run_id()
    fs = store.findings(rid) if rid else []
    docs = store.documents()
    run_row = next((dict(r) for r in store.runs() if r["run_id"] == rid), None)
    notes = json.loads(run_row["notes"]) if run_row and run_row.get("notes") else {}
    return {
        "run_id": rid, "run": run_row, "total": len(fs),
        "severity": {s: sum(f.severity.value == s for f in fs) for s in SEVERITIES},
        "status": dict(Counter(f.status for f in fs)),
        "categories": dict(Counter(f.category.value for f in fs)),
        "checks": dict(Counter(f.check_id for f in fs)),
        "documents": [{"doc_id": d.doc_id, "name": d.name, "category": d.category, "type": d.doc_type.value,
                       "pages": d.n_pages} for d in docs],
        "stats": notes, "requirements": dict(Counter(r.status.value for r in store.requirements())),
    }


def rules(store: Store, params: dict) -> dict:
    """De-duplicated rule groups, filtered by status and document."""
    status = set(params.get("status", ["verified", "unverified", "approved", "rejected"]))
    names = {d.doc_id: d.name for d in store.documents()}
    reqs = [r for r in store.requirements() if r.status.value in status]
    groups = dedupe(reqs)
    return {"before_dedupe": len(reqs), "groups": [
        {"ids": ids, "count": len(ids), "document": names.get(r.source_doc_id, r.source_doc_id),
         "rule": r.model_dump(mode="json")} for r, ids in groups]}


def finding_decision(store: Store, finding_id: str, body: dict) -> dict:
    """Accept, dismiss or reopen a finding with an officer note."""
    status = body.get("status")
    if status not in ("open", "accepted", "dismissed"):
        raise ApiError(400, "status must be open, accepted or dismissed")
    store.set_finding_status(finding_id, status, body.get("note"))
    return {"ok": True}


def rule_decision(store: Store, body: dict) -> dict:
    """Approve, reject (many ids) or edit one rule."""
    action = body.get("action")
    if action == "edit":
        edit_value(store, body["req_id"], body["value"], body.get("unit"), "officer")
        return {"ok": True}
    fn = {"approve": approve, "reject": reject}.get(action)
    if fn is None:
        raise ApiError(400, "action must be approve, reject or edit")
    for rid in body.get("ids", []):
        fn(store, rid, "officer")
    return {"ok": True, "changed": len(body.get("ids", []))}


def evidence_page(store: Store, params: dict) -> dict:
    """Stored page text for the evidence viewer."""
    doc_id, page_no = params["doc_id"][0], int(params["page_no"][0])
    doc, page = store.document(doc_id), store.get_page(doc_id, page_no)
    if doc is None or page is None:
        raise ApiError(404, "page not found")
    return {"doc_id": doc_id, "doc_name": doc.name, "page_no": page_no, "sheet": page.sheet, "text": page.text,
            "doc_type": doc.doc_type.value, "n_pages": doc.n_pages}


def snippet_path(store: Store, params: dict) -> Path:
    """Render and return the PNG for a PDF evidence quote."""
    doc = store.document(params["doc_id"][0])
    if doc is None or doc.doc_type is not DocType.PDF:
        raise ApiError(404, "no snippet for this document")
    png = render_snippet(doc, int(params["page_no"][0]), (params.get("quote") or [""])[0] or None)
    if png is None:
        raise ApiError(404, "page could not be rendered")
    return png


def export_path(store: Store, fmt: str) -> Path:
    """Build and return an export file for the latest run."""
    rid = store.latest_run_id()
    if not rid or fmt not in MIME:
        raise ApiError(404, "no run or unknown format")
    target = OUT_DIR / f"{rid}.{fmt}"
    try:
        if fmt == "xlsx":
            return export_findings_xlsx(store, rid, target)
        return export_html(store, rid, target) if fmt == "html" else export_pdf(store, rid, target)
    except (RuntimeError, ValueError, OSError) as e:
        raise ApiError(501, f"{fmt} export unavailable: {e}") from e


def _run_job(data: str, use_llm: bool) -> None:
    try:
        s = run(Path(data), DEFAULT_DB, use_llm=use_llm)
        RUN_STATE.update(state="done", message=f"{s.findings} findings in {s.seconds}s", summary=asdict(s))
    except Exception as e:  # noqa: BLE001 - surface any pipeline failure to the UI instead of dying silently
        log.error("pipeline failed: %s", e, exc_info=True)
        RUN_STATE.update(state="error", message=str(e))


def start_run(body: dict) -> dict:
    """Start the pipeline in a background thread (one at a time)."""
    data = body.get("data", "data")
    if not Path(data).is_dir():
        raise ApiError(400, f"data folder not found: {data}")
    with RUN_LOCK:
        if RUN_STATE["state"] == "running":
            raise ApiError(409, "a run is already in progress")
        RUN_STATE.update(state="running", message=f"processing {data}", summary=None)
    threading.Thread(target=_run_job, args=(data, bool(body.get("use_llm"))), daemon=True).start()
    return RUN_STATE


class Handler(BaseHTTPRequestHandler):
    """Routes /api/* requests."""

    def _send(self, code: int, payload: bytes, ctype: str, extra: dict | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(payload)

    def _json(self, obj: object, code: int = 200) -> None:
        self._send(code, json.dumps(obj, default=str).encode(), "application/json")

    def _file(self, path: Path, ctype: str, download: bool = False) -> None:
        extra = {"Content-Disposition": f'attachment; filename="{path.name}"'} if download else None
        self._send(200, path.read_bytes(), ctype, extra)

    def _dispatch(self, method: str) -> None:
        url = urlparse(self.path)
        params, parts = parse_qs(url.query), url.path.strip("/").split("/")
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        store = _store()
        key = (method, *parts[1:3])
        if key == ("GET", "summary"):
            return self._json(summary(store))
        if key == ("GET", "findings"):
            return self._json([f.model_dump(mode="json") for f in store.findings()])
        if method == "PATCH" and parts[1:2] == ["findings"]:
            return self._json(finding_decision(store, parts[2], body))
        if key == ("GET", "rules"):
            return self._json(rules(store, params))
        if key == ("POST", "rules"):
            return self._json(rule_decision(store, body))
        if key == ("GET", "evidence"):
            return self._json(evidence_page(store, params))
        if key == ("GET", "snippet"):
            return self._file(snippet_path(store, params), "image/png")
        if method == "GET" and parts[1:2] == ["export"]:
            return self._file(export_path(store, parts[2]), MIME[parts[2]], download=True)
        if key == ("POST", "run"):
            return self._json(start_run(body), 202)
        if key == ("GET", "run"):
            return self._json(RUN_STATE)
        raise ApiError(404, "unknown endpoint")

    def _handle(self, method: str) -> None:
        try:
            self._dispatch(method)
        except ApiError as e:
            self._json({"error": str(e)}, e.status)
        except (KeyError, ValueError) as e:
            self._json({"error": f"bad request: {e}"}, 400)
        except Exception as e:  # noqa: BLE001 - last-resort guard so the server keeps serving
            log.error("api error %s %s: %s", method, self.path, e, exc_info=True)
            self._json({"error": "internal error"}, 500)

    def do_GET(self) -> None:  # noqa: N802
        self._handle("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._handle("POST")

    def do_PATCH(self) -> None:  # noqa: N802
        self._handle("PATCH")

    def log_message(self, fmt: str, *args: object) -> None:
        log.debug(fmt, *args)


def main() -> None:
    """Serve the API on localhost only."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    a = ap.parse_args()
    log.info("API on http://127.0.0.1:%d", a.port)
    ThreadingHTTPServer(("127.0.0.1", a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
