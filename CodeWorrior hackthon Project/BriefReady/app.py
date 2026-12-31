"""BriefReady - Smart Project Brief Generator (Streamlit Web Application).

Team Name: Code Warrior
Hackathon: CodeOfDuty Hackathon - Round 2: The Build
Engine: Transparent Python Rule-Based Requirement Analysis Engine (No paid APIs / No LLM claims)
"""

from __future__ import annotations

import copy
import html
import json
import time
from pathlib import Path
from typing import Any, Dict, List

import streamlit as st
import streamlit.components.v1 as components

from analyzer import (
    SPACY_AVAILABLE,
    analyze_project_request,
    format_brief_as_text,
    format_section_as_text,
    highlight_vague_text_html,
    validate_project_input,
)
from database import (
    delete_project,
    get_project,
    get_project_stats,
    init_db,
    list_projects,
    save_project,
    update_approval_status,
    update_project,
)
from docx_generator import generate_brief_docx
from pdf_generator import generate_brief_pdf

# ---------------------------------------------------------------------------
# Paths & Initialization
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
SAMPLES_PATH = BASE_DIR / "samples" / "sample_requests.json"
CSS_PATH = ASSETS_DIR / "style.css"
LOGO_PATH = ASSETS_DIR / "logo.png"

NAV_PAGES = [
    "Home",
    "Create Brief",
    "My Projects",
    "Sample Projects",
    "About BriefReady",
    "Help & Guidance",
]

NAV_LABELS = {
    "Home": "🏠  Home",
    "Create Brief": "✨  Create Brief",
    "My Projects": "🗂️  My Projects",
    "Sample Projects": "📚  Sample Projects",
    "About BriefReady": "💡  About BriefReady",
    "Help & Guidance": "❓  Help & Guidance",
}

PROJECT_CATEGORIES = [
    "",
    "E-commerce / Web Application",
    "Education / ERP Software",
    "EdTech / Web & Mobile Platform",
    "Business Website / Portfolio",
    "SaaS / Web Platform",
    "Mobile Application (Android/iOS)",
    "Healthcare / Clinic Management",
    "Finance / Billing / Inventory",
    "Backend API / Automation Tool",
    "College Mini / Final Year Project",
    "Other",
]

