# CodeWorrior Hackathon Project — BriefReady AI

> **"Smart Briefs. Clear Directions."**  
> **Team:** Code Warrior — Anshuka Fande (Leader), Tanuja Makde, Om Rakhade

## Quick Run (Windows File Explorer)
1. **Full BriefReady AI SaaS (FastAPI + Auth + Admin MFA + SQLite + PDF/DOCX/MD):**
   - Double-click **`START_BRIEFREADY_AI.bat`**, then open **`http://localhost:8000`**
   - Admin Portal (MFA): `http://localhost:8000/#admin-login`
   - API Docs: `http://localhost:8000/api/docs`
2. **Direct Browser Mode (No Server Required):**
   - Double-click **`index.html`**
3. **Legacy Round 2 Streamlit App:**
   - Run `streamlit run BriefReady/app.py`

## Folder Contents
- `briefready_ai/` — Production FastAPI SaaS (backend, 18-table relational DB, Argon2id + CSRF + TOTP MFA security, AI engine + optional Gemini/OpenAI, 19-page dark glassmorphism UI, security tests)
- `BriefReady/` — Shared core engines (`analyzer.py`, `pdf_generator.py`, `docx_generator.py`), Round 2 Streamlit app, sample requests, updated documentation, testing report & submission PDF
- `index.html` — Standalone direct-run browser version
- `START_BRIEFREADY_AI.bat` — One-click Windows launcher
- `.gitignore` — Excludes caches, secrets (`.env`), and local databases

## Latest Verification
- **Tests:** **35 / 35 Passed** (`python -m pytest briefready_ai/tests BriefReady/tests -v`)
- **Detailed Docs:** `briefready_ai/README.md` and `BriefReady/README.md`
