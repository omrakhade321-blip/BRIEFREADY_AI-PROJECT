# BriefReady — Automated Testing Report

**Project:** BriefReady – Smart Project Brief Generator  
**Team:** Code Warrior (CodeOfDuty Hackathon – Round 2)  
**Test Runner:** `pytest -v --tb=short` (Actual Execution)  
**Exit Code:** `0`

---

## Summary Metrics

| Metric | Actual Result |
|--------|---------------|
| Total Automated Test Cases | **35** |
| Passed Test Cases | **35** |
| Failed Test Cases | **0** |
| Analyzer Scenarios Tested | **24** (covers short, detailed, vague, incomplete, budgets, deadlines, multi-feature, duplicates, non-UI, XSS/unusual input) |
| Database & Export Tests | CRUD, Persistence, SQL Injection Safety, Validation, TXT/PDF/DOCX Generation |

---

## Detailed Scenario Evaluation (24 Project Requests)

| Test ID | Scenario | Confirmed Reqs | Vague Items | Missing Info | Questions | Budget Output | Deadline Output | Info Score | Outcome |
|---------|----------|---------------:|------------:|-------------:|----------:|---------------|-----------------|-----------:|---------|
| `TC01_prompt_vague_ecommerce` | Core vague e-commerce request (from prompt) | 2 | 4 | 8 | 15 | To be confirmed | To be confirmed | 50% | **PASS** |
| `TC02_very_short_app` | Very short request | 0 | 0 | 8 | 9 | To be confirmed | To be confirmed | 14% | **PASS** |
| `TC03_short_website_only` | Short vague portfolio request | 1 | 2 | 7 | 10 | To be confirmed | To be confirmed | 24% | **PASS** |
| `TC04_detailed_budget_deadline_inr` | Detailed request with INR budget and weeks deadline | 5 | 0 | 2 | 3 | Rs. 1,20,000 | within 8 weeks | 94% | **PASS** |
| `TC05_detailed_usd_date_deadline` | Detailed request with USD budget and calendar date | 4 | 0 | 4 | 6 | $15,000 | 2027-03-31 | 76% | **PASS** |
| `TC06_college_management` | College Management System request | 5 | 4 | 6 | 12 | To be confirmed | before next semester | 60% | **PASS** |
| `TC07_online_learning_lms` | Online Learning Platform (LMS) | 5 | 2 | 5 | 12 | ₹85,000 | in 6 weeks | 88% | **PASS** |
| `TC08_duplicate_requirements` | Request with repeated duplicate sentences | 3 | 0 | 8 | 11 | To be confirmed | To be confirmed | 54% | **PASS** |
| `TC09_backend_api_only` | Pure backend REST API (context-aware non-UI) | 3 | 0 | 1 | 3 | USD 3000 | within 4 weeks | 90% | **PASS** |
| `TC10_hospital_appointment` | Clinic / Hospital booking portal | 2 | 3 | 7 | 16 | To be confirmed | To be confirmed | 56% | **PASS** |
| `TC11_restaurant_ordering` | Restaurant online food ordering | 2 | 4 | 8 | 15 | To be confirmed | To be confirmed | 50% | **PASS** |
| `TC12_very_vague_buzzwords` | Heavily vague buzzword request | 1 | 10 | 9 | 19 | To be confirmed | To be confirmed | 18% | **PASS** |
| `TC13_multi_feature_erp` | Multi-feature business ERP | 4 | 0 | 4 | 7 | INR 4,50,000 | 15 August 2027 | 88% | **PASS** |
| `TC14_brochure_site_no_payments` | Simple static business site (no payment gateway decision) | 3 | 0 | 4 | 6 | To be confirmed | To be confirmed | 60% | **PASS** |
| `TC15_library_system_student` | College library mini-project | 3 | 0 | 8 | 12 | To be confirmed | To be confirmed | 52% | **PASS** |
| `TC16_event_ticketing` | Event ticketing platform | 2 | 1 | 6 | 9 | To be confirmed | within 10 weeks | 58% | **PASS** |
| `TC17_budget_k_format` | Budget in short '50k INR' format | 2 | 0 | 6 | 8 | 50k INR, Budget is 50k | 30 days | 80% | **PASS** |
| `TC18_xss_html_input` | Unusual input containing script/HTML injection attempt | 1 | 3 | 8 | 15 | To be confirmed | To be confirmed | 20% | **PASS** |
| `TC19_numbers_and_emojis` | Unusual input with emojis and metrics | 3 | 0 | 6 | 9 | To be confirmed | 12/10/2027 | 64% | **PASS** |
| `TC20_tentative_uncertain` | Request full of uncertain maybe/probably statements | 1 | 3 | 8 | 15 | To be confirmed | To be confirmed | 20% | **PASS** |
| `TC21_marketplace_vendors` | Multi-vendor marketplace with Stripe | 2 | 0 | 7 | 12 | To be confirmed | To be confirmed | 56% | **PASS** |
| `TC22_cli_automation_script` | CLI automation script (no UI) | 1 | 1 | 4 | 6 | To be confirmed | To be confirmed | 46% | **PASS** |
| `TC23_multiline_bullet_request` | Multiline bulleted feature list | 5 | 0 | 5 | 7 | €4,500 | 2 months | 78% | **PASS** |
| `TC24_real_estate_abbreviations` | Request with abbreviations, URLs, and emails | 1 | 2 | 8 | 14 | To be confirmed | To be confirmed | 26% | **PASS** |

