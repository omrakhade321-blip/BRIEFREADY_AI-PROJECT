"""Professional PDF export generator for BriefReady using ReportLab."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Brand Palette
NAVY_DARK = colors.HexColor("#0B1224")
NAVY_MID = colors.HexColor("#172347")
BLUE_ACCENT = colors.HexColor("#3B82F6")
PURPLE_ACCENT = colors.HexColor("#7C3AED")
INDIGO_SOFT = colors.HexColor("#EEF2FF")
SLATE_BG = colors.HexColor("#F8FAFC")
SLATE_BORDER = colors.HexColor("#CBD5E1")
TEXT_DARK = colors.HexColor("#0F172A")
TEXT_MUTED = colors.HexColor("#475569")

GREEN_TEXT = colors.HexColor("#065F46")
GREEN_BG = colors.HexColor("#D1FAE5")
AMBER_TEXT = colors.HexColor("#92400E")
AMBER_BG = colors.HexColor("#FEF3C7")
ROSE_TEXT = colors.HexColor("#9F1239")
ROSE_BG = colors.HexColor("#FFE4E6")
VIOLET_TEXT = colors.HexColor("#5B21B6")
VIOLET_BG = colors.HexColor("#EDE9FE")


def _safe_text(val: Any) -> str:
    """Convert text safely for built-in PDF Helvetica font (replace unsupported Unicode symbols)."""
    if val is None:
        return ""
    s = str(val)
    replacements = {
        "\u20b9": "Rs. ",   # ₹
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2022": "*",
        "\u2026": "...",
        "\u00a0": " ",
        "\u20ac": "EUR ",
        "\u00a3": "GBP ",
    }
    for bad, good in replacements.items():
        s = s.replace(bad, good)
    # Escape XML entities for ReportLab Paragraphs
    return escape(s).replace("\n", "<br/>")


def _styles() -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "brand": ParagraphStyle(
            "Brand",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=20,
            textColor=colors.white,
            leading=24,
            spaceAfter=2,
        ),
        "tagline": ParagraphStyle(
            "Tagline",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            textColor=colors.HexColor("#C7D2FE"),
            leading=12,
        ),
        "doc_title": ParagraphStyle(
            "DocTitle",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=14,
            textColor=TEXT_DARK,
            spaceBefore=6,
            spaceAfter=4,
        ),
        "section": ParagraphStyle(
            "Section",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11.5,
            textColor=NAVY_MID,
            spaceBefore=12,
            spaceAfter=5,
            leading=14,
        ),
        "body": ParagraphStyle(
            "Body",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            textColor=TEXT_DARK,
            leading=12.5,
            spaceAfter=3,
        ),
        "body_small": ParagraphStyle(
            "BodySmall",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.2,
            textColor=TEXT_DARK,
            leading=11,
        ),
        "muted": ParagraphStyle(
            "Muted",
            parent=base["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=8,
            textColor=TEXT_MUTED,
            leading=10.5,
        ),
        "th": ParagraphStyle(
            "TH",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.2,
            textColor=colors.white,
            leading=10.5,
        ),
        "label": ParagraphStyle(
            "Label",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.3,
            textColor=NAVY_MID,
            leading=11,
        ),
        "center_bold": ParagraphStyle(
            "CenterBold",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            alignment=TA_CENTER,
            textColor=TEXT_DARK,
        ),
    }


def _page_footer(canvas, doc):
    canvas.saveState()
    width, height = A4
    canvas.setStrokeColor(SLATE_BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(16 * mm, 13 * mm, width - 16 * mm, 13 * mm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(TEXT_MUTED)
    canvas.drawString(
        16 * mm,
        8.5 * mm,
        "BriefReady - Smart Briefs. Clear Directions. | Team Code Warrior | Rule-Based Analysis",
    )
    canvas.drawRightString(width - 16 * mm, 8.5 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _styled_table(headers: Sequence[str], rows: List[List[Any]], col_widths: Sequence[float], header_bg=NAVY_MID) -> Table:
    st = _styles()
    data = [[Paragraph(_safe_text(h), st["th"]) for h in headers]] + rows
    tbl = Table(data, colWidths=list(col_widths), repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), header_bg),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SLATE_BG]),
                ("GRID", (0, 0), (-1, -1), 0.4, SLATE_BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return tbl


def generate_brief_pdf(brief: Dict[str, Any], project_uid: str = "") -> bytes:
    """Generate a professionally styled PDF bytes payload from a BriefReady brief dictionary."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=18 * mm,
        title=f"BriefReady - {brief.get('project_name', 'Project Brief')}",
        author="BriefReady | Team Code Warrior",
    )

    st = _styles()
    usable_w = A4[0] - 32 * mm
    story: List[Any] = []

    # Header banner
    comp = brief.get("completeness", {})
    approval = brief.get("approval_status", "Draft")
    banner_data = [
        [
            Paragraph("BRIEFREADY", st["brand"]),
            Paragraph(
                f"<b>PROJECT BRIEF</b><br/>Status: {_safe_text(approval)}<br/>Completeness: {comp.get('score', 0)}%",
                ParagraphStyle("RightWhite", parent=st["tagline"], alignment=TA_RIGHT, textColor=colors.white),
            ),
        ],
        [
            Paragraph("Smart Briefs. Clear Directions.  |  Structured Project Brief Report", st["tagline"]),
            Paragraph(
                _safe_text(project_uid or brief.get("analyzed_at", "")),
                ParagraphStyle("RightSoft", parent=st["tagline"], alignment=TA_RIGHT, fontSize=8),
            ),
        ],
    ]
    banner = Table(banner_data, colWidths=[usable_w * 0.68, usable_w * 0.32])
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY_DARK),
                ("LINEBELOW", (0, 1), (-1, 1), 2.5, PURPLE_ACCENT),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, 0), 11),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 10),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 8))

    # Project metadata strip
    summary = brief.get("project_summary", {})
    meta_tbl = Table(
        [
            [
                Paragraph(f"<b>Project:</b> {_safe_text(brief.get('project_name', 'Untitled Project Brief'))}", st["body_small"]),
                Paragraph(f"<b>Category:</b> {_safe_text(brief.get('project_category', 'To be confirmed'))}", st["body_small"]),
            ],
            [
                Paragraph(f"<b>Budget:</b> {_safe_text(summary.get('budget', 'To be confirmed'))}", st["body_small"]),
                Paragraph(f"<b>Deadline:</b> {_safe_text(summary.get('deadline', 'To be confirmed'))}", st["body_small"]),
            ],
            [
                Paragraph(f"<b>Platform:</b> {_safe_text(summary.get('platform', 'To be confirmed'))}", st["body_small"]),
                Paragraph(f"<b>Engine:</b> {_safe_text(brief.get('engine_mode', 'Rule-Based Python Engine'))}", st["body_small"]),
            ],
        ],
        colWidths=[usable_w * 0.5, usable_w * 0.5],
    )
    meta_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), INDIGO_SOFT),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C7D2FE")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(meta_tbl)
    story.append(Spacer(1, 6))

    # Review notice
    notice = Table(
        [[Paragraph(
            f"<b>Human Review Notice:</b> {_safe_text(brief.get('disclaimer', 'Generated suggestions require human review and approval before use.'))}",
            ParagraphStyle("Notice", parent=st["body_small"], textColor=AMBER_TEXT),
        )]],
        colWidths=[usable_w],
    )
    notice.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), AMBER_BG),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#F59E0B")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(notice)

    # Project Summary
    story.append(Paragraph("Project Summary", st["section"]))
    sum_rows = [
        [Paragraph("<b>What the Client Wants</b>", st["label"]), Paragraph(_safe_text(summary.get("what_client_wants", "To be confirmed")), st["body_small"])],
        [Paragraph("<b>Main Objective</b>", st["label"]), Paragraph(_safe_text(summary.get("main_objective", "To be confirmed")), st["body_small"])],
        [Paragraph("<b>Expected Outcome</b>", st["label"]), Paragraph(_safe_text(summary.get("expected_outcome", "To be confirmed")), st["body_small"])],
        [Paragraph("<b>Confirmed Scope</b>", st["label"]), Paragraph(_safe_text(summary.get("confirmed_scope", "To be confirmed")), st["body_small"])],
        [Paragraph("<b>Awaiting Confirmation</b>", st["label"]), Paragraph(_safe_text(summary.get("awaiting_confirmation", "To be confirmed")), st["body_small"])],
    ]
    sum_tbl = Table(sum_rows, colWidths=[usable_w * 0.28, usable_w * 0.72])
    sum_tbl.setStyle(
        TableStyle(
            [
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, SLATE_BG]),
                ("GRID", (0, 0), (-1, -1), 0.4, SLATE_BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(sum_tbl)
    story.append(
        Paragraph(
            f"Completeness Indicator: {comp.get('score', 0)}% ({_safe_text(comp.get('band', 'N/A'))}). "
            f"{_safe_text(comp.get('disclaimer', ''))}",
            st["muted"],
        )
    )

    # A. Confirmed Requirements
    story.append(Paragraph("A. Confirmed Requirements", st["section"]))
    reqs = brief.get("confirmed_requirements", [])
    if reqs:
        req_rows = [
            [
                Paragraph(_safe_text(r.get("id", "")), st["body_small"]),
                Paragraph(_safe_text(r.get("requirement", "")), st["body_small"]),
                Paragraph(_safe_text(r.get("original_sentence", "")), st["muted"]),
                Paragraph(_safe_text(r.get("category", "")), st["body_small"]),
                Paragraph(_safe_text(r.get("status", "Confirmed")), ParagraphStyle("G", parent=st["body_small"], textColor=GREEN_TEXT, fontName="Helvetica-Bold")),
            ]
            for r in reqs
        ]
        story.append(
            _styled_table(
                ["ID", "Requirement", "Original Sentence", "Category", "Status"],
                req_rows,
                [usable_w * 0.10, usable_w * 0.28, usable_w * 0.34, usable_w * 0.16, usable_w * 0.12],
                header_bg=colors.HexColor("#065F46"),
            )
        )
    else:
        story.append(Paragraph("No confirmed requirements extracted. Clarify scope with the client.", st["muted"]))

    # B. Unclear / Vague Statements
    story.append(Paragraph("B. Unclear / Vague Statements", st["section"]))
    vags = brief.get("vague_statements", [])
    if vags:
        vag_rows = [
            [
                Paragraph(f"<b>\"{_safe_text(v.get('term', ''))}\"</b>", ParagraphStyle("A", parent=st["body_small"], textColor=AMBER_TEXT)),
                Paragraph(_safe_text(v.get("original_wording", "")), st["muted"]),
                Paragraph(_safe_text(v.get("reason", "")), st["body_small"]),
                Paragraph(_safe_text(v.get("clarification_needed", "")), st["body_small"]),
            ]
            for v in vags
        ]
        story.append(
            _styled_table(
                ["Vague Term", "Original Wording", "Why Unclear", "Clarification Needed"],
                vag_rows,
                [usable_w * 0.16, usable_w * 0.28, usable_w * 0.26, usable_w * 0.30],
                header_bg=colors.HexColor("#B45309"),
            )
        )
    else:
        story.append(Paragraph("No common vague words detected in this request.", st["muted"]))

    # C. Missing Information
    story.append(Paragraph("C. Missing Information", st["section"]))
    miss = brief.get("missing_information", [])
    if miss:
        miss_rows = [
            [
                Paragraph(f"<b>{_safe_text(m.get('category', ''))}</b>", st["body_small"]),
                Paragraph(_safe_text(m.get("importance", "Medium")), st["center_bold"]),
                Paragraph(_safe_text(m.get("reason", "")), st["body_small"]),
                Paragraph(_safe_text(m.get("status", "To be confirmed")), ParagraphStyle("R", parent=st["body_small"], textColor=ROSE_TEXT, fontName="Helvetica-Bold")),
            ]
            for m in miss
        ]
        story.append(
            _styled_table(
                ["Category", "Importance", "Observation", "Status"],
                miss_rows,
                [usable_w * 0.22, usable_w * 0.12, usable_w * 0.48, usable_w * 0.18],
                header_bg=colors.HexColor("#9F1239"),
            )
        )
    else:
        story.append(Paragraph("No major missing project categories flagged.", st["muted"]))

    # D. Decisions Still Required
    story.append(Paragraph("D. Decisions Still Required", st["section"]))
    decs = brief.get("decisions_required", [])
    if decs:
        dec_rows = [
            [
                Paragraph(_safe_text(d.get("id", "")), st["body_small"]),
                Paragraph(_safe_text(d.get("category", "")), st["body_small"]),
                Paragraph(_safe_text(d.get("decision", "")), st["body_small"]),
                Paragraph(_safe_text(d.get("status", "To be confirmed")), ParagraphStyle("V", parent=st["body_small"], textColor=VIOLET_TEXT, fontName="Helvetica-Bold")),
            ]
            for d in decs
        ]
        story.append(
            _styled_table(
                ["ID", "Area", "Decision Required", "Status"],
                dec_rows,
                [usable_w * 0.10, usable_w * 0.19, usable_w * 0.53, usable_w * 0.18],
                header_bg=colors.HexColor("#5B21B6"),
            )
        )
    else:
        story.append(Paragraph("No pending pre-development decisions listed.", st["muted"]))

    # E. Original Client Request
    story.append(Paragraph("E. Original Client Request (Exact Verbatim)", st["section"]))
    orig_box = Table(
        [[Paragraph(_safe_text(brief.get("original_request", "")), st["body"])]],
        colWidths=[usable_w],
    )
    orig_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SLATE_BG),
                ("LINEBEFORE", (0, 0), (0, -1), 3.5, BLUE_ACCENT),
                ("BOX", (0, 0), (-1, -1), 0.4, SLATE_BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(orig_box)

    # F. Deliverables Checklist
    story.append(Paragraph("F. Deliverables Checklist", st["section"]))
    delivs = brief.get("deliverables", [])
    if delivs:
        del_rows = [
            [
                Paragraph("[X]" if d.get("checked") else "[  ]", st["center_bold"]),
                Paragraph(_safe_text(d.get("task", "")), st["body_small"]),
                Paragraph(_safe_text(d.get("status", "To be confirmed")), st["body_small"]),
                Paragraph(_safe_text(d.get("reference", "")), st["muted"]),
            ]
            for d in delivs
        ]
        story.append(
            _styled_table(
                ["Done", "Deliverable Task", "Status", "Supporting Reference"],
                del_rows,
                [usable_w * 0.08, usable_w * 0.34, usable_w * 0.20, usable_w * 0.38],
                header_bg=NAVY_MID,
            )
        )

    # G. Client Questions
    story.append(Paragraph("G. Questions to Ask the Client", st["section"]))
    qs = brief.get("client_questions", [])
    if qs:
        q_rows = [
            [
                Paragraph(_safe_text(q.get("id", "")), st["body_small"]),
                Paragraph(
                    f"<b>{_safe_text(q.get('priority', 'Medium'))}</b>",
                    ParagraphStyle(
                        "P",
                        parent=st["center_bold"],
                        textColor=ROSE_TEXT if q.get("priority") == "High" else (AMBER_TEXT if q.get("priority") == "Medium" else BLUE_ACCENT),
                    ),
                ),
                Paragraph(_safe_text(q.get("category", "")), st["body_small"]),
                Paragraph(_safe_text(q.get("question", "")), st["body_small"]),
            ]
            for q in qs
        ]
        story.append(
            _styled_table(
                ["ID", "Priority", "Category", "Question"],
                q_rows,
                [usable_w * 0.09, usable_w * 0.12, usable_w * 0.21, usable_w * 0.58],
                header_bg=colors.HexColor("#1E3A8A"),
            )
        )

    doc.build(story, onFirstPage=_page_footer, onLaterPages=_page_footer)
    return buffer.getvalue()


def generate_round2_submission_pdf(
    output_path: Path | str,
    test_summary: Dict[str, Any],
    screenshots: Optional[List[Dict[str, str]]] = None,
    logo_path: Optional[Path | str] = None,
) -> Path:
    """Build the comprehensive CodeOfDuty Hackathon Round 2 Submission PDF."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(target),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=18 * mm,
        title="BriefReady - CodeOfDuty Hackathon Round 2 Submission",
        author="Team Code Warrior",
    )
    st = _styles()
    usable_w = A4[0] - 32 * mm
    story: List[Any] = []

    # Cover Page
    cover_banner = Table(
        [
            [Paragraph("CODE OF DUTY HACKATHON  |  ROUND 2: THE BUILD", ParagraphStyle("Eyebrow", parent=st["tagline"], fontSize=9, textColor=colors.HexColor("#93C5FD")))],
            [Paragraph("BRIEFREADY", ParagraphStyle("CoverTitle", parent=st["brand"], fontSize=30, leading=34))],
            [Paragraph("Smart Project Brief Generator  |  \"Smart Briefs. Clear Directions.\"", ParagraphStyle("CoverSub", parent=st["tagline"], fontSize=12, textColor=colors.HexColor("#DDD6FE")))],
        ],
        colWidths=[usable_w],
    )
    cover_banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY_DARK),
                ("LINEBELOW", (0, 2), (-1, 2), 4, PURPLE_ACCENT),
                ("LEFTPADDING", (0, 0), (-1, -1), 18),
                ("RIGHTPADDING", (0, 0), (-1, -1), 18),
                ("TOPPADDING", (0, 0), (-1, 0), 22),
                ("BOTTOMPADDING", (0, 2), (-1, 2), 20),
            ]
        )
    )
    story.append(cover_banner)
    story.append(Spacer(1, 18))

    if logo_path and Path(logo_path).exists():
        img = Image(str(logo_path), width=2.8 * inch, height=0.85 * inch, kind="proportional")
        img.hAlign = "CENTER"
        story.append(img)
        story.append(Spacer(1, 14))

    team_tbl = _styled_table(
        ["Submission Field", "Details"],
        [
            [Paragraph("<b>Project Title</b>", st["label"]), Paragraph("BriefReady - Smart Project Brief Generator", st["body"])],
            [Paragraph("<b>Team Name</b>", st["label"]), Paragraph("Code Warrior", st["body"])],
            [Paragraph("<b>Team Leader</b>", st["label"]), Paragraph("Anshuka Fande", st["body"])],
            [Paragraph("<b>Team Members</b>", st["label"]), Paragraph("Anshuka Fande, Tanuja Makde, Om Rakhade", st["body"])],
            [Paragraph("<b>Hackathon Round</b>", st["label"]), Paragraph("Round 2 - The Build (Functional Working Product)", st["body"])],
            [Paragraph("<b>Core Engine</b>", st["label"]), Paragraph("Python Rule-Based Requirement Analysis Engine (Zero Paid APIs, Zero LLM Claims)", st["body"])],
            [Paragraph("<b>Submission Date</b>", st["label"]), Paragraph("December 2026", st["body"])],
        ],
        [usable_w * 0.32, usable_w * 0.68],
        header_bg=NAVY_MID,
    )
    story.append(team_tbl)
    story.append(Spacer(1, 18))

    toc_box = Table(
        [[Paragraph(
            "<b>Document Contents</b><br/>"
            "1. Project Introduction &nbsp;&nbsp;|&nbsp;&nbsp; 2. Problem Statement &nbsp;&nbsp;|&nbsp;&nbsp; 3. Proposed Solution<br/>"
            "4. Target Users &nbsp;&nbsp;|&nbsp;&nbsp; 5. System Architecture &nbsp;&nbsp;|&nbsp;&nbsp; 6. Technology Stack<br/>"
            "7. Complete Workflow &nbsp;&nbsp;|&nbsp;&nbsp; 8. Implemented Features vs. Planned &nbsp;&nbsp;|&nbsp;&nbsp; 9. Actual App Screenshots<br/>"
            "10. Testing Results &nbsp;&nbsp;|&nbsp;&nbsp; 11. Privacy and Security &nbsp;&nbsp;|&nbsp;&nbsp; 12. Changes from Round 1<br/>"
            "13. Current Limitations &nbsp;&nbsp;|&nbsp;&nbsp; 14. Round 3 Future Scope &nbsp;&nbsp;|&nbsp;&nbsp; 15. Team Information",
            ParagraphStyle("TOC", parent=st["body_small"], leading=13.5, textColor=NAVY_MID),
        )]],
        colWidths=[usable_w],
    )
    toc_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), INDIGO_SOFT),
                ("BOX", (0, 0), (-1, -1), 0.7, BLUE_ACCENT),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.append(toc_box)
    story.append(PageBreak())

    # 1. Introduction
    story.append(Paragraph("1. Project Introduction", st["section"]))
    story.append(Paragraph(
        "BriefReady is a smart, web-based project brief generation application designed to eliminate requirement ambiguity "
        "before software development begins. Instead of relying on paid external AI APIs or mandatory accounts, BriefReady uses "
        "a transparent, deterministic Python analysis engine to inspect actual client text, separate facts from vague wishes, "
        "flag missing information as 'To be confirmed', and produce an editable, exportable, and review-ready project brief.",
        st["body"],
    ))

    # 2. Problem Statement
    story.append(Paragraph("2. Problem Statement", st["section"]))
    story.append(Paragraph(
        "Clients frequently describe software ideas using unclear, incomplete, or subjective language such as 'build a modern "
        "website quickly that is attractive and easy to use'. This creates misunderstandings between clients, developers, and "
        "project managers, leading to missed deadlines, scope creep, hidden costs, and rework.",
        st["body"],
    ))

    # 3. Proposed Solution
    story.append(Paragraph("3. Proposed Solution", st["section"]))
    story.append(Paragraph(
        "BriefReady converts raw, unstructured project requests into seven clearly separated, traceable brief sections: "
        "(1) Confirmed Requirements backed by exact original sentences, (2) Unclear or Vague Statements with inline highlighting, "
        "(3) Missing Information marked 'To be confirmed', (4) Decisions Still Required prior to development, "
        "(5) Verbatim Original Client Request, (6) Editable Deliverables Checklist, and (7) Prioritized Questions to Ask the Client, "
        "alongside an executive Project Summary and transparent Completeness Indicator.",
        st["body"],
    ))

    # 4. Target Users
    story.append(Paragraph("4. Target Users", st["section"]))
    story.append(Paragraph(
        "Clients and Business Owners  |  Software Developers  |  Project Managers  |  "
        "College Students & Hackathon Teams  |  Freelancers  |  Software Development Agencies",
        st["body"],
    ))

    # 5. System Architecture
    story.append(Paragraph("5. System Architecture", st["section"]))
    arch_tbl = _styled_table(
        ["Layer", "Module", "Responsibility"],
        [
            [Paragraph("Presentation Layer", st["label"]), Paragraph("app.py + assets/style.css", st["body_small"]), Paragraph("Responsive 6-page Streamlit SaaS UI with glassmorphism dark navy theme, interactive editors, and clipboard copy widget.", st["body_small"])],
            [Paragraph("Analysis Engine", st["label"]), Paragraph("analyzer.py", st["body_small"]), Paragraph("10+ reusable functions: preprocessing, sentence splitting, regex extraction, keyword taxonomy, vague detection, missing info, decisions, deliverables, deduplication, summary.", st["body_small"])],
            [Paragraph("Persistence Layer", st["label"]), Paragraph("database.py + data/briefready.db", st["body_small"]), Paragraph("SQLite storage with parameterized queries, search/filter, draft/reviewed/approved lifecycle, timestamps.", st["body_small"])],
            [Paragraph("Export Layer", st["label"]), Paragraph("pdf_generator.py + docx_generator.py", st["body_small"]), Paragraph("Generates branded PDF (ReportLab), DOCX (python-docx), and clean TXT documents from edited briefs.", st["body_small"])],
            [Paragraph("Testing & QA", st["label"]), Paragraph("tests/test_analyzer.py + test_database.py", st["body_small"]), Paragraph("Automated pytest test suite covering 24 diverse project requests plus full SQLite CRUD and security checks.", st["body_small"])],
        ],
        [usable_w * 0.22, usable_w * 0.26, usable_w * 0.52],
    )
    story.append(arch_tbl)

    # 6. Technology Stack
    story.append(Paragraph("6. Technology Stack", st["section"]))
    stack_tbl = _styled_table(
        ["Category", "Technology", "Purpose"],
        [
            [Paragraph("Frontend", st["label"]), Paragraph("HTML5, CSS3, Custom Streamlit Theme", st["body_small"]), Paragraph("Responsive dark navy UI, glassmorphism cards, category badges, vague-word highlighting.", st["body_small"])],
            [Paragraph("Framework", st["label"]), Paragraph("Python Streamlit (>=1.36)", st["body_small"]), Paragraph("Multi-page interactive web application with instant reactivity.", st["body_small"])],
            [Paragraph("Backend & NLP", st["label"]), Paragraph("Python 3.12, RegEx, Rule-Based Engine, Optional spaCy", st["body_small"]), Paragraph("Transparent deterministic text processing without paid APIs or LLM claims.", st["body_small"])],
            [Paragraph("Database", st["label"]), Paragraph("SQLite 3 (WAL mode)", st["body_small"]), Paragraph("Local persistent project history surviving restarts.", st["body_small"])],
            [Paragraph("Exports", st["label"]), Paragraph("ReportLab (PDF), python-docx (DOCX), TXT", st["body_small"]), Paragraph("Formatted, shareable project brief downloads.", st["body_small"])],
            [Paragraph("Testing", st["label"]), Paragraph("pytest + Python unittest", st["body_small"]), Paragraph("Automated validation of analysis accuracy, edge cases, and persistence.", st["body_small"])],
        ],
        [usable_w * 0.20, usable_w * 0.30, usable_w * 0.50],
    )
    story.append(stack_tbl)

    # 7. Complete Workflow
    story.append(Paragraph("7. Complete Application Workflow", st["section"]))
    wf_tbl = _styled_table(
        ["Step", "Action", "Outcome"],
        [
            [Paragraph("1", st["center_bold"]), Paragraph("Paste Project Request", st["label"]), Paragraph("User enters optional project name/category and raw client request (or loads 1 of 3 samples).", st["body_small"])],
            [Paragraph("2", st["center_bold"]), Paragraph("Validate & Analyze", st["label"]), Paragraph("Validates text safety/length, runs analyzer.py, highlights vague terms, extracts facts via regex.", st["body_small"])],
            [Paragraph("3", st["center_bold"]), Paragraph("Inspect Structured Brief", st["label"]), Paragraph("Reviews 7 structured sections with evidence traceability and completeness indicator.", st["body_small"])],
            [Paragraph("4", st["center_bold"]), Paragraph("Edit & Customize", st["label"]), Paragraph("Edits requirements, vague notes, decisions, questions, summary, and deliverables checklist.", st["body_small"])],
            [Paragraph("5", st["center_bold"]), Paragraph("Human Review & Approve", st["label"]), Paragraph("Marks Draft -> Reviewed -> Approved explicitly before saving/using.", st["body_small"])],
            [Paragraph("6", st["center_bold"]), Paragraph("Save, Copy & Export", st["label"]), Paragraph("Persists in SQLite, copies full brief or section, exports as PDF, DOCX, or TXT.", st["body_small"])],
        ],
        [usable_w * 0.08, usable_w * 0.27, usable_w * 0.65],
    )
    story.append(wf_tbl)

    # 8. Implemented Features vs Planned
    story.append(Paragraph("8. Implemented Features vs. Planned Features", st["section"]))
    feat_tbl = _styled_table(
        ["Feature", "Status", "Notes"],
        [
            [Paragraph("Rule-based requirement & vague word analyzer (analyzer.py)", st["body_small"]), Paragraph("IMPLEMENTED", ParagraphStyle("I", parent=st["body_small"], textColor=GREEN_TEXT, fontName="Helvetica-Bold")), Paragraph("10+ reusable functions, 50+ vague terms, regex extractors", st["body_small"])],
            [Paragraph("Original request preservation & inline vague highlighting", st["body_small"]), Paragraph("IMPLEMENTED", ParagraphStyle("I2", parent=st["body_small"], textColor=GREEN_TEXT, fontName="Helvetica-Bold")), Paragraph("HTML-escaped safe rendering", st["body_small"])],
            [Paragraph("Context-aware Missing Info & Decisions Required", st["body_small"]), Paragraph("IMPLEMENTED", ParagraphStyle("I3", parent=st["body_small"], textColor=GREEN_TEXT, fontName="Helvetica-Bold")), Paragraph("Unknown fields strictly labeled 'To be confirmed'", st["body_small"])],
            [Paragraph("Prioritized Client Questions & Duplicate Detection", st["body_small"]), Paragraph("IMPLEMENTED", ParagraphStyle("I4", parent=st["body_small"], textColor=GREEN_TEXT, fontName="Helvetica-Bold")), Paragraph("High / Medium / Low priorities with Jaccard deduplication", st["body_small"])],
            [Paragraph("Editable sections, Deliverables checklist & Human Approval", st["body_small"]), Paragraph("IMPLEMENTED", ParagraphStyle("I5", parent=st["body_small"], textColor=GREEN_TEXT, fontName="Helvetica-Bold")), Paragraph("Draft -> Reviewed -> Approved workflow", st["body_small"])],
            [Paragraph("SQLite Project History (Save/Open/Edit/Delete/Search)", st["body_small"]), Paragraph("IMPLEMENTED", ParagraphStyle("I6", parent=st["body_small"], textColor=GREEN_TEXT, fontName="Helvetica-Bold")), Paragraph("Persistent storage in data/briefready.db", st["body_small"])],
            [Paragraph("PDF, DOCX, TXT exports & Copy buttons", st["body_small"]), Paragraph("IMPLEMENTED", ParagraphStyle("I7", parent=st["body_small"], textColor=GREEN_TEXT, fontName="Helvetica-Bold")), Paragraph("Complete brief & individual section copy", st["body_small"])],
            [Paragraph("Multilingual AI/LLM understanding (English/Marathi/Hinglish)", st["body_small"]), Paragraph("PLANNED (R3)", ParagraphStyle("P1", parent=st["body_small"], textColor=VIOLET_TEXT, fontName="Helvetica-Bold")), Paragraph("Modular hook prepared in analyzer.py", st["body_small"])],
            [Paragraph("Live client share links & revision collaboration", st["body_small"]), Paragraph("PLANNED (R3)", ParagraphStyle("P2", parent=st["body_small"], textColor=VIOLET_TEXT, fontName="Helvetica-Bold")), Paragraph("Scheduled for Round 3 product expansion", st["body_small"])],
            [Paragraph("PM tool task sync (Jira/Trello/Slack)", st["body_small"]), Paragraph("PLANNED (R3)", ParagraphStyle("P3", parent=st["body_small"], textColor=VIOLET_TEXT, fontName="Helvetica-Bold")), Paragraph("Convert approved briefs into tracked tasks", st["body_small"])],
        ],
        [usable_w * 0.44, usable_w * 0.18, usable_w * 0.38],
    )
    story.append(feat_tbl)

    # 9. Screenshots
    if screenshots:
        story.append(PageBreak())
        story.append(Paragraph("9. Screenshots of Actual Working Application", st["section"]))
        for shot in screenshots:
            p = Path(shot.get("path", ""))
            if p.exists():
                story.append(
                    KeepTogether([
                        Paragraph(f"<b>{_safe_text(shot.get('caption', p.name))}</b>", st["label"]),
                        Spacer(1, 3),
                        Image(str(p), width=usable_w, height=3.35 * inch, kind="proportional"),
                        Spacer(1, 8),
                    ])
                )
    else:
        story.append(Paragraph("9. Screenshots of Actual Working Application", st["section"]))
        story.append(Paragraph("See documentation screenshots folder for captured application views.", st["muted"]))

    # 10. Testing Results
    story.append(Paragraph("10. Testing Results (Actual Automated Outcomes)", st["section"]))
    t_total = test_summary.get("total", 0)
    t_passed = test_summary.get("passed", 0)
    t_failed = test_summary.get("failed", 0)
    story.append(
        _styled_table(
            ["Metric", "Actual Result"],
            [
                [Paragraph("Total Automated Test Cases", st["label"]), Paragraph(str(t_total), st["body"])],
                [Paragraph("Passed Test Cases", st["label"]), Paragraph(str(t_passed), ParagraphStyle("TP", parent=st["body"], textColor=GREEN_TEXT, fontName="Helvetica-Bold"))],
                [Paragraph("Failed Test Cases", st["label"]), Paragraph(str(t_failed), ParagraphStyle("TF", parent=st["body"], textColor=ROSE_TEXT if t_failed else GREEN_TEXT, fontName="Helvetica-Bold"))],
                [Paragraph("Observed Issues / Notes", st["label"]), Paragraph(_safe_text(test_summary.get("notes", "See documentation/testing_report.md for full case-by-case outcomes.")), st["body_small"])],
            ],
            [usable_w * 0.35, usable_w * 0.65],
        )
    )

    # 11. Privacy and Security
    story.append(Paragraph("11. Privacy and Security", st["section"]))
    story.append(Paragraph(
        "- Safe Input Handling & Validation: Rejects empty, punctuation-only, or oversized inputs (20,000-character limit).<br/>"
        "- XSS Protection: Original user text is HTML-escaped before vague-word highlighting.<br/>"
        "- SQL Injection Protection: All SQLite queries use parameterized placeholders (`?`).<br/>"
        "- Zero External Data Transmission: Processing runs locally without paid APIs, keys, or tracking.<br/>"
        "- Human Oversight Notice: All generated briefs display an explicit disclaimer requiring user review and approval.",
        st["body"],
    ))

    # 12. Changes from Round 1
    story.append(Paragraph("12. Changes from Round 1", st["section"]))
    story.append(Paragraph(
        "- Converted the Round 1 conceptual plan into a fully functional multi-page Streamlit web application.<br/>"
        "- Implemented the complete end-to-end input -> analysis -> edit -> approve -> export workflow.<br/>"
        "- Added requirement traceability linking every confirmed item back to its exact original sentence.<br/>"
        "- Added original verbatim request preservation and inline vague-word highlighting.<br/>"
        "- Added context-aware missing information detection and prioritized, deduplicated client questions.<br/>"
        "- Added editable deliverables checklist, full SQLite project history, PDF/DOCX/TXT exports, and clipboard copy.<br/>"
        "- Built and executed systematic automated tests (analyzer + database).",
        st["body"],
    ))

    # 13. Current Limitations
    story.append(Paragraph("13. Current Limitations", st["section"]))
    story.append(Paragraph(
        "- Rule-based analysis excels at explicit keyword/pattern extraction but cannot fully interpret deep sarcasm, "
        "implied business jargon, or mixed-language prose without advanced NLP.<br/>"
        "- Primary language coverage is currently English (Marathi/Hinglish planned in Round 3).<br/>"
        "- Single-user local SQLite deployment (multi-user shared workspaces planned in Round 3).<br/>"
        "- Does not perform automated effort/cost estimation; budgets and deadlines come strictly from client input or 'To be confirmed'.",
        st["body"],
    ))

    # 14. Round 3 Future Improvements
    story.append(Paragraph("14. Round 3 Future Scope", st["section"]))
    r3_tbl = _styled_table(
        ["Improvement", "Description"],
        [
            [Paragraph("1. Advanced AI & Multilingual Understanding", st["label"]), Paragraph("Integrate optional hybrid AI/NLP models supporting English, Marathi, and Hinglish requests for deeper contextual requirement reasoning and smarter follow-up questions.", st["body_small"])],
            [Paragraph("2. Collaboration & Client Approval Portal", st["label"]), Paragraph("Secure shareable brief links allowing clients to answer open questions inline, approve individual requirements, comment, and track revision history.", st["body_small"])],
            [Paragraph("3. Smart Project Management Integration", st["label"]), Paragraph("Automatically convert approved requirements and deliverables into structured tasks with owners, milestones, and export/sync to Jira, Trello, Notion, or Slack.", st["body_small"])],
        ],
        [usable_w * 0.34, usable_w * 0.66],
        header_bg=PURPLE_ACCENT,
    )
    story.append(r3_tbl)

    # 15. Team Information
    story.append(Paragraph("15. Team Information", st["section"]))
    story.append(
        _styled_table(
            ["Role", "Name", "Project"],
            [
                [Paragraph("Team Leader", st["label"]), Paragraph("Anshuka Fande", st["body"]), Paragraph("BriefReady - Smart Project Brief Generator", st["body"])],
                [Paragraph("Team Member", st["label"]), Paragraph("Tanuja Makde", st["body"]), Paragraph("Team Code Warrior", st["body"])],
                [Paragraph("Team Member", st["label"]), Paragraph("Om Rakhade", st["body"]), Paragraph("CodeOfDuty Hackathon - Round 2", st["body"])],
            ],
            [usable_w * 0.24, usable_w * 0.30, usable_w * 0.46],
            header_bg=NAVY_DARK,
        )
    )

    doc.build(story, onFirstPage=_page_footer, onLaterPages=_page_footer)
    return target
