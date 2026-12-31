"""Authenticated user workspace, brief generation, clarification, versioning, exports, sharing, and AI chat."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field

from ..ai_engine import answer_project_chat, apply_clarifications_and_diff, generate_brief
from ..config import settings
from ..db import create_notification, db_session, get_system_setting, log_audit, utc_now_iso
from ..deps import require_user
from ..export_service import export_docx, export_markdown, export_pdf, export_txt
from ..security import generate_token, hash_password, hash_token, safe_download_filename

router = APIRouter(prefix="/api", tags=["Workspace & Briefs"])


class CreateBriefRequest(BaseModel):
    title: str = Field(default="", max_length=160)
    category: str = Field(default="", max_length=120)
    original_request: str = Field(..., min_length=5, max_length=20000)


class UpdateProjectRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=160)
    category: Optional[str] = Field(default=None, max_length=120)
    status: Optional[str] = Field(default=None)
    brief: Optional[Dict[str, Any]] = None
    change_summary: str = Field(default="Manual edit", max_length=200)


class ClarificationAnswerItem(BaseModel):
    question_id: Optional[int] = None
    question: str = Field(default="", max_length=400)
    category: str = Field(default="General", max_length=100)
    answer_text: str = Field(default="", max_length=1200)
    decision: str = Field(default="answered")


class ApplyClarificationsRequest(BaseModel):
    answers: List[ClarificationAnswerItem] = Field(..., min_length=1, max_length=50)


class CreateShareLinkRequest(BaseModel):
    label: str = Field(default="Client Read-only Link", max_length=120)
    expires_hours: int = Field(default=72, ge=1, le=2160)
    password: Optional[str] = Field(default="", max_length=128)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1500)


def _check_daily_ai_limit(conn, user: Dict[str, Any]) -> None:
    today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM ai_usage_records WHERE user_id = ? AND created_at LIKE ?;",
        (user["id"], f"{today_prefix}%"),
    ).fetchone()
    used = int(row["cnt"]) if row else 0
    limit = int(user.get("daily_ai_limit") or settings.default_daily_ai_limit)
    if used >= limit:
        raise HTTPException(
            status_code=429,
            detail=f"Daily AI brief/chat limit reached ({used}/{limit}). Contact an administrator to increase your limit.",
        )


def _assert_maintenance_ok(conn, user: Dict[str, Any]) -> None:
    if user.get("role") != "admin" and get_system_setting(conn, "maintenance_mode", "false").lower() == "true":
        raise HTTPException(status_code=503, detail="BriefReady AI is temporarily in maintenance mode.")


def _get_owned_project(conn, project_id: int, user_id: int) -> Dict[str, Any]:
    """Enforce strict user-level data isolation — prevents cross-user IDOR."""
    row = conn.execute(
        """
        SELECT p.*, pb.brief_json, pb.engine_used, pb.quality_score, pb.completeness_score,
               pb.approval_status, pb.approved_at
        FROM projects p
        LEFT JOIN project_briefs pb ON pb.project_id = p.id
        WHERE p.id = ? AND p.user_id = ?;
        """,
        (project_id, user_id),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Project not found.")
    data = dict(row)
    data["brief"] = json.loads(data["brief_json"]) if data.get("brief_json") else {}
    data.pop("brief_json", None)
    return data


def _sync_normalized_children(conn, project_id: int, brief: Dict[str, Any]) -> None:
    now = utc_now_iso()
    conn.execute("DELETE FROM requirements WHERE project_id = ?;", (project_id,))
    for r in brief.get("confirmed_requirements", []):
        conn.execute(
            """
            INSERT INTO requirements (project_id, req_code, req_type, category, priority, statement, original_sentence, status, created_at)
            VALUES (?, ?, 'confirmed', ?, 'High', ?, ?, ?, ?);
            """,
            (project_id, str(r.get("id", "REQ"))[:20], str(r.get("category", "Core Feature"))[:80], str(r.get("requirement", ""))[:1000], str(r.get("original_sentence", ""))[:1000], str(r.get("status", "Confirmed"))[:40], now),
        )
    for n in brief.get("non_functional_requirements", []):
        conn.execute(
            """
            INSERT INTO requirements (project_id, req_code, req_type, category, priority, statement, original_sentence, status, created_at)
            VALUES (?, ?, 'non_functional', ?, 'Medium', ?, '', ?, ?);
            """,
            (project_id, str(n.get("id", "NFR"))[:20], str(n.get("category", "Quality"))[:80], str(n.get("requirement", ""))[:1000], str(n.get("status", "Recommended"))[:60], now),
        )

    existing_q = conn.execute("SELECT COUNT(*) AS c FROM clarification_questions WHERE project_id = ?;", (project_id,)).fetchone()
    if int(existing_q["c"]) == 0:
        for q in brief.get("client_questions", []):
            prio = q.get("priority", "Medium")
            if prio not in ("High", "Medium", "Low"):
                prio = "Medium"
            conn.execute(
                """
                INSERT INTO clarification_questions (project_id, q_code, category, priority, question, source, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'Open', ?);
                """,
                (project_id, str(q.get("id", "Q"))[:20], str(q.get("category", "General"))[:80], prio, str(q.get("question", ""))[:600], str(q.get("source", ""))[:160], now),
            )


@router.get("/dashboard")
def get_user_dashboard(user=Depends(require_user)):
    """Real live user dashboard metrics queried directly from relational tables."""
    with db_session() as conn:
        totals = conn.execute(
            """
            SELECT
              COUNT(*) AS total_projects,
              SUM(CASE WHEN is_archived = 0 AND status = 'Draft' THEN 1 ELSE 0 END) AS drafts,
              SUM(CASE WHEN is_archived = 0 AND status = 'Approved' THEN 1 ELSE 0 END) AS approved,
              SUM(CASE WHEN is_archived = 1 THEN 1 ELSE 0 END) AS archived
            FROM projects WHERE user_id = ?;
            """,
            (user["id"],),
        ).fetchone()
        briefs_cnt = conn.execute(
            "SELECT COUNT(*) AS cnt FROM brief_versions WHERE created_by = ?;",
            (user["id"],),
        ).fetchone()
        ai_today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        ai_today = conn.execute(
            "SELECT COUNT(*) AS cnt FROM ai_usage_records WHERE user_id = ? AND created_at LIKE ?;",
            (user["id"], f"{ai_today_prefix}%"),
        ).fetchone()
        recent = conn.execute(
            """
            SELECT p.id, p.project_uid, p.title, p.category, p.status, p.is_archived,
                   p.current_version, p.updated_at, pb.quality_score, pb.completeness_score, pb.engine_used
            FROM projects p
            LEFT JOIN project_briefs pb ON pb.project_id = p.id
            WHERE p.user_id = ? AND p.is_archived = 0
            ORDER BY p.updated_at DESC LIMIT 6;
            """,
            (user["id"],),
        ).fetchall()
        unread_notifs = conn.execute(
            "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = ? AND is_read = 0;",
            (user["id"],),
        ).fetchone()
        anns = conn.execute(
            "SELECT id, title, message, level, created_at FROM announcements WHERE is_active = 1 ORDER BY id DESC LIMIT 3;"
        ).fetchall()

    return {
        "stats": {
            "total_projects": int(totals["total_projects"] or 0),
            "total_briefs_generated": int(briefs_cnt["cnt"] or 0),
            "saved_drafts": int(totals["drafts"] or 0),
            "approved_projects": int(totals["approved"] or 0),
            "archived_projects": int(totals["archived"] or 0),
            "ai_used_today": int(ai_today["cnt"] or 0),
            "daily_ai_limit": int(user["daily_ai_limit"]),
            "unread_notifications": int(unread_notifs["cnt"] or 0),
        },
        "recent_projects": [dict(r) for r in recent],
        "announcements": [dict(a) for a in anns],
    }


@router.get("/projects")
def list_user_projects(
    search: str = Query(default="", max_length=120),
    status_filter: str = Query(default="All"),
    include_archived: bool = Query(default=False),
    sort: str = Query(default="updated_desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    user=Depends(require_user),
):
    clauses = ["p.user_id = ?"]
    params: List[Any] = [user["id"]]
    if not include_archived:
        clauses.append("p.is_archived = 0")
    if status_filter and status_filter != "All":
        clauses.append("p.status = ?")
        params.append(status_filter)
    if search.strip():
        pat = f"%{search.strip()}%"
        clauses.append("(p.title LIKE ? OR p.category LIKE ? OR p.project_uid LIKE ? OR p.original_request LIKE ?)")
        params.extend([pat, pat, pat, pat])

    order_sql = {
        "updated_desc": "p.updated_at DESC, p.id DESC",
        "created_desc": "p.created_at DESC, p.id DESC",
        "title_asc": "p.title COLLATE NOCASE ASC",
        "quality_desc": "pb.quality_score DESC",
    }.get(sort, "p.updated_at DESC, p.id DESC")

    where_sql = " AND ".join(clauses)
    offset = (page - 1) * page_size
    with db_session() as conn:
        total_row = conn.execute(f"SELECT COUNT(*) AS c FROM projects p WHERE {where_sql};", tuple(params)).fetchone()
        rows = conn.execute(
            f"""
            SELECT p.id, p.project_uid, p.title, p.category, p.status, p.is_archived,
                   p.current_version, p.created_at, p.updated_at,
                   pb.engine_used, pb.quality_score, pb.completeness_score, pb.approval_status
            FROM projects p
            LEFT JOIN project_briefs pb ON pb.project_id = p.id
            WHERE {where_sql}
            ORDER BY {order_sql}
            LIMIT ? OFFSET ?;
            """,
            tuple(params + [page_size, offset]),
        ).fetchall()
    return {
        "total": int(total_row["c"] or 0),
        "page": page,
        "page_size": page_size,
        "projects": [dict(r) for r in rows],
    }


@router.post("/briefs/generate", status_code=status.HTTP_201_CREATED)
def api_generate_brief(payload: CreateBriefRequest, user=Depends(require_user)):
    with db_session() as conn:
        _assert_maintenance_ok(conn, user)
        _check_daily_ai_limit(conn, user)

    try:
        brief, usage = generate_brief(
            payload.original_request,
            project_title=payload.title,
            category=payload.category,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    now = utc_now_iso()
    uid = f"BR-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    title = brief.get("project_title") or "Untitled Project Brief"
    category = brief.get("project_category") or "Web Application"
    brief_json = json.dumps(brief, ensure_ascii=False)

    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO projects (project_uid, user_id, title, category, original_request, status, is_archived, current_version, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'Draft', 0, 1, ?, ?);
            """,
            (uid, user["id"], title[:160], category[:120], payload.original_request, now, now),
        )
        project_id = int(cur.lastrowid)
        conn.execute(
            """
            INSERT INTO project_briefs (project_id, brief_json, engine_used, quality_score, completeness_score, approval_status, updated_at)
            VALUES (?, ?, ?, ?, ?, 'Draft', ?);
            """,
            (project_id, brief_json, usage["engine_used"], int(brief.get("quality_score", 0)), int(brief["completeness"]["score"]), now),
        )
        conn.execute(
            """
            INSERT INTO brief_versions (project_id, version_number, brief_json, change_summary, created_by, created_at)
            VALUES (?, 1, ?, 'Initial generated brief', ?, ?);
            """,
            (project_id, brief_json, user["id"], now),
        )
        _sync_normalized_children(conn, project_id, brief)
        conn.execute(
            """
            INSERT INTO ai_usage_records (user_id, project_id, action, engine_used, input_chars, output_chars, latency_ms, success, error_code, created_at)
            VALUES (?, ?, 'generate_brief', ?, ?, ?, ?, 1, ?, ?);
            """,
            (user["id"], project_id, usage["engine_used"], usage["input_chars"], usage["output_chars"], usage["latency_ms"], usage["error_code"], now),
        )
        create_notification(
            conn,
            user["id"],
            "Brief Generated",
            f"Generated brief for '{title}' ({uid}) using {usage['engine_used']}.",
            category="brief",
        )
        log_audit(conn, "brief_generated", actor_id=user["id"], actor_email=user["email"], target_type="project", target_id=uid, metadata={"engine": usage["engine_used"]})

    return {
        "project_id": project_id,
        "project_uid": uid,
        "title": title,
        "category": category,
        "version": 1,
        "engine_used": usage["engine_used"],
        "brief": brief,
    }


