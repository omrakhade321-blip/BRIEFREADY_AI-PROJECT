"""Professional DOCX export generator for BriefReady using python-docx."""

from __future__ import annotations

import io
from typing import Any, Dict, List, Sequence

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

NAVY_HEX = "0B1224"
INDIGO_HEX = "172347"
SOFT_BG_HEX = "F1F5F9"
INDIGO_SOFT_HEX = "EEF2FF"
AMBER_BG_HEX = "FEF3C7"


def _set_cell_bg(cell, hex_color: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=80, bottom=80, left=110, right=110) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _set_left_border(cell, hex_color: str, sz: str = "24") -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{hex_color}"/>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        f"</w:tcBorders>"
    )
    tcPr.append(tcBorders)


def _add_section_heading(doc: Document, title: str, color_rgb=(23, 35, 71)) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(title)
    run.bold = True
    run.font.size = Pt(12)
    run.font.color.rgb = RGBColor(*color_rgb)


def _add_styled_table(
    doc: Document,
    headers: Sequence[str],
    rows: List[List[str]],
    header_hex: str = INDIGO_HEX,
    col_widths_inches: Sequence[float] | None = None,
) -> None:
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"

    # Header row
    hdr_cells = tbl.rows[0].cells
    for idx, h in enumerate(headers):
        cell = hdr_cells[idx]
        _set_cell_bg(cell, header_hex)
        _set_cell_margins(cell, top=80, bottom=80, left=90, right=90)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run(str(h))
        run.bold = True
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(255, 255, 255)

    for r_idx, row_vals in enumerate(rows):
        cells = tbl.add_row().cells
        bg = SOFT_BG_HEX if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_vals):
            cell = cells[c_idx]
            _set_cell_bg(cell, bg)
            _set_cell_margins(cell, top=65, bottom=65, left=90, right=90)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            run = p.add_run(str(val or ""))
            run.font.size = Pt(8.8)
            run.font.color.rgb = RGBColor(15, 23, 42)

    if col_widths_inches:
        for row in tbl.rows:
            for idx, w in enumerate(col_widths_inches):
                row.cells[idx].width = Inches(w)


