"""Administrator endpoints — protected by RBAC + MFA-verified session.

PRIVACY GUARANTEE: Does NOT expose private user project contents to admins by default.
All administrative actions are written to `audit_logs`.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from ..config import settings
from ..db import create_db_backup, create_notification, db_session, log_audit, utc_now_iso
from ..deps import get_client_ip, require_admin

router = APIRouter(prefix="/api/admin", tags=["Admin (Protected)"])


class RoleUpdateRequest(BaseModel):
    role: str = Field(..., pattern="^(user|admin)$")


class SettingUpdateRequest(BaseModel):
    value: str = Field(..., min_length=1, max_length=200)


class AnnouncementRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=120)
    message: str = Field(..., min_length=3, max_length=600)
    level: str = Field(default="info", pattern="^(info|warning|success)$")


@router.get("/analytics")
def admin_analytics(admin=Depends(require_admin)):
    """Real live platform analytics queried strictly from SQLite tables."""
    week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    day_ago = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")

    with db_session() as conn:
        u_stats = conn.execute(
            """
            SELECT
              COUNT(*) AS total_users,
              SUM(CASE WHEN is_suspended = 0 THEN 1 ELSE 0 END) AS active_accounts,
              SUM(CASE WHEN created_at >= ? THEN 1 ELSE 0 END) AS new_last_7d,
              SUM(CASE WHEN last_login_at >= ? THEN 1 ELSE 0 END) AS active_last_24h
            FROM users;
            """,
            (week_ago, day_ago),
        ).fetchone()
        p_stats = conn.execute("SELECT COUNT(*) AS total_projects FROM projects;").fetchone()
        b_stats = conn.execute("SELECT COUNT(*) AS total_briefs FROM brief_versions;").fetchone()
        ai_stats = conn.execute(
            """
            SELECT
              COUNT(*) AS total_calls,
              SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) AS ok_calls,
              AVG(latency_ms) AS avg_latency_ms
            FROM ai_usage_records;
            """
        ).fetchone()
        engine_breakdown = conn.execute(
            "SELECT engine_used, COUNT(*) AS cnt FROM ai_usage_records GROUP BY engine_used ORDER BY cnt DESC;"
        ).fetchall()
        daily_usage = conn.execute(
            """
            SELECT substr(created_at, 1, 10) AS day, COUNT(*) AS cnt
            FROM ai_usage_records
            GROUP BY day ORDER BY day DESC LIMIT 7;
            """
        ).fetchall()
        recent_activity = conn.execute(
            """
            SELECT id, actor_email, action, target_type, target_id, severity, created_at
            FROM audit_logs ORDER BY id DESC LIMIT 12;
            """
        ).fetchall()
        suspicious_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM audit_logs WHERE severity IN ('warning', 'critical') AND created_at >= ?;",
            (week_ago,),
        ).fetchone()

    return {
        "metrics": {
            "total_users": int(u_stats["total_users"] or 0),
            "active_accounts": int(u_stats["active_accounts"] or 0),
            "new_registrations_7d": int(u_stats["new_last_7d"] or 0),
            "active_users_24h": int(u_stats["active_last_24h"] or 0),
            "total_projects": int(p_stats["total_projects"] or 0),
            "total_briefs_generated": int(b_stats["total_briefs"] or 0),
            "total_ai_calls": int(ai_stats["total_calls"] or 0),
            "ai_success_calls": int(ai_stats["ok_calls"] or 0),
            "avg_latency_ms": round(float(ai_stats["avg_latency_ms"] or 0), 1),
            "security_events_7d": int(suspicious_count["cnt"] or 0),
        },
        "system_health": {
            "database": "connected",
            "ai_engine": settings.active_ai_engine(),
            "google_oauth": "configured" if settings.google_oauth_configured else "not_configured",
            "smtp": "configured" if settings.smtp_configured else "not_configured",
            "admin_mfa_enforced": settings.require_admin_mfa,
        },
        "engine_breakdown": [dict(r) for r in engine_breakdown],
        "daily_usage": list(reversed([dict(r) for r in daily_usage])),
        "recent_activity": [dict(r) for r in recent_activity],
    }


@router.get("/users")
def admin_list_users(
    search: str = Query(default="", max_length=120),
    role: str = Query(default="All"),
    admin=Depends(require_admin),
):
    clauses = ["1=1"]
    params = []
    if search.strip():
        pat = f"%{search.strip()}%"
        clauses.append("(u.email LIKE ? OR p.full_name LIKE ?)")
        params.extend([pat, pat])
    if role in ("user", "admin", "guest"):
        clauses.append("r.name = ?")
        params.append(role)
    where_sql = " AND ".join(clauses)

    with db_session() as conn:
        rows = conn.execute(
            f"""
            SELECT u.id, u.email, r.name AS role, u.is_verified, u.is_suspended,
                   u.mfa_enabled, u.daily_ai_limit, u.last_login_at, u.created_at,
                   p.full_name, p.company,
                   (SELECT COUNT(*) FROM projects pr WHERE pr.user_id = u.id) AS project_count
            FROM users u
            JOIN user_roles r ON r.id = u.role_id
            LEFT JOIN user_profiles p ON p.user_id = u.id
            WHERE {where_sql}
            ORDER BY u.id DESC LIMIT 200;
            """,
            tuple(params),
        ).fetchall()
    return {"users": [dict(r) for r in rows]}


@router.post("/users/{target_user_id}/suspend")
def admin_suspend_user(target_user_id: int, request: Request, suspend: bool = True, admin=Depends(require_admin)):
    if target_user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="Administrators cannot suspend their own account.")
    with db_session() as conn:
        row = conn.execute("SELECT email FROM users WHERE id = ?;", (target_user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found.")
        now = utc_now_iso()
        conn.execute("UPDATE users SET is_suspended = ?, updated_at = ? WHERE id = ?;", (1 if suspend else 0, now, target_user_id))
        if suspend:
            conn.execute("UPDATE user_sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL;", (now, target_user_id))
            create_notification(conn, target_user_id, "Account Suspended", "Your account was suspended by an administrator.", category="security")
        else:
            create_notification(conn, target_user_id, "Account Reactivated", "Your account has been reactivated.", category="account")
        log_audit(
            conn,
            "admin_user_suspended" if suspend else "admin_user_reactivated",
            actor_id=admin["id"],
            actor_email=admin["email"],
            target_type="user",
            target_id=str(target_user_id),
            ip_address=get_client_ip(request),
            severity="warning",
        )
    return {"message": "User suspended." if suspend else "User reactivated."}


@router.put("/users/{target_user_id}/role")
def admin_change_role(target_user_id: int, payload: RoleUpdateRequest, request: Request, admin=Depends(require_admin)):
    if target_user_id == admin["id"] and payload.role != "admin":
        raise HTTPException(status_code=400, detail="Cannot remove your own admin role.")
    with db_session() as conn:
        role_row = conn.execute("SELECT id FROM user_roles WHERE name = ?;", (payload.role,)).fetchone()
        if not role_row:
            raise HTTPException(status_code=400, detail="Invalid role.")
        cur = conn.execute("UPDATE users SET role_id = ?, updated_at = ? WHERE id = ?;", (int(role_row["id"]), utc_now_iso(), target_user_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="User not found.")
        log_audit(
            conn,
            "admin_role_changed",
            actor_id=admin["id"],
            actor_email=admin["email"],
            target_type="user",
            target_id=str(target_user_id),
            ip_address=get_client_ip(request),
            severity="critical",
            metadata={"new_role": payload.role},
        )
    return {"message": f"User role updated to {payload.role}."}


@router.get("/settings")
def admin_get_settings(admin=Depends(require_admin)):
    with db_session() as conn:
        rows = conn.execute("SELECT key, value, description, updated_at FROM system_settings ORDER BY key;").fetchall()
    return {"settings": [dict(r) for r in rows]}


@router.put("/settings/{key}")
def admin_update_setting(key: str, payload: SettingUpdateRequest, request: Request, admin=Depends(require_admin)):
    with db_session() as conn:
        cur = conn.execute(
            "UPDATE system_settings SET value = ?, updated_at = ? WHERE key = ?;",
            (payload.value.strip(), utc_now_iso(), key),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Setting key not found.")
        log_audit(
            conn,
            "admin_setting_updated",
            actor_id=admin["id"],
            actor_email=admin["email"],
            target_type="setting",
            target_id=key,
            ip_address=get_client_ip(request),
            severity="warning",
            metadata={"value": payload.value.strip()},
        )
    return {"message": f"Setting '{key}' updated."}


@router.post("/announcements")
def admin_create_announcement(payload: AnnouncementRequest, request: Request, admin=Depends(require_admin)):
    with db_session() as conn:
        cur = conn.execute(
            "INSERT INTO announcements (title, message, level, is_active, created_by, created_at) VALUES (?, ?, ?, 1, ?, ?);",
            (payload.title.strip(), payload.message.strip(), payload.level, admin["id"], utc_now_iso()),
        )
        log_audit(
            conn,
            "admin_announcement_created",
            actor_id=admin["id"],
            actor_email=admin["email"],
            target_type="announcement",
            target_id=str(cur.lastrowid),
            ip_address=get_client_ip(request),
        )
    return {"id": int(cur.lastrowid), "message": "Announcement published."}


@router.get("/audit-logs")
def admin_audit_logs(
    severity: str = Query(default="All"),
    limit: int = Query(default=100, ge=1, le=300),
    admin=Depends(require_admin),
):
    with db_session() as conn:
        if severity in ("info", "warning", "critical"):
            rows = conn.execute(
                "SELECT * FROM audit_logs WHERE severity = ? ORDER BY id DESC LIMIT ?;",
                (severity, limit),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?;", (limit,)).fetchall()
    return {"logs": [dict(r) for r in rows]}


@router.post("/backup")
def admin_trigger_backup(request: Request, admin=Depends(require_admin)):
    dest = create_db_backup()
    with db_session() as conn:
        log_audit(
            conn,
            "admin_backup_created",
            actor_id=admin["id"],
            actor_email=admin["email"],
            target_type="database",
            target_id=dest.name,
            ip_address=get_client_ip(request),
            severity="warning",
        )
    return {"message": "Database backup created.", "backup_file": dest.name}
