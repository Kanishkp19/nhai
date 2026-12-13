"""Registry of validator functions: a plain list of (family, function)."""
from __future__ import annotations

from collections.abc import Callable

from dpr.db.store import Store
from dpr.models import RawIssue
from dpr.validate.arithmetic import check_arithmetic, check_cell_errors, check_formulas
from dpr.validate.chainage_consistency import check_chainage_extent, check_kml_step
from dpr.validate.completeness import check_empty_description, check_numbering
from dpr.validate.chainage_base import check_chainage_base
from dpr.validate.code_refs import check_code_refs
from dpr.validate.compliance import check_requirements
from dpr.validate.continuity import check_continuity
from dpr.validate.curve_speed import check_curve_speed
from dpr.validate.duplicates import check_duplicates
from dpr.validate.cross_doc_values import check_cross_doc_values
from dpr.validate.outliers import check_outliers
from dpr.validate.table_rules import check_table_rules
from dpr.validate.count_facts import check_count_facts
from dpr.validate.structure_counts import check_structure_counts
from dpr.validate.identity_consistency import check_identity_length, check_identity_nh

Check = Callable[[Store], list[RawIssue]]

ALL_CHECKS: list[tuple[str, Check]] = [
    ("continuity", check_continuity),
    ("chainage_extent", check_chainage_extent),
    ("chainage_kml_step", check_kml_step),
    ("identity_nh", check_identity_nh),
    ("identity_length", check_identity_length),
    ("arithmetic_totals", check_arithmetic),
    ("arithmetic_formulas", check_formulas),
    ("arithmetic_errors", check_cell_errors),
    ("completeness_empty", check_empty_description),
    ("completeness_numbering", check_numbering),
    ("cross_doc_values", check_cross_doc_values),
    ("outliers", check_outliers),
    ("duplicates", check_duplicates),
    ("compliance", check_requirements),
    ("code_refs", check_code_refs),
    ("curve_speed", check_curve_speed),
    ("chainage_base", check_chainage_base),
    ("structure_counts", check_structure_counts),
    ("count_facts", check_count_facts),
    ("table_rules", check_table_rules),
]
