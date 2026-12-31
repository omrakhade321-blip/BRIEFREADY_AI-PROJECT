"""Normalized relational SQLite database with foreign keys, constraints, indexes, migrations, and backups."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

from .config import settings


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    target = Path(db_path) if db_path else settings.db_path
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 10000;")
    return conn


@contextmanager
def db_session(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


MIGRATIONS = [
    (
        1,
        "initial_relational_schema",
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS user_roles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE CHECK(name IN ('guest', 'user', 'admin')),
            description TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT,
            role_id INTEGER NOT NULL REFERENCES user_roles(id),
            is_verified INTEGER NOT NULL DEFAULT 0 CHECK(is_verified IN (0, 1)),
            is_suspended INTEGER NOT NULL DEFAULT 0 CHECK(is_suspended IN (0, 1)),
            failed_login_attempts INTEGER NOT NULL DEFAULT 0,
            locked_until TEXT,
            mfa_enabled INTEGER NOT NULL DEFAULT 0 CHECK(mfa_enabled IN (0, 1)),
            mfa_secret TEXT,
            oauth_provider TEXT,
            oauth_sub TEXT,
            daily_ai_limit INTEGER NOT NULL DEFAULT 50,
            last_login_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
        CREATE INDEX IF NOT EXISTS idx_users_role ON users(role_id);

        CREATE TABLE IF NOT EXISTS user_profiles (
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            full_name TEXT NOT NULL DEFAULT '',
            company TEXT NOT NULL DEFAULT '',
            job_title TEXT NOT NULL DEFAULT '',
            bio TEXT NOT NULL DEFAULT '',
            notification_prefs TEXT NOT NULL DEFAULT '{"email":true,"security":true,"briefs":true,"announcements":true}',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS user_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            token_hash TEXT NOT NULL UNIQUE,
            csrf_token TEXT NOT NULL,
            remember_me INTEGER NOT NULL DEFAULT 0 CHECK(remember_me IN (0, 1)),
            mfa_verified INTEGER NOT NULL DEFAULT 0 CHECK(mfa_verified IN (0, 1)),
            ip_address TEXT,
            user_agent TEXT,
            expires_at TEXT NOT NULL,
            revoked_at TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_sessions_token ON user_sessions(token_hash);
        CREATE INDEX IF NOT EXISTS idx_sessions_user ON user_sessions(user_id);

        CREATE TABLE IF NOT EXISTS auth_tokens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            token_hash TEXT NOT NULL UNIQUE,
            token_type TEXT NOT NULL CHECK(token_type IN ('email_verify', 'password_reset')),
            expires_at TEXT NOT NULL,
            used_at TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_auth_tokens_hash ON auth_tokens(token_hash);

        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_uid TEXT NOT NULL UNIQUE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT '',
            original_request TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Draft' CHECK(status IN ('Draft', 'In Clarification', 'Reviewed', 'Approved', 'Archived')),
            is_archived INTEGER NOT NULL DEFAULT 0 CHECK(is_archived IN (0, 1)),
            current_version INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_projects_user ON projects(user_id);
        CREATE INDEX IF NOT EXISTS idx_projects_status ON projects(status);
        CREATE INDEX IF NOT EXISTS idx_projects_updated ON projects(updated_at DESC);

        CREATE TABLE IF NOT EXISTS project_briefs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL UNIQUE REFERENCES projects(id) ON DELETE CASCADE,
            brief_json TEXT NOT NULL,
            engine_used TEXT NOT NULL,
            quality_score INTEGER NOT NULL DEFAULT 0 CHECK(quality_score BETWEEN 0 AND 100),
            completeness_score INTEGER NOT NULL DEFAULT 0 CHECK(completeness_score BETWEEN 0 AND 100),
            approval_status TEXT NOT NULL DEFAULT 'Draft' CHECK(approval_status IN ('Draft', 'Reviewed', 'Approved')),
            approved_at TEXT,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS requirements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            req_code TEXT NOT NULL,
            req_type TEXT NOT NULL CHECK(req_type IN ('confirmed', 'functional', 'non_functional', 'recommended')),
            category TEXT NOT NULL DEFAULT 'Core Feature',
            priority TEXT NOT NULL DEFAULT 'Medium' CHECK(priority IN ('High', 'Medium', 'Low')),
            statement TEXT NOT NULL,
            original_sentence TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Confirmed',
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_req_project ON requirements(project_id);

        CREATE TABLE IF NOT EXISTS clarification_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            q_code TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'General',
            priority TEXT NOT NULL DEFAULT 'Medium' CHECK(priority IN ('High', 'Medium', 'Low')),
            question TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Open' CHECK(status IN ('Open', 'Answered', 'Confirmed', 'Rejected')),
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_cq_project ON clarification_questions(project_id);

        CREATE TABLE IF NOT EXISTS clarification_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id INTEGER NOT NULL UNIQUE REFERENCES clarification_questions(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            answer_text TEXT NOT NULL DEFAULT '',
            decision TEXT NOT NULL DEFAULT 'answered' CHECK(decision IN ('answered', 'confirmed', 'rejected', 'edited')),
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS brief_versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            version_number INTEGER NOT NULL,
            brief_json TEXT NOT NULL,
            change_summary TEXT NOT NULL DEFAULT '',
            created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            created_at TEXT NOT NULL,
            UNIQUE(project_id, version_number)
        );
        CREATE INDEX IF NOT EXISTS idx_bv_project ON brief_versions(project_id);

        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            category TEXT NOT NULL DEFAULT 'info',
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER NOT NULL DEFAULT 0 CHECK(is_read IN (0, 1)),
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_notif_user ON notifications(user_id, is_read);

        CREATE TABLE IF NOT EXISTS shared_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            token_hash TEXT NOT NULL UNIQUE,
            label TEXT NOT NULL DEFAULT 'Read-only Share Link',
            password_hash TEXT,
            expires_at TEXT,
            is_revoked INTEGER NOT NULL DEFAULT 0 CHECK(is_revoked IN (0, 1)),
            view_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_share_token ON shared_links(token_hash);

        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            actor_email TEXT NOT NULL DEFAULT 'system',
            action TEXT NOT NULL,
            target_type TEXT NOT NULL DEFAULT '',
            target_id TEXT NOT NULL DEFAULT '',
            ip_address TEXT,
            severity TEXT NOT NULL DEFAULT 'info' CHECK(severity IN ('info', 'warning', 'critical')),
            metadata_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_logs(action);

        CREATE TABLE IF NOT EXISTS ai_usage_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
            action TEXT NOT NULL,
            engine_used TEXT NOT NULL,
            input_chars INTEGER NOT NULL DEFAULT 0,
            output_chars INTEGER NOT NULL DEFAULT 0,
            latency_ms INTEGER NOT NULL DEFAULT 0,
            success INTEGER NOT NULL DEFAULT 1 CHECK(success IN (0, 1)),
            error_code TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_ai_usage_user ON ai_usage_records(user_id, created_at);

        CREATE TABLE IF NOT EXISTS system_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS announcements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            level TEXT NOT NULL DEFAULT 'info' CHECK(level IN ('info', 'warning', 'success')),
            is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1)),
            created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
            content TEXT NOT NULL,
            engine_used TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_chat_project ON chat_messages(project_id, created_at);
        """,
    ),
]


