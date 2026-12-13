from dpr.models import Document, DocType, Extractor, Fact, Operator, Requirement, RuleStatus
from dpr.rules.requirement_extractor import agree
from dpr.rules.rule_store import approve, reusable
from dpr.validate.compliance import check_requirements


def _setup(store, status):
    store.upsert_document(Document(doc_id="d", path="p", name="Sch B.pdf", doc_type=DocType.PDF, size_bytes=1, category="c"))
    from dpr.models import Page, TextSource
    store.add_pages([Page(doc_id="d", page_no=1, text="min vertical clearance 5.5 m", source=TextSource.NATIVE, char_count=30)])
    store.add_facts([Fact(fact_id="f", doc_id="d", page_no=1, subject="VUP", attribute="vertical clearance",
                          value_raw="5.0", value_num=5.0, unit="m", quote="5.0", extractor=Extractor.LLM)])
    r = Requirement(req_id="r", clause_hash="h", source_doc_id="d", page_no=1, clause_text="min vertical clearance 5.5 m",
                    subject="VUP", parameter="vertical clearance", operator=Operator.GE, value=5.5, unit="m", status=status)
    store.upsert_requirement(r)


def test_violation_flagged_when_approved(store):
    _setup(store, RuleStatus.UNVERIFIED)
    assert check_requirements(store) == []          # unverified rules are not applied
    approve(store, "r", "officer")
    iss = check_requirements(store)
    assert len(iss) == 1 and iss[0].check_id == "REQ-CHECK" and len(iss[0].evidence) == 2
    assert reusable(store, "h").req_id == "r"


def test_passing_value_not_flagged(store):
    _setup(store, RuleStatus.APPROVED)
    store.con.execute("UPDATE facts SET value_num=6.0, value_raw='6.0'")
    assert check_requirements(store) == []


def test_agree_matches_and_flags_unmatched():
    a = [{"parameter": "vertical clearance", "operator": ">=", "value": 5.5}]
    b = [{"parameter": "Minimum vertical clearance", "operator": ">=", "value": 5.5}, {"parameter": "x y", "operator": "<=", "value": 1}]
    res = agree(a, b)
    assert res[0][2] is True and res[1][2] is False


def test_agree_uses_governing_value_from_pass_b():
    a = [{"parameter": "vertical clearance", "operator": ">=", "value": 5.5}]
    b = [{"parameter": "vertical clearance", "operator": ">=", "governing_value": 5.5, "applies_to": "VUP"}]
    assert agree(a, b)[0][2] is True


def test_dedupe_collapses_duplicates_verified_first():
    from dpr.rules.rule_store import dedupe

    def mk(i, st):
        return Requirement(req_id=i, clause_hash=i, source_doc_id="d", page_no=1, clause_text="t", subject="s", parameter="width",
                           operator=Operator.GE, value=1.5, unit="m", status=st)
    res = dedupe([mk("a", RuleStatus.UNVERIFIED), mk("b", RuleStatus.VERIFIED), mk("c", RuleStatus.UNVERIFIED)])
    assert len(res) == 1 and res[0][0].req_id == "b" and sorted(res[0][1]) == ["a", "b", "c"]


def test_scope_statement_detects_second_project_title_but_not_junction_text():
    from dpr.validate.identity_consistency import _is_scope_statement
    assert _is_scope_statement("DPR for (ii) Upgradation of existing 2-lane to 4-lane of Padhi-Dahod section of NH-113")
    assert not _is_scope_statement("The traffic count was taken at the junction with NH-56 near the village")


def test_code_ref_pattern_and_definition_window():
    from dpr.validate.code_refs import _CITE, _DEFINES
    s = "Manual for Two Laning by IRC - IRC: SP: 73 - 2018 referred to herein as the manual."
    m = _CITE.search(s)
    assert m and m.group(1) == "73" and m.group(2) == "2018"
    assert _DEFINES.search(s[m.end():])
    assert not _DEFINES.search("as per IRC:SP:84-2019 clause 2.5")


def test_curve_speed_number_parser_handles_units():
    from dpr.validate.curve_speed import _num
    assert _num("360.000m") == 360.0 and _num("80 km/h") == 80.0 and _num("") is None


def test_structure_kind_orders_light_vehicular_before_vehicular_and_dedupes_pairs():
    from dpr.validate.structure_counts import _kind
    assert _kind("Light Vehicular Underpass (Nos.)") == "LVUP" and _kind("Vehicular Underpass (Nos.)") == "VUP"
    assert _kind("Box Culverts (Nos.)") == "Box culvert" and _kind("Total length") is None


def test_chainage_base_pattern_accepts_branch_suffix_only_for_plain_metres():
    from dpr.validate.chainage_base import _PLAIN_M
    assert _PLAIN_M.match("100 A") and _PLAIN_M.match("320D") and _PLAIN_M.match("962")
    assert not _PLAIN_M.match("116+670")


