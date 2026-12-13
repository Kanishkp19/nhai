"""Runs the no-LLM pipeline on the sample data (skipped if data/ is absent) and checks the ground-truth table."""
from pathlib import Path

import pytest

from dpr.db.store import Store
from dpr.pipeline import run

DATA = Path(__file__).resolve().parents[2] / "data"
pytestmark = pytest.mark.skipif(not DATA.exists(), reason="sample data not present")


@pytest.fixture(scope="module")
def findings(tmp_path_factory):
    db = tmp_path_factory.mktemp("db") / "it.sqlite"
    s = run(DATA, db, use_llm=False)
    return Store(db).findings(s.run_id)


def _by(findings, check):
    return [f for f in findings if f.check_id == check]


def test_gt1_chainage_systems(findings):
    f = _by(findings, "CH-SYSTEMS")
    assert f and len(f[0].evidence) >= 2


def test_gt2_foreign_title_is_critical(findings):
    f = [x for x in _by(findings, "ID-NH") if "pptx" in x.evidence[0].doc_name.lower() and x.evidence[0].page_no == 1]
    assert f and f[0].severity.value == "Critical"


def test_gt4_end_chainage_and_lengths(findings):
    ext = _by(findings, "CH-EXTENT")
    assert ext and "172+898" in ext[0].title and "172+900" in ext[0].title
    assert _by(findings, "ID-LENGTH")


def test_gt6_outlier_285(findings):
    assert any("285" in f.title for f in _by(findings, "OUT-COL"))


def test_gt8_errors_found(findings):
    sheets = " ".join(f.title for f in _by(findings, "ARITH-ERR"))
    assert "Minor Bridge" in sheets and "Summary Str." in sheets


def test_gt11_tcs_schedule_has_no_gap_or_overlap(findings):
    bad = [f for f in findings if f.check_id in ("CONT-GAP", "CONT-OVERLAP", "CONT-LEN")
           and any("TCS Schedule" in e.doc_name for e in f.evidence)]
    assert not bad


def test_every_finding_is_grounded_and_tagged(findings):
    assert all(f.review_tag == "FOR OFFICER REVIEW" and f.evidence and all(e.quote_verified for e in f.evidence)
               for f in findings)