@router.get("/projects/{project_id}")
def get_project_detail(project_id: int, user=Depends(require_user)):
    with db_session() as conn:
        proj = _get_owned_project(conn, project_id, user["id"])
        questions = conn.execute(
            """
            SELECT cq.*, ca.answer_text, ca.decision, ca.updated_at AS answered_at
            FROM clarification_questions cq
            LEFT JOIN clarification_answers ca ON ca.question_id = cq.id
            WHERE cq.project_id = ?
            ORDER BY CASE cq.priority WHEN 'High' THEN 0 WHEN 'Medium' THEN 1 ELSE 2 END, cq.id;
            """,
            (project_id,),
        ).fetchall()
        versions = conn.execute(
            "SELECT id, version_number, change_summary, created_at FROM brief_versions WHERE project_id = ? ORDER BY version_number DESC;",
            (project_id,),
        ).fetchall()
        shares = conn.execute(
            "SELECT id, label, expires_at, is_revoked, view_count, (password_hash IS NOT NULL) AS has_password, created_at FROM shared_links WHERE project_id = ? AND owner_id = ? ORDER BY id DESC;",
            (project_id, user["id"]),
        ).fetchall()
        chat = conn.execute(
            "SELECT id, role, content, engine_used, created_at FROM chat_messages WHERE project_id = ? AND user_id = ? ORDER BY id ASC LIMIT 60;",
            (project_id, user["id"]),
        ).fetchall()
    proj["clarification_questions"] = [dict(q) for q in questions]
    proj["versions"] = [dict(v) for v in versions]
    proj["shared_links"] = [dict(s) for s in shares]
    proj["chat_messages"] = [dict(m) for m in chat]
    return proj


