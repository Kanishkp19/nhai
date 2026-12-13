"""Pydantic v2 schemas shared by every module."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Severity(str, Enum):
    CRITICAL = "Critical"
    MAJOR = "Major"
    MINOR = "Minor"
    ADVISORY = "Advisory"


class Category(str, Enum):
    IDENTITY = "Project identity"
    CHAINAGE = "Chainage"
    CONTINUITY = "Continuity"
    ARITHMETIC = "Arithmetic"
    CONSISTENCY = "Cross-document consistency"
    COMPLETENESS = "Completeness"
    COMPLIANCE = "Code compliance"
    DUPLICATE = "Duplicate"
    DATA_QUALITY = "Data quality"


class DocType(str, Enum):
    PDF = "pdf"
    XLSX = "xlsx"
    PPTX = "pptx"
    KML = "kml"


class TextSource(str, Enum):
    NATIVE = "native"
    OCR = "ocr"
    CELL = "cell"
    SLIDE = "slide"


class Extractor(str, Enum):
    TABLE = "table"
    KV = "kv"
    IDENTITY = "identity"
    LLM = "llm"
    KML = "kml"


class RuleStatus(str, Enum):
    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    APPROVED = "approved"
    REJECTED = "rejected"


class Operator(str, Enum):
    GE = ">="
    LE = "<="
    EQ = "=="
    RANGE = "between"
    ONE_OF = "one_of"
    PRESENT = "present"
    WITHIN_CHAINAGE = "within_chainage"


class _M(BaseModel):
    model_config = ConfigDict(frozen=False, extra="forbid")


class Document(_M):
    doc_id: str
    path: str
    name: str
    doc_type: DocType
    size_bytes: int
    n_pages: int = 0
    category: str
    title: str | None = None


class Page(_M):
    doc_id: str
    page_no: int
    sheet: str | None = None
    text: str
    source: TextSource
    char_count: int
    has_images: bool = False


class TableRecord(_M):
    table_id: str
    doc_id: str
    page_no: int
    sheet: str | None = None
    caption: str | None = None
    header: list[str]
    rows: list[list[str]]
    cell_refs: list[list[str]] | None = None
    bbox: tuple[float, float, float, float] | None = None


class Chainage(_M):
    metres: float
    raw: str
    system: Literal["design", "existing", "unknown"] = "unknown"
    branch: str | None = None


class Fact(_M):
    fact_id: str
    doc_id: str
    page_no: int
    sheet: str | None = None
    cell_ref: str | None = None
    table_id: str | None = None
    row_idx: int | None = None
    subject: str
    attribute: str
    value_raw: str
    value_num: float | None = None
    unit: str | None = None
    ch_from: Chainage | None = None
    ch_to: Chainage | None = None
    quote: str
    extractor: Extractor
    confidence: float = 1.0
    canonical_key: str | None = None
    project_tag: str | None = None


class Requirement(_M):
    req_id: str
    clause_hash: str
    source_doc_id: str
    page_no: int
    clause_ref: str | None = None
    clause_text: str
    code_name: str | None = None
    subject: str
    parameter: str
    canonical_key: str | None = None
    operator: Operator
    value: float | str | None = None
    value_max: float | None = None
    unit: str | None = None
    conditions: dict[str, str | float] = Field(default_factory=dict)

    @field_validator("conditions", mode="before")
    @classmethod
    def _flatten_conditions(cls, v):  # noqa: ANN001, ANN206
        """LLMs return lists for multi-valued conditions; store them as comma-joined text."""
        if not isinstance(v, dict):
            return v
        return {k: ", ".join(map(str, x)) if isinstance(x, (list, tuple)) else x for k, x in v.items()}
    ch_from_m: float | None = None
    ch_to_m: float | None = None
    status: RuleStatus
    pass_a: dict = Field(default_factory=dict)
    pass_b: dict | None = None
    scope: str = "project"
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    note: str | None = None


class Evidence(_M):
    doc_id: str
    doc_name: str
    page_no: int
    sheet: str | None = None
    cell_ref: str | None = None
    table_ref: str | None = None
    chapter: str | None = None
    quote: str
    value: str | None = None
    quote_verified: bool = False

    @model_validator(mode="after")
    def _quote_required(self) -> "Evidence":
        if not self.quote.strip():
            raise ValueError("Evidence.quote must be non-empty")
        return self


class RawIssue(_M):
    check_id: str
    category: Category
    summary: str
    evidence: list[Evidence] = Field(min_length=1)
    expected: str | None = None
    observed: str | None = None
    delta: str | None = None
    requirement_id: str | None = None
    magnitude: float | None = None
    action_hint: str | None = None


class Finding(_M):
    finding_id: str
    run_id: str
    check_id: str
    category: Category
    severity: Severity
    title: str
    description: str
    suggested_action: str
    evidence: list[Evidence]
    requirement: Requirement | None = None
    expected: str | None = None
    observed: str | None = None
    delta: str | None = None
    review_tag: Literal["FOR OFFICER REVIEW"] = "FOR OFFICER REVIEW"
    machine_generated: bool = True
    wording_source: Literal["llm", "template"]
    status: Literal["open", "accepted", "dismissed"] = "open"
    officer_note: str | None = None


class AlignmentPoint(_M):
    chainage: Chainage
    lon: float
    lat: float


class RangeRow(_M):
    row_idx: int
    ch_from: Chainage
    ch_to: Chainage
    length_stated_m: float | None = None
    label: str | None = None
    evidence: Evidence


class RangeTable(_M):
    table_id: str
    doc_id: str
    caption: str | None = None
    rows: list[RangeRow]
    total_stated_m: float | None = None
    total_evidence: Evidence | None = None
