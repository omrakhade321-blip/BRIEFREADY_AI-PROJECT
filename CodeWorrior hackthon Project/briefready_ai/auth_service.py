"""Authentication, session, MFA, token, and profile service for BriefReady AI."""

from __future__ import annotations

import json
import smtplib
import sqlite3
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any, Dict, Optional, Tuple

from .config import settings
from .db import create_notification, db_session, log_audit, utc_now_iso
from .security import (
    generate_token,
    hash_password,
    hash_token,
    validate_password_strength,
    verify_mfa_code,
    verify_password,
)


def _future_iso(hours: int = 0, days: int = 0, minutes: int = 0) -> str:
    dt = datetime.now(timezone.utc) + timedelta(hours=hours, days=days, minutes=minutes)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _is_expired(iso_str: Optional[str]) -> bool:
    if not iso_str:
        return True
    try:
        dt = datetime.strptime(iso_str, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) >= dt
    except ValueError:
        return True


def _send_email_if_configured(to_email: str, subject: str, body: str) -> bool:
    if not settings.smtp_configured:
        return False
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from
        msg["To"] = to_email
        msg.set_content(body)
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            if settings.smtp_use_tls:
                server.starttls()
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        return True
    except Exception:
        return False


def _create_auth_token(conn: sqlite3.Connection, user_id: int, token_type: str, ttl_hours: int) -> str:
    raw = generate_token(32)
    conn.execute(
        """
        INSERT INTO auth_tokens (user_id, token_hash, token_type, expires_at, created_at)
        VALUES (?, ?, ?, ?, ?);
        """,
        (user_id, hash_token(raw), token_type, _future_iso(hours=ttl_hours), utc_now_iso()),
    )
    return raw


def create_session(
    conn: sqlite3.Connection,
    user_id: int,
    remember_me: bool = False,
    mfa_verified: bool = False,
    ip_address: str = "",
    user_agent: str = "",
) -> Tuple[str, str, str]:
    raw_token = generate_token(32)
    csrf_token = generate_token(24)
    expires_at = (
        _future_iso(days=settings.session_remember_days)
        if remember_me
        else _future_iso(hours=settings.session_ttl_hours)
    )
    conn.execute(
        """
        INSERT INTO user_sessions (user_id, token_hash, csrf_token, remember_me, mfa_verified, ip_address, user_agent, expires_at, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        (
            user_id,
            hash_token(raw_token),
            csrf_token,
            1 if remember_me else 0,
            1 if mfa_verified else 0,
            (ip_address or "")[:64],
            (user_agent or "")[:240],
            expires_at,
            utc_now_iso(),
        ),
    )
    return raw_token, csrf_token, expires_at


def get_session_user(raw_token: str | None) -> Optional[Dict[str, Any]]:
    if not raw_token:
        return None
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT s.id AS session_id, s.csrf_token, s.expires_at, s.revoked_at, s.mfa_verified,
                   u.id AS user_id, u.email, u.is_verified, u.is_suspended, u.mfa_enabled,
                   u.daily_ai_limit, u.last_login_at, u.created_at,
                   r.name AS role,
                   p.full_name, p.company, p.job_title, p.bio, p.notification_prefs
            FROM user_sessions s
            JOIN users u ON u.id = s.user_id
            JOIN user_roles r ON r.id = u.role_id
            LEFT JOIN user_profiles p ON p.user_id = u.id
            WHERE s.token_hash = ?;
            """,
            (hash_token(raw_token),),
        ).fetchone()
        if not row:
            return None
        if row["revoked_at"] or _is_expired(row["expires_at"]) or row["is_suspended"]:
            return None
        prefs = {}
        try:
            prefs = json.loads(row["notification_prefs"] or "{}")
        except json.JSONDecodeError:
            prefs = {}
        return {
            "session_id": int(row["session_id"]),
            "csrf_token": row["csrf_token"],
            "mfa_verified": bool(row["mfa_verified"]),
            "id": int(row["user_id"]),
            "email": row["email"],
            "role": row["role"],
            "is_verified": bool(row["is_verified"]),
            "is_suspended": bool(row["is_suspended"]),
            "mfa_enabled": bool(row["mfa_enabled"]),
            "daily_ai_limit": int(row["daily_ai_limit"]),
            "last_login_at": row["last_login_at"],
            "created_at": row["created_at"],
            "full_name": row["full_name"] or "",
            "company": row["company"] or "",
            "job_title": row["job_title"] or "",
            "bio": row["bio"] or "",
            "notification_prefs": prefs,
        }


