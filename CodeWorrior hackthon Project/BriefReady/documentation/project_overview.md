# BriefReady AI — Project Overview & Updated Architecture

**Project:** BriefReady AI – Smart Project Brief Generator  
**Tagline:** *"Smart Briefs. Clear Directions."*  
**Team:** Code Warrior — Anshuka Fande (Leader), Tanuja Makde, Om Rakhade

---

## 1. Evolution Summary
1. **Round 2 (`BriefReady/`):** Deterministic Python rule-based Streamlit app with SQLite persistence, editable sections, human approval, PDF/DOCX/TXT exports, and 30 automated tests.
2. **Direct Browser Launcher (`index.html`):** Single offline HTML file for zero-setup demos, updated to point to the upgraded SaaS server.
3. **BriefReady AI SaaS (`briefready_ai/`):** Full-stack FastAPI application reusing `BriefReady/analyzer.py`, `pdf_generator.py`, and `docx_generator.py` directly, adding:
   - Role-based authentication (`guest`, `user`, `admin`), Argon2id hashing, HttpOnly DB-backed sessions, Remember Me, email verification, forgot/reset password, change password, profile & account deletion.
   - Dedicated Admin portal with backend-controlled CLI initialization (`admin_init.py`) and **TOTP MFA** (`pyotp`).
   - Normalized 18-table relational SQLite schema with foreign keys, constraints, indexes, versioned migrations, and live DB backups.
   - Enriched AI analysis: contradiction detection, functional/NFR breakdown, risks, dependencies, scope/out-of-scope, acceptance criteria, roadmap, Quality & Completeness scores, prompt-injection defense, and optional real **Gemini / OpenAI** server-side integration.
   - Interactive clarification workflow with **before/after diff** and version history/restore.
   - Context-aware **AI Chat Assistant** scoped strictly to authorized project owners.
   - Expiring, revocable, password-protected **read-only share links**.
   - **PDF, DOCX, Markdown, TXT** exports, Copy & Print.
   - **19-page dark navy + purple/blue glassmorphism UI** with real live analytics and audit logs (no static fake numbers, no private user brief text exposed to admins).

## 2. Security Controls
- Argon2id password hashing + strong password complexity policy.
- HttpOnly, SameSite=Lax session cookies (Secure in production).
- CSRF token validation on all authenticated state-changing requests.
- Sliding-window rate limiting + temporary account lockout after repeated failed logins.
- Strict per-user ownership checks preventing cross-user IDOR on every project endpoint.
- Admin RBAC + MFA-verified session checks on every `/api/admin/*` route.
- CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, and safe generic error handlers.
- Untrusted-input handling & prompt-injection detection in both brief generation and chat.
- Zero hardcoded secrets or demo credentials (all external keys loaded via `.env`).

## 3. Verification Status
- **35 / 35 automated tests passing** (`briefready_ai/tests` + `BriefReady/tests`).
- **Live browser QA passed** on `http://localhost:8000` with zero console errors or failed HTTP requests.
- See `testing_report.md` for full real test outcomes.
