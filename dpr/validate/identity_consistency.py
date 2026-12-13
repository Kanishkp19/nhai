"""Project identity: foreign NH numbers, multi-project documents, project-length conflicts."""
from __future__ import annotations

import re

from config.settings import LEN_NEAR_REL, LEN_TOL_KM, MAX_EVIDENCE
from dpr.db.store import Store
from dpr.extract.identity import NH_PATTERN, majority_identity, norm_nh, segment_ranges
from dpr.models import Category, Evidence, Fact, RawIssue
from dpr.validate._util import doc_names, fact_evidence, majority_extent

MULTI_PROJECT_PAGES = 3          # a doc with this many foreign-NH pages is treated as multi-project
_KM_NUM = re.compile(r"\bkm\.?\s*\d+(?:\.\d+)?|\d+\s*[+/]\s*\d{3}", re.IGNORECASE)
_LEN_CLAIM = re.compile(r"length[^.]{0,30}\d+(?:\.\d+)?\s*km", re.IGNORECASE)


_JUNCTION = re.compile(r"(junction|intersect\w*|connect\w*|crosses|meets|joins|terminat\w*)[^.]{0,40}$", re.IGNORECASE)


def _is_junction_ref(line: str, token: str) -> bool:
    """The other NH is only named as the place where this project ends or connects."""
    i = line.find(token.replace("NH-", "NH"))
    i = i if i >= 0 else line.find(token)
    return i >= 0 and bool(_JUNCTION.search(line[:i]))


def _is_claim(line: str) -> bool:
    """A line that states a stretch (two km/chainage numbers) or a km length: a project-identity claim."""
    return len(_KM_NUM.findall(line)) >= 2 or bool(_LEN_CLAIM.search(line))
FIRST_PAGE = 1


_SCOPE_VERB = re.compile(r"\b(upgradation|widening|four[- ]?laning|4[- ]?laning|2[- ]?lane to 4[- ]?lane|"
                         r"rehabilitation|consultancy services|preparation of dpr)\b", re.IGNORECASE)
_SCOPE_NOUN = re.compile(r"\b(section|stretch|corridor|project)\b", re.IGNORECASE)
SCOPE_WINDOW = 250      # chars of page text either side of the NH mention


def _is_scope_statement(window: str) -> bool:
    """Text that states what work/project the document covers (title page, background): a scope claim."""
    return bool(_SCOPE_VERB.search(window) and _SCOPE_NOUN.search(window))


def _context(page_text: str, quote: str) -> str:
    """Page text around ``quote`` (falls back to the quote itself)."""
    i = page_text.find(quote[:40]) if quote else -1
    return page_text[max(0, i - SCOPE_WINDOW): i + len(quote) + SCOPE_WINDOW] if i >= 0 else quote


def _foreign_facts(store: Store, maj: str) -> list[Fact]:
    """NH facts of another highway in a project claim (stretch/length or scope statement), not a junction reference."""
    out, texts = [], {}
    for f in store.facts(attribute="nh_number"):
        if f.value_raw == maj or maj in {norm_nh(t) for t in NH_PATTERN.findall(f.quote)}:
            continue
        if _is_junction_ref(f.quote, f.value_raw):
            continue
        if f.doc_id not in texts:
            texts[f.doc_id] = {pg.page_no: pg.text for pg in store.pages(f.doc_id)}
        window = _context(texts[f.doc_id].get(f.page_no, ""), f.quote)
        if _is_claim(f.quote) or _is_scope_statement(window):
            out.append(f)
    return out


def check_identity_nh(store: Store) -> list[RawIssue]:
    """ID-NH (isolated foreign project) and ID-SEGMENT (multi-project documents).

    Args:
        store: populated store.

    Returns:
        Raw issues.
    """
    ident = majority_identity(store)
    if not ident:
        return []
    by_doc: dict[str, list[Fact]] = {}
    for f in _foreign_facts(store, ident.nh):
        by_doc.setdefault(f.doc_id, []).append(f)
    out: list[RawIssue] = []
    for doc_id, facts in by_doc.items():
        runs = [s for s in segment_ranges(store, doc_id, ident.nh)
                if s[2] != ident.nh and s[1] - s[0] + 1 >= MULTI_PROJECT_PAGES]
        in_run = [f for f in facts if any(a <= f.page_no <= b for a, b, _ in runs)]
        if runs and in_run:
            out.append(_segment_issue(store, doc_id, in_run, ident.nh))
        out += [_nh_issue(store, f, ident.nh) for f in _first_per_page([f for f in facts if f not in in_run])]
    return out


def _first_per_page(facts: list[Fact]) -> list[Fact]:
    seen, out = set(), []
    for f in facts:
        if (f.doc_id, f.page_no) not in seen:
            seen.add((f.doc_id, f.page_no))
            out.append(f)
    return out


def _nh_issue(store: Store, f: Fact, maj: str) -> RawIssue:
    ev = fact_evidence(store, f)
    return RawIssue(check_id="ID-NH", category=Category.IDENTITY,
                    summary=f"{ev.doc_name} p{f.page_no} refers to {f.value_raw}, but the project is {maj}",
                    evidence=[ev], expected=maj, observed=f.value_raw,
                    magnitude=1.0 if f.page_no == FIRST_PAGE else 0.0,
                    action_hint="Remove or correct the text that belongs to another project.")


def _segment_issue(store: Store, doc_id: str, facts: list[Fact], maj: str) -> RawIssue:
    segs = [s for s in segment_ranges(store, doc_id, maj) if s[2] != maj]
    name = doc_names(store).get(doc_id, doc_id)
    rng = ", ".join(f"pp.{a}-{b} ({t})" for a, b, t in segs) or "several pages"
    return RawIssue(check_id="ID-SEGMENT", category=Category.IDENTITY,
                    summary=f"{name} covers more than one project: {rng}; the project is {maj}",
                    evidence=[fact_evidence(store, f) for f in _first_per_page(facts)][:MAX_EVIDENCE],
                    expected=maj, observed=", ".join(sorted({f.value_raw for f in facts})),
                    action_hint="Confirm that no value from the other project is used for this project.")


def check_identity_length(store: Store) -> list[RawIssue]:
    """ID-LENGTH: project length stated differently across documents (within a plausible band)."""
    ext = majority_extent(store)
    if not ext:
        return []
    span_km = (ext[1] - ext[0]) / 1000
    vals: dict[float, list[Fact]] = {}
    for f in store.facts(attribute="project_length"):
        km = (f.value_num or 0) / (1000 if f.unit == "m" else 1)
        if km and abs(km - span_km) <= LEN_NEAR_REL * span_km and all(f.doc_id != g.doc_id for g in vals.get(round(km, 3), [])):
            vals.setdefault(round(km, 3), []).append(f)
    keys = sorted(vals)
    if len(keys) < 2 or keys[-1] - keys[0] <= LEN_TOL_KM:
        return []
    ev = [fact_evidence(store, f, f"{k} km") for k in keys for f in vals[k][:2]][:MAX_EVIDENCE]
    return [RawIssue(check_id="ID-LENGTH", category=Category.IDENTITY,
                     summary="Project length stated differently: " + " / ".join(f"{k:g} km" for k in keys),
                     evidence=ev, expected=f"{span_km:.3f} km (design chainage span)",
                     observed=" / ".join(f"{k:g} km" for k in keys),
                     delta=f"{(keys[-1] - keys[0]) * 1000:.0f} m", magnitude=keys[-1] - keys[0],
                     action_hint="Use one consistent project length across all documents.")]