@router.put("/projects/{project_id}")
def update_project_detail(project_id: int, payload: UpdateProjectRequest, user=Depends(require_user)):
    allowed_statuses = {"Draft", "In Clarification", "Reviewed", "Approved", "Archived"}
    with db_session() as conn:
        existing = _get_owned_project(conn, project_id, user["id"])
        now = utc_now_iso()
        new_title = (payload.title.strip() if payload.title is not None else existing["title"]) or existing["title"]
        new_cat = (payload.category.strip() if payload.category is not None else existing["category"])
        new_status = payload.status if (payload.status and payload.status in allowed_statuses) else existing["status"]
        is_archived = 1 if new_status == "Archived" else existing["is_archived"]

        new_brief = payload.brief if payload.brief is not None else existing["brief"]
        new_version = int(existing["current_version"])
        approval_status = existing.get("approval_status", "Draft")
        approved_at = existing.get("approved_at")

        if new_status == "Approved":
            approval_status = "Approved"
            approved_at = approved_at or now
            new_brief["approval_status"] = "Approved"
        elif new_status == "Reviewed":
            approval_status = "Reviewed"
            new_brief["approval_status"] = "Reviewed"

        if payload.brief is not None:
            new_version += 1
            new_brief["project_title"] = new_title
            new_brief["project_name"] = new_title
            new_brief["project_category"] = new_cat
            brief_json = json.dumps(new_brief, ensure_ascii=False)
            conn.execute(
                """
                UPDATE project_briefs
                SET brief_json = ?, quality_score = ?, completeness_score = ?, approval_status = ?, approved_at = ?, updated_at = ?
                WHERE project_id = ?;
                """,
                (
                    brief_json,
                    max(0, min(100, int(new_brief.get("quality_score", existing.get("quality_score", 0))))),
                    max(0, min(100, int((new_brief.get("completeness") or {}).get("score", existing.get("completeness_score", 0))))),
                    approval_status,
                    approved_at,
                    now,
                    project_id,
                ),
            )
            conn.execute(
                "INSERT INTO brief_versions (project_id, version_number, brief_json, change_summary, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?);",
                (project_id, new_version, brief_json, payload.change_summary[:200], user["id"], now),
            )
        else:
            conn.execute(
                "UPDATE project_briefs SET approval_status = ?, approved_at = ?, updated_at = ? WHERE project_id = ?;",
                (approval_status, approved_at, now, project_id),
            )

        conn.execute(
            "UPDATE projects SET title = ?, category = ?, status = ?, is_archived = ?, current_version = ?, updated_at = ? WHERE id = ? AND user_id = ?;",
            (new_title[:160], new_cat[:120], new_status, is_archived, new_version, now, project_id, user["id"]),
        )
        create_notification(conn, user["id"], "Brief Updated", f"Project '{new_title}' saved (v{new_version}, {new_status}).", category="brief")
    return {"message": "Project updated.", "version": new_version, "status": new_status}


