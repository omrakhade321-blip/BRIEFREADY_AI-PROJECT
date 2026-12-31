"""SQLite persistence layer for BriefReady - Smart Project Brief Generator.

All SQL operations use parameterized queries to prevent SQL injection.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_DB_PATH = DATA_DIR / "briefready.db"

VALID_APPROVAL_STATUSES = {"Draft", "Reviewed", "Approved"}


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _connect(db_path: Optional[Path | str] = None) -> sqlite3.Connection:
    target = Path(db_path) if db_path else DEFAULT_DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db(db_path: Optional[Path | str] = None) -> None:
    """Create the projects table and indexes if they do not exist."""
    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_uid TEXT UNIQUE NOT NULL,
                project_name TEXT NOT NULL,
                project_category TEXT DEFAULT '',
                original_request TEXT NOT NULL,
                generated_analysis TEXT NOT NULL,
                edited_brief TEXT NOT NULL,
                completeness_score INTEGER DEFAULT 0,
                approval_status TEXT NOT NULL DEFAULT 'Draft',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                approved_at TEXT
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_projects_name ON projects(project_name);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_projects_status ON projects(approval_status);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_projects_updated ON projects(updated_at DESC);"
        )
        conn.commit()


def _serialize_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    item = dict(row)
    for field in ("generated_analysis", "edited_brief"):
        raw = item.get(field)
        if isinstance(raw, str):
            try:
                item[field] = json.loads(raw)
            except json.JSONDecodeError:
                item[field] = {}
    return item


def _generate_uid() -> str:
    stamp = datetime.now().strftime("%Y%m%d")
    token = uuid.uuid4().hex[:6].upper()
    return f"BR-{stamp}-{token}"


def save_project(
    project_name: str,
    original_request: str,
    generated_analysis: Dict[str, Any],
    edited_brief: Optional[Dict[str, Any]] = None,
    project_category: str = "",
    approval_status: str = "Draft",
    db_path: Optional[Path | str] = None,
) -> int:
    """Insert a new project record and return its integer Project ID."""
    init_db(db_path)

    clean_name = (project_name or "").strip() or "Untitled Project Brief"
    clean_category = (project_category or "").strip()
    if not isinstance(original_request, str) or not original_request.strip():
        raise ValueError("Original request text cannot be empty.")

    status = approval_status if approval_status in VALID_APPROVAL_STATUSES else "Draft"
    final_brief = edited_brief if edited_brief is not None else generated_analysis
    score = int(
        (final_brief.get("completeness") or generated_analysis.get("completeness") or {}).get(
            "score", 0
        )
    )
    score = max(0, min(100, score))

    now = _now_iso()
    approved_at = now if status == "Approved" else None
    project_uid = _generate_uid()

    with _connect(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO projects (
                project_uid,
                project_name,
                project_category,
                original_request,
                generated_analysis,
                edited_brief,
                completeness_score,
                approval_status,
                created_at,
                updated_at,
                approved_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                project_uid,
                clean_name[:200],
                clean_category[:120],
                original_request,
                _serialize_json(generated_analysis),
                _serialize_json(final_brief),
                score,
                status,
                now,
                now,
                approved_at,
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def get_project(
    project_id: int,
    db_path: Optional[Path | str] = None,
) -> Optional[Dict[str, Any]]:
    """Fetch a single project by its integer ID."""
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM projects WHERE id = ?;",
            (int(project_id),),
        ).fetchone()
    return _row_to_dict(row) if row else None


def list_projects(
    search_query: str = "",
    status_filter: str = "All",
    db_path: Optional[Path | str] = None,
) -> List[Dict[str, Any]]:
    """List saved projects ordered by last updated descending, with optional search & status filter."""
    init_db(db_path)

    clauses: List[str] = []
    params: List[Any] = []

    if search_query and search_query.strip():
        pattern = f"%{search_query.strip()}%"
        clauses.append(
            "(project_name LIKE ? OR project_category LIKE ? OR original_request LIKE ? OR project_uid LIKE ?)"
        )
        params.extend([pattern, pattern, pattern, pattern])

    if status_filter and status_filter != "All" and status_filter in VALID_APPROVAL_STATUSES:
        clauses.append("approval_status = ?")
        params.append(status_filter)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"SELECT * FROM projects {where_sql} ORDER BY updated_at DESC, id DESC;"

    with _connect(db_path) as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
    return [_row_to_dict(r) for r in rows]


def update_project(
    project_id: int,
    edited_brief: Dict[str, Any],
    project_name: Optional[str] = None,
    project_category: Optional[str] = None,
    approval_status: Optional[str] = None,
    db_path: Optional[Path | str] = None,
) -> bool:
    """Update an existing saved project's edited brief and optional metadata."""
    init_db(db_path)
    existing = get_project(project_id, db_path=db_path)
    if not existing:
        return False

    new_name = (
        (project_name.strip() if project_name is not None else existing["project_name"])
        or "Untitled Project Brief"
    )
    new_category = (
        project_category.strip()
        if project_category is not None
        else (existing.get("project_category") or "")
    )
    new_status = (
        approval_status
        if (approval_status is not None and approval_status in VALID_APPROVAL_STATUSES)
        else existing["approval_status"]
    )
    score = int(
        (edited_brief.get("completeness") or {}).get(
            "score", existing.get("completeness_score", 0)
        )
    )
    score = max(0, min(100, score))

    now = _now_iso()
    approved_at = existing.get("approved_at")
    if new_status == "Approved" and not approved_at:
        approved_at = now
    elif new_status != "Approved":
        approved_at = None

    with _connect(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE projects
            SET project_name = ?,
                project_category = ?,
                edited_brief = ?,
                completeness_score = ?,
                approval_status = ?,
                updated_at = ?,
                approved_at = ?
            WHERE id = ?;
            """,
            (
                new_name[:200],
                new_category[:120],
                _serialize_json(edited_brief),
                score,
                new_status,
                now,
                approved_at,
                int(project_id),
            ),
        )
        conn.commit()
        return cursor.rowcount > 0


def update_approval_status(
    project_id: int,
    approval_status: str,
    db_path: Optional[Path | str] = None,
) -> bool:
    """Update only the approval status of a project."""
    if approval_status not in VALID_APPROVAL_STATUSES:
        raise ValueError(f"Invalid approval status: {approval_status}")

    init_db(db_path)
    now = _now_iso()
    approved_at = now if approval_status == "Approved" else None

    with _connect(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE projects
            SET approval_status = ?,
                updated_at = ?,
                approved_at = ?
            WHERE id = ?;
            """,
            (approval_status, now, approved_at, int(project_id)),
        )
        conn.commit()
        return cursor.rowcount > 0


def delete_project(
    project_id: int,
    db_path: Optional[Path | str] = None,
) -> bool:
    """Delete a project record by ID."""
    init_db(db_path)
    with _connect(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM projects WHERE id = ?;",
            (int(project_id),),
        )
        conn.commit()
        return cursor.rowcount > 0


def get_project_stats(db_path: Optional[Path | str] = None) -> Dict[str, int]:
    """Return aggregate counts for dashboard display."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT approval_status, COUNT(*) AS cnt FROM projects GROUP BY approval_status;"
        ).fetchall()
    counts = {"total": 0, "Draft": 0, "Reviewed": 0, "Approved": 0}
    for row in rows:
        status = row["approval_status"]
        cnt = int(row["cnt"])
        counts["total"] += cnt
        if status in counts:
            counts[status] = cnt
    return counts
