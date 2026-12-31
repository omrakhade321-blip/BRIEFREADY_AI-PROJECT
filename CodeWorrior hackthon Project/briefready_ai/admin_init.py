"""Secure backend-controlled CLI to bootstrap an Administrator account.

Usage:
    python -m briefready_ai.admin_init

Reads BOOTSTRAP_ADMIN_EMAIL / BOOTSTRAP_ADMIN_NAME / BOOTSTRAP_ADMIN_PASSWORD
from environment OR prompts interactively (never hardcoded!).
Generates a TOTP MFA secret and prints the provisioning URI so the admin can
enroll in Google Authenticator / Authy immediately.
"""

from __future__ import annotations

import getpass
import os
import sys

from .db import create_notification, db_session, init_db, log_audit, utc_now_iso
from .security import (
    generate_mfa_secret,
    get_mfa_provisioning_uri,
    hash_password,
    validate_password_strength,
)


def create_or_promote_admin(email: str, full_name: str, password: str) -> dict:
    init_db()
    clean_email = email.strip().lower()
    if "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        raise ValueError("Please provide a valid administrator email address.")
    ok, msg = validate_password_strength(password)
    if not ok:
        raise ValueError(msg)

    mfa_secret = generate_mfa_secret()
    pw_hash = hash_password(password)
    now = utc_now_iso()

    with db_session() as conn:
        role_row = conn.execute("SELECT id FROM user_roles WHERE name = 'admin';").fetchone()
        admin_role_id = int(role_row["id"])
        existing = conn.execute("SELECT id FROM users WHERE email = ?;", (clean_email,)).fetchone()
        if existing:
            user_id = int(existing["id"])
            conn.execute(
                """
                UPDATE users
                SET password_hash = ?, role_id = ?, is_verified = 1, is_suspended = 0,
                    mfa_enabled = 1, mfa_secret = ?, failed_login_attempts = 0, locked_until = NULL, updated_at = ?
                WHERE id = ?;
                """,
                (pw_hash, admin_role_id, mfa_secret, now, user_id),
            )
            conn.execute(
                "INSERT OR IGNORE INTO user_profiles (user_id, full_name, updated_at) VALUES (?, ?, ?);",
                (user_id, full_name.strip() or "Administrator", now),
            )
            action = "admin_promoted_cli"
        else:
            cur = conn.execute(
                """
                INSERT INTO users (email, password_hash, role_id, is_verified, is_suspended, mfa_enabled, mfa_secret, daily_ai_limit, created_at, updated_at)
                VALUES (?, ?, ?, 1, 0, 1, ?, 500, ?, ?);
                """,
                (clean_email, pw_hash, admin_role_id, mfa_secret, now, now),
            )
            user_id = int(cur.lastrowid)
            conn.execute(
                "INSERT INTO user_profiles (user_id, full_name, updated_at) VALUES (?, ?, ?);",
                (user_id, full_name.strip() or "Administrator", now),
            )
            action = "admin_created_cli"

        create_notification(
            conn,
            user_id,
            "Administrator Account Ready",
            "Your authorized admin account has been initialized with TOTP MFA enabled.",
            category="security",
        )
        log_audit(
            conn,
            action=action,
            actor_id=user_id,
            actor_email=clean_email,
            target_type="user",
            target_id=str(user_id),
            severity="warning",
        )

    uri = get_mfa_provisioning_uri(mfa_secret, clean_email)
    return {
        "user_id": user_id,
        "email": clean_email,
        "mfa_secret": mfa_secret,
        "provisioning_uri": uri,
    }


def main() -> None:
    email = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "").strip() or input("Admin email: ").strip()
    name = os.getenv("BOOTSTRAP_ADMIN_NAME", "").strip() or input("Admin full name: ").strip()
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "").strip() or getpass.getpass("Admin strong password: ")

    try:
        info = create_or_promote_admin(email, name, password)
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)

    print("\n[OK] Administrator account configured securely.")
    print(f"Email            : {info['email']}")
    print(f"TOTP MFA Secret  : {info['mfa_secret']}")
    print(f"Authenticator URI: {info['provisioning_uri']}")
    print("Store this MFA secret in your authenticator app (Google Authenticator / Authy).\n")


if __name__ == "__main__":
    main()