@router.delete("/projects/{project_id}")
def delete_user_project(project_id: int, user=Depends(require_user)):
    with db_session() as conn:
        proj = _get_owned_project(conn, project_id, user["id"])
        conn.execute("DELETE FROM projects WHERE id = ? AND user_id = ?;", (project_id, user["id"]))
        log_audit(conn, "project_deleted", actor_id=user["id"], actor_email=user["email"], target_type="project", target_id=proj["project_uid"])
    return {"message": "Project deleted permanently."}


@router.post("/projects/{project_id}/duplicate", status_code=status.HTTP_201_CREATED)
def duplicate_project(project_id: int, user=Depends(require_user)):
    with db_session() as conn:
        src = _get_owned_project(conn, project_id, user["id"])
        now = utc_now_iso()
        new_uid = f"BR-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        new_title = f"{src['title']} (Copy)"[:160]
        brief = dict(src["brief"])
        brief["project_title"] = new_title
        brief["project_name"] = new_title
        brief["approval_status"] = "Draft"
        brief_json = json.dumps(brief, ensure_ascii=False)
        cur = conn.execute(
            """
            INSERT INTO projects (project_uid, user_id, title, category, original_request, status, is_archived, current_version, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'Draft', 0, 1, ?, ?);
            """,
            (new_uid, user["id"], new_title, src["category"], src["original_request"], now, now),
        )
        new_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO project_briefs (project_id, brief_json, engine_used, quality_score, completeness_score, approval_status, updated_at) VALUES (?, ?, ?, ?, ?, 'Draft', ?);",
            (new_id, brief_json, src["engine_used"], int(src["quality_score"]), int(src["completeness_score"]), now),
        )
        conn.execute(
            "INSERT INTO brief_versions (project_id, version_number, brief_json, change_summary, created_by, created_at) VALUES (?, 1, ?, ?, ?, ?);",
            (new_id, brief_json, f"Duplicated from {src['project_uid']}", user["id"], now),
        )
        _sync_normalized_children(conn, new_id, brief)
    return {"message": "Project duplicated.", "project_id": new_id, "project_uid": new_uid}


