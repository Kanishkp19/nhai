"""Prompt templates (versioned). Every prompt carries the grounding preamble."""
from __future__ import annotations

import json
from dataclasses import dataclass

PROMPT_VERSION = "v1"

GROUNDING_PREAMBLE = """You extract information from document pages.
Rules:
- Use only the text between <<<PAGE n>>> markers. Never use outside knowledge of IRC/MoRTH values.
- Every item must include `quote`: an exact, contiguous copy (<= 300 chars) from the page text, plus `page_no`.
- If unsure, omit the item. Do not infer values that are not printed.
- Output JSON only, matching the schema. No prose.
"""


@dataclass(frozen=True)
class PromptSpec:
    name: str
    version: str
    template: str


EXTRACT_FACTS = PromptSpec("extract_facts", PROMPT_VERSION, GROUNDING_PREAMBLE + """
Document role: {doc_role}
Extract quantitative statements: counts, lengths, widths, chainages, speeds, clearances, spans, amounts,
design parameters and project identity.
Schema: {{"facts":[{{"page_no":int,"subject":str,"attribute":str,"value_raw":str,"unit":str|null,
"ch_from":str|null,"ch_to":str|null,"quote":str}}]}}
{pages}""")

REQ_A = PromptSpec("extract_requirements_A", PROMPT_VERSION, GROUNDING_PREAMBLE + """
Go clause by clause. For each sentence with shall/should/minimum/maximum/not less than/as per table, emit one
requirement.
Schema: {{"requirements":[{{"clause_ref":str|null,"clause_text":str,"subject":str,"parameter":str,
"operator":">="|"<="|"=="|"between"|"one_of"|"present"|"within_chainage","value":number|string|null,
"value_max":number|null,"unit":str|null,"conditions":{{}},"ch_from":str|null,"ch_to":str|null,"page_no":int}}]}}
{pages}""")

REQ_B = PromptSpec("extract_requirements_B", PROMPT_VERSION, GROUNDING_PREAMBLE + """
List every design parameter that has a governing value, then cite the sentence that states it.
Schema: {{"parameters":[{{"parameter":str,"governing_value":number|string,"operator":">="|"<="|"=="|"between",
"unit":str|null,"applies_to":str,"applicable_stretch":str|null,"clause_ref":str|null,
"verbatim_support":str,"page_no":int}}]}}
{pages}""")

RESOLVE = PromptSpec("resolve_entities", PROMPT_VERSION, """Group these labels that name the same real-world quantity.
Invent a short dotted lower-case canonical_key for each group. Output JSON only.
Schema: {{"clusters":[{{"canonical_key":str,"members":[int],"rationale":str}}]}}
Labels:
{labels}""")

SEGMENT = PromptSpec("segment_projects", PROMPT_VERSION, GROUNDING_PREAMBLE + """
Each line is the header of one page. Report page ranges that belong to different projects.
Schema: {{"segments":[{{"page_from":int,"page_to":int,"project":str,"quote":str}}]}}
{pages}""")

WORD = PromptSpec("word_findings", PROMPT_VERSION, """Write neutral review wording for each issue below.
Use ONLY facts and numbers present in the issue. title <= 90 chars; description <= 3 sentences.
Return JSON only. Schema: {{"items":[{{"idx":int,"title":str,"description":str,"suggested_action":str}}]}}
Issues:
{issues}""")


def pages_block(pages: list[tuple[int, str]]) -> str:
    """Render pages with <<<PAGE n>>> markers."""
    return "\n".join(f"<<<PAGE {n}>>>\n{t}" for n, t in pages)


def extract_facts_prompt(doc_role: str, pages: list[tuple[int, str]]) -> str:
    return EXTRACT_FACTS.template.format(doc_role=doc_role, pages=pages_block(pages))


def req_prompt(spec: PromptSpec, pages: list[tuple[int, str]]) -> str:
    return spec.template.format(pages=pages_block(pages))


def resolve_entities_prompt(labels: list[str]) -> str:
    return RESOLVE.template.format(labels="\n".join(f"{i}: {s}" for i, s in enumerate(labels)))


def segment_prompt(headers: list[tuple[int, str]]) -> str:
    return SEGMENT.template.format(pages=pages_block(headers))


def word_findings_prompt(issues) -> str:  # noqa: ANN001
    items = [{"idx": i, "check": x.check_id, "summary": x.summary, "expected": x.expected,
              "observed": x.observed, "delta": x.delta, "evidence": [e.quote[:200] for e in x.evidence]}
             for i, x in enumerate(issues)]
    return WORD.template.format(issues=json.dumps(items, ensure_ascii=False))
