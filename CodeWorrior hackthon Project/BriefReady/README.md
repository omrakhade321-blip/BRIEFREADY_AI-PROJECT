# BRIEFREADY AI — Smart Project Brief Generator

> **"Smart Briefs. Clear Directions."**  
> **CodeOfDuty Hackathon — Updated Full-Stack Production SaaS Edition**  
> **Team Name:** Code Warrior  
> **Team Leader:** Anshuka Fande  
> **Team Members:** Anshuka Fande, Tanuja Makde, Om Rakhade

---

## Overview

**BriefReady AI** converts vague, incomplete, or unstructured project ideas into clear, structured, traceable, and approval-ready project briefs.

This repository now ships the **upgraded BriefReady AI SaaS platform** (`briefready_ai/`), which directly reuses the core Round 2 engines (`BriefReady/analyzer.py`, `pdf_generator.py`, `docx_generator.py`) and preserves both the Round 2 Streamlit app (`BriefReady/app.py`) and the zero-server browser launcher (`index.html`).

> **Engine Honesty:** Runs a deterministic **Rule-Based BriefReady Engine** by default with zero paid API keys and no LLM claims. When `GEMINI_API_KEY` or `OPENAI_API_KEY` is configured in `briefready_ai/.env`, real server-side AI calls are executed with timeouts, prompt-injection defense, schema validation, and graceful fallback.

---

## Ways to Run

### 1. BriefReady AI — Full-Stack FastAPI SaaS (Recommended)
```powershell
python -m pip install -r briefready_ai/requirements.txt
python -m briefready_ai.admin_init   # Optional: create MFA-protected Admin account
python -m uvicorn briefready_ai.main:app --host 127.0.0.1 --port 8000
```
- **App:** `http://localhost:8000`
- **Admin Portal (MFA):** `http://localhost:8000/#admin-login`
- **OpenAPI Docs:** `http://localhost:8000/api/docs`
- **Health Check:** `http://localhost:8000/api/health`

### 2. Legacy Round 2 Streamlit App
```powershell
streamlit run BriefReady/app.py
```

### 3. Direct Browser Edition (No Server)
Double-click `index.html` in the workspace root.

### 4. Run All Automated & Security Tests (35 Tests)
```powershell
python -m pytest briefready_ai/tests BriefReady/tests -v
```

---

## Clean Project Structure

```
CodeWorrior hackthon Project/
|-- index.html                           # Standalone offline direct-run edition
|-- .gitignore                           # Protects secrets, caches & local DBs
|-- briefready_ai/                       # PRIMARY: Production FastAPI SaaS
|   |-- main.py                          # App entry, CSP/CORS/security headers, 404
|   |-- config.py                        # Env-based settings (no hardcoded secrets)
|   |-- db.py                            # Relational SQLite (18 tables, migrations, backups)
|   |-- security.py                      # Argon2id, tokens, rate limit, TOTP MFA, injection guard
|   |-- auth_service.py                  # Auth, lockout, reset, verify, sessions, profile
|   |-- ai_engine.py                     # Enriched brief engine, diff, Gemini/OpenAI, chat
|   |-- export_service.py                # PDF, DOCX, Markdown & TXT exports
|   |-- admin_init.py                    # Secure CLI Admin bootstrap with MFA
|   |-- routers/                         # public, auth, projects, notifications, admin
|   |-- templates/index.html             # 19-page dark glassmorphism SaaS UI
|   |-- static/css/app.css & js/app.js   # Responsive frontend styling & controller
|   |-- tests/test_briefready_ai.py      # Auth, RBAC, MFA, IDOR, CSRF, sharing & chat tests
|   |-- .env.example                     # Documented environment variable template
|   |-- README.md                        # Detailed deployment & credential docs
|-- BriefReady/                          # Shared Core Modules + Preserved Round 2 App
    |-- analyzer.py                      # Reused by briefready_ai & Streamlit
    |-- pdf_generator.py                 # Reused by briefready_ai & Streamlit
    |-- docx_generator.py                # Reused by briefready_ai & Streamlit
    |-- app.py & database.py             # Preserved Round 2 Streamlit app
    |-- assets/logo.png & style.css
    |-- samples/sample_requests.json
    |-- tests/                           # 30 preserved analyzer & SQLite tests
    |-- documentation/                   # Updated overview, test report & submission PDF
```

---

## Optional External Credentials
Copy `briefready_ai/.env.example` → `briefready_ai/.env` to enable:
- **Gemini / OpenAI AI Calls:** `GEMINI_API_KEY` or `OPENAI_API_KEY`
- **Google OAuth 2.0 Sign-In:** `GOOGLE_CLIENT_ID` & `GOOGLE_CLIENT_SECRET`
- **SMTP Verification & Reset Emails:** `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`
