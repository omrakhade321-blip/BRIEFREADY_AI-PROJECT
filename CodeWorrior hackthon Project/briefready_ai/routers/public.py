"""Public endpoints: health check, capabilities, rate-limited guest demo, and tokenized share links."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from ..ai_engine import generate_brief
from ..config import settings
from ..db import db_session, utc_now_iso
from ..deps import get_client_ip
from ..security import hash_token, rate_limiter, verify_password

router = APIRouter(prefix="/api", tags=["Public"])


class DemoBriefRequest(BaseModel):
    text: str = Field(..., min_length=5, max_length=6000)
    project_title: str = Field(default="Guest Demo Brief", max_length=120)
    category: str = Field(default="", max_length=100)


class ShareAccessRequest(BaseModel):
    password: Optional[str] = Field(default="", max_length=128)


@router.get("/health")
def health_check():
    """Production health-check endpoint verifying DB connectivity."""
    db_ok = False
    try:
        with db_session() as conn:
            conn.execute("SELECT 1;").fetchone()
            db_ok = True
    except Exception:
        db_ok = False
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "ai_engine": settings.active_ai_engine(),
        "timestamp": utc_now_iso(),
    }


@router.get("/config/public")
def public_config():
    """Expose non-secret frontend capability flags."""
    caps = settings.public_capabilities()
    with db_session() as conn:
        anns = conn.execute(
            "SELECT id, title, message, level, created_at FROM announcements WHERE is_active = 1 ORDER BY id DESC LIMIT 5;"
        ).fetchall()
        caps["announcements"] = [dict(a) for a in anns]
    return caps


@router.post("/demo/analyze")
def guest_demo_analyze(payload: DemoBriefRequest, request: Request):
    """Limited guest demo brief generation (rate-limited, not persisted)."""
    ip = get_client_ip(request)
    allowed, retry = rate_limiter.allow(f"demo:{ip}", max_requests=10, window_seconds=300)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Guest demo rate limit reached. Try again in {retry}s or sign up for full access.",
        )
    try:
        brief, usage = generate_brief(payload.text, payload.project_title, payload.category)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO ai_usage_records (user_id, project_id, action, engine_used, input_chars, output_chars, latency_ms, success, error_code, created_at)
            VALUES (NULL, NULL, 'guest_demo', ?, ?, ?, ?, 1, ?, ?);
            """,
            (usage["engine_used"], usage["input_chars"], usage["output_chars"], usage["latency_ms"], usage["error_code"], utc_now_iso()),
        )
    return {
        "guest_demo": True,
        "brief": brief,
        "usage": {"engine_used": usage["engine_used"], "latency_ms": usage["latency_ms"]},
    }


@router.post("/share/{token}")
def access_shared_brief(token: str, payload: ShareAccessRequest, request: Request):
    """View a read-only shared project brief via secure hashed token with expiry & optional password."""
    ip = get_client_ip(request)
    allowed, retry = rate_limiter.allow(f"share:{ip}", max_requests=30, window_seconds=60)
    if not allowed:
        raise HTTPException(status_code=429, detail=f"Too many requests. Retry in {retry}s.")

    with db_session() as conn:
        row = conn.execute(
            """
            SELECT sl.*, p.title, p.category, p.project_uid, p.current_version, pb.brief_json, pb.approval_status
            FROM shared_links sl
            JOIN projects p ON p.id = sl.project_id
            JOIN project_briefs pb ON pb.project_id = p.id
            WHERE sl.token_hash = ?;
            """,
            (hash_token(token),),
        ).fetchone()

        if not row or row["is_revoked"]:
            raise HTTPException(status_code=404, detail="Shared link not found or has been revoked.")

        if row["expires_at"]:
            try:
                exp = datetime.strptime(row["expires_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                if datetime.now(timezone.utc) >= exp:
                    raise HTTPException(status_code=410, detail="This shared link has expired.")
            except ValueError:
                pass

        if row["password_hash"]:
            if not payload.password:
                return {"requires_password": True, "label": row["label"]}
            if not verify_password(row["password_hash"], payload.password):
                raise HTTPException(status_code=403, detail="Incorrect share link password.")

        conn.execute("UPDATE shared_links SET view_count = view_count + 1 WHERE id = ?;", (int(row["id"]),))
        return {
            "requires_password": False,
            "project_uid": row["project_uid"],
            "title": row["title"],
            "category": row["category"],
            "version": int(row["current_version"]),
            "approval_status": row["approval_status"],
            "expires_at": row["expires_at"],
            "view_count": int(row["view_count"]) + 1,
            "brief": json.loads(row["brief_json"]),
        }