@router.post("/projects/{project_id}/archive")
def toggle_archive_project(project_id: int, archive: bool = True, user=Depends(require_user)):
    with db_session() as conn:
        _get_owned_project(conn, project_id, user["id"])
        new_status = "Archived" if archive else "Draft"
        conn.execute(
            "UPDATE projects SET is_archived = ?, status = ?, updated_at = ? WHERE id = ? AND user_id = ?;",
            (1 if archive else 0, new_status, utc_now_iso(), project_id, user["id"]),
        )
    return {"message": "Project archived." if archive else "Project restored from archive.", "status": new_status}


@router.post("/projects/{project_id}/clarify")
def apply_clarification(project_id: int, payload: ApplyClarificationsRequest, user=Depends(require_user)):
    with db_session() as conn:
        proj = _get_owned_project(conn, project_id, user["id"])
        now = utc_now_iso()
        ans_dicts = [a.model_dump() for a in payload.answers]

        for a in ans_dicts:
            qid = a.get("question_id")
            if qid:
                q_row = conn.execute(
                    "SELECT id, question, category FROM clarification_questions WHERE id = ? AND project_id = ?;",
                    (qid, project_id),
                ).fetchone()
                if q_row:
                    a["question"] = q_row["question"]
                    a["category"] = q_row["category"]
                    dec = a.get("decision") if a.get("decision") in ("answered", "confirmed", "rejected", "edited") else "answered"
                    conn.execute(
                        """
                        INSERT INTO clarification_answers (question_id, user_id, answer_text, decision, updated_at)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(question_id) DO UPDATE SET answer_text = excluded.answer_text, decision = excluded.decision, updated_at = excluded.updated_at;
                        """,
                        (qid, user["id"], a["answer_text"][:1200], dec, now),
                    )
                    q_status = "Confirmed" if dec == "confirmed" else ("Rejected" if dec == "rejected" else "Answered")
                    conn.execute("UPDATE clarification_questions SET status = ? WHERE id = ?;", (q_status, qid))

        updated_brief, diff = apply_clarifications_and_diff(proj["brief"], ans_dicts)
        new_version = int(proj["current_version"]) + 1
        brief_json = json.dumps(updated_brief, ensure_ascii=False)
        conn.execute(
            "UPDATE project_briefs SET brief_json = ?, quality_score = ?, completeness_score = ?, updated_at = ? WHERE project_id = ?;",
            (brief_json, int(updated_brief.get("quality_score", 0)), int(updated_brief["completeness"]["score"]), now, project_id),
        )
        conn.execute(
            "INSERT INTO brief_versions (project_id, version_number, brief_json, change_summary, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?);",
            (project_id, new_version, brief_json, diff["summary"][:200], user["id"], now),
        )
        conn.execute(
            "UPDATE projects SET status = 'In Clarification', current_version = ?, updated_at = ? WHERE id = ? AND user_id = ?;",
            (new_version, now, project_id, user["id"]),
        )
        create_notification(conn, user["id"], "Brief Regenerated", diff["summary"], category="brief")
    return {"version": new_version, "brief": updated_brief, "diff": diff}


