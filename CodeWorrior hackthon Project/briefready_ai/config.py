"""Environment-driven configuration for BriefReady AI.

Zero secrets are hardcoded. All external APIs (Gemini, OpenAI, Google OAuth, SMTP)
are strictly optional and configured via server-side environment variables.
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import List

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except Exception:
    pass

PACKAGE_DIR = Path(__file__).resolve().parent
WORKSPACE_ROOT = PACKAGE_DIR.parent
EXISTING_BRIEFREADY_DIR = WORKSPACE_ROOT / "BriefReady"


def _env_bool(key: str, default: bool = False) -> bool:
    val = os.getenv(key)
    if val is None or val.strip() == "":
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(key: str, default: int) -> int:
    val = os.getenv(key)
    if val is None or val.strip() == "":
        return default
    try:
        return int(val.strip())
    except ValueError:
        return default


def _resolve_path(env_key: str, default: Path) -> Path:
    raw = os.getenv(env_key, "").strip()
    if not raw:
        return default
    p = Path(raw)
    return p if p.is_absolute() else (WORKSPACE_ROOT / p)


class Settings:
    """Immutable-style runtime settings resolved from environment variables."""

    def __init__(self) -> None:
        self.app_env: str = os.getenv("APP_ENV", "development").strip().lower()
        self.is_prod: bool = self.app_env == "production"
        self.app_name: str = os.getenv("APP_NAME", "BriefReady AI").strip() or "BriefReady AI"
        self.app_base_url: str = os.getenv("APP_BASE_URL", "http://localhost:8000").rstrip("/")

        raw_origins = os.getenv(
            "CORS_ALLOWED_ORIGINS",
            "http://localhost:8000,http://127.0.0.1:8000",
        )
        self.cors_origins: List[str] = [o.strip() for o in raw_origins.split(",") if o.strip()]

        # Ephemeral dev fallback if SECRET_KEY unset; production MUST set SECRET_KEY.
        env_secret = os.getenv("SECRET_KEY", "").strip()
        self.secret_key: str = env_secret if env_secret else secrets.token_urlsafe(48)
        self.secret_is_ephemeral: bool = not bool(env_secret)

        self.session_cookie_name: str = os.getenv("SESSION_COOKIE_NAME", "briefready_session").strip()
        self.session_ttl_hours: int = max(1, _env_int("SESSION_TTL_HOURS", 24))
        self.session_remember_days: int = max(1, _env_int("SESSION_REMEMBER_DAYS", 14))
        self.cookie_secure: bool = _env_bool("COOKIE_SECURE", self.is_prod)

        self.max_login_attempts: int = max(3, _env_int("MAX_LOGIN_ATTEMPTS", 5))
        self.lockout_minutes: int = max(1, _env_int("LOCKOUT_MINUTES", 15))
        self.require_admin_mfa: bool = _env_bool("REQUIRE_ADMIN_MFA", True)

        self.db_path: Path = _resolve_path("DATABASE_PATH", PACKAGE_DIR / "data" / "briefready_ai.db")
        self.backup_dir: Path = _resolve_path("BACKUP_DIR", PACKAGE_DIR / "data" / "backups")

        # Optional External AI Providers (server-side only)
        self.ai_provider: str = os.getenv("AI_PROVIDER", "auto").strip().lower()
        self.gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
        self.gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()
        self.openai_api_key: str = os.getenv("OPENAI_API_KEY", "").strip()
        self.openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
        self.ai_timeout_seconds: int = max(5, _env_int("AI_REQUEST_TIMEOUT_SECONDS", 25))
        self.ai_max_input_chars: int = max(1000, _env_int("AI_MAX_INPUT_CHARS", 20000))
        self.default_daily_ai_limit: int = max(1, _env_int("DEFAULT_DAILY_AI_LIMIT", 50))

        # Optional Google OAuth
        self.google_client_id: str = os.getenv("GOOGLE_CLIENT_ID", "").strip()
        self.google_client_secret: str = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()

        # Optional SMTP
        self.smtp_host: str = os.getenv("SMTP_HOST", "").strip()
        self.smtp_port: int = _env_int("SMTP_PORT", 587)
        self.smtp_user: str = os.getenv("SMTP_USER", "").strip()
        self.smtp_password: str = os.getenv("SMTP_PASSWORD", "").strip()
        self.smtp_from: str = os.getenv("SMTP_FROM", "no-reply@briefready.local").strip()
        self.smtp_use_tls: bool = _env_bool("SMTP_USE_TLS", True)

    @property
    def google_oauth_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from)

    def active_ai_engine(self) -> str:
        pref = self.ai_provider
        if pref == "rule_based":
            return "rule_based"
        if pref == "gemini" and self.gemini_api_key:
            return "gemini"
        if pref == "openai" and self.openai_api_key:
            return "openai"
        if pref == "auto":
            if self.gemini_api_key:
                return "gemini"
            if self.openai_api_key:
                return "openai"
        return "rule_based"

    def public_capabilities(self) -> dict:
        engine = self.active_ai_engine()
        return {
            "app_name": self.app_name,
            "environment": self.app_env,
            "ai_engine": engine,
            "ai_engine_label": (
                f"Gemini AI ({self.gemini_model})" if engine == "gemini"
                else (f"OpenAI ({self.openai_model})" if engine == "openai" else "Rule-Based BriefReady Engine (No LLM / No Paid API)")
            ),
            "google_oauth_enabled": self.google_oauth_configured,
            "smtp_enabled": self.smtp_configured,
            "admin_mfa_required": self.require_admin_mfa,
            "max_input_chars": self.ai_max_input_chars,
        }


settings = Settings()