st.set_page_config(
    page_title="BriefReady — Smart Project Brief Generator",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_db()


def load_css() -> None:
    if CSS_PATH.exists():
        css = CSS_PATH.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def load_samples() -> List[Dict[str, str]]:
    if SAMPLES_PATH.exists():
        try:
            data = json.loads(SAMPLES_PATH.read_text(encoding="utf-8"))
            return data.get("samples", [])
        except Exception:
            return []
    return []


def init_session_state() -> None:
    defaults: Dict[str, Any] = {
        "nav_page": "Home",
        "input_project_name": "",
        "input_project_category": "",
        "input_request_text": "",
        "original_analysis": None,
        "edited_brief": None,
        "active_project_id": None,
        "active_project_uid": "",
        "confirm_delete_id": None,
        "toast_msg": None,
        "last_copy_label": "",
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def safe_esc(value: Any) -> str:
    return html.escape(str(value or ""))


def goto_page(page_name: str) -> None:
    st.session_state["nav_page"] = page_name
    st.rerun()


def render_copy_button(text_to_copy: str, button_label: str = "Copy to Clipboard", key: str = "copy_btn") -> None:
    """Render a secure one-click JS clipboard copy button with animated success feedback."""
    escaped_js_text = json.dumps(text_to_copy)
    safe_label = html.escape(button_label)
    safe_key = "".join(ch for ch in key if ch.isalnum() or ch == "_")
    snippet = f"""
    <div style="display:flex;align-items:center;gap:10px;font-family:Inter,system-ui,sans-serif;">
      <button id="btn_{safe_key}" style="
        background: linear-gradient(95deg, #2563eb 0%, #6366f1 55%, #7c3aed 100%);
        color:#ffffff; border:1px solid rgba(191,219,254,0.35);
        border-radius:10px; padding:8px 16px; font-size:13px; font-weight:600;
        cursor:pointer; box-shadow:0 4px 14px rgba(79,70,229,0.35); transition:all 0.2s ease;">
        📋 {safe_label}
      </button>
      <span id="msg_{safe_key}" style="
        color:#6ee7b7; font-size:12.5px; font-weight:600; opacity:0; transition:opacity 0.25s ease;">
        ✓ Copied successfully!
      </span>
    </div>
    <script>
      (function() {{
        const btn = document.getElementById("btn_{safe_key}");
        const msg = document.getElementById("msg_{safe_key}");
        const payload = {escaped_js_text};
        btn.addEventListener("click", async function() {{
          let ok = false;
          try {{
            if (navigator.clipboard && window.isSecureContext) {{
              await navigator.clipboard.writeText(payload);
              ok = true;
            }}
          }} catch (e) {{ ok = false; }}
          if (!ok) {{
            const ta = document.createElement("textarea");
            ta.value = payload;
            ta.style.position = "fixed";
            ta.style.opacity = "0";
            document.body.appendChild(ta);
            ta.select();
            try {{ ok = document.execCommand("copy"); }} catch (err) {{ ok = false; }}
            document.body.removeChild(ta);
          }}
          msg.textContent = ok ? "✓ Copied successfully!" : "Please select text below and press Ctrl+C";
          msg.style.color = ok ? "#6ee7b7" : "#fde68a";
          msg.style.opacity = "1";
          btn.style.filter = "brightness(1.12)";
          setTimeout(() => {{ msg.style.opacity = "0"; btn.style.filter = "none"; }}, 2600);
        }});
      }})();
    </script>
    """
    components.html(snippet, height=48)


def render_footer() -> None:
    engine_label = (
        "Rule-Based Python + Optional spaCy"
        if SPACY_AVAILABLE
        else "Rule-Based Python Engine (No LLM / No Paid APIs)"
    )
    st.markdown(
        f"""
        <div class="br-footer">
          <div><b>BRIEFREADY</b> — Smart Briefs. Clear Directions. &nbsp;|&nbsp; Team <b>Code Warrior</b> (CodeOfDuty Hackathon Round 2)</div>
          <div>Engine: {safe_esc(engine_label)} &nbsp;|&nbsp; Local SQLite Storage</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar() -> str:
    with st.sidebar:
        if LOGO_PATH.exists():
            st.image(str(LOGO_PATH), use_container_width=True)
        else:
            st.markdown(
                """
                <div class="br-brand">
                  <div class="br-brand-icon">BR</div>
                  <div>
                    <div class="br-brand-name">BRIEFREADY</div>
                    <div class="br-brand-tag">Smart Briefs. Clear Directions.</div>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("<hr style='margin:0.6rem 0 0.85rem 0;'/>", unsafe_allow_html=True)

        current_index = NAV_PAGES.index(st.session_state["nav_page"]) if st.session_state["nav_page"] in NAV_PAGES else 0
        chosen = st.radio(
            "Navigation",
            options=NAV_PAGES,
            index=current_index,
            format_func=lambda p: NAV_LABELS[p],
            label_visibility="collapsed",
        )
        if chosen != st.session_state["nav_page"]:
            st.session_state["nav_page"] = chosen
            st.rerun()

        st.markdown("<hr style='margin:1rem 0 0.8rem 0;'/>", unsafe_allow_html=True)

        stats = get_project_stats()
        st.markdown(
            f"""
            <div style="background:rgba(15,23,46,0.68);border:1px solid rgba(129,140,248,0.22);border-radius:12px;padding:0.75rem 0.9rem;">
              <div style="font-size:0.7rem;text-transform:uppercase;letter-spacing:0.06em;color:#94a3b8;font-weight:700;">Workspace Status</div>
              <div style="display:flex;justify-content:space-between;margin-top:0.45rem;font-size:0.84rem;">
                <span style="color:#cbd5e1;">Saved Briefs</span>
                <b style="color:#93c5fd;">{stats['total']}</b>
              </div>
              <div style="display:flex;justify-content:space-between;margin-top:0.2rem;font-size:0.84rem;">
                <span style="color:#cbd5e1;">Approved</span>
                <b style="color:#6ee7b7;">{stats['Approved']}</b>
              </div>
              <div style="display:flex;justify-content:space-between;margin-top:0.2rem;font-size:0.84rem;">
                <span style="color:#cbd5e1;">Drafts</span>
                <b style="color:#fcd34d;">{stats['Draft']}</b>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown(
            """
            <div style="margin-top:0.9rem;font-size:0.74rem;color:#94a3b8;line-height:1.45;">
              <b style="color:#c4b5fd;">Engine Disclosure:</b><br/>
              Runs deterministic Python rule-based analysis locally. No paid API keys, no LLM claims, no login needed.
            </div>
            """,
            unsafe_allow_html=True,
        )

    return st.session_state["nav_page"]


def load_sample_into_state(sample: Dict[str, str], navigate: bool = True) -> None:
    st.session_state["input_project_name"] = sample.get("name", "")
    st.session_state["input_project_category"] = sample.get("category", "")
    st.session_state["input_request_text"] = sample.get("request", "")
    st.session_state["active_project_id"] = None
    st.session_state["active_project_uid"] = ""
    st.session_state["original_analysis"] = None
    st.session_state["edited_brief"] = None
    if navigate:
        st.session_state["nav_page"] = "Create Brief"
        st.rerun()


def load_saved_project_into_state(record: Dict[str, Any]) -> None:
    st.session_state["active_project_id"] = record["id"]
    st.session_state["active_project_uid"] = record.get("project_uid", "")
    st.session_state["input_project_name"] = record.get("project_name", "")
    st.session_state["input_project_category"] = record.get("project_category", "")
    st.session_state["input_request_text"] = record.get("original_request", "")
    st.session_state["original_analysis"] = copy.deepcopy(record.get("generated_analysis") or {})
    st.session_state["edited_brief"] = copy.deepcopy(record.get("edited_brief") or record.get("generated_analysis") or {})
    st.session_state["nav_page"] = "Create Brief"
    st.rerun()


def get_safe_filename(project_name: str, ext: str) -> str:
    clean = "".join(ch if ch.isalnum() or ch in (" ", "-", "_") else "" for ch in (project_name or "BriefReady_Brief"))
    clean = "_".join(clean.strip().split())[:48] or "BriefReady_Brief"
    return f"{clean}.{ext}"


# ---------------------------------------------------------------------------
# Page 1: HOME
# ---------------------------------------------------------------------------
def page_home() -> None:
    st.markdown(
        """
        <div class="br-hero">
          <div class="br-hero-badge">⚡ CodeOfDuty Hackathon • Round 2: The Build</div>
          <div class="br-hero-title">BRIEFREADY — Smart Project Brief Generator</div>
          <div class="br-hero-subtitle">
            <b>"Smart Briefs. Clear Directions."</b><br/>
            Turn vague, incomplete client messages into crystal-clear, structured, editable, and
            approval-ready project briefs — separating confirmed facts from assumptions, without
            inventing a single missing detail.
          </div>
          <div class="br-hero-pills">
            <span class="br-pill">✅ Zero Paid APIs</span>
            <span class="br-pill">🛡️ Human-Reviewed Output</span>
            <span class="br-pill">🔍 Evidence Traceability</span>
            <span class="br-pill">💾 SQLite Persistence</span>
            <span class="br-pill">📄 PDF • DOCX • TXT Export</span>
            <span class="br-pill">🔓 No Login Required</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns([1.3, 1.1, 2.2])
    with c1:
        if st.button("🚀  Start Creating Brief", type="primary", use_container_width=True):
            goto_page("Create Brief")
    with c2:
        if st.button("📚  Try Sample Projects", use_container_width=True):
            goto_page("Sample Projects")

    st.markdown("### Why Teams Use BriefReady")
    b1, b2, b3, b4 = st.columns(4)
    benefits = [
        ("🎯", "Facts vs. Assumptions", "Confirmed requirements cite exact original sentences. Unknown items are always flagged as \"To be confirmed\"."),
        ("⚠️", "Vague Word Detection", "Spots subjective terms like modern, quickly, attractive, easy to use, and explains exactly what clarification is needed."),
        ("📋", "Editable Deliverables", "Auto-generates a traceable deliverables checklist you can edit, check off, add to, or prune before approval."),
        ("📤", "Instant Export & Copy", "Copy the full brief or any single section with one click, or download formatted PDF, DOCX, and TXT files."),
    ]
    for col, (icon, title, desc) in zip((b1, b2, b3, b4), benefits):
        with col:
            st.markdown(
                f"""
                <div class="br-card">
                  <div style="font-size:1.55rem;margin-bottom:0.35rem;">{icon}</div>
                  <div class="br-card-title">{safe_esc(title)}</div>
                  <div class="br-card-text">{safe_esc(desc)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("### How It Works")
    s1, s2, s3, s4 = st.columns(4)
    steps = [
        ("1", "Paste Request", "Enter any raw client message — short, messy, or detailed — with zero login friction."),
        ("2", "Analyze Text", "BriefReady's rule-based engine extracts keywords, regex entities, confirmed requirements, and vague wording."),
        ("3", "Review & Edit", "Inspect missing details, open decisions, questions, and edit every section to match real scope."),
        ("4", "Approve & Export", "Explicitly approve after review, save to SQLite history, copy, or download PDF / DOCX / TXT."),
    ]
    for col, (num, title, desc) in zip((s1, s2, s3, s4), steps):
        with col:
            st.markdown(
                f"""
                <div class="br-card br-card-info">
                  <div class="br-step-num">{num}</div>
                  <div class="br-card-title">{safe_esc(title)}</div>
                  <div class="br-card-text">{safe_esc(desc)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Live Sample Demonstration Preview
    st.markdown("### Live Sample Demonstration")
    demo_req = "Build a modern website quickly for my business. Customers should see products and purchase them online. Make it attractive and easy to use."
    demo = analyze_project_request(demo_req, project_name="Business Online Store (Demo)", project_category="E-commerce / Web Application")

    d_left, d_right = st.columns([1.05, 1.35])
    with d_left:
        st.markdown("**Original Client Request (with Vague Words Highlighted)**")
        hl_html = highlight_vague_text_html(demo_req, demo["vague_terms_found"])
        st.markdown(f'<div class="br-verbatim">{hl_html}</div>', unsafe_allow_html=True)
        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
        if st.button("✨  Open This Demo in Create Brief", use_container_width=True):
            load_sample_into_state(
                {
                    "name": "Business Online Store",
                    "category": "E-commerce / Web Application",
                    "request": demo_req,
                },
                navigate=True,
            )

    with d_right:
        m1, m2, m3, m4 = st.columns(4)
        for col, lbl, val, clr in (
            (m1, "Confirmed", demo["stats"]["confirmed_count"], "#6ee7b7"),
            (m2, "Vague Terms", demo["stats"]["vague_count"], "#fcd34d"),
            (m3, "Missing Info", demo["stats"]["missing_count"], "#fda4af"),
            (m4, "Questions", demo["stats"]["questions_count"], "#c4b5fd"),
        ):
            with col:
                st.markdown(
                    f"""
                    <div class="br-metric">
                      <div class="br-metric-label">{lbl}</div>
                      <div class="br-metric-value" style="color:{clr};">{val}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        st.markdown(
            f"""
            <div class="br-card br-card-confirmed" style="margin-top:0.75rem;margin-bottom:0.55rem;">
              <span class="br-badge br-badge-confirmed">Budget & Deadline Check</span>
              <div class="br-card-text" style="margin-top:0.35rem;">
                <b>Budget:</b> {safe_esc(demo['project_summary']['budget'])} &nbsp;&nbsp;|&nbsp;&nbsp;
                <b>Deadline:</b> {safe_esc(demo['project_summary']['deadline'])} &nbsp;&nbsp;|&nbsp;&nbsp;
                <b>Platform:</b> {safe_esc(demo['project_summary']['platform'])}
              </div>
            </div>
            <div class="br-card br-card-vague" style="margin-bottom:0;">
              <span class="br-badge br-badge-vague">Why It Matters</span>
              <div class="br-card-text" style="margin-top:0.35rem;">
                BriefReady did <b>not</b> invent a budget, deadline, or payment gateway. Instead, it separated what the client actually asked for from {demo['stats']['vague_count']} vague terms and prepared {demo['stats']['questions_count']} prioritized follow-up questions.
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------------------
# Page 2: CREATE BRIEF (Core End-to-End Workflow)
# ---------------------------------------------------------------------------
def _render_brief_summary_and_meta(brief: Dict[str, Any]) -> None:
    comp = brief.get("completeness", {})
    score = int(comp.get("score", 0))
    band = comp.get("band", "Needs Clarification")
    summary = brief.get("project_summary", {})
    stats = brief.get("stats", {})

    # Top KPI strip
    k1, k2, k3, k4, k5 = st.columns(5)
    kpis = [
        (k1, "Confirmed Reqs", len(brief.get("confirmed_requirements", [])), "#6ee7b7"),
        (k2, "Vague Statements", len(brief.get("vague_statements", [])), "#fcd34d"),
        (k3, "Missing Details", len(brief.get("missing_information", [])), "#fda4af"),
        (k4, "Decisions Open", len(brief.get("decisions_required", [])), "#c4b5fd"),
        (k5, "Client Questions", len(brief.get("client_questions", [])), "#7dd3fc"),
    ]
    for col, lbl, val, clr in kpis:
        with col:
            st.markdown(
                f"""
                <div class="br-metric">
                  <div class="br-metric-label">{lbl}</div>
                  <div class="br-metric-value" style="color:{clr};">{val}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    # Completeness Indicator + Key Extracted Facts
    c_left, c_right = st.columns([1.25, 1.0])
    with c_left:
        st.markdown(
            f"""
            <div class="br-card br-card-info">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <div class="br-card-title" style="margin:0;">📊 Project Information Completeness</div>
                <span class="br-badge br-badge-info">{score}% — {safe_esc(band)}</span>
              </div>
              <div class="br-progress-track">
                <div class="br-progress-fill" style="width:{score}%;"></div>
              </div>
              <div class="br-card-text" style="font-size:0.79rem;color:#94a3b8;margin-top:0.3rem;">
                {safe_esc(comp.get('disclaimer', 'Measures presence of requested project information, not guaranteed project readiness.'))}
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with c_right:
        st.markdown(
            f"""
            <div class="br-card">
              <div class="br-card-title">📌 Key Fact Snapshot</div>
              <div class="br-card-text">
                <b>Budget:</b> {safe_esc(summary.get('budget', 'To be confirmed'))}<br/>
                <b>Deadline:</b> {safe_esc(summary.get('deadline', 'To be confirmed'))}<br/>
                <b>Platform:</b> {safe_esc(summary.get('platform', 'To be confirmed'))}<br/>
                <b>Approval Status:</b> <span class="br-badge {'br-badge-confirmed' if brief.get('approval_status')=='Approved' else 'br-badge-vague'}">{safe_esc(brief.get('approval_status', 'Draft'))}</span>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if brief.get("analysis_notes"):
        for note in brief["analysis_notes"]:
            st.markdown(f'<div class="br-notice">ℹ️ {safe_esc(note)}</div>', unsafe_allow_html=True)

    # Editable Project Summary
    st.markdown("#### H. Project Summary (Editable)")
    sc1, sc2 = st.columns(2)
    with sc1:
        summary["what_client_wants"] = st.text_area(
            "What the Client Wants",
            value=summary.get("what_client_wants", ""),
            height=88,
            key="edit_sum_wants",
        )
        summary["main_objective"] = st.text_area(
            "Main Project Objective",
            value=summary.get("main_objective", ""),
            height=88,
            key="edit_sum_obj",
        )
        summary["budget"] = st.text_input("Budget", value=summary.get("budget", "To be confirmed"), key="edit_sum_budget")
    with sc2:
        summary["expected_outcome"] = st.text_area(
            "Expected Outcome",
            value=summary.get("expected_outcome", ""),
            height=88,
            key="edit_sum_outcome",
        )
        summary["confirmed_scope"] = st.text_area(
            "Confirmed Scope",
            value=summary.get("confirmed_scope", ""),
            height=88,
            key="edit_sum_scope",
        )
        summary["deadline"] = st.text_input("Deadline", value=summary.get("deadline", "To be confirmed"), key="edit_sum_deadline")

    summary["awaiting_confirmation"] = st.text_area(
        "Details Awaiting Confirmation",
        value=summary.get("awaiting_confirmation", ""),
        height=72,
        key="edit_sum_awaiting",
    )
    brief["project_summary"] = summary

    # Regex & Keyword Insights Expander
    with st.expander("🔎 Detected Keywords, Regex Entities & Engine Details"):
        st.caption(f"Engine: **{brief.get('engine_mode', 'Rule-Based Python Engine')}**  |  Words: {stats.get('word_count', 0)}  |  Sentences: {stats.get('sentence_count', 0)}  |  Duplicates removed: {stats.get('duplicates_removed', 0)}")
        kws = brief.get("keywords", {})
        if kws:
            for cat, terms in kws.items():
                st.markdown(f"- **{cat}:** " + ", ".join(f"`{t}`" for t in terms))
        else:
            st.caption("No predefined project keywords matched.")

        rf = brief.get("regex_findings", {})
        st.markdown("**Regex Extracted Entities:**")
        st.write(
            {
                "Budgets": rf.get("budgets") or ["To be confirmed"],
                "Dates": rf.get("dates") or ["To be confirmed"],
                "Durations": rf.get("durations") or ["None"],
                "Quantities": rf.get("quantities") or ["None"],
                "Emails": rf.get("emails") or ["None"],
                "URLs": rf.get("urls") or ["None"],
            }
        )
        if brief.get("spacy_entities"):
            st.markdown("**Optional spaCy Entities:**")
            st.write(brief["spacy_entities"])


def _render_confirmed_section(brief: Dict[str, Any]) -> None:
    st.markdown("#### A. Confirmed Requirements")
    st.caption("Only statements explicitly supported by evidence from the original request are listed here. Every requirement is traceable and editable.")

    reqs: List[Dict[str, Any]] = brief.get("confirmed_requirements", [])
    if not reqs:
        st.markdown(
            '<div class="br-empty">No unambiguous functional requirements met the confirmation threshold.<br/>Review the Original Request or add confirmed requirements manually below.</div>',
            unsafe_allow_html=True,
        )
    else:
        to_delete = None
        for idx, req in enumerate(reqs):
            with st.container():
                st.markdown(
                    f"""
                    <div class="br-card br-card-confirmed" style="padding:0.85rem 1.05rem;margin-bottom:0.45rem;">
                      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.4rem;">
                        <div>
                          <b style="color:#6ee7b7;">{safe_esc(req.get('id', f'REQ-{idx+1:03d}'))}</b>
                          &nbsp;<span class="br-badge br-badge-info">{safe_esc(req.get('category', 'General'))}</span>
                        </div>
                        <span class="br-badge br-badge-confirmed">✓ {safe_esc(req.get('status', 'Confirmed'))}</span>
                      </div>
                      <div style="font-size:0.82rem;color:#94a3b8;margin-top:0.3rem;">
                        <b>Original Sentence:</b> "{safe_esc(req.get('original_sentence', ''))}"
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                e1, e2, e3 = st.columns([3.2, 1.3, 0.55])
                with e1:
                    req["requirement"] = st.text_input(
                        "Requirement",
                        value=req.get("requirement", ""),
                        key=f"req_text_{idx}",
                        label_visibility="collapsed",
                    )
                with e2:
                    req["category"] = st.text_input(
                        "Category",
                        value=req.get("category", "Core Feature"),
                        key=f"req_cat_{idx}",
                        label_visibility="collapsed",
                    )
                with e3:
                    if st.button("🗑️", key=f"req_del_{idx}", help="Delete requirement"):
                        to_delete = idx
        if to_delete is not None:
            reqs.pop(to_delete)
            brief["confirmed_requirements"] = reqs
            st.rerun()

    with st.expander("➕ Add Confirmed Requirement Manually"):
        nr1, nr2 = st.columns([2.2, 1.2])
        with nr1:
            new_req_text = st.text_input("Requirement Statement", key="add_req_stmt", placeholder="e.g., Customers can filter products by price and category.")
        with nr2:
            new_req_cat = st.text_input("Category", value="Core Feature", key="add_req_cat")
        new_req_src = st.text_input("Supporting Original Sentence / Evidence", key="add_req_src", placeholder="Exact quote or stakeholder confirmation note")
        if st.button("Add Requirement", key="btn_add_req"):
            if new_req_text.strip():
                next_id = f"REQ-{len(reqs) + 1:03d}"
                reqs.append(
                    {
                        "id": next_id,
                        "requirement": new_req_text.strip(),
                        "original_sentence": new_req_src.strip() or "Added manually during user review.",
                        "category": new_req_cat.strip() or "Core Feature",
                        "status": "Confirmed",
                    }
                )
                brief["confirmed_requirements"] = reqs
                st.success(f"Added {next_id}.")
                st.rerun()
            else:
                st.warning("Enter a requirement statement first.")


def _render_vague_section(brief: Dict[str, Any]) -> None:
    st.markdown("#### B. Unclear / Vague Statements")
    st.caption("Subjective, unmeasurable, or open-ended words highlighted directly in the client's original text.")

    vague_terms = brief.get("vague_terms_found", [])
    hl_html = highlight_vague_text_html(brief.get("original_request", ""), vague_terms)
    st.markdown("**Highlighted Original Text**")
    st.markdown(f'<div class="br-verbatim" style="margin-bottom:1rem;">{hl_html}</div>', unsafe_allow_html=True)

    vags: List[Dict[str, Any]] = brief.get("vague_statements", [])
    if not vags:
        st.markdown(
            '<div class="br-empty">No common vague words were flagged in this request. You can still add manual clarification notes below.</div>',
            unsafe_allow_html=True,
        )
    else:
        to_delete = None
        for idx, v in enumerate(vags):
            st.markdown(
                f"""
                <div class="br-card br-card-vague" style="padding:0.85rem 1.05rem;margin-bottom:0.45rem;">
                  <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.4rem;">
                    <div>
                      <b style="color:#fcd34d;">{safe_esc(v.get('id', f'VAG-{idx+1:03d}'))}</b>
                      &nbsp;<span class="vague-chip">{safe_esc(v.get('term', ''))}</span>
                    </div>
                    <span class="br-badge br-badge-vague">{safe_esc(v.get('category', 'General'))}</span>
                  </div>
                  <div style="font-size:0.82rem;color:#94a3b8;margin-top:0.35rem;">
                    <b>Original Wording:</b> "{safe_esc(v.get('original_wording', ''))}"
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            c1, c2, c3 = st.columns([2.2, 2.5, 0.5])
            with c1:
                v["reason"] = st.text_input("Why Unclear", value=v.get("reason", ""), key=f"vag_rsn_{idx}")
            with c2:
                v["clarification_needed"] = st.text_input("Clarification Needed", value=v.get("clarification_needed", ""), key=f"vag_clr_{idx}")
            with c3:
                st.markdown("<div style='height:26px;'></div>", unsafe_allow_html=True)
                if st.button("🗑️", key=f"vag_del_{idx}", help="Remove vague item"):
                    to_delete = idx
        if to_delete is not None:
            vags.pop(to_delete)
            brief["vague_statements"] = vags
            st.rerun()

    with st.expander("➕ Add Unclear Statement Manually"):
        nv1, nv2 = st.columns([1.2, 2.2])
        with nv1:
            n_term = st.text_input("Vague Term / Phrase", key="add_vag_term")
        with nv2:
            n_word = st.text_input("Original Wording", key="add_vag_word")
        n_rsn = st.text_input("Why It Is Unclear", key="add_vag_rsn")
        n_clr = st.text_input("Clarification Needed", key="add_vag_clr")
        if st.button("Add Vague Statement", key="btn_add_vag"):
            if n_term.strip():
                vags.append(
                    {
                        "id": f"VAG-{len(vags)+1:03d}",
                        "term": n_term.strip(),
                        "original_wording": n_word.strip() or n_term.strip(),
                        "category": "Custom Note",
                        "reason": n_rsn.strip() or "Needs objective definition.",
                        "clarification_needed": n_clr.strip() or "Confirm exact requirement with client.",
                    }
                )
                if n_term.strip().lower() not in [t.lower() for t in vague_terms]:
                    vague_terms.append(n_term.strip())
                brief["vague_statements"] = vags
                brief["vague_terms_found"] = vague_terms
                st.rerun()


def _render_missing_and_decisions(brief: Dict[str, Any]) -> None:
    st.markdown("#### C. Missing Information")
    st.caption("Contextually relevant project details not found in the client's request. BriefReady never invents these values.")

    miss: List[Dict[str, Any]] = brief.get("missing_information", [])
    if not miss:
        st.markdown('<div class="br-empty">No relevant missing information categories were flagged.</div>', unsafe_allow_html=True)
    else:
        del_mis = None
        for idx, m in enumerate(miss):
            imp = m.get("importance", "Medium")
            badge_cls = "br-badge-high" if imp == "High" else ("br-badge-medium" if imp == "Medium" else "br-badge-low")
            st.markdown(
                f"""
                <div class="br-card br-card-missing" style="padding:0.75rem 1rem;margin-bottom:0.4rem;">
                  <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.35rem;">
                    <b style="color:#fda4af;">{safe_esc(m.get('category', ''))}</b>
                    <div>
                      <span class="br-badge {badge_cls}">{safe_esc(imp)} Priority</span>
                      <span class="br-badge br-badge-missing">{safe_esc(m.get('status', 'To be confirmed'))}</span>
                    </div>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            mc1, mc2, mc3 = st.columns([3.5, 1.3, 0.45])
            with mc1:
                m["reason"] = st.text_input("Detail", value=m.get("reason", ""), key=f"mis_rsn_{idx}", label_visibility="collapsed")
            with mc2:
                opts = ["To be confirmed", "Requested from Client", "Resolved"]
                cur = m.get("status", "To be confirmed")
                m["status"] = st.selectbox("Status", opts, index=opts.index(cur) if cur in opts else 0, key=f"mis_stat_{idx}", label_visibility="collapsed")
            with mc3:
                if st.button("🗑️", key=f"mis_del_{idx}", help="Remove missing item"):
                    del_mis = idx
        if del_mis is not None:
            miss.pop(del_mis)
            brief["missing_information"] = miss
            st.rerun()

    st.markdown("<hr/>", unsafe_allow_html=True)
    st.markdown("#### D. Decisions Still Required")
    st.caption("Key decisions the client must confirm before development begins. Edit items or add project-specific decisions.")

    decs: List[Dict[str, Any]] = brief.get("decisions_required", [])
    if not decs:
        st.markdown('<div class="br-empty">No open decisions listed.</div>', unsafe_allow_html=True)
    else:
        del_dec = None
        for idx, d in enumerate(decs):
            st.markdown(
                f"""
                <div class="br-card br-card-decision" style="padding:0.75rem 1rem;margin-bottom:0.4rem;">
                  <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;">
                    <b style="color:#ddd6fe;">{safe_esc(d.get('id', f'DEC-{idx+1:03d}'))} — {safe_esc(d.get('category', 'Scope'))}</b>
                    <span class="br-badge br-badge-decision">{safe_esc(d.get('status', 'To be confirmed'))}</span>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            dc1, dc2, dc3 = st.columns([3.5, 1.3, 0.45])
            with dc1:
                d["decision"] = st.text_input("Decision", value=d.get("decision", ""), key=f"dec_txt_{idx}", label_visibility="collapsed")
            with dc2:
                d_opts = ["To be confirmed", "Client Reviewing", "Confirmed"]
                cur_d = d.get("status", "To be confirmed")
                d["status"] = st.selectbox("Decision Status", d_opts, index=d_opts.index(cur_d) if cur_d in d_opts else 0, key=f"dec_stat_{idx}", label_visibility="collapsed")
            with dc3:
                if st.button("🗑️", key=f"dec_del_{idx}", help="Delete decision"):
                    del_dec = idx
        if del_dec is not None:
            decs.pop(del_dec)
            brief["decisions_required"] = decs
            st.rerun()

    with st.expander("➕ Add Pending Decision"):
        nd1, nd2 = st.columns([2.5, 1.2])
        with nd1:
            n_dec = st.text_input("Decision Question", key="add_dec_txt", placeholder="e.g., Should the store support Cash on Delivery?")
        with nd2:
            n_dec_cat = st.text_input("Area", value="Scope", key="add_dec_cat")
        if st.button("Add Decision", key="btn_add_dec"):
            if n_dec.strip():
                decs.append(
                    {
                        "id": f"DEC-{len(decs)+1:03d}",
                        "decision": n_dec.strip(),
                        "category": n_dec_cat.strip() or "Scope",
                        "status": "To be confirmed",
                        "impact": "Medium",
                    }
                )
                brief["decisions_required"] = decs
                st.rerun()


def _render_original_section(brief: Dict[str, Any]) -> None:
    st.markdown("#### E. Original Client Request (Verbatim — Preserved Unchanged)")
    st.caption("BriefReady never rewrites or modifies the client's original request.")
    orig = brief.get("original_request", "")
    st.markdown(f'<div class="br-verbatim">{safe_esc(orig)}</div>', unsafe_allow_html=True)
    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
    render_copy_button(orig, "Copy Original Request", key="copy_orig_req")


def _render_deliverables_section(brief: Dict[str, Any]) -> None:
    st.markdown("#### F. Deliverables Checklist")
    st.caption("Optional or uncertain deliverables are explicitly marked \"To be confirmed\" or \"Suggested Standard\" — never as confirmed commitments.")

    delivs: List[Dict[str, Any]] = brief.get("deliverables", [])
    done_count = sum(1 for d in delivs if d.get("checked"))
    st.progress(done_count / len(delivs) if delivs else 0.0, text=f"Checklist Progress: {done_count} / {len(delivs)} item(s) checked")

    del_idx = None
    for idx, item in enumerate(delivs):
        c1, c2, c3, c4 = st.columns([0.4, 2.7, 1.5, 0.45])
        with c1:
            st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
            item["checked"] = st.checkbox(
                "Done",
                value=bool(item.get("checked", False)),
                key=f"del_chk_{idx}",
                label_visibility="collapsed",
            )
        with c2:
            item["task"] = st.text_input(
                "Task Name",
                value=item.get("task", ""),
                key=f"del_task_{idx}",
                label_visibility="collapsed",
            )
        with c3:
            s_opts = ["Confirmed Scope", "To be confirmed", "Suggested Standard", "Completed", "Out of Scope"]
            cur_s = item.get("status", "To be confirmed")
            item["status"] = st.selectbox(
                "Status",
                s_opts,
                index=s_opts.index(cur_s) if cur_s in s_opts else 1,
                key=f"del_stat_{idx}",
                label_visibility="collapsed",
            )
        with c4:
            if st.button("🗑️", key=f"del_btn_{idx}", help="Delete checklist item"):
                del_idx = idx
        st.caption(f"↳ Ref: {item.get('reference', 'Added manually')}")

    if del_idx is not None:
        delivs.pop(del_idx)
        brief["deliverables"] = delivs
        st.rerun()

    st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
    with st.expander("➕ Add Deliverable Checklist Item"):
        a1, a2 = st.columns([2.4, 1.4])
        with a1:
            new_task = st.text_input("Deliverable Task Name", key="add_del_task", placeholder="e.g., Invoice PDF generation module")
        with a2:
            new_stat = st.selectbox("Status", ["To be confirmed", "Confirmed Scope", "Suggested Standard"], key="add_del_stat")
        new_ref = st.text_input("Supporting Requirement Reference", key="add_del_ref", placeholder="e.g., REQ-002 or Client call")
        if st.button("Add Checklist Item", key="btn_add_del"):
            if new_task.strip():
                delivs.append(
                    {
                        "id": f"DEL-{len(delivs)+1:03d}",
                        "task": new_task.strip(),
                        "checked": False,
                        "status": new_stat,
                        "reference": new_ref.strip() or "Added manually during review",
                    }
                )
                brief["deliverables"] = delivs
                st.rerun()


def _render_questions_section(brief: Dict[str, Any]) -> None:
    st.markdown("#### G. Questions to Ask the Client")
    st.caption("Prioritized and deduplicated questions derived directly from missing information, pending decisions, and vague wording.")

    qs: List[Dict[str, Any]] = brief.get("client_questions", [])
    if not qs:
        st.markdown('<div class="br-empty">No clarification questions generated.</div>', unsafe_allow_html=True)
    else:
        del_q = None
        for prio in ("High", "Medium", "Low"):
            group = [(i, q) for i, q in enumerate(qs) if q.get("priority", "Medium") == prio]
            if not group:
                continue
            badge_cls = "br-badge-high" if prio == "High" else ("br-badge-medium" if prio == "Medium" else "br-badge-low")
            st.markdown(f'<div style="margin:0.65rem 0 0.3rem 0;"><span class="br-badge {badge_cls}">{prio} Priority ({len(group)})</span></div>', unsafe_allow_html=True)
            for idx, q in group:
                qc1, qc2, qc3 = st.columns([3.7, 1.15, 0.45])
                with qc1:
                    q["question"] = st.text_input(
                        "Question",
                        value=q.get("question", ""),
                        key=f"q_txt_{idx}",
                        label_visibility="collapsed",
                    )
                    st.caption(f"{q.get('id', '')} • {q.get('category', '')} • Source: {q.get('source', '')}")
                with qc2:
                    p_opts = ["High", "Medium", "Low"]
                    cur_p = q.get("priority", "Medium")
                    q["priority"] = st.selectbox(
                        "Priority",
                        p_opts,
                        index=p_opts.index(cur_p) if cur_p in p_opts else 1,
                        key=f"q_prio_{idx}",
                        label_visibility="collapsed",
                    )
                with qc3:
                    if st.button("🗑️", key=f"q_del_{idx}", help="Delete question"):
                        del_q = idx
        if del_q is not None:
            qs.pop(del_q)
            brief["client_questions"] = qs
            st.rerun()

    with st.expander("➕ Add Client Question"):
        nq1, nq2, nq3 = st.columns([2.7, 1.1, 1.1])
        with nq1:
            n_q = st.text_input("Question", key="add_q_txt", placeholder="e.g., Will you provide product photos and descriptions?")
        with nq2:
            n_q_cat = st.text_input("Category", value="Content", key="add_q_cat")
        with nq3:
            n_q_prio = st.selectbox("Priority", ["High", "Medium", "Low"], key="add_q_prio")
        if st.button("Add Question", key="btn_add_q"):
            if n_q.strip():
                qs.append(
                    {
                        "id": f"Q-{len(qs)+1:03d}",
                        "question": n_q.strip(),
                        "category": n_q_cat.strip() or "General",
                        "priority": n_q_prio,
                        "source": "Added manually",
                    }
                )
                brief["client_questions"] = qs
                st.rerun()

    render_copy_button(format_section_as_text(brief, "questions"), "Copy All Client Questions", key="copy_qs_btn")


def _render_review_export_section(brief: Dict[str, Any]) -> None:
    st.markdown("#### Review, Human Approval, Save & Export")
    st.markdown(
        '<div class="br-warn-notice">⚠️ <b>Important Notice:</b> Generated project briefs are rule-based suggestions. Always review, verify, and approve every section before sharing with a client or committing project scope.</div>',
        unsafe_allow_html=True,
    )

    cur_status = brief.get("approval_status", "Draft")
    pid = st.session_state.get("active_project_id")
    puid = st.session_state.get("active_project_uid")

    st.markdown(
        f"""
        <div class="br-card" style="padding:0.9rem 1.2rem;">
          <b>Current Approval Status:</b>
          &nbsp;<span class="br-badge {'br-badge-confirmed' if cur_status=='Approved' else ('br-badge-info' if cur_status=='Reviewed' else 'br-badge-vague')}">{safe_esc(cur_status)}</span>
          &nbsp;&nbsp;|&nbsp;&nbsp;
          <b>Database Record:</b> {safe_esc(puid) if puid else 'Not saved yet'}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Human Approval Workflow Buttons
    a1, a2, a3 = st.columns(3)
    with a1:
        if st.button("👁️  Review Brief (Mark Reviewed)", use_container_width=True):
            brief["approval_status"] = "Reviewed"
            if pid:
                update_project(
                    pid,
                    edited_brief=brief,
                    project_name=brief.get("project_name"),
                    project_category=brief.get("project_category"),
                    approval_status="Reviewed",
                )
            st.success("Brief marked as Reviewed. Now verify details before approving.")
            st.rerun()

    with a2:
        review_confirm = st.checkbox(
            "I reviewed this brief",
            value=(cur_status == "Approved"),
            help="Approval requires explicit human confirmation after reviewing.",
            key="approve_confirm_chk",
        )
        if st.button("✅  Approve Brief", type="primary", use_container_width=True, disabled=not review_confirm):
            brief["approval_status"] = "Approved"
            if pid:
                update_project(
                    pid,
                    edited_brief=brief,
                    project_name=brief.get("project_name"),
                    project_category=brief.get("project_category"),
                    approval_status="Approved",
                )
            st.success("Project Brief Approved!")
            st.rerun()

    with a3:
        save_label = "💾  Update Saved Brief" if pid else "💾  Save Final Brief"
        if st.button(save_label, use_container_width=True):
            try:
                orig_analysis = st.session_state.get("original_analysis") or brief
                if pid:
                    ok = update_project(
                        pid,
                        edited_brief=brief,
                        project_name=brief.get("project_name"),
                        project_category=brief.get("project_category"),
                        approval_status=brief.get("approval_status", "Draft"),
                    )
                    if ok:
                        st.session_state["toast_msg"] = f"Updated project `{puid}` in SQLite database."
                        st.rerun()
                    else:
                        st.error("Project record could not be updated.")
                else:
                    new_id = save_project(
                        project_name=brief.get("project_name", "Untitled Project Brief"),
                        original_request=brief.get("original_request", ""),
                        generated_analysis=orig_analysis,
                        edited_brief=brief,
                        project_category=brief.get("project_category", ""),
                        approval_status=brief.get("approval_status", "Draft"),
                    )
                    saved_rec = get_project(new_id)
                    st.session_state["active_project_id"] = new_id
                    st.session_state["active_project_uid"] = saved_rec["project_uid"] if saved_rec else ""
                    st.session_state["toast_msg"] = f"Saved to Project History! ID: `{st.session_state['active_project_uid']}`"
                    st.rerun()
            except Exception as exc:
                st.error(f"Could not save project: {exc}")

    # Export Downloads
    st.markdown("##### 📥 Export Final Edited Brief")
    ex1, ex2, ex3 = st.columns(3)
    full_txt = format_brief_as_text(brief)
    p_name = brief.get("project_name", "BriefReady_Brief")

    with ex1:
        try:
            pdf_bytes = generate_brief_pdf(brief, project_uid=puid)
            st.download_button(
                "📄  Download PDF",
                data=pdf_bytes,
                file_name=get_safe_filename(p_name, "pdf"),
                mime="application/pdf",
                use_container_width=True,
            )
        except Exception as exc:
            st.error(f"PDF export failed: {exc}")

    with ex2:
        try:
            docx_bytes = generate_brief_docx(brief, project_uid=puid)
            st.download_button(
                "📘  Download DOCX",
                data=docx_bytes,
                file_name=get_safe_filename(p_name, "docx"),
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                use_container_width=True,
            )
        except Exception as exc:
            st.error(f"DOCX export failed: {exc}")

    with ex3:
        st.download_button(
            "📝  Download TXT",
            data=full_txt.encode("utf-8"),
            file_name=get_safe_filename(p_name, "txt"),
            mime="text/plain",
            use_container_width=True,
        )

    # Copy Complete Brief & Individual Section
    st.markdown("##### 📋 Copy Brief to Clipboard")
    cp1, cp2 = st.columns([1.3, 1.3])
    with cp1:
        st.caption("Complete Edited Brief:")
        render_copy_button(full_txt, "Copy Complete Brief", key="copy_complete_brief")
    with cp2:
        sec_map = {
            "Project Summary": "summary",
            "A. Confirmed Requirements": "confirmed",
            "B. Unclear / Vague Statements": "vague",
            "C. Missing Information": "missing",
            "D. Decisions Still Required": "decisions",
            "E. Original Client Request": "original",
            "F. Deliverables Checklist": "deliverables",
            "G. Questions to Ask the Client": "questions",
        }
        chosen_sec = st.selectbox("Select individual section to copy:", list(sec_map.keys()), label_visibility="collapsed", key="sec_copy_select")
        sec_txt = format_section_as_text(brief, sec_map[chosen_sec])
        render_copy_button(sec_txt, f"Copy {chosen_sec.split('. ')[-1]}", key=f"copy_sec_{sec_map[chosen_sec]}")

    with st.expander("Preview Complete Plain-Text Brief"):
        st.code(full_txt, language=None)


def page_create_brief() -> None:
    st.markdown('<div class="br-page-title">Create New Brief</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="br-page-sub">Paste any raw client project request to generate a traceable, editable, and export-ready brief.</div>',
        unsafe_allow_html=True,
    )

    samples = load_samples()

    # Step 1: Input Form
    with st.container():
        st.markdown("### Step 1 — Project Request Input")
        r1c1, r1c2 = st.columns([1.4, 1.1])
        with r1c1:
            p_name = st.text_input(
                "Project Name (optional)",
                value=st.session_state["input_project_name"],
                placeholder="e.g., Retail Business E-commerce Website",
                key="ui_project_name",
            )
            st.session_state["input_project_name"] = p_name
        with r1c2:
            cur_cat = st.session_state["input_project_category"]
            cat_idx = PROJECT_CATEGORIES.index(cur_cat) if cur_cat in PROJECT_CATEGORIES else 0
            p_cat = st.selectbox(
                "Project Category (optional)",
                PROJECT_CATEGORIES,
                index=cat_idx,
                format_func=lambda x: "— Auto-detect / Optional —" if x == "" else x,
                key="ui_project_category",
            )
            st.session_state["input_project_category"] = p_cat

        req_text = st.text_area(
            "Paste Project Request *",
            value=st.session_state["input_request_text"],
            height=155,
            placeholder=(
                "Example: Build a modern website quickly for my business. "
                "Customers should see products and purchase them online. "
                "Make it attractive and easy to use."
            ),
            key="ui_request_text",
        )
        st.session_state["input_request_text"] = req_text

        b1, b2, b3, b4 = st.columns([1.5, 0.9, 1.4, 1.0])
        with b1:
            analyze_clicked = st.button("🔍  Analyze Requirements", type="primary", use_container_width=True)
        with b2:
            clear_clicked = st.button("🧹  Clear", use_container_width=True)
        with b3:
            sample_names = [s["name"] for s in samples]
            chosen_sample = st.selectbox(
                "Choose Sample",
                sample_names,
                label_visibility="collapsed",
                key="ui_sample_pick",
            )
        with b4:
            load_sample_clicked = st.button("⚡  Load Sample", use_container_width=True)

        if clear_clicked:
            st.session_state["input_project_name"] = ""
            st.session_state["input_project_category"] = ""
            st.session_state["input_request_text"] = ""
            st.session_state["original_analysis"] = None
            st.session_state["edited_brief"] = None
            st.session_state["active_project_id"] = None
            st.session_state["active_project_uid"] = ""
            st.rerun()

        if load_sample_clicked:
            match = next((s for s in samples if s["name"] == chosen_sample), None)
            if match:
                load_sample_into_state(match, navigate=False)
                st.rerun()

        if analyze_clicked:
            valid, err = validate_project_input(req_text)
            if not valid:
                st.error(err)
            else:
                prog_bar = st.progress(0, text="Validating project request...")
                time.sleep(0.12)
                prog_bar.progress(30, text="Splitting sentences & extracting regex facts...")
                time.sleep(0.12)
                prog_bar.progress(65, text="Classifying confirmed requirements & vague wording...")
                result = analyze_project_request(req_text, project_name=p_name, project_category=p_cat)
                prog_bar.progress(100, text="Building structured project brief...")
                time.sleep(0.10)
                prog_bar.empty()

                st.session_state["original_analysis"] = copy.deepcopy(result)
                st.session_state["edited_brief"] = copy.deepcopy(result)
                st.session_state["active_project_id"] = None
                st.session_state["active_project_uid"] = ""
                st.success("✅ Analysis complete! Review and edit every section below before approving.")

    # Step 2 & 3: Output Brief
    brief = st.session_state.get("edited_brief")
    if not brief:
        st.markdown(
            """
            <div class="br-empty" style="margin-top:1.4rem;">
              <div style="font-size:2rem;margin-bottom:0.4rem;">📋</div>
              <div style="font-size:1.05rem;font-weight:700;color:#e2e8f0;">Ready to Analyze Your Project Request</div>
              <div style="font-size:0.88rem;margin-top:0.35rem;">
                Paste a client description above (or click <b>Load Sample</b>) and press <b>Analyze Requirements</b>.<br/>
                BriefReady will separate confirmed facts, vague words, missing information, open decisions, deliverables, and client questions.
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    # Keep metadata synced with edits
    if p_name.strip():
        brief["project_name"] = p_name.strip()
    if p_cat.strip():
        brief["project_category"] = p_cat.strip()

    st.markdown("<hr/>", unsafe_allow_html=True)
    header_l, header_r = st.columns([2.2, 1.0])
    with header_l:
        st.markdown(f"### Step 2 & 3 — Structured Project Brief: *{safe_esc(brief.get('project_name', 'Untitled Project Brief'))}*")
    with header_r:
        view_mode = st.radio("Layout", ["Tabbed View", "Full Scroll View"], horizontal=True, label_visibility="collapsed")

    if view_mode == "Tabbed View":
        tabs = st.tabs([
            "📊 Overview & Summary",
            f"✅ Confirmed ({len(brief.get('confirmed_requirements', []))})",
            f"⚠️ Vague ({len(brief.get('vague_statements', []))})",
            f"❓ Missing & Decisions ({len(brief.get('missing_information', [])) + len(brief.get('decisions_required', []))})",
            "📜 Original Request",
            f"☑️ Deliverables ({len(brief.get('deliverables', []))})",
            f"💬 Questions ({len(brief.get('client_questions', []))})",
            "🚀 Approve & Export",
        ])
        with tabs[0]:
            _render_brief_summary_and_meta(brief)
        with tabs[1]:
            _render_confirmed_section(brief)
        with tabs[2]:
            _render_vague_section(brief)
        with tabs[3]:
            _render_missing_and_decisions(brief)
        with tabs[4]:
            _render_original_section(brief)
        with tabs[5]:
            _render_deliverables_section(brief)
        with tabs[6]:
            _render_questions_section(brief)
        with tabs[7]:
            _render_review_export_section(brief)
    else:
        _render_brief_summary_and_meta(brief)
        st.markdown("<hr/>", unsafe_allow_html=True)
        _render_confirmed_section(brief)
        st.markdown("<hr/>", unsafe_allow_html=True)
        _render_vague_section(brief)
        st.markdown("<hr/>", unsafe_allow_html=True)
        _render_missing_and_decisions(brief)
        st.markdown("<hr/>", unsafe_allow_html=True)
        _render_original_section(brief)
        st.markdown("<hr/>", unsafe_allow_html=True)
        _render_deliverables_section(brief)
        st.markdown("<hr/>", unsafe_allow_html=True)
        _render_questions_section(brief)
        st.markdown("<hr/>", unsafe_allow_html=True)
        _render_review_export_section(brief)

    st.session_state["edited_brief"] = brief


# ---------------------------------------------------------------------------
# Page 3: MY PROJECTS (SQLite History)
# ---------------------------------------------------------------------------
def page_my_projects() -> None:
    st.markdown('<div class="br-page-title">My Projects</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="br-page-sub">Search, open, edit, export, or delete briefs saved persistently in SQLite.</div>',
        unsafe_allow_html=True,
    )

    stats = get_project_stats()
    s1, s2, s3, s4 = st.columns(4)
    for col, lbl, val, clr in (
        (s1, "Total Saved", stats["total"], "#93c5fd"),
        (s2, "Approved", stats["Approved"], "#6ee7b7"),
        (s3, "Reviewed", stats["Reviewed"], "#7dd3fc"),
        (s4, "Drafts", stats["Draft"], "#fcd34d"),
    ):
        with col:
            st.markdown(
                f"""
                <div class="br-metric">
                  <div class="br-metric-label">{lbl}</div>
                  <div class="br-metric-value" style="color:{clr};">{val}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
    fc1, fc2, fc3 = st.columns([2.2, 1.0, 0.9])
    with fc1:
        search_q = st.text_input("Search saved projects", placeholder="Search by project name, UID, category, or request text...", label_visibility="collapsed")
    with fc2:
        status_filter = st.selectbox("Status Filter", ["All", "Draft", "Reviewed", "Approved"], label_visibility="collapsed")
    with fc3:
        if st.button("➕  New Brief", type="primary", use_container_width=True):
            goto_page("Create Brief")

    records = list_projects(search_query=search_q, status_filter=status_filter)
    if not records:
        st.markdown(
            """
            <div class="br-empty" style="margin-top:1rem;">
              <div style="font-size:1.8rem;margin-bottom:0.3rem;">🗂️</div>
              <div style="font-weight:700;color:#e2e8f0;">No saved projects match your filter</div>
              <div style="font-size:0.86rem;margin-top:0.25rem;">Create and save a project brief from <b>Create Brief</b> — saved data stays available even after restarting the app.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    for rec in records:
        pid = rec["id"]
        status = rec.get("approval_status", "Draft")
        b_cls = "br-badge-confirmed" if status == "Approved" else ("br-badge-info" if status == "Reviewed" else "br-badge-vague")
        snippet = (rec.get("original_request") or "")[:190]
        if len(rec.get("original_request") or "") > 190:
            snippet += "..."

        st.markdown(
            f"""
            <div class="br-card" style="padding:1rem 1.2rem;margin-bottom:0.55rem;">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;">
                <div>
                  <span style="font-size:1.05rem;font-weight:700;color:#f8fafc;">{safe_esc(rec['project_name'])}</span>
                  &nbsp;<span class="br-badge br-badge-info">{safe_esc(rec['project_uid'])}</span>
                </div>
                <div>
                  <span class="br-badge {b_cls}">{safe_esc(status)}</span>
                  <span class="br-badge br-badge-decision">{int(rec.get('completeness_score', 0))}% Info</span>
                </div>
              </div>
              <div style="font-size:0.82rem;color:#94a3b8;margin-top:0.35rem;">
                <b>Category:</b> {safe_esc(rec.get('project_category') or 'General')} &nbsp;|&nbsp;
                <b>Created:</b> {safe_esc(rec.get('created_at', ''))} &nbsp;|&nbsp;
                <b>Updated:</b> {safe_esc(rec.get('updated_at', ''))}
              </div>
              <div style="font-size:0.86rem;color:#cbd5e1;margin-top:0.4rem;">"{safe_esc(snippet)}"</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        a1, a2, a3, a4 = st.columns([1.2, 1.0, 1.0, 0.9])
        with a1:
            if st.button("✏️  Open & Edit", key=f"open_{pid}", use_container_width=True):
                load_saved_project_into_state(rec)
        with a2:
            brief_data = rec.get("edited_brief") or rec.get("generated_analysis") or {}
            st.download_button(
                "📄  PDF",
                data=generate_brief_pdf(brief_data, project_uid=rec["project_uid"]),
                file_name=get_safe_filename(rec["project_name"], "pdf"),
                mime="application/pdf",
                key=f"pdf_{pid}",
                use_container_width=True,
            )
        with a3:
            st.download_button(
                "📘  DOCX",
                data=generate_brief_docx(brief_data, project_uid=rec["project_uid"]),
                file_name=get_safe_filename(rec["project_name"], "docx"),
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                key=f"docx_{pid}",
                use_container_width=True,
            )
        with a4:
            if st.button("🗑️  Delete", key=f"del_ask_{pid}", use_container_width=True):
                st.session_state["confirm_delete_id"] = pid

        if st.session_state.get("confirm_delete_id") == pid:
            dc1, dc2, dc3 = st.columns([2.2, 0.85, 0.85])
            with dc1:
                st.warning(f"Confirm permanent deletion of **{rec['project_name']}** (`{rec['project_uid']}`)?")
            with dc2:
                if st.button("Yes, Delete", key=f"del_yes_{pid}", type="primary", use_container_width=True):
                    delete_project(pid)
                    st.session_state["confirm_delete_id"] = None
                    st.success("Project deleted.")
                    st.rerun()
            with dc3:
                if st.button("Cancel", key=f"del_no_{pid}", use_container_width=True):
                    st.session_state["confirm_delete_id"] = None
                    st.rerun()


# ---------------------------------------------------------------------------
# Page 4: SAMPLE PROJECTS
# ---------------------------------------------------------------------------
def page_sample_projects() -> None:
    st.markdown('<div class="br-page-title">Sample Projects</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="br-page-sub">Load any realistic sample client request directly into Create Brief to test BriefReady end-to-end.</div>',
        unsafe_allow_html=True,
    )

    samples = load_samples()
    if not samples:
        st.error("Sample requests file not found.")
        return

    icons = {"ecommerce": "🛒", "college_mgmt": "🎓", "lms": "📚"}
    for sample in samples:
        icon = icons.get(sample.get("id", ""), "📋")
        st.markdown(
            f"""
            <div class="br-card br-card-info">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;">
                <div class="br-card-title" style="font-size:1.15rem;margin:0;">{icon} {safe_esc(sample.get('name', ''))}</div>
                <span class="br-badge br-badge-info">{safe_esc(sample.get('category', ''))}</span>
              </div>
              <div class="br-card-text" style="margin:0.45rem 0 0.7rem 0;">{safe_esc(sample.get('short_description', ''))}</div>
              <div class="br-verbatim" style="font-size:0.89rem;">{safe_esc(sample.get('request', ''))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        c1, c2 = st.columns([2.1, 2.3])
        with c1:
            if st.button(f"⚡  Load & Test {sample['name']}", key=f"load_samp_{sample['id']}", type="primary", use_container_width=True):
                load_sample_into_state(sample, navigate=True)


# ---------------------------------------------------------------------------
# Page 5: ABOUT BRIEFREADY
# ---------------------------------------------------------------------------
def page_about() -> None:
    st.markdown('<div class="br-page-title">About BriefReady</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="br-page-sub">Built by Team Code Warrior for CodeOfDuty Hackathon — Round 2: The Build.</div>',
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            """
            <div class="br-card br-card-missing">
              <div class="br-card-title">🚨 The Problem</div>
              <div class="br-card-text">
                Clients often describe software projects using unclear, incomplete, or vague phrases like
                <i>"make it modern, fast, and attractive"</i>. Misunderstandings between clients, developers,
                and project managers lead to scope creep, missed deadlines, and costly rework.
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            """
            <div class="br-card br-card-confirmed">
              <div class="br-card-title">💡 Our Solution</div>
              <div class="br-card-text">
                BriefReady converts raw client requests into structured, traceable, editable project briefs.
                It separates confirmed requirements from vague wording, flags missing details as
                <b>"To be confirmed"</b>, generates prioritized client questions, and enforces human review before approval.
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("### Technology Stack & Engine Honesty")
    t1, t2, t3 = st.columns(3)
    with t1:
        st.markdown(
            """
            <div class="br-card">
              <div class="br-card-title">Frontend & UI</div>
              <div class="br-card-text">• Python Streamlit<br/>• Custom HTML5 & CSS3<br/>• Dark Navy Glassmorphism<br/>• Mobile/Tablet Responsive</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with t2:
        st.markdown(
            """
            <div class="br-card">
              <div class="br-card-title">Analysis & Storage</div>
              <div class="br-card-text">• Pure Python Rule-Based Engine<br/>• Keyword Taxonomy & RegEx<br/>• Optional spaCy Hook<br/>• SQLite Persistent Database</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with t3:
        st.markdown(
            """
            <div class="br-card">
              <div class="br-card-title">Document Exports</div>
              <div class="br-card-text">• PDF Export (ReportLab)<br/>• DOCX Export (python-docx)<br/>• TXT Export (UTF-8)<br/>• One-Click Clipboard Copy</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("### Implemented Features (Round 2) vs. Planned Features (Round 3)")
    i_col, p_col = st.columns(2)
    with i_col:
        st.markdown(
            """
            <div class="br-card br-card-confirmed">
              <div class="br-card-title">✅ Implemented Now (Round 2)</div>
              <div class="br-card-text">
                • 10+ function rule-based analyzer (<code>analyzer.py</code>)<br/>
                • Verbatim original request preservation<br/>
                • Safe HTML inline vague-word highlighting<br/>
                • Context-aware Missing Info & Open Decisions<br/>
                • Requirement traceability & deduplication<br/>
                • Editable deliverables checklist & all brief sections<br/>
                • Human review → approve → save workflow<br/>
                • Persistent SQLite history & search/filter<br/>
                • PDF, DOCX, TXT exports & section/full copy<br/>
                • Automated test suite (24+ analysis cases + DB tests)
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with p_col:
        st.markdown(
            """
            <div class="br-card br-card-decision">
              <div class="br-card-title">🚀 Planned Future Improvements (Round 3)</div>
              <div class="br-card-text">
                <b>1. Advanced AI & Multilingual Understanding</b><br/>
                Hybrid AI/NLP supporting English, Marathi & Hinglish requests for deeper contextual analysis.<br/><br/>
                <b>2. Collaboration & Client Approval Portal</b><br/>
                Secure shareable brief links where clients answer questions inline, approve items, and view revision history.<br/><br/>
                <b>3. Smart Project Management Integration</b><br/>
                Turn approved briefs into assigned tasks with deadlines and sync with Jira, Trello, Notion, or Slack.
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("### Privacy, Security & Team Code Warrior")
    st.markdown(
        """
        <div class="br-card">
          <div class="br-card-text">
            <b>Privacy & Security:</b> Zero paid API keys • Zero external AI transmission • Safe input validation (length/empty checks) • HTML-escaped rendering against XSS • Parameterized SQLite queries against SQL injection.<br/><br/>
            <b>Team Name:</b> Code Warrior &nbsp;&nbsp;|&nbsp;&nbsp; <b>Team Leader:</b> Anshuka Fande &nbsp;&nbsp;|&nbsp;&nbsp;
            <b>Team Members:</b> Anshuka Fande, Tanuja Makde, Om Rakhade
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Page 6: HELP & GUIDANCE
# ---------------------------------------------------------------------------
def page_help() -> None:
    st.markdown('<div class="br-page-title">Help & Guidance</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="br-page-sub">Quick guide to getting accurate, honest project briefs out of BriefReady.</div>',
        unsafe_allow_html=True,
    )

    with st.expander("1. How do I generate a project brief?", expanded=True):
        st.markdown(
            """
            1. Open **Create Brief** from the sidebar.
            2. Optionally enter a **Project Name** and **Project Category**.
            3. Paste the client's raw message into **Paste Project Request** (or click **Load Sample**).
            4. Click **Analyze Requirements**.
            5. Review every section — Confirmed Requirements, Vague Statements, Missing Information, Decisions Required, Original Request, Deliverables Checklist, and Client Questions.
            6. Edit any item directly, check off deliverables, tick **I reviewed this brief**, click **Approve Brief**, then **Save Final Brief** or export as PDF / DOCX / TXT.
            """
        )

    with st.expander("2. Does BriefReady use an LLM or paid AI API?"):
        st.markdown(
            """
            **No.** BriefReady currently runs a transparent, deterministic **Python Rule-Based Analysis Engine** using keyword taxonomies,
            regular expressions, sentence classification, and Jaccard duplicate detection (with an optional spaCy hook if installed locally).
            It requires **no API keys, no internet calls, and no login**. Advanced AI/NLP and multilingual understanding are planned for Round 3.
            """
        )

    with st.expander("3. What does the Completeness Indicator actually mean?"):
        st.markdown(
            """
            The Completeness Indicator (0–100%) simply measures **how much requested project information is present in the submitted text**
            (such as platform, audience, budget, deadline, user roles, tech preferences, and specificity). It does **not** guarantee project readiness,
            effort accuracy, or technical feasibility.
            """
        )

    with st.expander("4. Why are budgets, deadlines, or payment gateways marked 'To be confirmed'?"):
        st.markdown(
            """
            By design, BriefReady **never invents missing requirements**. Words like `"quickly"`, `"ASAP"`, `"soon"`, or `"reasonable budget"`
            are flagged as vague — not converted into fake dates or numbers. Only explicit currencies/dates/durations detected in the text appear as confirmed.
            """
        )

    with st.expander("5. Tips for getting the clearest possible brief"):
        st.markdown(
            """
            - Include who will use the product (e.g., customers, students, teachers, admins).
            - Specify platform clearly (responsive website, Android/iOS app, desktop, API).
            - Include concrete budget ranges and dates (e.g., `Rs. 1,20,000`, `within 8 weeks`, `by 15 March 2027`).
            - List must-have features separately from optional "nice-to-have" ideas.
            - Mention any existing tools, branding guidelines, or integrations (Razorpay, Stripe, WhatsApp, etc.).
            """
        )

    with st.expander("6. Where is my saved project data stored?"):
        st.markdown(
            """
            All saved projects are stored locally in the SQLite database file `data/briefready.db` on your machine.
            Your briefs stay persisted even after restarting Streamlit. No personal data is collected or transmitted externally.
            """
        )


# ---------------------------------------------------------------------------
# App Router
# ---------------------------------------------------------------------------
def main() -> None:
    load_css()
    init_session_state()
    page = render_sidebar()

    if st.session_state.get("toast_msg"):
        st.success(st.session_state["toast_msg"])
        st.session_state["toast_msg"] = None

    if page == "Home":
        page_home()
    elif page == "Create Brief":
        page_create_brief()
    elif page == "My Projects":
        page_my_projects()
    elif page == "Sample Projects":
        page_sample_projects()
    elif page == "About BriefReady":
        page_about()
    elif page == "Help & Guidance":
        page_help()
    else:
        page_home()

    render_footer()


if __name__ == "__main__":
    main()