def test_table_row_quote_with_pipe_separators_is_grounded_by_tokens():
    from dpr.findings.grounding import verify_evidence
    from dpr.models import Evidence

    class _Page:
        text = "63 | Line | 80 km/h | 132+106.92m | 1200.000m | 360.000m"

    class _Store:
        def get_page(self, doc_id, page_no):  # noqa: ANN001, ANN201
            return _Page()

    ev = Evidence(doc_id="d", doc_name="n", page_no=1, table_ref="t", quote="360.000m | 1200.000m | 80 km/h")
    assert verify_evidence(_Store(), ev).quote_verified


def test_repeated_violations_collapse_to_one_issue(store):
    _setup(store, RuleStatus.APPROVED)
    store.add_facts([Fact(fact_id="g", doc_id="d", page_no=1, subject="VUP", attribute="vertical clearance",
                          value_raw="5.0", value_num=5.0, unit="m", quote="5.0", extractor=Extractor.LLM)])
    assert len(check_requirements(store)) == 1


def test_count_facts_flags_prose_vs_table_conflict(store):
    from dpr.models import DocType, Page, TextSource
    from dpr.validate.count_facts import check_count_facts
    for d in ("a", "b"):
        store.upsert_document(Document(doc_id=d, path=d, name=d + ".pdf", doc_type=DocType.PDF, size_bytes=1, category="c"))
    store.add_facts([Fact(fact_id="x", doc_id="a", page_no=1, subject="Minor bridge", attribute="count", value_raw="11", value_num=11,
                          quote="11 minor bridges", extractor=Extractor.LLM),
                     Fact(fact_id="y", doc_id="b", page_no=1, subject="Minor bridge", attribute="value", value_raw="10", value_num=10,
                          quote="Minor bridge 10", extractor=Extractor.TABLE)])
    res = check_count_facts(store)
    assert len(res) == 1 and "10 vs 11" in res[0].summary


def test_table_rule_uses_column_mapping_and_condition(store, monkeypatch):
    from dpr.models import TableRecord
    from dpr.validate import table_rules
    store.upsert_document(Document(doc_id="d", path="p", name="c.xlsx", doc_type=DocType.XLSX, size_bytes=1, category="c"))
    store.upsert_requirement(Requirement(req_id="r", clause_hash="h", source_doc_id="d", page_no=1, clause_text="min radius 360 m",
                                         subject="curve", parameter="radius", operator=Operator.GE, value=360, unit="m",
                                         conditions={"design_speed": "100 kmph"}, status=RuleStatus.VERIFIED))
    store.add_tables([TableRecord(table_id="t", doc_id="d", page_no=1, sheet="Curves", header=["No", "Radius (m)", "Design speed (km/h)"],
                                  rows=[["1", "300", "100"], ["2", "300", "80"], ["3", "450", "100"]])])
    monkeypatch.setattr(table_rules, "map_columns", lambda h, n: {"Radius (m)": "radius", "Design speed (km/h)": "design_speed"})
    res = table_rules.check_table_rules(store)
    assert len(res) == 1 and res[0].observed == "300"       # row 2 has another speed, row 3 passes


def test_docling_layer_is_off_by_default(monkeypatch):
    from dpr.ingest.docling_tables import docling_tables
    monkeypatch.delenv("DPR_DOCLING", raising=False)
    assert docling_tables(Document(doc_id="d", path="x.pdf", name="x.pdf", doc_type=DocType.PDF, size_bytes=1, category="c"), 1) == []


def test_count_words_and_nos_unit():
    from dpr.extract.prose_counts import _WORDS
    from dpr.validate.count_facts import COUNT_UNITS
    assert _WORDS["eleven"] == 11 and "nos" in COUNT_UNITS


def test_generic_parameter_must_match_rule_subject(store):
    _setup(store, RuleStatus.APPROVED)
    store.con.execute("UPDATE requirements SET subject='service road', parameter='width', value=7.0, unit='m'")
    store.add_facts([Fact(fact_id="m", doc_id="d", page_no=1, subject="Median", attribute="Width", value_raw="4.5", value_num=4.5,
                          unit="m", quote="Median 4.5", extractor=Extractor.LLM),
                     Fact(fact_id="s", doc_id="d", page_no=1, subject="Service road", attribute="Width", value_raw="5.0", value_num=5.0,
                          unit="m", quote="Service road 5.0", extractor=Extractor.LLM)])
    obs = {i.observed for i in check_requirements(store)}
    assert "5.0 m" in obs and "4.5 m" not in obs


def test_clause_sanity_requires_value_in_clause():
    from dpr.rules.requirement_extractor import clause_is_sane
    assert clause_is_sane("The width of service road shall be 7.0 m.", "width", "service road", 7.0)
    assert not clause_is_sane("The width of service road shall be 7.0 m.", "width", "service road", 9.0)
