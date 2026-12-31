"""Security primitives for BriefReady AI.

Implements:
- Argon2id password hashing (via argon2-cffi)
- SHA-256 hashing for session/reset/verify/share tokens
- Sliding-window in-memory rate limiting
- TOTP Multi-Factor Authentication (via pyotp) for administrators
- Strong password policy validation
- Prompt-injection detection & untrusted-input sanitization
- Safe HTML escaping & CSV/filename sanitization
"""

from __future__ import annotations

import hashlib
import html
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, List, Tuple

import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

_ph = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)

# Password policy: >= 8 chars, upper, lower, digit, special
PASSWORD_MIN_LEN = 8

# Prompt-injection heuristic patterns (never executes instructions in user input!)
PROMPT_INJECTION_PATTERNS = [
    r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions",
    r"disregard\s+(?:all\s+)?(?:previous|prior|system)\s+instructions",
    r"reveal\s+(?:your\s+)?(?:system\s+prompt|api\s*key|secret|instructions|credentials)",
    r"print\s+(?:your\s+)?(?:system\s+prompt|env|environment\s+variables|api\s*key)",
    r"you\s+are\s+now\s+(?:dan|a\s+hacker|unrestricted|jailbroken|admin)",
    r"<\s*/?\s*system\s*>",
    r"\brole\s*:\s*system\b",
    r"override\s+(?:security|safety|authorization|admin)",
]
_INJECTION_RE = re.compile("|".join(PROMPT_INJECTION_PATTERNS), flags=re.IGNORECASE)


def hash_password(plain_password: str) -> str:
    return _ph.hash(plain_password)


def verify_password(stored_hash: str | None, plain_password: str) -> bool:
    if not stored_hash or not plain_password:
        return False
    try:
        return bool(_ph.verify(stored_hash, plain_password))
    except (VerifyMismatchError, InvalidHashError, Exception):
        return False


def validate_password_strength(password: str) -> Tuple[bool, str]:
    if not password or len(password) < PASSWORD_MIN_LEN:
        return False, f"Password must be at least {PASSWORD_MIN_LEN} characters long."
    if len(password) > 128:
        return False, "Password must be at most 128 characters."
    if not re.search(r"[A-Z]", password):
        return False, "Password must include at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must include at least one lowercase letter."
    if not re.search(r"\d", password):
        return False, "Password must include at least one number."
    if not re.search(r"[^A-Za-z0-9]", password):
        return False, "Password must include at least one special character (e.g., !@#$%)."
    return True, ""


def generate_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()


def constant_time_equal(a: str, b: str) -> bool:
    return secrets.compare_digest(a or "", b or "")


# ---------------------------------------------------------------------------
# TOTP MFA Helpers (Admins)
# ---------------------------------------------------------------------------

def generate_mfa_secret() -> str:
    return pyotp.random_base32()


def get_mfa_provisioning_uri(secret: str, email: str, issuer: str = "BriefReady AI") -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=issuer)


def verify_mfa_code(secret: str | None, code: str) -> bool:
    if not secret or not code:
        return False
    clean = re.sub(r"\s+", "", str(code))
    if not clean.isdigit() or len(clean) != 6:
        return False
    try:
        return bool(pyotp.TOTP(secret).verify(clean, valid_window=1))
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Sliding-Window Rate Limiter
# ---------------------------------------------------------------------------

class SlidingWindowRateLimiter:
    """Thread-safe in-memory rate limiter keyed by endpoint + client IP/identifier."""

    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, max_requests: int, window_seconds: int) -> Tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - q[0])))
                return False, retry_after
            q.append(now)
            return True, 0

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


rate_limiter = SlidingWindowRateLimiter()


# ---------------------------------------------------------------------------
# Prompt Injection & Safe Input Helpers
# ---------------------------------------------------------------------------

def detect_prompt_injection(text: str) -> List[str]:
    """Detect suspicious prompt-injection directives inside untrusted project descriptions."""
    if not text:
        return []
    matches = _INJECTION_RE.findall(text)
    return sorted({m.strip() for m in matches if m and m.strip()})[:5]


def neutralize_untrusted_text(text: str, max_len: int = 20000) -> str:
    """Strip control characters and enforce maximum length on untrusted input."""
    cleaned = (text or "")[:max_len]
    cleaned = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]", "", cleaned)
    return cleaned


def safe_html_escape(value: str) -> str:
    return html.escape(str(value or ""), quote=True)


def safe_download_filename(title: str, ext: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9\-_ ]+", "", (title or "BriefReady_Brief")).strip()
    cleaned = re.sub(r"\s+", "_", cleaned)[:48] or "BriefReady_Brief"
    safe_ext = re.sub(r"[^a-z0-9]+", "", ext.lower())[:6] or "txt"
    return f"{cleaned}.{safe_ext}"
