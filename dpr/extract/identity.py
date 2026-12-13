"""Project identity facts (NH numbers, extents, lengths) and majority identity."""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from dataclasses import dataclass, field

from config.settings import CONTEXT_WINDOW
from dpr.db.store import Store
from dpr.models import Chainage, Extractor, Fact, Page
from dpr.normalize.chainage import CH_PATTERN, parse_range

NH_PATTERN = re.compile(r"\bNH[- ]?\d{1,4}[A-Z]{0,2}\b")
_LEN = re.compile(r"(?:design\s+)?length[^\n.;]{0,50}?(\d+(?:\.\d+)?)\s*(km|kms|m)\b", re.IGNORECASE)
_LEN_APPROX = re.compile(r"(\d+(?:\.\d+)?)\s*km\b", re.IGNORECASE)
_LEN_CTX = re.compile(r"design length|existing length|project length|length of (?:the )?project|total length", re.IGNORECASE)
KEY_NH, KEY_EXTENT, KEY_LEN = "project.nh_number", "project.extent", "project.length"


def norm_nh(tok: str) -> str:
    """"NH 48B" / "NH48B" -> "NH-48B"."""
    return "NH-" + re.sub(r"^NH[- ]?", "", tok.strip())


@dataclass
class ProjectIdentity:
    nh: str
    name_tokens: list[str] = field(default_factory=list)
    extent_design: tuple[float, float] | None = None


def _fid(*p: object) -> str:
    return hashlib.sha1("|".join(map(str, p)).encode()).hexdigest()[:12]


def _base(page: Page, quote: str, kind: str, n: int, key: str, **kw) -> Fact:  # noqa: ANN003
    return Fact(fact_id=_fid(page.doc_id, page.page_no, kind, n), doc_id=page.doc_id, page_no=page.page_no,
                sheet=page.sheet, subject="Project", quote=quote[:300].strip(), extractor=Extractor.IDENTITY,
                canonical_key=key, **kw)


def identity_facts(page: Page) -> list[Fact]:
    """NH tokens, chainage-range extents and stated lengths of one page (line by line)."""
    facts: list[Fact] = []
    for n, line in enumerate(page.text.splitlines()):
        for tok in dict.fromkeys(norm_nh(t) for t in NH_PATTERN.findall(line)):
            facts.append(_base(page, line, "nh", n, KEY_NH, attribute="nh_number", value_raw=tok))
        rng = parse_range(line)
        if rng and re.search(r"\b(design|existing|ch|chainage|km|from)\b", line, re.IGNORECASE):
            a, b = rng
            facts.append(_base(page, line, "ext", n, KEY_EXTENT, attribute="project_extent",
                               value_raw=f"{a.raw} to {b.raw}", value_num=b.metres - a.metres,
                               ch_from=a, ch_to=b))
    return facts + _length_facts(page)


def _length_facts(page: Page) -> list[Fact]:
    """Project-length statements, sentence by sentence (sentences may wrap across lines)."""
    out = []
    for n, sent in enumerate(re.split(r"(?<=[.;])\s+(?=[A-Z])", re.sub(r"\s+", " ", page.text))):
        m = _LEN.search(sent)
        if m and (_LEN_CTX.search(sent) or (CH_PATTERN.search(sent) and NH_PATTERN.search(sent))):
            km = m[2].lower() != "m"
            out.append(_base(page, sent, "len", n, KEY_LEN, attribute="project_length", value_raw=m[1],
                             value_num=float(m[1]), unit="km" if km else "m"))
    return out


def majority_identity(store: Store) -> ProjectIdentity | None:
    """Most frequent NH token across identity facts; extent = most common design range."""
    nh = Counter(f.value_raw for f in store.facts(attribute="nh_number"))
    if not nh:
        return None
    top = nh.most_common(1)[0][0]
    ext = Counter((f.ch_from.metres, f.ch_to.metres) for f in store.facts(attribute="project_extent")
                  if f.ch_from and f.ch_to and f.ch_from.system == "design")
    return ProjectIdentity(nh=top, extent_design=ext.most_common(1)[0][0] if ext else None)


def segment_ranges(store: Store, doc_id: str, majority: str) -> list[tuple[int, int, str]]:
    """Regex segmentation: consecutive pages dominated by one NH token become a range."""
    per_page: dict[int, Counter] = {}
    for f in store.facts(doc_id=doc_id, attribute="nh_number"):
        per_page.setdefault(f.page_no, Counter())[f.value_raw] += 1
    segs: list[tuple[int, int, str]] = []
    for pg in sorted(per_page):
        tag = per_page[pg].most_common(1)[0][0]
        if segs and segs[-1][2] == tag and pg - segs[-1][1] <= 3:
            segs[-1] = (segs[-1][0], pg, tag)
        else:
            segs.append((pg, pg, tag))
    return segs


def table_extent_facts(store: Store) -> list[Fact]:
    """Project extent/length facts from short tables whose row holds two chainages (e.g. a 1-row key table)."""
    from dpr.normalize.chainage import find_chainages, infer_system
    out: list[Fact] = []
    for t in store.tables():
        if len(t.rows) > 3 or t.sheet:
            continue
        head = " ".join(t.header)
        if "chainage" not in head.lower():
            continue
        for i, row in enumerate(t.rows):
            chs = [c for cell in row for c, _ in find_chainages(cell)]
            if len(chs) != 2:
                continue
            sysm = infer_system(head)
            a, b = (c.model_copy(update={"system": sysm}) for c in chs)
            quote = " ".join(c for c in row if c)
            out.append(Fact(fact_id=_fid(t.table_id, "tx", i), doc_id=t.doc_id, page_no=t.page_no,
                            subject="Project", attribute="project_extent", value_raw=f"{a.raw} to {b.raw}",
                            value_num=b.metres - a.metres, ch_from=a, ch_to=b, quote=quote[:300],
                            extractor=Extractor.IDENTITY, canonical_key=KEY_EXTENT, table_id=t.table_id, row_idx=i))
            out += _length_cells(t, i, row, quote)
    return out


def _length_cells(t, i: int, row: list[str], quote: str) -> list[Fact]:  # noqa: ANN001
    out = []
    for j, h in enumerate(t.header):
        if "length" in h.lower() and j < len(row) and re.fullmatch(r"\d+(?:\.\d+)?", row[j].strip()):
            out.append(Fact(fact_id=_fid(t.table_id, "tl", i, j), doc_id=t.doc_id, page_no=t.page_no,
                            subject="Project", attribute="project_length", value_raw=row[j].strip(),
                            value_num=float(row[j]), unit="km", quote=quote[:300], extractor=Extractor.IDENTITY,
                            canonical_key=KEY_LEN, table_id=t.table_id, row_idx=i))
    return out