---

## Observed Issues & Heuristic Limitations

- No assertion failures observed across the 24 scenario tests. Known heuristic trade-off: domain-specific implicit jargon or non-English phrasing may not be captured by English keyword lists (addressed in Round 3).

## Improvements Identified for Future Iterations

1. Expand domain keyword dictionaries for niche verticals (e.g., agriculture, legal, logistics, hardware/IoT).
2. Add fuzzy spelling tolerance for typos inside client requests (e.g., `"websit"`, `"paymnt"`).
3. Support Marathi, Hindi, and Hinglish project requests alongside English (Round 3 AI/NLP upgrade).
4. Add Playwright/browser-level automated UI regression checks in CI.

---

## Raw Pytest Output

```text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\VICTUS\AppData\Local\Programs\Python\Python312\python.exe
rootdir: C:\Users\VICTUS\OneDrive\Documents\CodeWorrior hackthon Project
plugins: anyio-4.16.0
collecting ... collected 35 items

briefready_ai/tests/test_briefready_ai.py::test_security_headers_and_health PASSED [  2%]
briefready_ai/tests/test_briefready_ai.py::test_auth_lifecycle_lockout_and_reset PASSED [  5%]
briefready_ai/tests/test_briefready_ai.py::test_admin_mfa_rbac_and_privacy PASSED [  8%]
briefready_ai/tests/test_briefready_ai.py::test_workspace_clarification_versions_exports_sharing_chat_and_idor PASSED [ 11%]
briefready_ai/tests/test_briefready_ai.py::test_guest_demo_endpoint PASSED [ 14%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC01_prompt_vague_ecommerce] PASSED [ 17%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC02_very_short_app] PASSED [ 20%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC03_short_website_only] PASSED [ 22%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC04_detailed_budget_deadline_inr] PASSED [ 25%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC05_detailed_usd_date_deadline] PASSED [ 28%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC06_college_management] PASSED [ 31%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC07_online_learning_lms] PASSED [ 34%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC08_duplicate_requirements] PASSED [ 37%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC09_backend_api_only] PASSED [ 40%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC10_hospital_appointment] PASSED [ 42%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC11_restaurant_ordering] PASSED [ 45%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC12_very_vague_buzzwords] PASSED [ 48%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC13_multi_feature_erp] PASSED [ 51%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC14_brochure_site_no_payments] PASSED [ 54%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC15_library_system_student] PASSED [ 57%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC16_event_ticketing] PASSED [ 60%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC17_budget_k_format] PASSED [ 62%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC18_xss_html_input] PASSED [ 65%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC19_numbers_and_emojis] PASSED [ 68%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC20_tentative_uncertain] PASSED [ 71%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC21_marketplace_vendors] PASSED [ 74%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC22_cli_automation_script] PASSED [ 77%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC23_multiline_bullet_request] PASSED [ 80%]
BriefReady/tests/test_analyzer.py::test_project_scenarios[TC24_real_estate_abbreviations] PASSED [ 82%]
BriefReady/tests/test_analyzer.py::test_input_validation_rejects_bad_inputs PASSED [ 85%]
BriefReady/tests/test_analyzer.py::test_text_format_helpers_and_exports PASSED [ 88%]
BriefReady/tests/test_analyzer.py::test_pdf_and_docx_generation PASSED   [ 91%]
BriefReady/tests/test_database.py::test_sqlite_full_crud_and_persistence PASSED [ 94%]
BriefReady/tests/test_database.py::test_sql_injection_safety PASSED      [ 97%]
BriefReady/tests/test_database.py::test_validation_guards PASSED         [100%]

============================== warnings summary ===============================
..\..\..\AppData\Local\Programs\Python\Python312\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\VICTUS\AppData\Local\Programs\Python\Python312\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 35 passed, 1 warning in 4.86s ========================
```
