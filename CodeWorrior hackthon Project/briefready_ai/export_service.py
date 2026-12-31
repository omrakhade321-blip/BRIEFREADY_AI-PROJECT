"""Document export service reusing existing BriefReady PDF & DOCX generators plus Markdown & TXT."""

from __future__ import annotations

import sys
from typing import Any, Dict

from .config import EXISTING_BRIEFREADY_DIR

if str(EXISTING_BRIEFREADY_DIR) not in sys.path:
    sys.path.insert(0, str(EXISTING_BRIEFREADY_DIR))

from analyzer import format_brief_as_text  # type: ignore  # noqa: E402
from docx_generator import generate_brief_docx  # type: ignore  # noqa: E402
from pdf_generator import generate_brief_pdf  # type: ignore  # noqa: E402


def export_pdf(brief: Dict[str, Any], project_uid: str = "") -> bytes:
    return generate_brief_pdf(brief, project_uid=project_uid)


def export_docx(brief: Dict[str, Any], project_uid: str = "") -> bytes:
    return generate_brief_docx(brief, project_uid=project_uid)


def export_txt(brief: Dict[str, Any]) -> bytes:
    return format_brief_as_text(brief).encode("utf-8")


def export_markdown(brief: Dict[str, Any], project_uid: str = "") -> bytes:
    s = brief.get("project_summary", {})
    lines = [
        f"# {brief.get('project_title', brief.get('project_name', 'Project Brief'))}",
        "",
        f"> **BriefReady AI** — *Smart Briefs. Clear Directions.*  ",
        f"> **Project ID:** `{project_uid or 'N/A'}` | **Category:** {brief.get('project_category', 'To be confirmed')} | "
        f"**Status:** `{brief.get('approval_status', 'Draft')}`  ",
        f"> **Completeness Score:** {brief.get('completeness', {}).get('score', 0)}% | "
        f"**Quality Score:** {brief.get('quality_score', 0)}% | "
        f"**Engine:** {brief.get('engine_mode', 'Rule-Based Engine')}",
        "",
        "## Overview",
        s.get("what_client_wants", "To be confirmed"),
        "",
        f"- **Budget:** {s.get('budget', 'To be confirmed')}",
        f"- **Deadline:** {s.get('deadline', 'To be confirmed')}",
        f"- **Platform:** {s.get('platform', 'To be confirmed')}",
        f"- **Target Audience:** {brief.get('target_audience', 'To be confirmed')}",
        "",
        "## Problem Statement",
        brief.get("problem_statement", "To be confirmed"),
        "",
        "## Objectives",
        *[f"- {o}" for o in brief.get("objectives", [])],
        "",
        "## Confirmed Requirements",
    ]
    reqs = brief.get("confirmed_requirements", [])
    if reqs:
        lines.extend(
            f"- **`{r.get('id', 'REQ')}`** ({r.get('category', '')}) — {r.get('requirement', '')}  \n  *Source:* \"{r.get('original_sentence', '')}\""
            for r in reqs
        )
    else:
        lines.append("- *No confirmed requirements extracted yet.*")

    lines.extend(["", "## Functional & Non-Functional Requirements"])
    for n in brief.get("non_functional_requirements", []):
        lines.append(f"- **[{n.get('category', 'NFR')}]** {n.get('requirement', '')} *({n.get('status', '')})*")

    lines.extend(["", "## Unclear / Ambiguous Statements"])
    for v in brief.get("vague_statements", []):
        lines.append(f"- **\"{v.get('term', '')}\"** — {v.get('reason', '')} *(Clarify: {v.get('clarification_needed', '')})*")

    lines.extend(["", "## Missing Information & Decisions Required"])
    for m in brief.get("missing_information", []):
        lines.append(f"- **{m.get('category', '')}** `[{m.get('status', 'To be confirmed')}]` — {m.get('reason', '')}")
    for d in brief.get("decisions_required", []):
        lines.append(f"- **`{d.get('id', 'DEC')}`** {d.get('decision', '')} `[{d.get('status', 'To be confirmed')}]`")

    lines.extend(["", "## Technology Suggestions *(Not Confirmed)*"])
    for t in brief.get("technology_suggestions", []):
        lines.append(f"- **{t.get('layer', '')}:** {t.get('suggestion', '')} *({t.get('status', '')})*")

    lines.extend(["", "## Risks & Dependencies"])
    for r in brief.get("risks", []):
        lines.append(f"- **[{r.get('severity', 'Medium')}]** {r.get('risk', '')} — *Mitigation:* {r.get('mitigation', '')}")
    for dep in brief.get("dependencies", []):
        lines.append(f"- Dependency: {dep}")

    lines.extend(["", "## Acceptance Criteria"])
    for ac in brief.get("acceptance_criteria", []):
        lines.append(f"- [ ] {ac}")

    lines.extend(["", "## Implementation Roadmap"])
    for p in brief.get("roadmap", []):
        lines.append(f"- **{p.get('phase', '')}:** {p.get('focus', '')} *({p.get('status', '')})*")

    lines.extend([
        "",
        "## Original Client Request (Verbatim)",
        "```text",
        brief.get("original_request", ""),
        "```",
        "",
        "---",
        "*Notice: BriefReady AI suggestions require human review and approval before use.*",
    ])
    return "\n".join(lines).encode("utf-8")
