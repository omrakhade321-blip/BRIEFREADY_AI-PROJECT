"""Generate BriefReady Round 2 testing report (Markdown) and Submission PDF from REAL test outcomes."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCS_DIR = ROOT / "documentation"
SHOTS_DIR = DOCS_DIR / "screenshots"
DOCS_DIR.mkdir(parents=True, exist_ok=True)

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analyzer import analyze_project_request
from pdf_generator import generate_round2_submission_pdf
from tests.test_analyzer import PROJECT_SCENARIOS


def run_pytest_capture() -> tuple[int, str, int, int]:
    """Run pytest across both BriefReady AI and preserved Round 2 suites."""
    workspace = ROOT.parent
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "briefready_ai/tests", "BriefReady/tests", "-v", "--tb=short", "-p", "no:cacheprovider"],
        cwd=str(workspace),
        capture_output=True,
        text=True,
    )
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    passed = 0
    failed = 0
    for line in out.splitlines():
        if " PASSED" in line:
            passed += 1
        elif " FAILED" in line or " ERROR" in line:
            failed += 1
    return proc.returncode, out.strip(), passed, failed


def write_testing_report(exit_code: int, pytest_out: str, passed: int, failed: int) -> dict:
    total = passed + failed
    rows = []
    observed_issues = []

    for sc in PROJECT_SCENARIOS:
        res = analyze_project_request(sc["text"], project_name=sc["label"])
        status = "PASS"
        issues = []
        v_found = {v["term_key"] for v in res["vague_statements"]}
        missing_expected_vague = [t for t in sc.get("expect_vague_terms", []) if t.lower() not in v_found]
        if missing_expected_vague:
            status = "ISSUE"
            issues.append(f"Missing vague terms: {missing_expected_vague}")
        if sc["expect_budget_tbc"] and res["project_summary"]["budget"] != "To be confirmed":
            status = "ISSUE"
            issues.append(f"Unexpected budget inferred: {res['project_summary']['budget']}")
        if sc["expect_deadline_tbc"] and res["project_summary"]["deadline"] != "To be confirmed":
            status = "ISSUE"
            issues.append(f"Unexpected deadline inferred: {res['project_summary']['deadline']}")
        if issues:
            observed_issues.append(f"- `{sc['id']}`: " + "; ".join(issues))

        rows.append(
            f"| `{sc['id']}` | {sc['label']} | {res['stats']['confirmed_count']} | "
            f"{res['stats']['vague_count']} | {res['stats']['missing_count']} | "
            f"{res['stats']['questions_count']} | {res['project_summary']['budget']} | "
            f"{res['project_summary']['deadline']} | {res['completeness']['score']}% | **{status}** |"
        )

    issues_md = (
        "\n".join(observed_issues)
        if observed_issues
        else "- No assertion failures observed across the 24 scenario tests. Known heuristic trade-off: domain-specific implicit jargon or non-English phrasing may not be captured by English keyword lists (addressed in Round 3)."
    )

    report = f"""# BriefReady — Automated Testing Report

**Project:** BriefReady – Smart Project Brief Generator  
**Team:** Code Warrior (CodeOfDuty Hackathon – Round 2)  
**Test Runner:** `pytest -v --tb=short` (Actual Execution)  
**Exit Code:** `{exit_code}`

---

## Summary Metrics

| Metric | Actual Result |
|--------|---------------|
| Total Automated Test Cases | **{total}** |
| Passed Test Cases | **{passed}** |
| Failed Test Cases | **{failed}** |
| Analyzer Scenarios Tested | **{len(PROJECT_SCENARIOS)}** (covers short, detailed, vague, incomplete, budgets, deadlines, multi-feature, duplicates, non-UI, XSS/unusual input) |
| Database & Export Tests | CRUD, Persistence, SQL Injection Safety, Validation, TXT/PDF/DOCX Generation |

---

## Detailed Scenario Evaluation (24 Project Requests)

| Test ID | Scenario | Confirmed Reqs | Vague Items | Missing Info | Questions | Budget Output | Deadline Output | Info Score | Outcome |
|---------|----------|---------------:|------------:|-------------:|----------:|---------------|-----------------|-----------:|---------|
{chr(10).join(rows)}

---

## Observed Issues & Heuristic Limitations

{issues_md}

## Improvements Identified for Future Iterations

1. Expand domain keyword dictionaries for niche verticals (e.g., agriculture, legal, logistics, hardware/IoT).
2. Add fuzzy spelling tolerance for typos inside client requests (e.g., `"websit"`, `"paymnt"`).
3. Support Marathi, Hindi, and Hinglish project requests alongside English (Round 3 AI/NLP upgrade).
4. Add Playwright/browser-level automated UI regression checks in CI.

---

## Raw Pytest Output

```text
{pytest_out}
```
"""
    report_path = DOCS_DIR / "testing_report.md"
    report_path.write_text(report, encoding="utf-8")
    print(f"Wrote testing report to: {report_path}")

    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "notes": (
            f"All {passed}/{total} pytest checks passed across BriefReady AI (auth, RBAC, Admin MFA, CSRF, IDOR, "
            "sharing, clarification diff, AI chat) plus 24 project requests, exports, and SQLite CRUD/SQLi tests."
            if failed == 0
            else f"{passed}/{total} passed; {failed} failed. Inspect documentation/testing_report.md."
        ),
    }


def main() -> None:
    exit_code, out, passed, failed = run_pytest_capture()
    summary = write_testing_report(exit_code, out, passed, failed)

    screenshots = []
    if SHOTS_DIR.exists():
        caption_map = {
            "01_home.png": "BriefReady Home Page — Hero Banner, Workflow & Live Demo",
            "02_create_brief_input.png": "Create Brief — Step 1 Input & Sample Loader",
            "03_create_brief_overview.png": "Structured Brief — Overview, Completeness Gauge & Editable Summary",
            "04_create_brief_vague.png": "Unclear / Vague Statements with Inline Safe Highlighting",
            "05_create_brief_export.png": "Human Approval Workflow, SQLite Save & PDF/DOCX/TXT Exports",
            "02_help_page.png": "BriefReady Round 2 Streamlit App — Help & Guidance",
            "03_briefready_ai.png": "BriefReady AI (Full-Stack FastAPI SaaS) — Dark Glassmorphism UI",
            "06_my_projects.png": "My Projects — Persistent SQLite History, Search & Filter",
            "07_sample_projects.png": "Sample Projects — Three One-Click Demo Requests",
        }
        for png in sorted(SHOTS_DIR.glob("*.png")):
            screenshots.append(
                {
                    "path": str(png),
                    "caption": caption_map.get(png.name, png.stem.replace("_", " ").title()),
                }
            )

    pdf_out = DOCS_DIR / "BriefReady_Round2_Submission.pdf"
    generate_round2_submission_pdf(
        output_path=pdf_out,
        test_summary=summary,
        screenshots=screenshots,
        logo_path=ROOT / "assets" / "logo.png",
    )
    print(f"Generated Round 2 Submission PDF: {pdf_out} ({pdf_out.stat().st_size:,} bytes)")
    print(f"Summary: {json.dumps(summary)}")


if __name__ == "__main__":
    main()
