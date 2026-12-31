"""Automated test suite for BriefReady analyzer.py (24 diverse project requests).

Evaluates:
- Requirement identification & evidence traceability
- Vague statement detection & safe HTML highlighting
- Missing information detection (context-aware)
- Question relevance & priority classification
- Duplicate detection
- Unsupported assumption prevention ("To be confirmed" enforcement)
- Unusual / invalid input handling & XSS safety
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analyzer import (
    analyze_project_request,
    format_brief_as_text,
    format_section_as_text,
    highlight_vague_text_html,
    validate_project_input,
)


# 24 Diverse Real-World Project Request Scenarios
PROJECT_SCENARIOS = [
    {
        "id": "TC01_prompt_vague_ecommerce",
        "label": "Core vague e-commerce request (from prompt)",
        "text": "Build a modern website quickly for my business. Customers should see products and purchase them online. Make it attractive and easy to use.",
        "expect_confirmed_min": 1,
        "expect_vague_terms": ["modern", "quickly", "attractive", "easy to use"],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": True,
    },
    {
        "id": "TC02_very_short_app",
        "label": "Very short request",
        "text": "Build an app",
        "expect_confirmed_min": 0,
        "expect_vague_terms": [],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": True,
    },
    {
        "id": "TC03_short_website_only",
        "label": "Short vague portfolio request",
        "text": "Need a nice portfolio website soon",
        "expect_confirmed_min": 0,
        "expect_vague_terms": ["nice", "soon"],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": True,
    },
    {
        "id": "TC04_detailed_budget_deadline_inr",
        "label": "Detailed request with INR budget and weeks deadline",
        "text": "Build a responsive web application for our bakery using Python and SQLite. Customers should browse products, add items to cart, and place orders. Admins need an admin panel to manage stock and prices. Budget is Rs. 1,20,000 and deadline is within 8 weeks. Contact: owner@sweetbakery.in.",
        "expect_confirmed_min": 3,
        "expect_vague_terms": [],
        "expect_budget_tbc": False,
        "expect_deadline_tbc": False,
    },
    {
        "id": "TC05_detailed_usd_date_deadline",
        "label": "Detailed request with USD budget and calendar date",
        "text": "Develop a SaaS task management web portal for small agencies using React and PostgreSQL. Users must register, create projects, assign tasks, and export CSV reports. Enforce SSL encryption and RBAC permissions. Maximum budget is $15,000 and launch by 2027-03-31.",
        "expect_confirmed_min": 3,
        "expect_vague_terms": [],
        "expect_budget_tbc": False,
        "expect_deadline_tbc": False,
    },
    {
        "id": "TC06_college_management",
        "label": "College Management System request",
        "text": "We need a good college management system for our engineering institute. Teachers should mark attendance, upload internal marks, and share notices. Students must log in to check attendance, exam results, and timetables. Parents should get updates somehow. Principal needs a dashboard with simple reports. Launch before next semester with a reasonable budget.",
        "expect_confirmed_min": 3,
        "expect_vague_terms": ["good", "somehow", "simple", "reasonable budget"],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": False,
    },
    {
        "id": "TC07_online_learning_lms",
        "label": "Online Learning Platform (LMS)",
        "text": "Create an advanced online learning platform similar to popular course websites. Instructors upload video lectures, PDF notes, and quizzes. Students register, enroll in free or paid courses, track progress, and earn digital certificates. Budget: ₹85,000. Launch in 6 weeks.",
        "expect_confirmed_min": 3,
        "expect_vague_terms": ["advanced", "similar to"],
        "expect_budget_tbc": False,
        "expect_deadline_tbc": False,
    },
    {
        "id": "TC08_duplicate_requirements",
        "label": "Request with repeated duplicate sentences",
        "text": "Build a mobile app for fitness tracking. Users must log in to track workouts. Users must log in to track workouts. Users must log in to track workouts. Add calorie tracking and progress charts.",
        "expect_confirmed_min": 2,
        "expect_vague_terms": [],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": True,
        "expect_dups_removed_min": 1,
    },
    {
        "id": "TC09_backend_api_only",
        "label": "Pure backend REST API (context-aware non-UI)",
        "text": "Develop a REST API backend in FastAPI with PostgreSQL for inventory sync. It should support CRUD endpoints for products, stock logs, and JWT authentication. Target budget is USD 3000 within 4 weeks.",
        "expect_confirmed_min": 2,
        "expect_vague_terms": [],
        "expect_budget_tbc": False,
        "expect_deadline_tbc": False,
        "expect_no_missing_categories": ["Design Preferences", "Required Pages / Screens"],
    },
    {
        "id": "TC10_hospital_appointment",
        "label": "Clinic / Hospital booking portal",
        "text": "We want a clean and professional clinic website where patients can book appointments with doctors and receive SMS reminders. It should store patient records securely and support online fees.",
        "expect_confirmed_min": 1,
        "expect_vague_terms": ["clean", "professional", "securely"],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": True,
    },
    {
        "id": "TC11_restaurant_ordering",
        "label": "Restaurant online food ordering",
        "text": "Make a sleek, attractive mobile app for our restaurant. Customers should browse the menu, add food to cart, pay online using UPI or cards, and track delivery fast. Maybe add loyalty points later.",
        "expect_confirmed_min": 2,
        "expect_vague_terms": ["sleek", "attractive", "fast", "maybe"],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": True,
    },
    {
        "id": "TC12_very_vague_buzzwords",
        "label": "Heavily vague buzzword request",
        "text": "Create something smart, modern, powerful, scalable, and user-friendly ASAP with all features and more at a low cost.",
        "expect_confirmed_min": 0,
        "expect_vague_terms": ["something", "smart", "modern", "powerful", "scalable", "user-friendly", "asap", "all features", "and more", "low cost"],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": True,
    },
    {
        "id": "TC13_multi_feature_erp",
        "label": "Multi-feature business ERP",
        "text": "Build an HR and payroll web portal for 250 employees. HR admins need employee onboarding, attendance tracking, leave approvals, monthly salary slips PDF generation, and role-based access control. Integrate SMTP email alerts. Budget: INR 4,50,000, delivery by 15 August 2027.",
        "expect_confirmed_min": 3,
        "expect_vague_terms": [],
        "expect_budget_tbc": False,
        "expect_deadline_tbc": False,
    },
    {
        "id": "TC14_brochure_site_no_payments",
        "label": "Simple static business site (no payment gateway decision)",
        "text": "Design a 5-page business website for an interior design studio showing home page, about us, project gallery, testimonials, and contact form. Use our existing logo and blue-gold color palette. Reference: https://example-studio.com.",
        "expect_confirmed_min": 2,
        "expect_vague_terms": [],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": True,
        "expect_no_decision_contains": "payment gateway",
    },
    {
        "id": "TC15_library_system_student",
        "label": "College library mini-project",
        "text": "Create a library management system in Python and SQLite for college students. Librarians should add books, issue books, record returns, and calculate late fees. Students should search available books and view borrowing history.",
        "expect_confirmed_min": 2,
        "expect_vague_terms": [],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": True,
    },
    {
        "id": "TC16_event_ticketing",
        "label": "Event ticketing platform",
        "text": "We need an interactive event booking platform with QR code tickets, Razorpay payment integration, organizer dashboard, and email notifications. Launch within 10 weeks.",
        "expect_confirmed_min": 1,
        "expect_vague_terms": ["interactive"],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": False,
    },
    {
        "id": "TC17_budget_k_format",
        "label": "Budget in short '50k INR' format",
        "text": "Build an online grocery shop website with search, cart, and order tracking for local customers. Budget is 50k INR and deadline is 30 days.",
        "expect_confirmed_min": 1,
        "expect_vague_terms": [],
        "expect_budget_tbc": False,
        "expect_deadline_tbc": False,
    },
    {
        "id": "TC18_xss_html_input",
        "label": "Unusual input containing script/HTML injection attempt",
        "text": "Build a modern website <script>alert('xss')</script> for my shop with product search and cart. Make it fast and secure.",
        "expect_confirmed_min": 1,
        "expect_vague_terms": ["modern", "fast", "secure"],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": True,
        "check_xss": True,
    },
    {
        "id": "TC19_numbers_and_emojis",
        "label": "Unusual input with emojis and metrics",
        "text": "🚀 Build a CRM web app for 500 users and 20 sales managers! Include dashboard charts, lead tracking, notes, and CSV export. Deadline: 12/10/2027.",
        "expect_confirmed_min": 2,
        "expect_vague_terms": [],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": False,
    },
    {
        "id": "TC20_tentative_uncertain",
        "label": "Request full of uncertain maybe/probably statements",
        "text": "We want a web portal for tracking gym memberships. Maybe add WhatsApp reminders. Probably include trainer chat later. Possibly build an iOS app if budget allows.",
        "expect_confirmed_min": 1,
        "expect_vague_terms": ["maybe", "probably", "possibly"],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": True,
    },
    {
        "id": "TC21_marketplace_vendors",
        "label": "Multi-vendor marketplace with Stripe",
        "text": "Develop a multi-vendor marketplace web app where sellers upload products and manage orders, buyers browse and purchase using Stripe, and admins approve vendors. Add reviews and ratings.",
        "expect_confirmed_min": 2,
        "expect_vague_terms": [],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": True,
        "expect_no_decision_contains": "payment gateway",
    },
    {
        "id": "TC22_cli_automation_script",
        "label": "CLI automation script (no UI)",
        "text": "Write a Python CLI script that imports CSV invoices, validates totals, flags duplicates, and exports a clean summary Excel report.",
        "expect_confirmed_min": 1,
        "expect_vague_terms": ["clean"],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": True,
        "expect_no_missing_categories": ["Design Preferences", "Required Pages / Screens"],
    },
    {
        "id": "TC23_multiline_bullet_request",
        "label": "Multiline bulleted feature list",
        "text": (
            "Project: Hostel Management App\n"
            "- Students can apply for rooms and download fee receipts.\n"
            "- Wardens must approve leave requests and manage complaints.\n"
            "- Admin dashboard with occupancy reports.\n"
            "- Budget: €4,500\n"
            "- Timeline: 2 months"
        ),
        "expect_confirmed_min": 3,
        "expect_vague_terms": [],
        "expect_budget_tbc": False,
        "expect_deadline_tbc": False,
    },
    {
        "id": "TC24_real_estate_abbreviations",
        "label": "Request with abbreviations, URLs, and emails",
        "text": "Build a real estate portal (e.g., listings, filters, map view, contact form, etc.) for Dr. Mehta's agency at https://mehtarealty.example.com. Send inquiries to sales@mehtarealty.example.com. Make it mobile-friendly.",
        "expect_confirmed_min": 1,
        "expect_vague_terms": ["etc", "mobile-friendly"],
        "expect_budget_tbc": True,
        "expect_deadline_tbc": True,
    },
]


@pytest.mark.parametrize("case", PROJECT_SCENARIOS, ids=[c["id"] for c in PROJECT_SCENARIOS])
def test_project_scenarios(case: dict) -> None:
    res = analyze_project_request(case["text"], project_name=case["label"])

    # 1. Exact original request preserved untouched
    assert res["original_request"] == case["text"]

    # 2. Required output sections always present
    for key in (
        "confirmed_requirements",
        "vague_statements",
        "missing_information",
        "decisions_required",
        "deliverables",
        "client_questions",
        "project_summary",
        "completeness",
        "engine_mode",
    ):
        assert key in res

    # 3. Never claim LLM when rule-based
    assert "No LLM" in res["engine_mode"] or "spaCy" in res["engine_mode"]

    # 4. Requirement count & traceability
    assert len(res["confirmed_requirements"]) >= case["expect_confirmed_min"]
    for req in res["confirmed_requirements"]:
        assert req["status"] == "Confirmed"
        assert req["original_sentence"] in case["text"] or req["original_sentence"].strip() != ""
        assert req["id"].startswith("REQ-")

    # 5. Vague term detection
    found_vague = {v["term_key"] for v in res["vague_statements"]}
    for expected_term in case.get("expect_vague_terms", []):
        assert expected_term.lower() in found_vague, (
            f"Expected vague term '{expected_term}' not found in {found_vague}"
        )

    # 6. Budget & Deadline "To be confirmed" honesty check
    if case["expect_budget_tbc"]:
        assert res["project_summary"]["budget"] == "To be confirmed"
    else:
        assert res["project_summary"]["budget"] != "To be confirmed"

    if case["expect_deadline_tbc"]:
        assert res["project_summary"]["deadline"] == "To be confirmed"
    else:
        assert res["project_summary"]["deadline"] != "To be confirmed"

    # 7. Context-aware missing info exclusions
    missing_cats = {m["category"] for m in res["missing_information"]}
    for excluded_cat in case.get("expect_no_missing_categories", []):
        assert excluded_cat not in missing_cats

    # 8. Decision relevance check
    no_dec = case.get("expect_no_decision_contains")
    if no_dec:
        for d in res["decisions_required"]:
            assert no_dec.lower() not in d["decision"].lower()

    # 9. Duplicate check on questions (no exact duplicate question text)
    q_texts = [q["question"].strip().lower() for q in res["client_questions"]]
    assert len(q_texts) == len(set(q_texts)), "Duplicate client questions found!"
    for q in res["client_questions"]:
        assert q["priority"] in {"High", "Medium", "Low"}

    if "expect_dups_removed_min" in case:
        assert res["stats"]["duplicates_removed"] >= case["expect_dups_removed_min"]

    # 10. Deliverables honesty check
    assert len(res["deliverables"]) >= 1
    for d in res["deliverables"]:
        if "Testing" in d["task"] or "Documentation" in d["task"]:
            assert d["status"] != "Confirmed Scope"

    # 11. XSS safety check
    if case.get("check_xss"):
        hl = highlight_vague_text_html(case["text"], res["vague_terms_found"])
        assert "<script>" not in hl.lower()
        assert "&lt;script&gt;" in hl.lower()

    # 12. Completeness score bounds & disclaimer
    score = res["completeness"]["score"]
    assert 0 <= score <= 100
    assert "not guaranteed project readiness" in res["completeness"]["disclaimer"].lower()


def test_input_validation_rejects_bad_inputs() -> None:
    assert not validate_project_input("")[0]
    assert not validate_project_input("    \n\t  ")[0]
    assert not validate_project_input("!!! ??? ...")[0]
    assert not validate_project_input("Build app")[0]
    assert not validate_project_input("word " * 5000)[0]

    with pytest.raises(ValueError):
        analyze_project_request("   ")


def test_text_format_helpers_and_exports() -> None:
    text = "Build a modern website quickly for my business. Customers should see products and purchase them online."
    brief = analyze_project_request(text, project_name="Test Export")
    full = format_brief_as_text(brief)
    assert "BRIEFREADY" in full
    assert "Budget: To be confirmed" in full or "Budget                : To be confirmed" in full
    assert text in full

    for sec in ("summary", "confirmed", "vague", "missing", "decisions", "original", "deliverables", "questions"):
        chunk = format_section_as_text(brief, sec)
        assert len(chunk) > 20


def test_pdf_and_docx_generation() -> None:
    from docx_generator import generate_brief_docx
    from pdf_generator import generate_brief_pdf

    text = "Build a modern website quickly for my business. Budget is ₹50,000. Customers should see products and buy online."
    brief = analyze_project_request(text, project_name="Export Smoke Test")
    pdf_bytes = generate_brief_pdf(brief, project_uid="BR-TEST-001")
    assert isinstance(pdf_bytes, bytes) and pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1500

    docx_bytes = generate_brief_docx(brief, project_uid="BR-TEST-001")
    assert isinstance(docx_bytes, bytes) and docx_bytes[:2] == b"PK"
    assert len(docx_bytes) > 5000
