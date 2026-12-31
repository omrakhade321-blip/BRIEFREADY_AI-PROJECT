"""Automated test suite for BriefReady SQLite database layer (database.py)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analyzer import analyze_project_request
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


def test_sqlite_full_crud_and_persistence(tmp_path: Path) -> None:
    db_file = tmp_path / "test_briefready.db"
    init_db(db_file)
    assert db_file.exists()

    raw_req = "Build a modern website quickly for my business. Customers should purchase products online."
    analysis = analyze_project_request(raw_req, project_name="My Shop", project_category="E-commerce")

    # CREATE
    pid = save_project(
        project_name="My Shop",
        original_request=raw_req,
        generated_analysis=analysis,
        edited_brief=analysis,
        project_category="E-commerce",
        approval_status="Draft",
        db_path=db_file,
    )
    assert isinstance(pid, int) and pid > 0

    # READ (re-open fresh connection simulating app restart)
    loaded = get_project(pid, db_path=db_file)
    assert loaded is not None
    assert loaded["project_name"] == "My Shop"
    assert loaded["original_request"] == raw_req
    assert loaded["approval_status"] == "Draft"
    assert loaded["project_uid"].startswith("BR-")

    # UPDATE
    edited = dict(analysis)
    edited["project_summary"] = dict(analysis["project_summary"])
    edited["project_summary"]["budget"] = "Rs. 75,000 (Confirmed in call)"
    ok = update_project(
        pid,
        edited_brief=edited,
        project_name="My Shop v2",
        approval_status="Approved",
        db_path=db_file,
    )
    assert ok is True
    updated = get_project(pid, db_path=db_file)
    assert updated["project_name"] == "My Shop v2"
    assert updated["approval_status"] == "Approved"
    assert updated["approved_at"] is not None
    assert updated["edited_brief"]["project_summary"]["budget"] == "Rs. 75,000 (Confirmed in call)"
    # Original analysis remains preserved separately!
    assert updated["generated_analysis"]["project_summary"]["budget"] == "To be confirmed"

    # STATUS UPDATE
    assert update_approval_status(pid, "Reviewed", db_path=db_file) is True
    rev = get_project(pid, db_path=db_file)
    assert rev["approval_status"] == "Reviewed"
    assert rev["approved_at"] is None

    # SEARCH & FILTER
    assert len(list_projects(search_query="Shop v2", db_path=db_file)) == 1
    assert len(list_projects(search_query="NONEXISTENT_XYZ", db_path=db_file)) == 0
    assert len(list_projects(status_filter="Reviewed", db_path=db_file)) == 1
    assert len(list_projects(status_filter="Approved", db_path=db_file)) == 0

    # STATS
    stats = get_project_stats(db_path=db_file)
    assert stats["total"] == 1
    assert stats["Reviewed"] == 1

    # DELETE
    assert delete_project(pid, db_path=db_file) is True
    assert get_project(pid, db_path=db_file) is None
    assert get_project_stats(db_path=db_file)["total"] == 0


def test_sql_injection_safety(tmp_path: Path) -> None:
    db_file = tmp_path / "sec_test.db"
    init_db(db_file)
    req = "Build a web app with login and dashboard."
    analysis = analyze_project_request(req)
    save_project("Normal Project", req, analysis, db_path=db_file)

    malicious = "'; DROP TABLE projects; --"
    results = list_projects(search_query=malicious, db_path=db_file)
    assert results == []
    # Table must still exist and hold the saved record!
    assert len(list_projects(db_path=db_file)) == 1


def test_validation_guards(tmp_path: Path) -> None:
    db_file = tmp_path / "guard_test.db"
    with pytest.raises(ValueError):
        save_project("Empty", "   ", {}, db_path=db_file)
    with pytest.raises(ValueError):
        update_approval_status(1, "InvalidStatus", db_path=db_file)
