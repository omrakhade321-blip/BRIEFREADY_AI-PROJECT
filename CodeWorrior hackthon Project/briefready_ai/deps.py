"""Shared FastAPI security dependencies (auth cookies, CSRF, RBAC, MFA, IP extraction)."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import Depends, HTTPException, Request, status

from .auth_service import get_session_user
from .config import settings
from .security import constant_time_equal


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").strip()
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "unknown")[:64]


def get_optional_user(request: Request) -> Optional[Dict[str, Any]]:
    raw_token = request.cookies.get(settings.session_cookie_name)
    return get_session_user(raw_token)


def require_user(
    request: Request,
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
) -> Dict[str, Any]:
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    # Enforce CSRF token on all state-changing authenticated API calls!
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent_csrf = request.headers.get("x-csrf-token", "")
        if not sent_csrf or not constant_time_equal(sent_csrf, user.get("csrf_token", "")):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid or missing CSRF token.",
            )
    return user


def require_admin(user: Dict[str, Any] = Depends(require_user)) -> Dict[str, Any]:
    if user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required.",
        )
    if settings.require_admin_mfa and not user.get("mfa_verified"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator MFA verification required.",
        )
    return user