def register_user(email: str, password: str, full_name: str = "", ip_address: str = "") -> Dict[str, Any]:
    clean_email = (email or "").strip().lower()
    if "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        raise ValueError("Please enter a valid email address.")
    ok, err = validate_password_strength(password)
    if not ok:
        raise ValueError(err)

    with db_session() as conn:
        allow_reg = conn.execute("SELECT value FROM system_settings WHERE key = 'allow_registrations';").fetchone()
        if allow_reg and str(allow_reg["value"]).lower() == "false":
            raise PermissionError("New registrations are currently disabled by the administrator.")

        exists = conn.execute("SELECT id FROM users WHERE email = ?;", (clean_email,)).fetchone()
        if exists:
            raise ValueError("An account with this email already exists.")

        # NEVER allow users to register as admin via public signup!
        role_row = conn.execute("SELECT id FROM user_roles WHERE name = 'user';").fetchone()
        user_role_id = int(role_row["id"])
        now = utc_now_iso()
        limit_row = conn.execute("SELECT value FROM system_settings WHERE key = 'daily_ai_limit';").fetchone()
        daily_limit = int(limit_row["value"]) if limit_row else settings.default_daily_ai_limit

        cur = conn.execute(
            """
            INSERT INTO users (email, password_hash, role_id, is_verified, is_suspended, daily_ai_limit, created_at, updated_at)
            VALUES (?, ?, ?, 0, 0, ?, ?, ?);
            """,
            (clean_email, hash_password(password), user_role_id, daily_limit, now, now),
        )
        user_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO user_profiles (user_id, full_name, updated_at) VALUES (?, ?, ?);",
            (user_id, (full_name or clean_email.split("@")[0]).strip()[:120], now),
        )
        verify_token = _create_auth_token(conn, user_id, "email_verify", ttl_hours=24)
        verify_url = f"{settings.app_base_url}/verify-email?token={verify_token}"
        email_sent = _send_email_if_configured(
            clean_email,
            "Verify your BriefReady AI email",
            f"Welcome to BriefReady AI!\n\nVerify your email address using this link:\n{verify_url}\n\nThis link expires in 24 hours.",
        )

        create_notification(
            conn,
            user_id,
            "Welcome to BriefReady AI",
            "Your account was created successfully. Please verify your email address to complete setup.",
            category="account",
        )
        log_audit(
            conn,
            action="user_registered",
            actor_id=user_id,
            actor_email=clean_email,
            target_type="user",
            target_id=str(user_id),
            ip_address=ip_address,
        )

    result: Dict[str, Any] = {
        "user_id": user_id,
        "email": clean_email,
        "email_sent": email_sent,
        "message": "Registration successful. Please verify your email address.",
    }
    if not settings.is_prod and not email_sent:
        # Development-only preview token so judges/devs can test email verification without SMTP!
        result["dev_verify_token"] = verify_token
    return result


