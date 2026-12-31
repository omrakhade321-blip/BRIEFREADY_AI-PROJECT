"""Authentication & profile endpoints with Argon2id, HttpOnly cookies, CSRF, MFA, and rate limiting."""

from __future__ import annotations

from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field

from ..auth_service import (
    authenticate_user,
    change_password,
    delete_user_account,
    register_user,
    request_password_reset,
    reset_password_with_token,
    revoke_session,
    update_profile,
    verify_email_token,
)
from ..config import settings
from ..deps import get_client_ip, get_optional_user, require_user
from ..security import rate_limiter

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = False
    mfa_code: str = Field(default="", max_length=10)


class VerifyEmailRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=256)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=120)
    company: str = Field(default="", max_length=120)
    job_title: str = Field(default="", max_length=120)
    bio: str = Field(default="", max_length=600)
    notification_prefs: Optional[Dict[str, bool]] = None


class DeleteAccountRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=128)


def _set_session_cookie(response: Response, token: str, remember_me: bool) -> None:
    max_age = settings.session_remember_days * 86400 if remember_me else settings.session_ttl_hours * 3600
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=max_age,
        path="/",
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
def api_register(payload: RegisterRequest, request: Request):
    ip = get_client_ip(request)
    allowed, retry = rate_limiter.allow(f"register:{ip}", max_requests=10, window_seconds=300)
    if not allowed:
        raise HTTPException(status_code=429, detail=f"Too many signup attempts. Retry in {retry}s.")
    try:
        return register_user(payload.email, payload.password, payload.full_name, ip_address=ip)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))


@router.post("/login")
def api_login(payload: LoginRequest, request: Request, response: Response):
    ip = get_client_ip(request)
    allowed, retry = rate_limiter.allow(f"login:{ip}:{payload.email.lower()}", max_requests=15, window_seconds=300)
    if not allowed:
        raise HTTPException(status_code=429, detail=f"Too many login attempts. Retry in {retry}s.")
    try:
        result = authenticate_user(
            email=payload.email,
            password=payload.password,
            remember_me=payload.remember_me,
            ip_address=ip,
            user_agent=request.headers.get("user-agent", ""),
            admin_only=False,
            mfa_code=payload.mfa_code,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    _set_session_cookie(response, result["session_token"], payload.remember_me)
    return {
        "message": "Login successful.",
        "user": {
            "id": result["user_id"],
            "email": result["email"],
            "role": result["role"],
            "mfa_verified": result["mfa_verified"],
        },
        "csrf_token": result["csrf_token"],
        "expires_at": result["expires_at"],
    }


@router.post("/admin-login")
def api_admin_login(payload: LoginRequest, request: Request, response: Response):
    ip = get_client_ip(request)
    allowed, retry = rate_limiter.allow(f"admin_login:{ip}", max_requests=10, window_seconds=300)
    if not allowed:
        raise HTTPException(status_code=429, detail=f"Too many admin login attempts. Retry in {retry}s.")
    try:
        result = authenticate_user(
            email=payload.email,
            password=payload.password,
            remember_me=False,
            ip_address=ip,
            user_agent=request.headers.get("user-agent", ""),
            admin_only=True,
            mfa_code=payload.mfa_code,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    _set_session_cookie(response, result["session_token"], False)
    return {
        "message": "Administrator login verified.",
        "user": {
            "id": result["user_id"],
            "email": result["email"],
            "role": result["role"],
            "mfa_verified": result["mfa_verified"],
        },
        "csrf_token": result["csrf_token"],
        "expires_at": result["expires_at"],
    }


@router.post("/logout")
def api_logout(request: Request, response: Response, user=Depends(get_optional_user)):
    raw_token = request.cookies.get(settings.session_cookie_name)
    revoke_session(
        raw_token,
        actor_id=user["id"] if user else None,
        actor_email=user["email"] if user else "",
        ip_address=get_client_ip(request),
    )
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    return {"message": "Signed out safely."}


@router.get("/me")
def api_me(user=Depends(get_optional_user)):
    if not user:
        return {"authenticated": False, "user": None, "csrf_token": None}
    return {
        "authenticated": True,
        "csrf_token": user["csrf_token"],
        "user": {
            "id": user["id"],
            "email": user["email"],
            "role": user["role"],
            "is_verified": user["is_verified"],
            "mfa_enabled": user["mfa_enabled"],
            "mfa_verified": user["mfa_verified"],
            "daily_ai_limit": user["daily_ai_limit"],
            "last_login_at": user["last_login_at"],
            "created_at": user["created_at"],
            "full_name": user["full_name"],
            "company": user["company"],
            "job_title": user["job_title"],
            "bio": user["bio"],
            "notification_prefs": user["notification_prefs"],
        },
    }


@router.post("/verify-email")
def api_verify_email(payload: VerifyEmailRequest):
    if not verify_email_token(payload.token):
        raise HTTPException(status_code=400, detail="Verification token is invalid or expired.")
    return {"message": "Email verified successfully."}


@router.post("/forgot-password")
def api_forgot_password(payload: ForgotPasswordRequest, request: Request):
    ip = get_client_ip(request)
    allowed, retry = rate_limiter.allow(f"forgot:{ip}", max_requests=8, window_seconds=300)
    if not allowed:
        raise HTTPException(status_code=429, detail=f"Too many requests. Retry in {retry}s.")
    return request_password_reset(payload.email, ip_address=ip)


@router.post("/reset-password")
def api_reset_password(payload: ResetPasswordRequest, request: Request):
    try:
        ok = reset_password_with_token(payload.token, payload.new_password, ip_address=get_client_ip(request))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not ok:
        raise HTTPException(status_code=400, detail="Reset token is invalid or expired.")
    return {"message": "Password reset successfully. Please sign in with your new password."}


@router.post("/change-password")
def api_change_password(payload: ChangePasswordRequest, request: Request, user=Depends(require_user)):
    try:
        change_password(
            user_id=user["id"],
            current_password=payload.current_password,
            new_password=payload.new_password,
            current_session_id=user["session_id"],
            ip_address=get_client_ip(request),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    return {"message": "Password changed and other sessions signed out."}


@router.put("/profile")
def api_update_profile(payload: ProfileUpdateRequest, user=Depends(require_user)):
    update_profile(
        user_id=user["id"],
        full_name=payload.full_name,
        company=payload.company,
        job_title=payload.job_title,
        bio=payload.bio,
        notification_prefs=payload.notification_prefs,
    )
    return {"message": "Profile updated."}


@router.delete("/account")
def api_delete_account(payload: DeleteAccountRequest, request: Request, response: Response, user=Depends(require_user)):
    try:
        delete_user_account(user["id"], payload.password, ip_address=get_client_ip(request))
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    return {"message": "Account and all associated data deleted permanently."}


@router.get("/google")
def api_google_oauth_info():
    """Honest Google OAuth status endpoint (requires server GOOGLE_CLIENT_ID & SECRET)."""
    if not settings.google_oauth_configured:
        raise HTTPException(
            status_code=501,
            detail="Google Authentication requires GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET configured in server .env.",
        )
    redirect_uri = f"{settings.app_base_url}/api/auth/google/callback"
    url = (
        "https://accounts.google.com/o/oauth2/v2/auth"
        f"?client_id={settings.google_client_id}"
        f"&redirect_uri={redirect_uri}"
        "&response_type=code&scope=openid%20email%20profile"
    )
    return {"auth_url": url}