@router.post("/projects/{project_id}/versions/{version_number}/restore")
def restore_brief_version(project_id: int, version_number: int, user=Depends(require_user)):
    with db_session() as conn:
        proj = _get_owned_project(conn, project_id, user["id"])
        ver = conn.execute(
            "SELECT brief_json FROM brief_versions WHERE project_id = ? AND version_number = ?;",
            (project_id, version_number),
        ).fetchone()
        if not ver:
            raise HTTPException(status_code=404, detail="Version not found.")
        brief_json = ver["brief_json"]
        brief = json.loads(brief_json)
        new_version = int(proj["current_version"]) + 1
        now = utc_now_iso()
        conn.execute(
            "UPDATE project_briefs SET brief_json = ?, quality_score = ?, completeness_score = ?, updated_at = ? WHERE project_id = ?;",
            (brief_json, int(brief.get("quality_score", 0)), int((brief.get("completeness") or {}).get("score", 0)), now, project_id),
        )
        conn.execute(
            "INSERT INTO brief_versions (project_id, version_number, brief_json, change_summary, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?);",
            (project_id, new_version, brief_json, f"Restored from v{version_number}", user["id"], now),
        )
        conn.execute("UPDATE projects SET current_version = ?, updated_at = ? WHERE id = ?;", (new_version, now, project_id))
    return {"message": f"Restored v{version_number} as v{new_version}.", "version": new_version, "brief": brief}


