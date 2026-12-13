import pytest
from pydantic import ValidationError

from dpr.models import (Category, Document, DocType, Evidence, Fact, Extractor, Finding, Page,
                        TextSource)


def _doc():
    return Document(doc_id="d1", path="/x", name="x.pdf", doc_type=DocType.PDF, size_bytes=1, category="c")


def test_evidence_requires_quote():
    with pytest.raises(ValidationError):
        Evidence(doc_id="d", doc_name="n", page_no=1, quote="  ")


def test_page_and_fts(store):
    store.upsert_document(_doc())
    store.add_pages([Page(doc_id="d1", page_no=1, text="The NJCB pier", source=TextSource.NATIVE, char_count=13)])
    assert store.get_page("d1", 1).text == "The NJCB pier"
    assert store.search("NJCB")[0].page_no == 1
    assert store.get_page("d1", 9) is None


def test_fact_filter_and_finding_roundtrip(store):
    store.upsert_document(_doc())
    f = Fact(fact_id="f1", doc_id="d1", page_no=1, subject="s", attribute="a", value_raw="5",
             quote="q", extractor=Extractor.KV, canonical_key="k")
    store.add_facts([f])
    assert len(store.facts(canonical_key="k")) == 1 and store.facts(canonical_key="zz") == []
    run = store.start_run("data")
    ev = Evidence(doc_id="d1", doc_name="x.pdf", page_no=1, quote="hello", quote_verified=True)
    fi = Finding(finding_id="F1", run_id=run, check_id="X", category=Category.IDENTITY, severity="Major",
                 title="t", description="d", suggested_action="a", evidence=[ev], wording_source="template")
    store.add_findings(run, [fi])
    store.finish_run(run, {})
    got = store.findings(run)[0]
    assert got.evidence[0].quote == "hello" and got.review_tag == "FOR OFFICER REVIEW"
