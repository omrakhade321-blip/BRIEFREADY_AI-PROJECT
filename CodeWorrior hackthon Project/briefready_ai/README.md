# BriefReady AI — Production Full-Stack SaaS

> **"Smart Briefs. Clear Directions."**  
> Built on top of **BriefReady** (Round 2), preserving `BriefReady/analyzer.py`, `pdf_generator.py`, `docx_generator.py`, `app.py` (Streamlit), and standalone `index.html`.

---

## Quick Start (Local Development)

### 1. Install dependencies
```powershell
python -m pip install -r briefready_ai/requirements.txt
```

### 2. Configure environment variables
Copy `briefready_ai/.env.example` → `briefready_ai/.env`.
- For local development with zero paid API keys, leave `GEMINI_API_KEY`, `OPENAI_API_KEY`, `GOOGLE_CLIENT_ID`, and `SMTP_HOST` blank — BriefReady AI runs its built-in **Rule-Based BriefReady Engine** honestly with zero external calls.
- Generate a strong `SECRET_KEY` for production:
  ```powershell
  python -c "import secrets; print(secrets.token_urlsafe(48))"
  ```

### 3. Initialize an Administrator Account (Secure CLI — Never Hardcoded)
```powershell
python -m briefready_ai.admin_init
```
Save the printed **TOTP MFA Secret** in Google Authenticator / Authy before logging in at `#admin-login`.

### 4. Start the Server
```powershell
python -m uvicorn briefready_ai.main:app --host 127.0.0.1 --port 8000 --reload
```
- **App URL:** `http://localhost:8000`
- **Interactive OpenAPI Docs:** `http://localhost:8000/api/docs`
- **Health Check:** `http://localhost:8000/api/health`

### 5. Run Automated & Security Tests
```powershell
python -m pytest briefready_ai/tests -v
```

---

## Features Requiring External Credentials (Clearly Identified)

| Feature | Env Variables Required | Behavior When Unconfigured |
|---|---|---|
| **Gemini AI / OpenAI Brief & Chat** | `GEMINI_API_KEY` or `OPENAI_API_KEY` | Runs built-in deterministic Rule-Based BriefReady Engine (honestly labeled) |
| **Google OAuth 2.0 Sign-In** | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Returns `501` explaining credentials are required |
| **SMTP Verification & Reset Emails** | `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | In `development` mode, displays one-time verification/reset token for testing |

---

## Database Architecture & Migrations

Auto-created relational SQLite database (`briefready_ai/data/briefready_ai.db`) with `PRAGMA foreign_keys = ON`, `WAL` mode, constraints, indexes, and versioned `schema_migrations`:
- `user_roles`, `users`, `user_profiles`, `user_sessions`, `auth_tokens`
- `projects`, `project_briefs`, `requirements`, `clarification_questions`, `clarification_answers`, `brief_versions`
- `notifications`, `shared_links`, `audit_logs`, `ai_usage_records`, `system_settings`, `announcements`, `chat_messages`

### Backup & Recovery
- Admins can trigger a live consistent SQLite snapshot anytime via **Admin Dashboard → Create DB Backup** (`POST /api/admin/backup`), stored in `briefready_ai/data/backups/`.
- To recover, stop the server, copy the desired `.db` snapshot over `briefready_ai/data/briefready_ai.db`, and restart.

---

## Production Deployment Checklist

1. Set `APP_ENV=production`, `COOKIE_SECURE=true`, strong `SECRET_KEY`, and exact `CORS_ALLOWED_ORIGINS` (no wildcards).
2. Run behind a TLS/HTTPS reverse proxy (Nginx, Caddy, Render, Railway, or Fly.io) using `uvicorn briefready_ai.main:app --host 0.0.0.0 --port 8000`.
3. Configure `GEMINI_API_KEY` or `OPENAI_API_KEY` and `SMTP_*` credentials on the server host.
4. Run `python -m briefready_ai.admin_init` once in the server shell to create your MFA-protected administrator account.
5. Schedule periodic backups of `briefready_ai.db` (or swap to PostgreSQL for multi-instance horizontal scaling).