@router.get("/projects/{project_id}/export/{fmt}")
def export_project_brief(project_id: int, fmt: str, user=Depends(require_user)):
    with db_session() as conn:
        proj = _get_owned_project(conn, project_id, user["id"])
    brief = proj["brief"]
    title = proj["title"]
    uid = proj["project_uid"]

    if fmt == "pdf":
        data = export_pdf(brief, project_uid=uid)
        media = "application/pdf"
    elif fmt == "docx":
        data = export_docx(brief, project_uid=uid)
        media = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif fmt == "md":
        data = export_markdown(brief, project_uid=uid)
        media = "text/markdown; charset=utf-8"
    elif fmt == "txt":
        data = export_txt(brief)
        media = "text/plain; charset=utf-8"
    else:
        raise HTTPException(status_code=400, detail="Unsupported export format. Use pdf, docx, md, or txt.")

    fname = safe_download_filename(title, fmt)
    return Response(
        content=data,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.post("/projects/{project_id}/share", status_code=status.HTTP_201_CREATED)
def create_share_link(project_id: int, payload: CreateShareLinkRequest, user=Depends(require_user)):
    with db_session() as conn:
        if get_system_setting(conn, "share_links_enabled", "true").lower() != "true":
            raise HTTPException(status_code=403, detail="Share links are disabled by the administrator.")
        proj = _get_owned_project(conn, project_id, user["id"])
        raw_token = generate_token(24)
        expires_at = (datetime.now(timezone.utc) + timedelta(hours=payload.expires_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
        pw_hash = hash_password(payload.password) if (payload.password and payload.password.strip()) else None
        cur = conn.execute(
            """
            INSERT INTO shared_links (project_id, owner_id, token_hash, label, password_hash, expires_at, is_revoked, view_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 0, 0, ?);
            """,
            (project_id, user["id"], hash_token(raw_token), payload.label[:120], pw_hash, expires_at, utc_now_iso()),
        )
        log_audit(conn, "share_link_created", actor_id=user["id"], actor_email=user["email"], target_type="project", target_id=proj["project_uid"], metadata={"expires_at": expires_at, "password_protected": bool(pw_hash)})
    return {
        "share_id": int(cur.lastrowid),
        "token": raw_token,
        "share_url": f"{settings.app_base_url}/#share/{raw_token}",
        "expires_at": expires_at,
        "password_protected": bool(pw_hash),
    }


@router.delete("/projects/{project_id}/share/{share_id}")
def revoke_share_link(project_id: int, share_id: int, user=Depends(require_user)):
    with db_session() as conn:
        _get_owned_project(conn, project_id, user["id"])
        cur = conn.execute(
            "UPDATE shared_links SET is_revoked = 1 WHERE id = ? AND project_id = ? AND owner_id = ?;",
            (share_id, project_id, user["id"]),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Share link not found.")
    return {"message": "Share link revoked."}


@router.post("/projects/{project_id}/chat")
def project_chat(project_id: int, payload: ChatRequest, user=Depends(require_user)):
    with db_session() as conn:
        _assert_maintenance_ok(conn, user)
        _check_daily_ai_limit(conn, user)
        proj = _get_owned_project(conn, project_id, user["id"])

    try:
        reply, engine = answer_project_chat(proj["brief"], payload.message)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    now = utc_now_iso()
    with db_session() as conn:
        conn.execute(
            "INSERT INTO chat_messages (project_id, user_id, role, content, engine_used, created_at) VALUES (?, ?, 'user', ?, '', ?);",
            (project_id, user["id"], payload.message[:1500], now),
        )
        conn.execute(
            "INSERT INTO chat_messages (project_id, user_id, role, content, engine_used, created_at) VALUES (?, ?, 'assistant', ?, ?, ?);",
            (project_id, user["id"], reply, engine, now),
        )
        conn.execute(
            """
            INSERT INTO ai_usage_records (user_id, project_id, action, engine_used, input_chars, output_chars, latency_ms, success, created_at)
            VALUES (?, ?, 'project_chat', ?, ?, ?, 0, 1, ?);
            """,
            (user["id"], project_id, engine, len(payload.message), len(reply), now),
        )
    return {"reply": reply, "engine_used": engine, "created_at": now}