def init_db(db_path: Optional[Path] = None) -> None:
    """Apply pending schema migrations and seed core roles & default system settings."""
    with db_session(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                applied_at TEXT NOT NULL
            );
            """
        )
        applied = {
            int(r["version"])
            for r in conn.execute("SELECT version FROM schema_migrations;").fetchall()
        }
        now = utc_now_iso()
        for version, name, sql in MIGRATIONS:
            if version not in applied:
                conn.executescript(sql)
                conn.execute("PRAGMA foreign_keys = ON;")
                conn.execute(
                    "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?);",
                    (version, name, now),
                )

        # Seed roles idempotently
        role_defs = [
            ("guest", "Limited demo access without account persistence"),
            ("user", "Registered user with private workspace and brief generation"),
            ("admin", "Authorized platform administrator with MFA and audit controls"),
        ]
        for rname, rdesc in role_defs:
            conn.execute(
                "INSERT OR IGNORE INTO user_roles (name, description) VALUES (?, ?);",
                (rname, rdesc),
            )

        # Seed default settings idempotently
        defaults = [
            ("daily_ai_limit", str(settings.default_daily_ai_limit), "Default daily brief/chat requests per user"),
            ("allow_registrations", "true", "Allow public user signup"),
            ("maintenance_mode", "false", "Restrict non-admin usage during maintenance"),
            ("share_links_enabled", "true", "Allow users to create expiring share links"),
        ]
        for k, v, d in defaults:
            conn.execute(
                "INSERT OR IGNORE INTO system_settings (key, value, description, updated_at) VALUES (?, ?, ?, ?);",
                (k, v, d, now),
            )


def get_system_setting(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM system_settings WHERE key = ?;", (key,)).fetchone()
    return str(row["value"]) if row else default


def log_audit(
    conn: sqlite3.Connection,
    action: str,
    actor_id: Optional[int] = None,
    actor_email: str = "system",
    target_type: str = "",
    target_id: str = "",
    ip_address: Optional[str] = None,
    severity: str = "info",
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    sev = severity if severity in ("info", "warning", "critical") else "info"
    conn.execute(
        """
        INSERT INTO audit_logs (actor_id, actor_email, action, target_type, target_id, ip_address, severity, metadata_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        (
            actor_id,
            actor_email[:160],
            action[:100],
            target_type[:60],
            str(target_id)[:80],
            (ip_address or "")[:64],
            sev,
            json.dumps(metadata or {}, ensure_ascii=False, default=str)[:4000],
            utc_now_iso(),
        ),
    )


def create_notification(
    conn: sqlite3.Connection,
    user_id: int,
    title: str,
    message: str,
    category: str = "info",
) -> None:
    conn.execute(
        """
        INSERT INTO notifications (user_id, category, title, message, is_read, created_at)
        VALUES (?, ?, ?, ?, 0, ?);
        """,
        (user_id, category[:40], title[:140], message[:600], utc_now_iso()),
    )


def create_db_backup(db_path: Optional[Path] = None, backup_dir: Optional[Path] = None) -> Path:
    """Create a consistent SQLite backup snapshot."""
    target_db = Path(db_path) if db_path else settings.db_path
    out_dir = Path(backup_dir) if backup_dir else settings.backup_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = out_dir / f"briefready_ai_backup_{stamp}.db"
    src_conn = sqlite3.connect(str(target_db))
    dst_conn = sqlite3.connect(str(dest))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    return dest