def generate_brief_docx(brief: Dict[str, Any], project_uid: str = "") -> bytes:
    """Generate a formatted DOCX document bytes payload from a BriefReady brief dictionary."""
    doc = Document()

    # Set narrow clean margins
    for section in doc.sections:
        section.top_margin = Inches(0.55)
        section.bottom_margin = Inches(0.6)
        section.left_margin = Inches(0.6)
        section.right_margin = Inches(0.6)

        footer = section.footer
        fp = footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fr = fp.add_run("BriefReady - Smart Briefs. Clear Directions. | Team Code Warrior | Rule-Based Analysis Engine")
        fr.font.size = Pt(7.5)
        fr.font.color.rgb = RGBColor(100, 116, 139)

    comp = brief.get("completeness", {})
    summary = brief.get("project_summary", {})

    # Dark Navy Banner
    banner = doc.add_table(rows=1, cols=2)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    c0, c1 = banner.rows[0].cells
    _set_cell_bg(c0, NAVY_HEX)
    _set_cell_bg(c1, NAVY_HEX)
    _set_cell_margins(c0, top=130, bottom=130, left=160, right=100)
    _set_cell_margins(c1, top=130, bottom=130, left=100, right=160)

    p0 = c0.paragraphs[0]
    p0.paragraph_format.space_after = Pt(2)
    r_brand = p0.add_run("BRIEFREADY")
    r_brand.bold = True
    r_brand.font.size = Pt(20)
    r_brand.font.color.rgb = RGBColor(255, 255, 255)
    p0b = c0.add_paragraph()
    p0b.paragraph_format.space_after = Pt(0)
    r_tag = p0b.add_run("Smart Briefs. Clear Directions.  |  Structured Project Brief")
    r_tag.font.size = Pt(9)
    r_tag.font.color.rgb = RGBColor(199, 210, 254)

    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_after = Pt(0)
    r_meta = p1.add_run(
        f"Status: {brief.get('approval_status', 'Draft')}\n"
        f"Completeness: {comp.get('score', 0)}%\n"
        f"{project_uid or brief.get('analyzed_at', '')}"
    )
    r_meta.bold = True
    r_meta.font.size = Pt(8.8)
    r_meta.font.color.rgb = RGBColor(224, 231, 255)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    # Metadata Grid
    meta_tbl = doc.add_table(rows=3, cols=2)
    meta_tbl.style = "Table Grid"
    meta_pairs = [
        (f"Project: {brief.get('project_name', 'Untitled Project Brief')}", f"Category: {brief.get('project_category', 'To be confirmed')}"),
        (f"Budget: {summary.get('budget', 'To be confirmed')}", f"Deadline: {summary.get('deadline', 'To be confirmed')}"),
        (f"Platform: {summary.get('platform', 'To be confirmed')}", f"Engine: {brief.get('engine_mode', 'Rule-Based Python Engine')}"),
    ]
    for r_idx, (left, right) in enumerate(meta_pairs):
        for c_idx, txt in enumerate((left, right)):
            cell = meta_tbl.rows[r_idx].cells[c_idx]
            _set_cell_bg(cell, INDIGO_SOFT_HEX)
            _set_cell_margins(cell, top=55, bottom=55, left=100, right=100)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            parts = txt.split(": ", 1)
            rb = p.add_run(parts[0] + ": ")
            rb.bold = True
            rb.font.size = Pt(8.8)
            rv = p.add_run(parts[1] if len(parts) > 1 else "")
            rv.font.size = Pt(8.8)

    # Human review notice
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    notice_tbl = doc.add_table(rows=1, cols=1)
    nc = notice_tbl.rows[0].cells[0]
    _set_cell_bg(nc, AMBER_BG_HEX)
    _set_cell_margins(nc, top=65, bottom=65, left=110, right=110)
    np = nc.paragraphs[0]
    np.paragraph_format.space_after = Pt(0)
    nb = np.add_run("Human Review Notice: ")
    nb.bold = True
    nb.font.size = Pt(8.5)
    nb.font.color.rgb = RGBColor(146, 64, 14)
    nt = np.add_run(brief.get("disclaimer", "Generated briefs are suggestions and must be reviewed and approved before use."))
    nt.font.size = Pt(8.5)
    nt.font.color.rgb = RGBColor(146, 64, 14)

    # Summary
    _add_section_heading(doc, "Project Summary")
    _add_styled_table(
        doc,
        ["Summary Dimension", "Details"],
        [
            ["What the Client Wants", summary.get("what_client_wants", "To be confirmed")],
            ["Main Objective", summary.get("main_objective", "To be confirmed")],
            ["Expected Outcome", summary.get("expected_outcome", "To be confirmed")],
            ["Confirmed Scope", summary.get("confirmed_scope", "To be confirmed")],
            ["Awaiting Confirmation", summary.get("awaiting_confirmation", "To be confirmed")],
        ],
        header_hex=INDIGO_HEX,
        col_widths_inches=[2.0, 5.2],
    )
    disc_p = doc.add_paragraph()
    disc_p.paragraph_format.space_before = Pt(3)
    dr = disc_p.add_run(f"Completeness Indicator: {comp.get('score', 0)}% ({comp.get('band', 'N/A')}). {comp.get('disclaimer', '')}")
    dr.italic = True
    dr.font.size = Pt(8)
    dr.font.color.rgb = RGBColor(71, 85, 105)

    # A. Confirmed Requirements
    _add_section_heading(doc, "A. Confirmed Requirements", color_rgb=(6, 95, 70))
    reqs = brief.get("confirmed_requirements", [])
    if reqs:
        _add_styled_table(
            doc,
            ["ID", "Requirement", "Original Sentence", "Category", "Status"],
            [
                [r.get("id", ""), r.get("requirement", ""), r.get("original_sentence", ""), r.get("category", ""), r.get("status", "Confirmed")]
                for r in reqs
            ],
            header_hex="065F46",
            col_widths_inches=[0.75, 2.05, 2.45, 1.15, 0.85],
        )
    else:
        doc.add_paragraph("No confirmed requirements extracted. Clarify scope with the client.")

    # B. Unclear / Vague Statements
    _add_section_heading(doc, "B. Unclear / Vague Statements", color_rgb=(180, 83, 9))
    vags = brief.get("vague_statements", [])
    if vags:
        _add_styled_table(
            doc,
            ["Vague Term", "Original Wording", "Why Unclear", "Clarification Needed"],
            [
                [f"\"{v.get('term', '')}\"", v.get("original_wording", ""), v.get("reason", ""), v.get("clarification_needed", "")]
                for v in vags
            ],
            header_hex="B45309",
            col_widths_inches=[1.15, 2.0, 1.9, 2.2],
        )
    else:
        doc.add_paragraph("No common vague terms detected.")

    # C. Missing Information
    _add_section_heading(doc, "C. Missing Information", color_rgb=(159, 18, 57))
    miss = brief.get("missing_information", [])
    if miss:
        _add_styled_table(
            doc,
            ["Category", "Importance", "Observation", "Status"],
            [
                [m.get("category", ""), m.get("importance", "Medium"), m.get("reason", ""), m.get("status", "To be confirmed")]
                for m in miss
            ],
            header_hex="9F1239",
            col_widths_inches=[1.6, 0.9, 3.45, 1.3],
        )
    else:
        doc.add_paragraph("No major missing project categories flagged.")

    # D. Decisions Still Required
    _add_section_heading(doc, "D. Decisions Still Required", color_rgb=(91, 33, 182))
    decs = brief.get("decisions_required", [])
    if decs:
        _add_styled_table(
            doc,
            ["ID", "Area", "Decision Required", "Status"],
            [
                [d.get("id", ""), d.get("category", ""), d.get("decision", ""), d.get("status", "To be confirmed")]
                for d in decs
            ],
            header_hex="5B21B6",
            col_widths_inches=[0.75, 1.4, 3.8, 1.3],
        )
    else:
        doc.add_paragraph("No pending decisions recorded.")

    # E. Original Client Request
    _add_section_heading(doc, "E. Original Client Request (Exact Verbatim)")
    orig_tbl = doc.add_table(rows=1, cols=1)
    oc = orig_tbl.rows[0].cells[0]
    _set_cell_bg(oc, SOFT_BG_HEX)
    _set_left_border(oc, "3B82F6", sz="24")
    _set_cell_margins(oc, top=90, bottom=90, left=130, right=110)
    op = oc.paragraphs[0]
    op.paragraph_format.space_after = Pt(0)
    orun = op.add_run(brief.get("original_request", ""))
    orun.font.size = Pt(9.2)
    orun.font.color.rgb = RGBColor(15, 23, 42)

    # F. Deliverables Checklist
    _add_section_heading(doc, "F. Deliverables Checklist")
    delivs = brief.get("deliverables", [])
    if delivs:
        _add_styled_table(
            doc,
            ["Done", "Deliverable Task", "Status", "Supporting Reference"],
            [
                ["[X]" if d.get("checked") else "[ ]", d.get("task", ""), d.get("status", "To be confirmed"), d.get("reference", "")]
                for d in delivs
            ],
            header_hex=INDIGO_HEX,
            col_widths_inches=[0.6, 2.45, 1.4, 2.8],
        )

    # G. Questions to Ask the Client
    _add_section_heading(doc, "G. Questions to Ask the Client", color_rgb=(30, 58, 138))
    qs = brief.get("client_questions", [])
    if qs:
        _add_styled_table(
            doc,
            ["ID", "Priority", "Category", "Question"],
            [
                [q.get("id", ""), q.get("priority", "Medium"), q.get("category", ""), q.get("question", "")]
                for q in qs
            ],
            header_hex="1E3A8A",
            col_widths_inches=[0.65, 0.85, 1.5, 4.25],
        )

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