def authenticate_user(
    email: str,
    password: str,
    remember_me: bool = False,
    ip_address: str = "",
    user_agent: str = "",
    admin_only: bool = False,
    mfa_code: str = "",
) -> Dict[str, Any]:
    clean_email = (email or "").strip().lower()
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT u.*, r.name AS role
            FROM users u
            JOIN user_roles r ON r.id = u.role_id
            WHERE u.email = ?;
            """,
            (clean_email,),
        ).fetchone()

        generic_err = "Invalid email or password."
        if not row:
            log_audit(conn, "login_failed_unknown", actor_email=clean_email, ip_address=ip_address, severity="warning")
            conn.commit()
            raise PermissionError(generic_err)

        user_id = int(row["id"])
        if row["is_suspended"]:
            log_audit(conn, "login_blocked_suspended", actor_id=user_id, actor_email=clean_email, ip_address=ip_address, severity="warning")
            conn.commit()
            raise PermissionError("This account has been suspended. Please contact an administrator.")

        if row["locked_until"] and not _is_expired(row["locked_until"]):
            log_audit(conn, "login_blocked_lockout", actor_id=user_id, actor_email=clean_email, ip_address=ip_address, severity="warning")
            conn.commit()
            raise PermissionError("Account temporarily locked due to repeated failed attempts. Try again later.")

        if not verify_password(row["password_hash"], password):
            attempts = int(row["failed_login_attempts"]) + 1
            locked_until = None
            if attempts >= settings.max_login_attempts:
                locked_until = _future_iso(minutes=settings.lockout_minutes)
                create_notification(
                    conn,
                    user_id,
                    "Security Alert: Account Locked",
                    f"Multiple failed login attempts locked your account for {settings.lockout_minutes} minutes.",
                    category="security",
                )
            conn.execute(
                "UPDATE users SET failed_login_attempts = ?, locked_until = ?, updated_at = ? WHERE id = ?;",
                (attempts, locked_until, utc_now_iso(), user_id),
            )
            log_audit(
                conn,
                "login_failed_password",
                actor_id=user_id,
                actor_email=clean_email,
                ip_address=ip_address,
                severity="warning",
                metadata={"attempts": attempts, "locked": bool(locked_until)},
            )
            conn.commit()
            raise PermissionError(generic_err)

        role = row["role"]
        if admin_only and role != "admin":
            log_audit(conn, "admin_login_denied_role", actor_id=user_id, actor_email=clean_email, ip_address=ip_address, severity="critical")
            conn.commit()
            raise PermissionError("Administrator privileges are required for this portal.")

        mfa_verified = False
        if role == "admin" and (settings.require_admin_mfa or row["mfa_enabled"]):
            if not row["mfa_secret"]:
                raise PermissionError("Admin MFA is not configured. Run admin_init on the server.")
            if not verify_mfa_code(row["mfa_secret"], mfa_code):
                log_audit(conn, "admin_mfa_failed", actor_id=user_id, actor_email=clean_email, ip_address=ip_address, severity="critical")
                conn.commit()
                raise PermissionError("Invalid or missing 6-digit MFA authenticator code.")
            mfa_verified = True
        elif row["mfa_enabled"]:
            if not verify_mfa_code(row["mfa_secret"], mfa_code):
                raise PermissionError("Invalid or missing 6-digit MFA authenticator code.")
            mfa_verified = True

        # Reset failed attempts and record login
        now = utc_now_iso()
        conn.execute(
            "UPDATE users SET failed_login_attempts = 0, locked_until = NULL, last_login_at = ?, updated_at = ? WHERE id = ?;",
            (now, now, user_id),
        )
        raw_token, csrf_token, expires_at = create_session(
            conn,
            user_id=user_id,
            remember_me=remember_me,
            mfa_verified=mfa_verified,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        create_notification(
            conn,
            user_id,
            "New Sign-In Detected",
            f"Successful {'administrator ' if admin_only else ''}login recorded.",
            category="security",
        )
        log_audit(
            conn,
            "admin_login_success" if admin_only else "user_login_success",
            actor_id=user_id,
            actor_email=clean_email,
            target_type="user",
            target_id=str(user_id),
            ip_address=ip_address,
            severity="warning" if admin_only else "info",
            metadata={"mfa_verified": mfa_verified, "remember_me": remember_me},
        )
        return {
            "user_id": user_id,
            "email": clean_email,
            "role": role,
            "session_token": raw_token,
            "csrf_token": csrf_token,
            "expires_at": expires_at,
            "mfa_verified": mfa_verified,
        }


def revoke_session(raw_token: str | None, actor_id: Optional[int] = None, actor_email: str = "", ip_address: str = "") -> None:
    if not raw_token:
        return
    with db_session() as conn:
        conn.execute(
            "UPDATE user_sessions SET revoked_at = ? WHERE token_hash = ?;",
            (utc_now_iso(), hash_token(raw_token)),
        )
        log_audit(conn, "logout", actor_id=actor_id, actor_email=actor_email or "user", ip_address=ip_address)


def verify_email_token(raw_token: str) -> bool:
    if not raw_token:
        return False
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM auth_tokens WHERE token_hash = ? AND token_type = 'email_verify';",
            (hash_token(raw_token),),
        ).fetchone()
        if not row or row["used_at"] or _is_expired(row["expires_at"]):
            return False
        now = utc_now_iso()
        conn.execute("UPDATE auth_tokens SET used_at = ? WHERE id = ?;", (now, int(row["id"])))
        conn.execute("UPDATE users SET is_verified = 1, updated_at = ? WHERE id = ?;", (now, int(row["user_id"])))
        create_notification(
            conn,
            int(row["user_id"]),
            "Email Verified",
            "Your email address has been verified successfully.",
            category="account",
        )
        log_audit(conn, "email_verified", actor_id=int(row["user_id"]), target_type="user", target_id=str(row["user_id"]))
        return True


def request_password_reset(email: str, ip_address: str = "") -> Dict[str, Any]:
    clean_email = (email or "").strip().lower()
    response: Dict[str, Any] = {
        "message": "If an account exists for this email, a password reset link has been sent."
    }
    with db_session() as conn:
        row = conn.execute("SELECT id, email FROM users WHERE email = ?;", (clean_email,)).fetchone()
        if not row:
            return response
        user_id = int(row["id"])
        raw_token = _create_auth_token(conn, user_id, "password_reset", ttl_hours=1)
        reset_url = f"{settings.app_base_url}/reset-password?token={raw_token}"
        sent = _send_email_if_configured(
            clean_email,
            "BriefReady AI Password Reset",
            f"Reset your BriefReady AI password using the link below (valid for 1 hour):\n{reset_url}",
        )
        log_audit(conn, "password_reset_requested", actor_id=user_id, actor_email=clean_email, ip_address=ip_address)
        if not settings.is_prod and not sent:
            response["dev_reset_token"] = raw_token
    return response


def reset_password_with_token(raw_token: str, new_password: str, ip_address: str = "") -> bool:
    ok, err = validate_password_strength(new_password)
    if not ok:
        raise ValueError(err)
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM auth_tokens WHERE token_hash = ? AND token_type = 'password_reset';",
            (hash_token(raw_token),),
        ).fetchone()
        if not row or row["used_at"] or _is_expired(row["expires_at"]):
            return False
        user_id = int(row["user_id"])
        now = utc_now_iso()
        conn.execute("UPDATE auth_tokens SET used_at = ? WHERE id = ?;", (now, int(row["id"])))
        conn.execute(
            "UPDATE users SET password_hash = ?, failed_login_attempts = 0, locked_until = NULL, updated_at = ? WHERE id = ?;",
            (hash_password(new_password), now, user_id),
        )
        # Invalidate all existing sessions after password reset
        conn.execute("UPDATE user_sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL;", (now, user_id))
        create_notification(
            conn,
            user_id,
            "Password Reset Successful",
            "Your password was changed and previous sessions were signed out.",
            category="security",
        )
        log_audit(conn, "password_reset_completed", actor_id=user_id, target_type="user", target_id=str(user_id), ip_address=ip_address, severity="warning")
        return True


def change_password(user_id: int, current_password: str, new_password: str, current_session_id: int, ip_address: str = "") -> None:
    ok, err = validate_password_strength(new_password)
    if not ok:
        raise ValueError(err)
    with db_session() as conn:
        row = conn.execute("SELECT email, password_hash FROM users WHERE id = ?;", (user_id,)).fetchone()
        if not row or not verify_password(row["password_hash"], current_password):
            raise PermissionError("Current password is incorrect.")
        now = utc_now_iso()
        conn.execute("UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?;", (hash_password(new_password), now, user_id))
        conn.execute(
            "UPDATE user_sessions SET revoked_at = ? WHERE user_id = ? AND id != ? AND revoked_at IS NULL;",
            (now, user_id, current_session_id),
        )
        create_notification(conn, user_id, "Password Changed", "Your account password was updated successfully.", category="security")
        log_audit(conn, "password_changed", actor_id=user_id, actor_email=row["email"], ip_address=ip_address, severity="warning")


def update_profile(
    user_id: int,
    full_name: str,
    company: str = "",
    job_title: str = "",
    bio: str = "",
    notification_prefs: Optional[Dict[str, bool]] = None,
) -> None:
    with db_session() as conn:
        now = utc_now_iso()
        prefs_str = json.dumps(notification_prefs or {"email": True, "security": True, "briefs": True, "announcements": True})
        conn.execute(
            """
            INSERT INTO user_profiles (user_id, full_name, company, job_title, bio, notification_prefs, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                full_name = excluded.full_name,
                company = excluded.company,
                job_title = excluded.job_title,
                bio = excluded.bio,
                notification_prefs = excluded.notification_prefs,
                updated_at = excluded.updated_at;
            """,
            (
                user_id,
                (full_name or "").strip()[:120],
                (company or "").strip()[:120],
                (job_title or "").strip()[:120],
                (bio or "").strip()[:600],
                prefs_str,
                now,
            ),
        )


def delete_user_account(user_id: int, password: str, ip_address: str = "") -> None:
    with db_session() as conn:
        row = conn.execute("SELECT email, password_hash FROM users WHERE id = ?;", (user_id,)).fetchone()
        if not row:
            raise ValueError("Account not found.")
        if row["password_hash"] and not verify_password(row["password_hash"], password):
            raise PermissionError("Password verification failed.")
        log_audit(conn, "account_deleted", actor_id=user_id, actor_email=row["email"], target_type="user", target_id=str(user_id), ip_address=ip_address, severity="warning")
        conn.execute("DELETE FROM users WHERE id = ?;", (user_id,))
