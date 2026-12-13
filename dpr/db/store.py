"""SQLite store with typed CRUD."""
from __future__ import annotations

import json
import re
import sqlite3
import uuid
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path

from dpr.models import (AlignmentPoint, Chainage, Document, Evidence, Fact, Finding, Page,
                        Requirement, RuleStatus, TableRecord)

SCHEMA = Path(__file__).with_name("schema.sql")
FTS_TOKEN = re.compile(r"[A-Za-z0-9]+")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ch(m: float | None, system: str | None) -> Chainage | None:
    if m is None:
        return None
    return Chainage(metres=m, raw=str(m), system=system or "unknown")  # type: ignore[arg-type]


class Store:
    """Thin typed wrapper over one SQLite file."""

    def __init__(self, db_path: Path | str) -> None:
        """Open (and create) the database.

        Args:
            db_path: sqlite file, or ":memory:".
        """
        if str(db_path) != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.path = str(db_path)
        self.con = sqlite3.connect(self.path, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys=ON")
        if self.path != ":memory:":
            self.con.execute("PRAGMA journal_mode=WAL")
        self.con.executescript(SCHEMA.read_text())
        self.con.commit()

    # documents / pages -------------------------------------------------
    def upsert_document(self, d: Document) -> None:
        """Insert or replace a document row."""
        self.con.execute(
            "INSERT OR REPLACE INTO documents VALUES(?,?,?,?,?,?,?,?,?)",
            (d.doc_id, d.path, d.name, d.doc_type.value, d.category, d.size_bytes, d.n_pages,
             d.title, _now()))
        self.con.commit()

    def documents(self) -> list[Document]:
        """All documents."""
        rows = self.con.execute("SELECT * FROM documents ORDER BY category, name").fetchall()
        return [Document(doc_id=r["doc_id"], path=r["path"], name=r["name"], doc_type=r["doc_type"],
                         size_bytes=r["size_bytes"], n_pages=r["n_pages"] or 0,
                         category=r["category"], title=r["title"]) for r in rows]

    def document(self, doc_id: str) -> Document | None:
        """One document by id."""
        return next((d for d in self.documents() if d.doc_id == doc_id), None)

    def has_document(self, doc_id: str) -> bool:
        """True if the doc was already ingested."""
        return self.con.execute("SELECT 1 FROM documents WHERE doc_id=?", (doc_id,)).fetchone() is not None

    def add_pages(self, pages: Iterable[Page]) -> int:
        """Insert pages and index them for FTS.

        Returns:
            Number inserted.
        """
        n = 0
        for p in pages:
            self.con.execute(
                "INSERT OR REPLACE INTO pages(doc_id,page_no,sheet,text,source,char_count,has_images)"
                " VALUES(?,?,?,?,?,?,?)",
                (p.doc_id, p.page_no, p.sheet, p.text, p.source.value, p.char_count, int(p.has_images)))
            self.con.execute("DELETE FROM pages_fts WHERE doc_id=? AND page_no=?", (p.doc_id, p.page_no))
            self.con.execute("INSERT INTO pages_fts(text,doc_id,page_no) VALUES(?,?,?)",
                             (p.text, p.doc_id, p.page_no))
            n += 1
        self.con.commit()
        return n

    @staticmethod
    def _page(r: sqlite3.Row) -> Page:
        return Page(doc_id=r["doc_id"], page_no=r["page_no"], sheet=r["sheet"], text=r["text"] or "",
                    source=r["source"], char_count=r["char_count"], has_images=bool(r["has_images"]))

    def get_page(self, doc_id: str, page_no: int) -> Page | None:
        """One page or None."""
        r = self.con.execute("SELECT * FROM pages WHERE doc_id=? AND page_no=?", (doc_id, page_no)).fetchone()
        return self._page(r) if r else None

    def pages(self, doc_id: str) -> list[Page]:
        """All pages of a doc in order."""
        rows = self.con.execute("SELECT * FROM pages WHERE doc_id=? ORDER BY page_no", (doc_id,)).fetchall()
        return [self._page(r) for r in rows]

    def page_tag(self, doc_id: str, page_no: int) -> str | None:
        """project_tag of a page."""
        r = self.con.execute("SELECT project_tag FROM pages WHERE doc_id=? AND page_no=?",
                             (doc_id, page_no)).fetchone()
        return r["project_tag"] if r else None

    def set_page_tags(self, doc_id: str, p_from: int, p_to: int, tag: str) -> None:
        """Tag a page range and its facts with a project."""
        self.con.execute("UPDATE pages SET project_tag=? WHERE doc_id=? AND page_no BETWEEN ? AND ?",
                         (tag, doc_id, p_from, p_to))
        self.con.execute("UPDATE facts SET project_tag=? WHERE doc_id=? AND page_no BETWEEN ? AND ?",
                         (tag, doc_id, p_from, p_to))
        self.con.commit()

    def search(self, query: str, limit: int = 20) -> list[Page]:
        """FTS5 search (tokens OR-ed)."""
        toks = FTS_TOKEN.findall(query)
        if not toks:
            return []
        rows = self.con.execute(
            "SELECT p.* FROM pages_fts f JOIN pages p ON p.doc_id=f.doc_id AND p.page_no=f.page_no"
            " WHERE pages_fts MATCH ? LIMIT ?", (" OR ".join(f'"{t}"' for t in toks), limit)).fetchall()
        return [self._page(r) for r in rows]

    # tables ------------------------------------------------------------
    def add_tables(self, tables: Iterable[TableRecord]) -> int:
        """Insert tables."""
        n = 0
        for t in tables:
            self.con.execute(
                "INSERT OR REPLACE INTO tables_ VALUES(?,?,?,?,?,?,?,?,?)",
                (t.table_id, t.doc_id, t.page_no, t.sheet, t.caption, json.dumps(t.header),
                 json.dumps(t.rows), json.dumps(t.cell_refs), json.dumps(t.bbox)))
            n += 1
        self.con.commit()
        return n

    def tables(self, doc_id: str | None = None) -> list[TableRecord]:
        """Tables, optionally for one doc."""
        q, a = "SELECT * FROM tables_", ()
        if doc_id:
            q, a = q + " WHERE doc_id=?", (doc_id,)
        out = []
        for r in self.con.execute(q + " ORDER BY doc_id, page_no, table_id", a).fetchall():
            bbox = json.loads(r["bbox_json"]) if r["bbox_json"] else None
            out.append(TableRecord(
                table_id=r["table_id"], doc_id=r["doc_id"], page_no=r["page_no"], sheet=r["sheet"],
                caption=r["caption"], header=json.loads(r["header_json"]), rows=json.loads(r["rows_json"]),
                cell_refs=json.loads(r["cell_refs_json"]) if r["cell_refs_json"] else None,
                bbox=tuple(bbox) if bbox else None))
        return out

    # facts -------------------------------------------------------------
    def add_facts(self, facts: Iterable[Fact]) -> int:
        """Insert facts."""
        n = 0
        for f in facts:
            self.con.execute(
                "INSERT OR REPLACE INTO facts VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (f.fact_id, f.doc_id, f.page_no, f.sheet, f.cell_ref, f.table_id, f.row_idx, f.subject,
                 f.attribute, f.value_raw, f.value_num, f.unit,
                 f.ch_from.metres if f.ch_from else None, f.ch_to.metres if f.ch_to else None,
                 (f.ch_from or f.ch_to).system if (f.ch_from or f.ch_to) else None,
                 f.quote, f.extractor.value, f.confidence, f.canonical_key, f.project_tag))
            n += 1
        self.con.commit()
        return n

    def facts(self, *, canonical_key: str | None = None, doc_id: str | None = None,
              project_tag: str | None = None, attribute: str | None = None,
              extractor: str | None = None) -> list[Fact]:
        """Filtered facts."""
        where, args = [], []
        for col, val in (("canonical_key", canonical_key), ("doc_id", doc_id),
                         ("project_tag", project_tag), ("attribute", attribute), ("extractor", extractor)):
            if val is not None:
                where.append(f"{col}=?")
                args.append(val)
        q = "SELECT * FROM facts" + (" WHERE " + " AND ".join(where) if where else "")
        return [self._fact(r) for r in self.con.execute(q, args).fetchall()]

    @staticmethod
    def _fact(r: sqlite3.Row) -> Fact:
        return Fact(
            fact_id=r["fact_id"], doc_id=r["doc_id"], page_no=r["page_no"], sheet=r["sheet"],
            cell_ref=r["cell_ref"], table_id=r["table_id"], row_idx=r["row_idx"], subject=r["subject"],
            attribute=r["attribute"], value_raw=r["value_raw"], value_num=r["value_num"], unit=r["unit"],
            ch_from=_ch(r["ch_from_m"], r["ch_system"]), ch_to=_ch(r["ch_to_m"], r["ch_system"]),
            quote=r["quote"], extractor=r["extractor"], confidence=r["confidence"] or 1.0,
            canonical_key=r["canonical_key"], project_tag=r["project_tag"])

    def clear_facts(self, extractor: str | None = None) -> None:
        """Delete facts (all, or one extractor) so a rerun is idempotent."""
        if extractor:
            self.con.execute("DELETE FROM facts WHERE extractor=?", (extractor,))
        else:
            self.con.execute("DELETE FROM facts")
        self.con.commit()

    def set_canonical_keys(self, mapping: dict[str, str]) -> int:
        """Apply label->key mapping; label is 'subject|attribute'."""
        n = 0
        for label, key in mapping.items():
            subj, _, attr = label.partition("|")
            n += self.con.execute("UPDATE facts SET canonical_key=? WHERE subject=? AND attribute=?",
                                  (key, subj, attr)).rowcount
        self.con.commit()
        return n

    def alias_map(self, approved_only: bool = False) -> dict[str, str]:
        """Stored aliases."""
        q = "SELECT alias, canonical_key FROM entity_aliases" + (" WHERE approved=1" if approved_only else "")
        return {r["alias"]: r["canonical_key"] for r in self.con.execute(q).fetchall()}

    def put_alias(self, alias: str, key: str, source: str, approved: bool = False) -> None:
        """Insert or replace an alias."""
        self.con.execute("INSERT OR REPLACE INTO entity_aliases VALUES(?,?,?,?)",
                         (alias, key, source, int(approved)))
        self.con.commit()

    # requirements ------------------------------------------------------
    def upsert_requirement(self, r: Requirement) -> None:
        """Insert or replace a requirement."""
        self.con.execute(
            "INSERT OR REPLACE INTO requirements VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (r.req_id, r.clause_hash, r.source_doc_id, r.page_no, r.clause_ref, r.clause_text, r.code_name,
             r.subject, r.parameter, r.canonical_key, r.operator.value,
             json.dumps(r.value), r.value_max, r.unit, json.dumps(r.conditions), r.ch_from_m, r.ch_to_m,
             r.status.value, json.dumps(r.pass_a), json.dumps(r.pass_b), r.scope, r.reviewed_by,
             r.reviewed_at.isoformat() if r.reviewed_at else None, r.note))
        self.con.commit()

    def requirements(self, statuses: set[RuleStatus] | None = None) -> list[Requirement]:
        """Requirements filtered by status."""
        out = []
        for r in self.con.execute("SELECT * FROM requirements ORDER BY page_no, req_id").fetchall():
            if statuses and RuleStatus(r["status"]) not in statuses:
                continue
            out.append(Requirement(
                req_id=r["req_id"], clause_hash=r["clause_hash"], source_doc_id=r["source_doc_id"],
                page_no=r["page_no"], clause_ref=r["clause_ref"], clause_text=r["clause_text"],
                code_name=r["code_name"], subject=r["subject"], parameter=r["parameter"],
                canonical_key=r["canonical_key"], operator=r["operator"], value=json.loads(r["value"]),
                value_max=r["value_max"], unit=r["unit"], conditions=json.loads(r["conditions_json"] or "{}"),
                ch_from_m=r["ch_from_m"], ch_to_m=r["ch_to_m"], status=r["status"],
                pass_a=json.loads(r["pass_a_json"] or "{}"), pass_b=json.loads(r["pass_b_json"] or "null"),
                scope=r["scope"] or "project", reviewed_by=r["reviewed_by"],
                reviewed_at=r["reviewed_at"], note=r["note"]))
        return out

    def set_requirement_status(self, req_id: str, status: RuleStatus, reviewer: str,
                               note: str | None = None) -> None:
        """Officer decision on a requirement."""
        self.con.execute("UPDATE requirements SET status=?, reviewed_by=?, reviewed_at=?, note=? WHERE req_id=?",
                         (status.value, reviewer, _now(), note, req_id))
        self.con.commit()

    # runs / findings ---------------------------------------------------
    def start_run(self, data_root: Path | str) -> str:
        """Create a run row."""
        rid = "run-" + uuid.uuid4().hex[:8]
        self.con.execute("INSERT INTO runs(run_id,started_at,data_root,status) VALUES(?,?,?,'running')",
                         (rid, _now(), str(data_root)))
        self.con.commit()
        return rid

    def finish_run(self, run_id: str, stats: dict) -> None:
        """Close a run with stats."""
        self.con.execute(
            "UPDATE runs SET finished_at=?, llm_calls=?, cache_hits=?, status='done', notes=? WHERE run_id=?",
            (_now(), stats.get("llm_calls", 0), stats.get("cache_hits", 0), json.dumps(stats), run_id))
        self.con.commit()

    def runs(self) -> list[sqlite3.Row]:
        """All runs, newest first."""
        return self.con.execute("SELECT * FROM runs ORDER BY started_at DESC").fetchall()

    def latest_run_id(self) -> str | None:
        """Most recent finished run."""
        r = self.con.execute("SELECT run_id FROM runs WHERE status='done' ORDER BY started_at DESC LIMIT 1").fetchone()
        return r["run_id"] if r else None

    def add_findings(self, run_id: str, findings: list[Finding]) -> int:
        """Persist findings with their evidence."""
        for f in findings:
            self.con.execute(
                "INSERT OR REPLACE INTO findings VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (f.finding_id, run_id, f.check_id, f.category.value, f.severity.value, f.title,
                 f.description, f.suggested_action, f.expected, f.observed, f.delta,
                 f.requirement.req_id if f.requirement else None, f.wording_source, f.status,
                 f.officer_note, _now()))
            for i, e in enumerate(f.evidence):
                self.con.execute(
                    "INSERT OR REPLACE INTO finding_evidence VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (f.finding_id, i, e.doc_id, e.page_no, e.sheet, e.cell_ref, e.table_ref, e.chapter,
                     e.quote, e.value, int(e.quote_verified)))
        self.con.commit()
        return len(findings)

    def findings(self, run_id: str | None = None) -> list[Finding]:
        """Findings for a run (default: latest)."""
        run_id = run_id or self.latest_run_id()
        out = []
        reqs = {r.req_id: r for r in self.requirements()}
        names = {d.doc_id: d.name for d in self.documents()}
        for r in self.con.execute("SELECT * FROM findings WHERE run_id=? ORDER BY finding_id", (run_id,)).fetchall():
            ev = [Evidence(doc_id=e["doc_id"], doc_name=names.get(e["doc_id"], e["doc_id"]),
                           page_no=e["page_no"], sheet=e["sheet"], cell_ref=e["cell_ref"],
                           table_ref=e["table_ref"], chapter=e["chapter"], quote=e["quote"], value=e["value"],
                           quote_verified=bool(e["quote_verified"]))
                  for e in self.con.execute("SELECT * FROM finding_evidence WHERE finding_id=? ORDER BY seq",
                                            (r["finding_id"],)).fetchall()]
            out.append(Finding(
                finding_id=r["finding_id"], run_id=r["run_id"], check_id=r["check_id"], category=r["category"],
                severity=r["severity"], title=r["title"], description=r["description"],
                suggested_action=r["suggested_action"], evidence=ev, requirement=reqs.get(r["requirement_id"]),
                expected=r["expected"], observed=r["observed"], delta=r["delta"],
                wording_source=r["wording_source"], status=r["status"], officer_note=r["officer_note"]))
        return out

    def set_finding_status(self, finding_id: str, status: str, note: str | None = None) -> None:
        """Officer accept/dismiss."""
        self.con.execute("UPDATE findings SET status=?, officer_note=? WHERE finding_id=?",
                         (status, note, finding_id))
        self.con.commit()

    # alignment ---------------------------------------------------------
    def add_alignment_points(self, doc_id: str, pts: list[AlignmentPoint]) -> int:
        """Store KML points."""
        self.con.execute("DELETE FROM alignment_points WHERE doc_id=?", (doc_id,))
        self.con.executemany("INSERT INTO alignment_points VALUES(?,?,?,?,?)",
                             [(doc_id, p.chainage.metres, p.chainage.raw, p.lon, p.lat) for p in pts])
        self.con.commit()
        return len(pts)

    def alignment_points(self) -> list[tuple[str, float, float, float]]:
        """(doc_id, chainage_m, lon, lat) sorted by chainage."""
        rows = self.con.execute("SELECT doc_id, chainage_m, lon, lat FROM alignment_points ORDER BY doc_id, rowid").fetchall()
        return [(r[0], r[1], r[2], r[3]) for r in rows]
