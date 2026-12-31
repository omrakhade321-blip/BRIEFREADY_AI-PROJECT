/* =========================================================================
   BriefReady AI — Modular 19-Page SPA Controller
   Every button & form connects to real FastAPI backend endpoints.
   Zero fake analytics, zero hardcoded credentials, strict XSS escaping.
   ========================================================================= */

const state = {
  user: null,
  csrfToken: null,
  config: { ai_engine_label: "Rule-Based Engine", google_oauth_enabled: false, smtp_enabled: false, announcements: [] },
  activeProject: null,
  activeDiff: null,
  demoBrief: null,
  analysisTab: "overview",
  route: "landing",
  shareToken: null,
};

const SAMPLES = {
  ecommerce: {
    title: "Business Online Store",
    category: "E-commerce / Marketplace",
    text: "Build a modern website quickly for my business. Customers should see products and purchase them online. Make it attractive and easy to use. They should search items, add products to a cart, and track orders. I also want to update product prices and stock myself. It should load fast on mobile phones."
  },
  college: {
    title: "College Management System",
    category: "Education / EdTech",
    text: "We need a good college management system for our engineering institute. Teachers should mark attendance, upload internal marks, and share announcements. Students must log in to check attendance, exam results, timetables, and notices. Parents should get updates somehow. Principal needs a dashboard with simple reports. Handle fee records securely and launch before next semester with a reasonable budget."
  },
  lms: {
    title: "Online Learning Platform",
    category: "Education / EdTech",
    text: "Create an advanced online learning platform similar to popular course websites. Instructors upload video lectures, PDF notes, and quizzes. Students register, enroll in free or paid courses, track progress, and earn digital certificates. Include reviews and clean modern design. Budget is Rs. 1,20,000 and launch in 8 weeks."
  }
};

function esc(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatChatSafe(raw) {
  return esc(raw)
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*\n]+)\*/g, "<em>$1</em>");
}

function toast(msg, isErr = false) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.className = isErr ? "toast err" : "toast";
  el.style.display = "block";
  clearTimeout(window._brToast);
  window._brToast = setTimeout(() => (el.style.display = "none"), 3400);
}

async function api(path, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (opts.body && !(opts.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  if (state.csrfToken && ["POST", "PUT", "PATCH", "DELETE"].includes((opts.method || "GET").toUpperCase())) {
    headers["X-CSRF-Token"] = state.csrfToken;
  }
  const resp = await fetch(path, {
    credentials: "same-origin",
    ...opts,
    headers,
    body: opts.body && !(opts.body instanceof FormData) ? JSON.stringify(opts.body) : opts.body,
  });
  let data = null;
  const ct = resp.headers.get("content-type") || "";
  if (ct.includes("application/json")) data = await resp.json();
  else data = await resp.text();
  if (!resp.ok) {
    const msg = (data && data.detail) ? (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)) : `Request failed (${resp.status})`;
    const err = new Error(msg);
    err.status = resp.status;
    throw err;
  }
  return data;
}

function navigate(route) {
  window.location.hash = "#" + route;
  document.getElementById("sidebar").classList.remove("open");
}

function parseHash() {
  const raw = (window.location.hash || "#landing").replace(/^#\/?/, "").trim();
  if (!raw) return { route: "landing", param: null };
  if (raw.startsWith("share/")) return { route: "share", param: raw.slice(6) };
  if (raw.startsWith("workspace/")) return { route: "workspace", param: raw.slice(10) };
  if (raw.startsWith("verify-email")) return { route: "verify-email", param: null };
  return { route: raw.split("?")[0], param: null };
}

function highlightVague(text, terms) {
  let out = esc(text);
  if (!terms || !terms.length) return out;
  const clean = [...new Set(terms)].sort((a, b) => b.length - a.length).map(t => esc(t).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const re = new RegExp("\\b(" + clean.join("|") + ")\\b", "gi");
  return out.replace(re, '<mark class="vague-chip">$1</mark>');
}

function badgeStatus(st) {
  if (st === "Approved" || st === "Confirmed" || st === "Resolved" || st === "healthy" || st === "connected") return `<span class="badge b-ok">${esc(st)}</span>`;
  if (st === "Draft" || st === "In Clarification" || st === "Medium" || st === "warning") return `<span class="badge b-warn">${esc(st)}</span>`;
  if (st === "Archived" || st === "Low" || st === "Reviewed" || st === "info") return `<span class="badge b-info">${esc(st)}</span>`;
  return `<span class="badge b-err">${esc(st)}</span>`;
}

// ---------------------------------------------------------------------------
// Shell Chrome (Sidebar & Topbar)
// ---------------------------------------------------------------------------
function renderChrome() {
  const nav = document.getElementById("navList");
  const u = state.user;
  const isAdmin = u && u.role === "admin" && u.mfa_verified;
  const r = state.route;

  const btn = (route, label) => `<button class="nav-item ${r === route ? "active" : ""}" data-nav="${route}">${label}</button>`;

  let html = "";
  if (!u) {
    html += `<div class="nav-section">Explore</div>`;
    html += btn("landing", "🏠 Landing Page");
    html += btn("privacy", "🔒 Privacy Policy");
    html += btn("terms", "📜 Terms & Conditions");
    html += `<div class="nav-section">Access</div>`;
    html += btn("login", "🔐 User Login");
    html += btn("signup", "✨ Create Account");
    html += btn("forgot-password", "🔑 Reset Password");
    html += btn("admin-login", "🛡️ Admin Portal");
  } else {
    html += `<div class="nav-section">Workspace</div>`;
    html += btn("dashboard", "📊 Dashboard");
    html += btn("create", "✨ Create Brief");
    html += btn("analysis", "🧠 AI Analysis Results");
    html += btn("clarify", "💬 Clarification");
    html += btn("workspace", "🛠️ Project Workspace");
    html += btn("history", "🗂️ Project History");
    html += `<div class="nav-section">Account</div>`;
    html += btn("profile", "👤 User Profile");
    html += btn("settings", "⚙️ Settings");
    if (isAdmin) {
      html += `<div class="nav-section">Administration</div>`;
      html += btn("admin", "🛡️ Admin Dashboard");
      html += btn("admin-users", "👥 User Management");
      html += btn("admin-analytics", "📈 Admin Analytics");
    }
    html += `<div class="nav-section">Legal</div>`;
    html += btn("privacy", "🔒 Privacy Policy");
    html += btn("terms", "📜 Terms");
  }
  nav.innerHTML = html;
  nav.querySelectorAll("[data-nav]").forEach(el => el.addEventListener("click", () => navigate(el.dataset.nav)));

  const badge = document.getElementById("engineBadge");
  badge.innerHTML = `⚙️ Engine: <b>${esc(state.config.ai_engine_label)}</b>`;

  const top = document.getElementById("topbarActions");
  if (!u) {
    top.innerHTML = `
      <button class="btn btn-sm" onclick="navigate('login')">Sign In</button>
      <button class="btn btn-sm btn-primary" onclick="navigate('signup')">Sign Up</button>
    `;
    document.getElementById("sidebarFooter").innerHTML = `<b>Guest Mode</b><br/>Try the live demo on the landing page, or sign up for private workspace, versioning, sharing &amp; exports.`;
  } else {
    top.innerHTML = `
      <span class="badge ${isAdmin ? "b-violet" : "b-info"}">${esc(u.role.toUpperCase())}${isAdmin ? " • MFA" : ""}</span>
      <span style="font-size:12.5px;color:#cbd5e1;">${esc(u.full_name || u.email)}</span>
      <button class="btn btn-sm btn-danger" id="btnLogout">Logout</button>
    `;
    document.getElementById("btnLogout").onclick = handleLogout;
    document.getElementById("sidebarFooter").innerHTML = `
      <b>${esc(u.full_name || "User")}</b><br/>
      <span style="font-size:11px;">${esc(u.email)}</span><br/>
      <span style="color:${u.is_verified ? "#6ee7b7" : "#fcd34d"}">${u.is_verified ? "✓ Verified email" : "⚠ Email not verified"}</span>
    `;
  }
}

async function handleLogout() {
  try { await api("/api/auth/logout", { method: "POST" }); } catch {}
  state.user = null;
  state.csrfToken = null;
  state.activeProject = null;
  toast("Signed out securely.");
  navigate("landing");
}

// ---------------------------------------------------------------------------
// 1. LANDING PAGE (with Guest Demo)
// ---------------------------------------------------------------------------
function viewLanding() {
  const anns = (state.config.announcements || []).map(a =>
    `<div class="notice n-${esc(a.level === "warning" ? "warn" : (a.level === "success" ? "ok" : "info"))}"><b>${esc(a.title)}:</b> ${esc(a.message)}</div>`
  ).join("");

  return `
    ${anns}
    <div class="hero">
      <span class="badge b-violet">⚡ BriefReady AI • Production SaaS Edition</span>
      <h1>Turn Vague Project Ideas Into Clear, Secure, Actionable Briefs.</h1>
      <p>
        Paste any raw client message or startup idea. BriefReady AI identifies confirmed requirements,
        ambiguous wording, contradictions, missing decisions, risks, NFRs, and a phased roadmap —
        <b>without inventing missing facts or exposing private data.</b>
      </p>
      <div class="row">
        <button class="btn btn-primary" onclick="navigate('${state.user ? "create" : "signup"}')">🚀 ${state.user ? "Create New Brief" : "Start Free Account"}</button>
        <button class="btn" onclick="navigate('login')">🔐 Sign In</button>
        <button class="btn" onclick="navigate('admin-login')">🛡️ Admin Login</button>
      </div>
    </div>

    <div class="grid-4">
      <div class="card hoverable"><h3 class="card-title">🔐 Real Security</h3><p class="page-sub" style="margin:0;">Argon2id hashing, HttpOnly sessions, CSRF tokens, rate limiting, account lockout, Admin TOTP MFA, CSP headers &amp; prompt-injection defense.</p></div>
      <div class="card hoverable"><h3 class="card-title">🧠 Honest AI Engine</h3><p class="page-sub" style="margin:0;">Deterministic Rule-Based engine works offline with zero keys; plugs into real Gemini/OpenAI APIs server-side when configured.</p></div>
      <div class="card hoverable"><h3 class="card-title">💬 Clarification &amp; Diff</h3><p class="page-sub" style="margin:0;">Answer open questions, regenerate briefs, compare before/after scores, restore previous versions &amp; chat with project context.</p></div>
      <div class="card hoverable"><h3 class="card-title">📤 Export &amp; Share</h3><p class="page-sub" style="margin:0;">Download PDF, DOCX, Markdown, or TXT — or share expiring, revocable, password-protected read-only links.</p></div>
    </div>

    <div class="card card-info" style="margin-top:16px;">
      <h3 class="card-title">🧪 Try Limited Guest Demo (No Signup Needed)</h3>
      <p class="page-sub" style="margin-bottom:8px;">Rate-limited preview powered by <code>POST /api/demo/analyze</code>. Results are not saved until you sign in.</p>
      <div class="field">
        <textarea id="demoText" rows="3" placeholder="Example: Build a modern website quickly for my business. Customers should see products and buy online. Make it attractive and easy to use."></textarea>
      </div>
      <div class="row">
        <button class="btn btn-primary" id="btnGuestDemo">✨ Analyze Demo Request</button>
        <button class="btn btn-sm" id="btnDemoSample">Load Sample</button>
      </div>
      <div id="demoResult" style="margin-top:14px;"></div>
    </div>
  `;
}

function bindLanding() {
  document.getElementById("btnDemoSample").onclick = () => {
    document.getElementById("demoText").value = SAMPLES.ecommerce.text;
  };
  document.getElementById("btnGuestDemo").onclick = async () => {
    const text = document.getElementById("demoText").value.trim();
    const box = document.getElementById("demoResult");
    if (text.split(/\s+/).length < 3) { toast("Enter at least 3 words.", true); return; }
    box.innerHTML = `<div class="notice n-info">Analyzing request…</div>`;
    try {
      const data = await api("/api/demo/analyze", { method: "POST", body: { text, project_title: "Guest Demo Brief" } });
      const b = data.brief;
      box.innerHTML = `
        <div class="grid-4" style="margin-bottom:10px;">
          <div class="metric"><div class="metric-lbl">Confirmed</div><div class="metric-val" style="color:#6ee7b7">${b.confirmed_requirements.length}</div></div>
          <div class="metric"><div class="metric-lbl">Vague Terms</div><div class="metric-val" style="color:#fcd34d">${b.vague_statements.length}</div></div>
          <div class="metric"><div class="metric-lbl">Quality Score</div><div class="metric-val" style="color:#c4b5fd">${b.quality_score}%</div></div>
          <div class="metric"><div class="metric-lbl">Budget / Deadline</div><div style="font-size:13px;font-weight:700;margin-top:8px;">${esc(b.project_summary.budget)} / ${esc(b.project_summary.deadline)}</div></div>
        </div>
        <div class="verbatim">${highlightVague(b.original_request, b.vague_terms_found)}</div>
        <div class="notice n-info" style="margin-top:10px;">Engine: <b>${esc(b.engine_mode)}</b>. Sign up to save, clarify, chat, version, share &amp; export!</div>
      `;
    } catch (e) {
      box.innerHTML = `<div class="notice n-err">${esc(e.message)}</div>`;
    }
  };
}

// ---------------------------------------------------------------------------
// 2–5. AUTH PAGES
// ---------------------------------------------------------------------------
function viewLogin() {
  return `
    <div class="auth-wrap">
      <div class="card auth-card">
        <h1 class="page-title" style="font-size:24px;">Welcome Back</h1>
        <p class="page-sub">Sign in to access your private BriefReady AI workspace.</p>
        <form id="loginForm">
          <div class="field"><label>Email Address</label><input type="email" id="loginEmail" required autocomplete="email" /></div>
          <div class="field"><label>Password</label><input type="password" id="loginPass" required autocomplete="current-password" /></div>
          <div class="row" style="justify-content:space-between;margin-bottom:12px;">
            <label style="display:flex;align-items:center;gap:6px;font-size:12.5px;color:#cbd5e1;cursor:pointer;">
              <input type="checkbox" id="loginRemember" /> Remember me (14 days)
            </label>
            <a href="#forgot-password" style="color:#93c5fd;font-size:12.5px;text-decoration:none;">Forgot password?</a>
          </div>
          <button type="submit" class="btn btn-primary" style="width:100%;">🔐 Sign In</button>
        </form>
        <div style="margin:12px 0;text-align:center;color:var(--muted);font-size:12px;">— or —</div>
        <button class="btn" id="btnGoogleLogin" style="width:100%;">🌐 Continue with Google</button>
        <div id="loginMsg"></div>
        <p class="page-sub" style="text-align:center;margin:14px 0 0;">No account? <a href="#signup" style="color:#93c5fd;">Create one free</a></p>
      </div>
    </div>
  `;
}

function bindLogin() {
  document.getElementById("loginForm").onsubmit = async (e) => {
    e.preventDefault();
    const box = document.getElementById("loginMsg");
    box.innerHTML = "";
    try {
      const res = await api("/api/auth/login", {
        method: "POST",
        body: {
          email: document.getElementById("loginEmail").value,
          password: document.getElementById("loginPass").value,
          remember_me: document.getElementById("loginRemember").checked,
        },
      });
      state.csrfToken = res.csrf_token;
      await refreshMe();
      toast("Signed in successfully!");
      navigate("dashboard");
    } catch (err) {
      box.innerHTML = `<div class="notice n-err">${esc(err.message)}</div>`;
    }
  };
  document.getElementById("btnGoogleLogin").onclick = async () => {
    try {
      const res = await api("/api/auth/google");
      window.location.href = res.auth_url;
    } catch (err) {
      toast(err.message, true);
    }
  };
}

function viewSignup() {
  return `
    <div class="auth-wrap">
      <div class="card auth-card">
        <h1 class="page-title" style="font-size:24px;">Create Your Account</h1>
        <p class="page-sub">All public signups receive standard <b>Registered User</b> access — never admin.</p>
        <form id="signupForm">
          <div class="field"><label>Full Name</label><input type="text" id="suName" required placeholder="e.g., Anshuka Fande" /></div>
          <div class="field"><label>Email Address</label><input type="email" id="suEmail" required autocomplete="email" /></div>
          <div class="field"><label>Strong Password (8+ chars, A-Z, a-z, 0-9, symbol)</label><input type="password" id="suPass" required minlength="8" autocomplete="new-password" /></div>
          <button type="submit" class="btn btn-primary" style="width:100%;">✨ Create Account</button>
        </form>
        <div id="signupMsg"></div>
        <p class="page-sub" style="text-align:center;margin:14px 0 0;">Already registered? <a href="#login" style="color:#93c5fd;">Sign in</a></p>
      </div>
    </div>
  `;
}

function bindSignup() {
  document.getElementById("signupForm").onsubmit = async (e) => {
    e.preventDefault();
    const box = document.getElementById("signupMsg");
    box.innerHTML = "";
    try {
      const res = await api("/api/auth/register", {
        method: "POST",
        body: {
          full_name: document.getElementById("suName").value,
          email: document.getElementById("suEmail").value,
          password: document.getElementById("suPass").value,
        },
      });
      let extra = "";
      if (res.dev_verify_token) {
        extra = `<br/><small>SMTP not configured (dev mode). Verification token: <code>${esc(res.dev_verify_token)}</code></small><br/><button class="btn btn-sm btn-primary" style="margin-top:6px;" id="btnDevVerify">✓ Verify Email Now</button>`;
      }
      box.innerHTML = `<div class="notice n-ok">${esc(res.message)}${extra}</div>`;
      if (res.dev_verify_token) {
        document.getElementById("btnDevVerify").onclick = async () => {
          try {
            await api("/api/auth/verify-email", { method: "POST", body: { token: res.dev_verify_token } });
            toast("Email verified! You can sign in now.");
            navigate("login");
          } catch (err) { toast(err.message, true); }
        };
      }
    } catch (err) {
      box.innerHTML = `<div class="notice n-err">${esc(err.message)}</div>`;
    }
  };
}

function viewAdminLogin() {
  return `
    <div class="auth-wrap">
      <div class="card auth-card card-decision">
        <span class="badge b-violet">🛡️ Restricted Administrator Portal</span>
        <h1 class="page-title" style="font-size:24px;margin-top:8px;">Admin Sign In</h1>
        <p class="page-sub">Requires an authorized backend-initialized admin account and a 6-digit TOTP MFA authenticator code.</p>
        <form id="adminLoginForm">
          <div class="field"><label>Administrator Email</label><input type="email" id="adEmail" required /></div>
          <div class="field"><label>Password</label><input type="password" id="adPass" required /></div>
          <div class="field"><label>6-Digit MFA Code (Authenticator App)</label><input type="text" id="adMfa" maxlength="6" placeholder="123456" required /></div>
          <button type="submit" class="btn btn-primary" style="width:100%;">🛡️ Verify &amp; Enter Admin Console</button>
        </form>
        <div id="adLoginMsg"></div>
      </div>
    </div>
  `;
}

function bindAdminLogin() {
  document.getElementById("adminLoginForm").onsubmit = async (e) => {
    e.preventDefault();
    const box = document.getElementById("adLoginMsg");
    box.innerHTML = "";
    try {
      const res = await api("/api/auth/admin-login", {
        method: "POST",
        body: {
          email: document.getElementById("adEmail").value,
          password: document.getElementById("adPass").value,
          mfa_code: document.getElementById("adMfa").value,
        },
      });
      state.csrfToken = res.csrf_token;
      await refreshMe();
      toast("Admin MFA verified!");
      navigate("admin");
    } catch (err) {
      box.innerHTML = `<div class="notice n-err">${esc(err.message)}</div>`;
    }
  };
}

function viewForgot() {
  return `
    <div class="auth-wrap">
      <div class="card auth-card">
        <h1 class="page-title" style="font-size:24px;">Reset Password</h1>
        <p class="page-sub">Request a single-use password reset token valid for 1 hour.</p>
        <form id="forgotForm">
          <div class="field"><label>Account Email</label><input type="email" id="fpEmail" required /></div>
          <button type="submit" class="btn btn-primary" style="width:100%;">Send Reset Token</button>
        </form>
        <div id="fpMsg"></div>
        <hr style="border-color:rgba(148,163,184,.16);margin:18px 0;"/>
        <form id="resetForm">
          <div class="field"><label>Reset Token</label><input type="text" id="rsToken" required /></div>
          <div class="field"><label>New Strong Password</label><input type="password" id="rsPass" required minlength="8" /></div>
          <button type="submit" class="btn" style="width:100%;">Reset Password</button>
        </form>
        <div id="rsMsg"></div>
      </div>
    </div>
  `;
}

function bindForgot() {
  document.getElementById("forgotForm").onsubmit = async (e) => {
    e.preventDefault();
    const box = document.getElementById("fpMsg");
    try {
      const res = await api("/api/auth/forgot-password", { method: "POST", body: { email: document.getElementById("fpEmail").value } });
      let extra = res.dev_reset_token ? `<br/><small>Dev token (SMTP unset): <code>${esc(res.dev_reset_token)}</code></small>` : "";
      box.innerHTML = `<div class="notice n-ok">${esc(res.message)}${extra}</div>`;
      if (res.dev_reset_token) document.getElementById("rsToken").value = res.dev_reset_token;
    } catch (err) {
      box.innerHTML = `<div class="notice n-err">${esc(err.message)}</div>`;
    }
  };
  document.getElementById("resetForm").onsubmit = async (e) => {
    e.preventDefault();
    try {
      const res = await api("/api/auth/reset-password", { method: "POST", body: { token: document.getElementById("rsToken").value, new_password: document.getElementById("rsPass").value } });
      toast(res.message);
      navigate("login");
    } catch (err) {
      document.getElementById("rsMsg").innerHTML = `<div class="notice n-err">${esc(err.message)}</div>`;
    }
  };
}

// ---------------------------------------------------------------------------
// 6. USER DASHBOARD
// ---------------------------------------------------------------------------
async function viewDashboard() {
  const data = await api("/api/dashboard");
  const s = data.stats;
  const anns = (data.announcements || []).map(a =>
    `<div class="notice n-${a.level === "warning" ? "warn" : (a.level === "success" ? "ok" : "info")}"><b>${esc(a.title)}:</b> ${esc(a.message)}</div>`
  ).join("");
  const recentRows = data.recent_projects.length
    ? data.recent_projects.map(p => `
        <tr>
          <td><b>${esc(p.title)}</b><br/><small style="color:var(--muted)">${esc(p.project_uid)}</small></td>
          <td>${esc(p.category)}</td>
          <td>${badgeStatus(p.status)}</td>
          <td>${esc(p.quality_score || 0)}%</td>
          <td>v${esc(p.current_version)}</td>
          <td><button class="btn btn-sm btn-primary" onclick="openProject(${p.id}, 'analysis')">Open</button></td>
        </tr>`).join("")
    : `<tr><td colspan="6" style="text-align:center;color:var(--muted);padding:20px;">No projects yet — click <b>Create New Brief</b> to start!</td></tr>`;

  return `
    ${anns}
    <div class="row" style="justify-content:space-between;margin-bottom:8px;">
      <div>
        <h1 class="page-title">Welcome, ${esc(state.user.full_name || state.user.email)} 👋</h1>
        <p class="page-sub" style="margin:0;">Your real-time private workspace analytics powered by SQLite.</p>
      </div>
      <button class="btn btn-primary" onclick="navigate('create')">✨ Create New Brief</button>
    </div>

    <div class="grid-4" style="margin:14px 0;">
      <div class="metric"><div class="metric-lbl">Total Projects</div><div class="metric-val" style="color:#93c5fd">${s.total_projects}</div></div>
      <div class="metric"><div class="metric-lbl">Briefs Generated</div><div class="metric-val" style="color:#c4b5fd">${s.total_briefs_generated}</div></div>
      <div class="metric"><div class="metric-lbl">Saved Drafts</div><div class="metric-val" style="color:#fcd34d">${s.saved_drafts}</div></div>
      <div class="metric"><div class="metric-lbl">AI Quota Today</div><div class="metric-val" style="color:#6ee7b7">${s.ai_used_today}/${s.daily_ai_limit}</div></div>
    </div>

    <div class="card">
      <div class="row" style="justify-content:space-between;margin-bottom:8px;">
        <h3 class="card-title" style="margin:0;">Recent Projects</h3>
        <button class="btn btn-sm" onclick="navigate('history')">View All (${s.total_projects})</button>
      </div>
      <div class="table-wrap"><table class="tbl"><thead><tr><th>Project</th><th>Category</th><th>Status</th><th>Quality</th><th>Ver</th><th></th></tr></thead><tbody>${recentRows}</tbody></table></div>
    </div>

    <div class="card" id="notifCard"><h3 class="card-title">🔔 Notifications (${s.unread_notifications} unread)</h3><div id="notifList" style="color:var(--muted);font-size:13px;">Loading…</div></div>
  `;
}

async function bindDashboard() {
  try {
    const data = await api("/api/notifications");
    const box = document.getElementById("notifList");
    if (!data.notifications.length) { box.innerHTML = "No notifications yet."; return; }
    box.innerHTML = `
      <div style="margin-bottom:8px;"><button class="btn btn-sm" id="btnReadAll">Mark all read</button></div>
      ${data.notifications.slice(0, 8).map(n => `
        <div style="padding:8px 0;border-bottom:1px solid rgba(148,163,184,0.12);">
          <b style="color:${n.is_read ? "#94a3b8" : "#f8fafc"}">${esc(n.title)}</b> — <span style="color:var(--text-2)">${esc(n.message)}</span>
          <small style="display:block;color:var(--muted)">${esc(n.created_at)}</small>
        </div>
      `).join("")}
    `;
    document.getElementById("btnReadAll").onclick = async () => {
      await api("/api/notifications/read-all", { method: "POST" });
      toast("Marked all notifications as read.");
      renderRoute();
    };
  } catch {}
}

// ---------------------------------------------------------------------------
// 7. CREATE BRIEF
// ---------------------------------------------------------------------------
function viewCreate() {
  return `
    <h1 class="page-title">Create New Project Brief</h1>
    <p class="page-sub">Describe your project idea, business problem, or requirements. Treated strictly as untrusted data with prompt-injection guards.</p>
    <div class="card">
      <div class="grid-2">
        <div class="field"><label>Project Title (optional — auto-titled if blank)</label><input type="text" id="cbTitle" placeholder="e.g., Retail E-commerce Platform" /></div>
        <div class="field"><label>Category (optional — auto-categorized if blank)</label>
          <select id="cbCat">
            <option value="">Auto-detect</option>
            <option>E-commerce / Marketplace</option>
            <option>Education / EdTech</option>
            <option>Healthcare / Clinic</option>
            <option>Business Operations / ERP</option>
            <option>SaaS / Web Application</option>
            <option>Mobile Application</option>
            <option>Backend API / Automation</option>
          </select>
        </div>
      </div>
      <div class="field">
        <label>Project Idea / Business Requirement *</label>
        <textarea id="cbText" rows="7" placeholder="Paste your vague or detailed project description here…"></textarea>
      </div>
      <div class="row">
        <button class="btn btn-primary" id="btnGenerate">✨ Generate Structured Brief</button>
        <button class="btn btn-sm" onclick="fillSample('ecommerce')">Sample: E-commerce</button>
        <button class="btn btn-sm" onclick="fillSample('college')">Sample: College ERP</button>
        <button class="btn btn-sm" onclick="fillSample('lms')">Sample: LMS</button>
      </div>
      <div id="cbMsg"></div>
    </div>
  `;
}

function fillSample(k) {
  const s = SAMPLES[k];
  document.getElementById("cbTitle").value = s.title;
  document.getElementById("cbCat").value = s.category;
  document.getElementById("cbText").value = s.text;
}

function bindCreate() {
  document.getElementById("btnGenerate").onclick = async () => {
    const btn = document.getElementById("btnGenerate");
    const msg = document.getElementById("cbMsg");
    const text = document.getElementById("cbText").value.trim();
    if (text.split(/\s+/).length < 3) { msg.innerHTML = `<div class="notice n-err">Enter at least 3 meaningful words.</div>`; return; }
    btn.disabled = true;
    btn.textContent = "⏳ Analyzing…";
    msg.innerHTML = "";
    try {
      const res = await api("/api/briefs/generate", {
        method: "POST",
        body: {
          title: document.getElementById("cbTitle").value,
          category: document.getElementById("cbCat").value,
          original_request: text,
        },
      });
      await openProject(res.project_id, "analysis");
      toast(`Brief generated (${res.engine_used})!`);
    } catch (err) {
      msg.innerHTML = `<div class="notice n-err">${esc(err.message)}</div>`;
      btn.disabled = false;
      btn.textContent = "✨ Generate Structured Brief";
    }
  };
}

async function openProject(id, targetRoute = "analysis") {
  try {
    state.lastShareUrl = null;
    state.activeProject = await api(`/api/projects/${id}`);
    navigate(targetRoute);
  } catch (err) {
    toast(err.message, true);
  }
}

// ---------------------------------------------------------------------------
// 8. AI ANALYSIS RESULTS
// ---------------------------------------------------------------------------
function viewAnalysis() {
  const p = state.activeProject;
  if (!p) return `<div class="empty"><h3>No Project Selected</h3><p>Generate a new brief or pick a project from History.</p><button class="btn btn-primary" onclick="navigate('create')">Create New Brief</button></div>`;
  const b = p.brief || {};
  const s = b.project_summary || {};
  const comp = (b.completeness || {}).score || 0;
  const qual = b.quality_score || 0;
  const tab = state.analysisTab;

  const tabs = [
    ["overview", "Overview & Roadmap"],
    ["reqs", `Requirements (${(b.confirmed_requirements || []).length})`],
    ["vague", `Unclear & Conflicts (${(b.vague_statements || []).length + (b.contradictions || []).length})`],
    ["missing", `Missing & Risks (${(b.missing_information || []).length})`],
    ["tech", "Tech & Recommendations"],
    ["original", "Original Verbatim"],
  ];

  let body = "";
  if (tab === "overview") {
    body = `
      <div class="card card-info">
        <h3 class="card-title">Problem Statement &amp; Overview</h3>
        <p class="page-sub" style="margin:0;">${esc(b.problem_statement || s.what_client_wants || "")}</p>
        <div class="grid-3" style="margin-top:12px;">
          <div><b>Budget:</b> ${esc(s.budget || "To be confirmed")}</div>
          <div><b>Deadline:</b> ${esc(s.deadline || "To be confirmed")}</div>
          <div><b>Platform:</b> ${esc(s.platform || "To be confirmed")}</div>
        </div>
        <div style="margin-top:10px;"><b>Target Audience:</b> ${esc(b.target_audience || "To be confirmed")} &nbsp;|&nbsp; <b>User Roles:</b> ${esc((b.user_roles || []).join(", "))}</div>
      </div>
      <div class="grid-2">
        <div class="card"><h3 class="card-title">Objectives</h3><ul>${(b.objectives || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>
        <div class="card"><h3 class="card-title">Acceptance Criteria</h3><ul>${(b.acceptance_criteria || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>
      </div>
      <div class="grid-2">
        <div class="card card-confirmed"><h3 class="card-title">In-Scope</h3><ul>${(b.project_scope || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>
        <div class="card card-missing"><h3 class="card-title">Out-of-Scope &amp; Limitations</h3><ul>${[...(b.out_of_scope || []), ...(b.scope_limitations || [])].map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>
      </div>
      <div class="card"><h3 class="card-title">Implementation Roadmap</h3>
        <div class="table-wrap"><table class="tbl"><thead><tr><th>Phase</th><th>Focus</th><th>Status</th></tr></thead><tbody>
        ${(b.roadmap || []).map(r => `<tr><td><b>${esc(r.phase)}</b></td><td>${esc(r.focus)}</td><td>${badgeStatus(r.status)}</td></tr>`).join("")}
        </tbody></table></div>
      </div>
    `;
  } else if (tab === "reqs") {
    body = `
      <div class="card card-confirmed"><h3 class="card-title">Confirmed Requirements (Traceable to Original Text)</h3>
        ${(b.confirmed_requirements || []).length
          ? (b.confirmed_requirements || []).map(r => `<div style="padding:9px 0;border-bottom:1px solid rgba(148,163,184,0.12);"><span class="badge b-ok">${esc(r.id)}</span> <span class="badge b-info">${esc(r.category)}</span> <b>${esc(r.requirement)}</b><br/><small style="color:var(--muted)">Source: "${esc(r.original_sentence)}"</small></div>`).join("")
          : `<p style="color:var(--muted)">No unambiguous requirements extracted yet.</p>`}
      </div>
      <div class="card"><h3 class="card-title">Non-Functional Requirements</h3>
        ${(b.non_functional_requirements || []).map(n => `<div style="padding:7px 0;border-bottom:1px solid rgba(148,163,184,0.12);"><b>${esc(n.id)} • ${esc(n.category)}:</b> ${esc(n.requirement)} <span class="badge b-warn">${esc(n.status)}</span></div>`).join("")}
      </div>
    `;
  } else if (tab === "vague") {
    body = `
      <div class="card card-vague"><h3 class="card-title">Highlighted Ambiguous Wording</h3>
        <div class="verbatim" style="margin-bottom:12px;">${highlightVague(b.original_request || "", b.vague_terms_found || [])}</div>
        ${(b.vague_statements || []).map(v => `<div style="padding:8px 0;border-bottom:1px solid rgba(148,163,184,0.12);"><mark class="vague-chip">${esc(v.term)}</mark> — ${esc(v.reason)}<br/><small style="color:#fde68a">Clarify: ${esc(v.clarification_needed)}</small></div>`).join("") || "No common vague terms flagged."}
      </div>
      <div class="card card-missing"><h3 class="card-title">Contradiction Detection</h3>
        ${(b.contradictions || []).map(c => `<div style="padding:8px 0;"><b>${esc(c.type)}:</b> ${esc(c.description)}<br/><small style="color:#bae6fd">Resolution: ${esc(c.resolution)}</small></div>`).join("") || "<p style='color:var(--muted);margin:0'>No logical contradictions detected.</p>"}
      </div>
    `;
  } else if (tab === "missing") {
    body = `
      <div class="card card-missing"><h3 class="card-title">Missing Information (Never Invented)</h3>
        ${(b.missing_information || []).map(m => `<div style="padding:7px 0;border-bottom:1px solid rgba(148,163,184,0.12);"><b>${esc(m.category)}</b> ${badgeStatus(m.status)} <span class="badge b-warn">${esc(m.importance)}</span><br/><small style="color:var(--text-2)">${esc(m.reason)}</small></div>`).join("")}
      </div>
      <div class="card card-decision"><h3 class="card-title">Decisions Still Required</h3>
        ${(b.decisions_required || []).map(d => `<div style="padding:7px 0;border-bottom:1px solid rgba(148,163,184,0.12);"><b>${esc(d.id)}:</b> ${esc(d.decision)} ${badgeStatus(d.status)}</div>`).join("")}
      </div>
      <div class="card"><h3 class="card-title">Risks &amp; Dependencies</h3>
        ${(b.risks || []).map(r => `<div style="padding:6px 0;">${badgeStatus(r.severity)} <b>${esc(r.risk)}</b> — <small style="color:#bae6fd">${esc(r.mitigation)}</small></div>`).join("")}
        <hr style="border-color:rgba(148,163,184,0.14)"/>
        <ul>${(b.dependencies || []).map(d => `<li>${esc(d)}</li>`).join("")}</ul>
      </div>
    `;
  } else if (tab === "tech") {
    body = `
      <div class="notice n-info">All technology choices and recommended features below are <b>suggestions only</b> — never confirmed requirements.</div>
      <div class="card"><h3 class="card-title">Technology Suggestions</h3>
        ${(b.technology_suggestions || []).map(t => `<div style="padding:7px 0;border-bottom:1px solid rgba(148,163,184,0.12);"><b>${esc(t.layer)}:</b> ${esc(t.suggestion)} <span class="badge b-violet">${esc(t.status)}</span></div>`).join("")}
      </div>
      <div class="card"><h3 class="card-title">Recommended Features &amp; Improvements</h3>
        ${(b.recommended_features || []).map(r => `<div style="padding:7px 0;border-bottom:1px solid rgba(148,163,184,0.12);"><b>${esc(r.feature)}:</b> ${esc(r.reason)} <span class="badge b-info">${esc(r.status)}</span></div>`).join("")}
        <ul>${(b.suggested_improvements || []).map(i => `<li>${esc(i)}</li>`).join("")}</ul>
      </div>
    `;
  } else {
    body = `<div class="card"><h3 class="card-title">Original Client Request (Verbatim)</h3><div class="verbatim">${esc(b.original_request || p.original_request)}</div></div>`;
  }

  return `
    <div class="row" style="justify-content:space-between;margin-bottom:8px;">
      <div>
        <h1 class="page-title">${esc(p.title)}</h1>
        <p class="page-sub" style="margin:0;">${esc(p.project_uid)} • ${esc(p.category)} • v${p.current_version} • ${badgeStatus(p.status)} • Engine: <b>${esc(b.engine_mode || p.engine_used)}</b></p>
      </div>
      <div class="row">
        <button class="btn" onclick="navigate('clarify')">💬 Clarify Requirements</button>
        <button class="btn btn-primary" onclick="navigate('workspace')">🛠️ Open Workspace &amp; Export</button>
      </div>
    </div>
    ${(b.analysis_notes || []).map(n => `<div class="notice n-warn">${esc(n)}</div>`).join("")}
    <div class="grid-4" style="margin:12px 0;">
      <div class="metric"><div class="metric-lbl">Brief Quality Score</div><div class="metric-val" style="color:#c4b5fd">${qual}%</div><div class="metric-sub">${esc(b.quality_label || "")}</div></div>
      <div class="metric"><div class="metric-lbl">Completeness Score</div><div class="metric-val" style="color:#7dd3fc">${comp}%</div><div class="metric-sub">Info presence only</div></div>
      <div class="metric"><div class="metric-lbl">Confirmed Reqs</div><div class="metric-val" style="color:#6ee7b7">${(b.confirmed_requirements || []).length}</div></div>
      <div class="metric"><div class="metric-lbl">Open Missing</div><div class="metric-val" style="color:#fda4af">${(b.missing_information || []).filter(m => m.status !== "Resolved").length}</div></div>
    </div>
    <div class="tabs">${tabs.map(([k, lbl]) => `<button class="tab-btn ${tab === k ? "active" : ""}" data-atab="${k}">${lbl}</button>`).join("")}</div>
    ${body}
  `;
}

function bindAnalysis() {
  document.querySelectorAll("[data-atab]").forEach(btn => btn.onclick = () => {
    state.analysisTab = btn.dataset.atab;
    renderRoute();
  });
}

// ---------------------------------------------------------------------------
// 9. REQUIREMENT CLARIFICATION (Interactive Q&A + Diff + Approval)
// ---------------------------------------------------------------------------
function viewClarify() {
  const p = state.activeProject;
  if (!p) return `<div class="empty">Select a project first to run clarification. <button class="btn btn-primary" onclick="navigate('history')">Open History</button></div>`;
  const qs = p.clarification_questions || [];
  const diffHtml = state.activeDiff ? `
    <div class="card card-confirmed">
      <h3 class="card-title">🔄 Changes Applied (${esc(state.activeDiff.summary)})</h3>
      <ul>${(state.activeDiff.changes || []).map(c => `<li><b>[${esc(c.type.toUpperCase())}] ${esc(c.field)}:</b> ${esc(c.detail)}</li>`).join("") || "<li>No field modifications recorded.</li>"}</ul>
    </div>` : "";

  return `
    <h1 class="page-title">Requirement Clarification — ${esc(p.title)}</h1>
    <p class="page-sub">Answer open questions, confirm or reject scope items, regenerate the brief, and review changes before approving.</p>
    ${diffHtml}
    <form id="clarifyForm">
      ${qs.map(q => `
        <div class="card">
          <div class="row" style="justify-content:space-between;margin-bottom:6px;">
            <div><b>${esc(q.q_code)}</b> <span class="badge b-info">${esc(q.category)}</span> ${badgeStatus(q.priority)}</div>
            <span class="badge b-violet">${esc(q.status)}</span>
          </div>
          <p style="margin:4px 0 8px;font-size:13.5px;">${esc(q.question)}</p>
          <div class="grid-2">
            <input type="text" data-qid="${q.id}" data-cat="${esc(q.category)}" class="cq-ans" value="${esc(q.answer_text || "")}" placeholder="Type client answer or edit decision…" />
            <select data-qid="${q.id}" class="cq-dec">
              ${["answered", "confirmed", "edited", "rejected"].map(d => `<option value="${d}" ${(q.decision || "answered") === d ? "selected" : ""}>Decision: ${d}</option>`).join("")}
            </select>
          </div>
        </div>
      `).join("")}
      <div class="row">
        <button type="submit" class="btn btn-primary">🔄 Regenerate Brief &amp; Show Diff</button>
        <button type="button" class="btn" id="btnApproveAfterClarify">✅ Confirm &amp; Mark Brief Approved</button>
      </div>
    </form>
  `;
}

function bindClarify() {
  const form = document.getElementById("clarifyForm");
  if (!form) return;
  form.onsubmit = async (e) => {
    e.preventDefault();
    const answers = [];
    document.querySelectorAll(".cq-ans").forEach(inp => {
      const qid = Number(inp.dataset.qid);
      const dec = document.querySelector(`.cq-dec[data-qid="${qid}"]`).value;
      if (inp.value.trim() || dec === "rejected") {
        answers.push({ question_id: qid, category: inp.dataset.cat, answer_text: inp.value.trim(), decision: dec });
      }
    });
    if (!answers.length) { toast("Answer at least one question or mark a decision.", true); return; }
    try {
      const res = await api(`/api/projects/${state.activeProject.id}/clarify`, { method: "POST", body: { answers } });
      state.activeDiff = res.diff;
      state.activeProject = await api(`/api/projects/${state.activeProject.id}`);
      toast("Brief regenerated! Version diff displayed above.");
      await renderRoute();
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) { toast(err.message, true); }
  };
  document.getElementById("btnApproveAfterClarify").onclick = async () => {
    try {
      await api(`/api/projects/${state.activeProject.id}`, { method: "PUT", body: { status: "Approved" } });
      state.activeProject = await api(`/api/projects/${state.activeProject.id}`);
      toast("Brief marked as Approved!");
      navigate("workspace");
    } catch (err) { toast(err.message, true); }
  };
}

// ---------------------------------------------------------------------------
// 10. PROJECT WORKSPACE (Edit, Versions, Export, Sharing, AI Chat Assistant)
// ---------------------------------------------------------------------------
function viewWorkspace() {
  const p = state.activeProject;
  if (!p) return `<div class="empty">Select a project from History first. <button class="btn btn-primary" onclick="navigate('history')">Open History</button></div>`;
  const b = p.brief || {};

  return `
    <div class="row" style="justify-content:space-between;margin-bottom:8px;">
      <div>
        <h1 class="page-title">Project Workspace</h1>
        <p class="page-sub" style="margin:0;">${esc(p.title)} (${esc(p.project_uid)}) • Version ${p.current_version} • ${badgeStatus(p.status)}</p>
      </div>
      <div class="row no-print">
        <a class="btn btn-sm" href="/api/projects/${p.id}/export/pdf">📄 PDF</a>
        <a class="btn btn-sm" href="/api/projects/${p.id}/export/docx">📘 DOCX</a>
        <a class="btn btn-sm" href="/api/projects/${p.id}/export/md">📝 Markdown</a>
        <button class="btn btn-sm" id="btnCopyBrief">📋 Copy</button>
        <button class="btn btn-sm" onclick="window.print()">🖨️ Print</button>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <h3 class="card-title">Edit Project &amp; Status</h3>
        <div class="field"><label>Title</label><input type="text" id="wsTitle" value="${esc(p.title)}" /></div>
        <div class="grid-2">
          <div class="field"><label>Category</label><input type="text" id="wsCat" value="${esc(p.category)}" /></div>
          <div class="field"><label>Status</label>
            <select id="wsStatus">${["Draft", "In Clarification", "Reviewed", "Approved", "Archived"].map(s => `<option ${p.status === s ? "selected" : ""}>${s}</option>`).join("")}</select>
          </div>
        </div>
        <div class="field"><label>Budget (edit or leave To be confirmed)</label><input type="text" id="wsBudget" value="${esc((b.project_summary || {}).budget || "To be confirmed")}" /></div>
        <div class="field"><label>Deadline (edit or leave To be confirmed)</label><input type="text" id="wsDeadline" value="${esc((b.project_summary || {}).deadline || "To be confirmed")}" /></div>
        <div class="row">
          <button class="btn btn-primary" id="btnWsSave">💾 Save New Version</button>
          <button class="btn btn-sm" id="btnWsDup">📑 Duplicate</button>
        </div>
      </div>

      <div class="card card-info">
        <h3 class="card-title">🤖 Context-Aware AI Chat Assistant</h3>
        <div class="chat-box" id="chatBox">
          ${(p.chat_messages || []).map(m => `<div class="msg msg-${m.role}">${m.role === "assistant" ? formatChatSafe(m.content) : esc(m.content)}${m.engine_used ? `<small style="display:block;opacity:.65;margin-top:4px;">via ${esc(m.engine_used)}</small>` : ""}</div>`).join("") || `<div style="color:var(--muted);font-size:12.5px;">Ask about missing requirements, risks, recommended features, or suitable tech stack for this project.</div>`}
        </div>
        <form id="chatForm" class="row">
          <input type="text" id="chatInput" placeholder="e.g., What requirements are missing?" style="flex:1;" />
          <button class="btn btn-primary btn-sm" type="submit">Send</button>
        </form>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <h3 class="card-title">🔗 Secure Read-Only Sharing</h3>
        <form id="shareForm" class="row" style="margin-bottom:10px;">
          <input type="text" id="shLabel" placeholder="Client review link" style="flex:1;min-width:180px;" />
          <input type="number" id="shHours" value="72" min="1" max="2160" style="width:92px;" title="Expiry hours" />
          <input type="password" id="shPass" placeholder="Optional password" style="width:155px;" />
          <button class="btn btn-primary btn-sm" type="submit">Create Link</button>
        </form>
        <div id="shareCreated">${state.lastShareUrl ? `<div class="notice n-ok">Share URL (copy now — token is hashed on server):<br/><code>${esc(state.lastShareUrl)}</code></div>` : ""}</div>
        ${(p.shared_links || []).map(sl => `
          <div class="row" style="justify-content:space-between;padding:7px 0;border-bottom:1px solid rgba(148,163,184,0.12);font-size:12.5px;">
            <div><b>${esc(sl.label)}</b> ${sl.has_password ? "🔒" : ""} <small style="color:var(--muted)">views: ${sl.view_count} • exp: ${esc((sl.expires_at || "").slice(0, 10))}</small></div>
            ${sl.is_revoked ? `<span class="badge b-err">Revoked</span>` : `<button class="btn btn-sm btn-danger" data-revoke="${sl.id}">Revoke</button>`}
          </div>
        `).join("") || `<small style="color:var(--muted)">No share links created. Private by default.</small>`}
      </div>

      <div class="card">
        <h3 class="card-title">🕒 Version History &amp; Restore</h3>
        ${(p.versions || []).map(v => `
          <div class="row" style="justify-content:space-between;padding:7px 0;border-bottom:1px solid rgba(148,163,184,0.12);font-size:12.5px;">
            <div><b>v${v.version_number}</b> — ${esc(v.change_summary)}<br/><small style="color:var(--muted)">${esc(v.created_at)}</small></div>
            ${v.version_number !== p.current_version ? `<button class="btn btn-sm" data-restore="${v.version_number}">Restore</button>` : `<span class="badge b-ok">Current</span>`}
          </div>
        `).join("")}
      </div>
    </div>
  `;
}

function bindWorkspace() {
  const p = state.activeProject;
  if (!p) return;
  document.getElementById("btnWsSave").onclick = async () => {
    const updatedBrief = JSON.parse(JSON.stringify(p.brief));
    updatedBrief.project_summary = updatedBrief.project_summary || {};
    updatedBrief.project_summary.budget = document.getElementById("wsBudget").value.trim() || "To be confirmed";
    updatedBrief.project_summary.deadline = document.getElementById("wsDeadline").value.trim() || "To be confirmed";
    try {
      await api(`/api/projects/${p.id}`, {
        method: "PUT",
        body: {
          title: document.getElementById("wsTitle").value,
          category: document.getElementById("wsCat").value,
          status: document.getElementById("wsStatus").value,
          brief: updatedBrief,
          change_summary: "Workspace metadata/summary update",
        },
      });
      state.activeProject = await api(`/api/projects/${p.id}`);
      toast("Project saved as new version!");
      renderRoute();
    } catch (err) { toast(err.message, true); }
  };
  document.getElementById("btnWsDup").onclick = async () => {
    try {
      const res = await api(`/api/projects/${p.id}/duplicate`, { method: "POST" });
      toast("Project duplicated!");
      await openProject(res.project_id, "workspace");
    } catch (err) { toast(err.message, true); }
  };
  document.getElementById("btnCopyBrief").onclick = async () => {
    const txt = await api(`/api/projects/${p.id}/export/txt`);
    try { await navigator.clipboard.writeText(txt); toast("Complete brief copied!"); } catch { toast("Clipboard blocked by browser.", true); }
  };
  document.getElementById("chatForm").onsubmit = async (e) => {
    e.preventDefault();
    const inp = document.getElementById("chatInput");
    const msg = inp.value.trim();
    if (!msg) return;
    inp.value = "";
    try {
      await api(`/api/projects/${p.id}/chat`, { method: "POST", body: { message: msg } });
      state.activeProject = await api(`/api/projects/${p.id}`);
      renderRoute();
      const cb = document.getElementById("chatBox");
      if (cb) cb.scrollTop = cb.scrollHeight;
    } catch (err) { toast(err.message, true); }
  };
  document.getElementById("shareForm").onsubmit = async (e) => {
    e.preventDefault();
    try {
      const res = await api(`/api/projects/${p.id}/share`, {
        method: "POST",
        body: {
          label: document.getElementById("shLabel").value || "Client Read-only Link",
          expires_hours: Number(document.getElementById("shHours").value || 72),
          password: document.getElementById("shPass").value,
        },
      });
      state.lastShareUrl = res.share_url;
      state.activeProject = await api(`/api/projects/${p.id}`);
      toast("Secure share link created!");
      renderRoute();
    } catch (err) { toast(err.message, true); }
  };
  document.querySelectorAll("[data-revoke]").forEach(btn => btn.onclick = async () => {
    await api(`/api/projects/${p.id}/share/${btn.dataset.revoke}`, { method: "DELETE" });
    state.activeProject = await api(`/api/projects/${p.id}`);
    toast("Share link revoked.");
    renderRoute();
  });
  document.querySelectorAll("[data-restore]").forEach(btn => btn.onclick = async () => {
    await api(`/api/projects/${p.id}/versions/${btn.dataset.restore}/restore`, { method: "POST" });
    state.activeProject = await api(`/api/projects/${p.id}`);
    toast(`Restored v${btn.dataset.restore}!`);
    renderRoute();
  });
}

// ---------------------------------------------------------------------------
// 11. PROJECT HISTORY
// ---------------------------------------------------------------------------
async function viewHistory() {
  const data = await api("/api/projects?include_archived=true");
  const rows = data.projects.map(p => `
    <tr>
      <td><b>${esc(p.title)}</b><br/><small style="color:var(--muted)">${esc(p.project_uid)}</small></td>
      <td>${esc(p.category)}</td>
      <td>${badgeStatus(p.status)}</td>
      <td>${p.quality_score || 0}% / ${p.completeness_score || 0}%</td>
      <td>v${p.current_version}</td>
      <td><div class="row">
        <button class="btn btn-sm btn-primary" onclick="openProject(${p.id}, 'analysis')">View</button>
        <button class="btn btn-sm" onclick="archiveToggle(${p.id}, ${p.is_archived ? "false" : "true"})">${p.is_archived ? "Unarchive" : "Archive"}</button>
        <button class="btn btn-sm btn-danger" onclick="delProject(${p.id})">Delete</button>
      </div></td>
    </tr>
  `).join("");
  return `
    <h1 class="page-title">Project History</h1>
    <p class="page-sub">Search, filter, archive, duplicate, or restore any project in your private account.</p>
    <div class="card">
      <div class="row" style="margin-bottom:12px;">
        <input type="text" id="histSearch" placeholder="Search title, ID, or text…" style="max-width:300px;" />
        <select id="histStatus" style="max-width:180px;">
          <option value="All">All Status</option><option>Draft</option><option>In Clarification</option><option>Reviewed</option><option>Approved</option><option>Archived</option>
        </select>
        <button class="btn btn-sm btn-primary" id="btnHistFilter">Filter</button>
      </div>
      <div class="table-wrap"><table class="tbl"><thead><tr><th>Project</th><th>Category</th><th>Status</th><th>Qual / Comp</th><th>Ver</th><th>Actions</th></tr></thead><tbody id="histBody">${rows || `<tr><td colspan="6" style="text-align:center;color:var(--muted);padding:18px;">No projects yet.</td></tr>`}</tbody></table></div>
    </div>
  `;
}

function bindHistory() {
  document.getElementById("btnHistFilter").onclick = async () => {
    const q = encodeURIComponent(document.getElementById("histSearch").value);
    const st = encodeURIComponent(document.getElementById("histStatus").value);
    const data = await api(`/api/projects?search=${q}&status_filter=${st}&include_archived=true`);
    document.getElementById("histBody").innerHTML = data.projects.map(p => `
      <tr>
        <td><b>${esc(p.title)}</b><br/><small style="color:var(--muted)">${esc(p.project_uid)}</small></td>
        <td>${esc(p.category)}</td><td>${badgeStatus(p.status)}</td><td>${p.quality_score || 0}% / ${p.completeness_score || 0}%</td><td>v${p.current_version}</td>
        <td><div class="row"><button class="btn btn-sm btn-primary" onclick="openProject(${p.id}, 'analysis')">View</button><button class="btn btn-sm btn-danger" onclick="delProject(${p.id})">Delete</button></div></td>
      </tr>`).join("") || `<tr><td colspan="6" style="text-align:center;color:var(--muted);padding:18px;">No matches.</td></tr>`;
  };
}

async function archiveToggle(id, arch) {
  await api(`/api/projects/${id}/archive?archive=${arch}`, { method: "POST" });
  toast(arch ? "Archived project." : "Restored project.");
  renderRoute();
}
async function delProject(id) {
  if (!confirm("Permanently delete this project and all versions?")) return;
  await api(`/api/projects/${id}`, { method: "DELETE" });
  if (state.activeProject && state.activeProject.id === id) state.activeProject = null;
  toast("Project deleted.");
  renderRoute();
}

// ---------------------------------------------------------------------------
// 12 & 16. PROFILE & SETTINGS
// ---------------------------------------------------------------------------
function viewProfile() {
  const u = state.user;
  return `
    <h1 class="page-title">User Profile</h1>
    <div class="grid-2">
      <div class="card"><h3 class="card-title">Profile Details</h3>
        <form id="profForm">
          <div class="field"><label>Full Name</label><input type="text" id="prName" value="${esc(u.full_name)}" required /></div>
          <div class="field"><label>Company / College</label><input type="text" id="prComp" value="${esc(u.company)}" /></div>
          <div class="field"><label>Job Title</label><input type="text" id="prTitle" value="${esc(u.job_title)}" /></div>
          <div class="field"><label>Bio</label><textarea id="prBio" rows="3">${esc(u.bio)}</textarea></div>
          <button class="btn btn-primary" type="submit">Save Profile</button>
        </form>
      </div>
      <div class="card"><h3 class="card-title">Change Password &amp; Security</h3>
        <form id="cpForm">
          <div class="field"><label>Current Password</label><input type="password" id="cpOld" required /></div>
          <div class="field"><label>New Strong Password</label><input type="password" id="cpNew" required minlength="8" /></div>
          <button class="btn" type="submit">Update Password</button>
        </form>
        <hr style="border-color:rgba(148,163,184,0.14);margin:16px 0;"/>
        <h3 class="card-title" style="color:#fda4af">Danger Zone: Delete Account</h3>
        <form id="delAccForm" class="row">
          <input type="password" id="daPass" placeholder="Confirm password" style="flex:1;" required />
          <button class="btn btn-danger btn-sm" type="submit">Delete Forever</button>
        </form>
      </div>
    </div>
  `;
}

function bindProfile() {
  document.getElementById("profForm").onsubmit = async (e) => {
    e.preventDefault();
    await api("/api/auth/profile", { method: "PUT", body: { full_name: document.getElementById("prName").value, company: document.getElementById("prComp").value, job_title: document.getElementById("prTitle").value, bio: document.getElementById("prBio").value, notification_prefs: state.user.notification_prefs } });
    await refreshMe();
    toast("Profile updated!");
  };
  document.getElementById("cpForm").onsubmit = async (e) => {
    e.preventDefault();
    try {
      await api("/api/auth/change-password", { method: "POST", body: { current_password: document.getElementById("cpOld").value, new_password: document.getElementById("cpNew").value } });
      toast("Password changed!");
      e.target.reset();
    } catch (err) { toast(err.message, true); }
  };
  document.getElementById("delAccForm").onsubmit = async (e) => {
    e.preventDefault();
    if (!confirm("Delete your account and all projects permanently?")) return;
    try {
      await api("/api/auth/account", { method: "DELETE", body: { password: document.getElementById("daPass").value } });
      state.user = null; state.csrfToken = null;
      toast("Account deleted.");
      navigate("landing");
    } catch (err) { toast(err.message, true); }
  };
}

async function viewSettings() {
  const isAdmin = state.user && state.user.role === "admin" && state.user.mfa_verified;
  let adminHtml = "";
  if (isAdmin) {
    const sets = await api("/api/admin/settings");
    adminHtml = `
      <div class="card card-decision"><h3 class="card-title">🛡️ Platform Settings (Admin Only)</h3>
        ${sets.settings.map(s => `
          <div class="row" style="justify-content:space-between;padding:8px 0;border-bottom:1px solid rgba(148,163,184,0.12);">
            <div><b>${esc(s.key)}</b><br/><small style="color:var(--muted)">${esc(s.description)}</small></div>
            <div class="row"><input type="text" data-setkey="${esc(s.key)}" value="${esc(s.value)}" style="width:120px;" /><button class="btn btn-sm btn-primary" data-setbtn="${esc(s.key)}">Save</button></div>
          </div>
        `).join("")}
        <hr style="border-color:rgba(148,163,184,0.14);margin:14px 0;"/>
        <h3 class="card-title">Publish Announcement</h3>
        <form id="annForm" class="row">
          <input type="text" id="annTitle" placeholder="Title" style="width:180px;" required />
          <input type="text" id="annMsg" placeholder="Message" style="flex:1;" required />
          <select id="annLvl" style="width:110px;"><option>info</option><option>warning</option><option>success</option></select>
          <button class="btn btn-primary btn-sm" type="submit">Publish</button>
        </form>
      </div>
    `;
  }
  const prefs = state.user.notification_prefs || { email: true, security: true, briefs: true, announcements: true };
  return `
    <h1 class="page-title">Settings</h1>
    <div class="card"><h3 class="card-title">Notification Preferences</h3>
      <div class="grid-2" style="margin-bottom:10px;">
        ${["email", "security", "briefs", "announcements"].map(k => `<label style="display:flex;gap:8px;align-items:center;"><input type="checkbox" class="pref-chk" data-pref="${k}" ${prefs[k] !== false ? "checked" : ""} /> Allow ${k} notifications</label>`).join("")}
      </div>
      <button class="btn btn-primary btn-sm" id="btnSavePrefs">Save Preferences</button>
    </div>
    ${adminHtml}
  `;
}

function bindSettings() {
  document.getElementById("btnSavePrefs").onclick = async () => {
    const prefs = {};
    document.querySelectorAll(".pref-chk").forEach(c => prefs[c.dataset.pref] = c.checked);
    await api("/api/auth/profile", { method: "PUT", body: { full_name: state.user.full_name || "User", company: state.user.company, job_title: state.user.job_title, bio: state.user.bio, notification_prefs: prefs } });
    await refreshMe();
    toast("Preferences saved.");
  };
  document.querySelectorAll("[data-setbtn]").forEach(btn => btn.onclick = async () => {
    const key = btn.dataset.setbtn;
    const val = document.querySelector(`[data-setkey="${key}"]`).value;
    await api(`/api/admin/settings/${key}`, { method: "PUT", body: { value: val } });
    toast(`Updated ${key}.`);
  });
  const af = document.getElementById("annForm");
  if (af) af.onsubmit = async (e) => {
    e.preventDefault();
    await api("/api/admin/announcements", { method: "POST", body: { title: document.getElementById("annTitle").value, message: document.getElementById("annMsg").value, level: document.getElementById("annLvl").value } });
    toast("Announcement published!");
    af.reset();
  };
}

// ---------------------------------------------------------------------------
// 13–15. ADMIN DASHBOARD, USER MANAGEMENT & ANALYTICS (Protected RBAC + MFA)
// ---------------------------------------------------------------------------
async function viewAdmin() {
  const data = await api("/api/admin/analytics");
  const m = data.metrics;
  const h = data.system_health;
  return `
    <div class="row" style="justify-content:space-between;margin-bottom:8px;">
      <div><h1 class="page-title">Admin Dashboard</h1><p class="page-sub" style="margin:0;">Live platform telemetry &amp; security posture. Private user project contents remain isolated.</p></div>
      <button class="btn btn-primary btn-sm" id="btnBackup">💾 Create DB Backup</button>
    </div>
    <div class="grid-4" style="margin:12px 0;">
      <div class="metric"><div class="metric-lbl">Total Users</div><div class="metric-val" style="color:#93c5fd">${m.total_users}</div><div class="metric-sub">+${m.new_registrations_7d} in 7d</div></div>
      <div class="metric"><div class="metric-lbl">Active (24h)</div><div class="metric-val" style="color:#6ee7b7">${m.active_users_24h}</div></div>
      <div class="metric"><div class="metric-lbl">Projects / Briefs</div><div class="metric-val" style="color:#c4b5fd">${m.total_projects} / ${m.total_briefs_generated}</div></div>
      <div class="metric"><div class="metric-lbl">Security Events (7d)</div><div class="metric-val" style="color:#fcd34d">${m.security_events_7d}</div></div>
    </div>
    <div class="card"><h3 class="card-title">System Health</h3>
      <div class="row">
        <span>DB: ${badgeStatus(h.database)}</span>
        <span>AI Engine: <span class="badge b-info">${esc(h.ai_engine)}</span></span>
        <span>Google OAuth: <span class="badge b-warn">${esc(h.google_oauth)}</span></span>
        <span>SMTP: <span class="badge b-warn">${esc(h.smtp)}</span></span>
        <span>Admin MFA: ${badgeStatus(h.admin_mfa_enforced ? "Approved" : "Draft")}</span>
      </div>
    </div>
    <div class="card"><h3 class="card-title">Recent Platform Audit Activity</h3>
      <div class="table-wrap"><table class="tbl"><thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Severity</th></tr></thead><tbody>
      ${data.recent_activity.map(a => `<tr><td><small>${esc(a.created_at)}</small></td><td>${esc(a.actor_email)}</td><td>${esc(a.action)}</td><td>${badgeStatus(a.severity)}</td></tr>`).join("")}
      </tbody></table></div>
    </div>
  `;
}

function bindAdmin() {
  const b = document.getElementById("btnBackup");
  if (b) b.onclick = async () => {
    const res = await api("/api/admin/backup", { method: "POST" });
    toast(`Backup created: ${res.backup_file}`);
  };
}

async function viewAdminUsers() {
  const data = await api("/api/admin/users");
  return `
    <h1 class="page-title">Admin User Management</h1>
    <p class="page-sub">Search users, suspend/reactivate accounts, and manage roles. Project content is never displayed here.</p>
    <div class="card"><div class="table-wrap"><table class="tbl"><thead><tr><th>Email</th><th>Role</th><th>Verified</th><th>Projects</th><th>Status</th><th>Actions</th></tr></thead><tbody>
    ${data.users.map(u => `
      <tr>
        <td><b>${esc(u.email)}</b><br/><small style="color:var(--muted)">${esc(u.full_name)}</small></td>
        <td>${badgeStatus(u.role === "admin" ? "Approved" : "info").replace(u.role === "admin" ? "Approved" : "info", esc(u.role))}</td>
        <td>${u.is_verified ? "✓" : "—"}</td>
        <td>${u.project_count}</td>
        <td>${u.is_suspended ? `<span class="badge b-err">Suspended</span>` : `<span class="badge b-ok">Active</span>`}</td>
        <td>${u.id !== state.user.id ? `<button class="btn btn-sm ${u.is_suspended ? "btn-primary" : "btn-danger"}" onclick="toggleSuspend(${u.id}, ${u.is_suspended ? "false" : "true"})">${u.is_suspended ? "Reactivate" : "Suspend"}</button>` : `<small style="color:var(--muted)">You</small>`}</td>
      </tr>`).join("")}
    </tbody></table></div></div>
  `;
}

async function toggleSuspend(uid, sus) {
  await api(`/api/admin/users/${uid}/suspend?suspend=${sus}`, { method: "POST" });
  toast(sus ? "User suspended." : "User reactivated.");
  renderRoute();
}

async function viewAdminAnalytics() {
  const data = await api("/api/admin/analytics");
  const logs = await api("/api/admin/audit-logs?limit=40");
  const maxVal = Math.max(1, ...data.daily_usage.map(d => d.cnt));
  const bars = data.daily_usage.map(d => {
    const h = Math.max(6, Math.round((d.cnt / maxVal) * 110));
    return `<div style="display:flex;flex-direction:column;align-items:center;gap:4px;flex:1;"><small style="color:#c4b5fd">${d.cnt}</small><div style="width:100%;max-width:44px;height:${h}px;border-radius:8px;background:linear-gradient(180deg,#8b5cf6,#3b82f6);"></div><small style="color:var(--muted)">${esc(d.day.slice(5))}</small></div>`;
  }).join("");

  return `
    <h1 class="page-title">Admin Analytics &amp; Audit Logs</h1>
    <div class="grid-2">
      <div class="card"><h3 class="card-title">Daily AI Requests (Last 7 Active Days)</h3><div style="display:flex;align-items:flex-end;gap:10px;height:155px;padding-top:14px;">${bars || `<span style="color:var(--muted)">No AI usage recorded yet.</span>`}</div></div>
      <div class="card"><h3 class="card-title">AI Engine Usage Breakdown</h3>
        ${data.engine_breakdown.map(e => `<div class="row" style="justify-content:space-between;padding:8px 0;border-bottom:1px solid rgba(148,163,184,0.12);"><span>${esc(e.engine_used)}</span><b>${e.cnt} calls</b></div>`).join("") || `<small style="color:var(--muted)">No data yet.</small>`}
        <p class="page-sub" style="margin:12px 0 0;">Avg Latency: <b>${data.metrics.avg_latency_ms} ms</b></p>
      </div>
    </div>
    <div class="card"><h3 class="card-title">Full Security Audit Log</h3>
      <div class="table-wrap"><table class="tbl"><thead><tr><th>Timestamp</th><th>Actor</th><th>Action</th><th>Target</th><th>IP</th><th>Severity</th></tr></thead><tbody>
      ${logs.logs.map(l => `<tr><td><small>${esc(l.created_at)}</small></td><td>${esc(l.actor_email)}</td><td>${esc(l.action)}</td><td>${esc(l.target_type)} ${esc(l.target_id)}</td><td><small>${esc(l.ip_address)}</small></td><td>${badgeStatus(l.severity)}</td></tr>`).join("")}
      </tbody></table></div>
    </div>
  `;
}

// ---------------------------------------------------------------------------
// 17–19. LEGAL, SHARED BRIEF & 404
// ---------------------------------------------------------------------------
function viewPrivacy() {
  return `<div class="card"><h1 class="page-title">Privacy Policy</h1><p class="page-sub">Effective December 2026 — BriefReady AI</p><p>We store only data required to deliver your account and private project workspace. Passwords are hashed using Argon2id. Project briefs are private by default and are never exposed to other users or administrators without authorization. External AI providers (Gemini/OpenAI) are called server-side only when explicitly enabled by the server operator.</p></div>`;
}
function viewTerms() {
  return `<div class="card"><h1 class="page-title">Terms &amp; Conditions</h1><p class="page-sub">BriefReady AI — Smart Project Brief Generator</p><p>Generated project briefs are decision-support suggestions and must be reviewed and approved by qualified humans before committing budgets, timelines, or contracts. Users must not upload illegal content or attempt unauthorized access, rate-limit evasion, or prompt injection attacks.</p></div>`;
}
function view404() {
  return `<div class="empty"><h1 class="page-title" style="font-size:48px;">404</h1><p>The requested page does not exist.</p><button class="btn btn-primary" onclick="navigate('landing')">Return Home</button></div>`;
}

async function viewShare(token) {
  state.shareToken = token;
  try {
    const res = await api(`/api/share/${encodeURIComponent(token)}`, { method: "POST", body: { password: "" } });
    if (res.requires_password) {
      return `<div class="auth-wrap"><div class="card auth-card"><h1 class="page-title">🔒 Password Protected Brief</h1><p class="page-sub">${esc(res.label)}</p><form id="shPwForm"><div class="field"><label>Share Link Password</label><input type="password" id="shPwIn" required /></div><button class="btn btn-primary" style="width:100%;" type="submit">Unlock Read-Only Brief</button></form><div id="shErr"></div></div></div>`;
    }
    return renderSharedContent(res);
  } catch (err) {
    return `<div class="empty"><h3>Shared Brief Unavailable</h3><p>${esc(err.message)}</p></div>`;
  }
}

function renderSharedContent(res) {
  const b = res.brief || {};
  return `
    <div class="card card-info"><span class="badge b-info">Read-Only Shared Brief</span> <h1 class="page-title" style="margin-top:8px;">${esc(res.title)}</h1><p class="page-sub">${esc(res.project_uid)} • v${res.version} • ${badgeStatus(res.approval_status)} • Views: ${res.view_count}</p></div>
    <div class="card"><h3 class="card-title">Overview &amp; Confirmed Requirements</h3><p>${esc(b.problem_statement || "")}</p><ul>${(b.confirmed_requirements || []).map(r => `<li><b>${esc(r.id)}:</b> ${esc(r.requirement)}</li>`).join("")}</ul></div>
    <div class="card"><h3 class="card-title">Original Request</h3><div class="verbatim">${esc(b.original_request || "")}</div></div>
  `;
}

function bindShare() {
  const f = document.getElementById("shPwForm");
  if (!f) return;
  f.onsubmit = async (e) => {
    e.preventDefault();
    try {
      const res = await api(`/api/share/${encodeURIComponent(state.shareToken)}`, { method: "POST", body: { password: document.getElementById("shPwIn").value } });
      document.getElementById("viewRoot").innerHTML = renderSharedContent(res);
    } catch (err) {
      document.getElementById("shErr").innerHTML = `<div class="notice n-err">${esc(err.message)}</div>`;
    }
  };
}

// ---------------------------------------------------------------------------
// Router
// ---------------------------------------------------------------------------
async function renderRoute() {
  const { route, param } = parseHash();
  state.route = route;
  const protectedRoutes = ["dashboard", "create", "analysis", "clarify", "workspace", "history", "profile", "settings"];
  const adminRoutes = ["admin", "admin-users", "admin-analytics"];

  if (protectedRoutes.includes(route) && !state.user) { navigate("login"); return; }
  if (adminRoutes.includes(route) && (!state.user || state.user.role !== "admin" || !state.user.mfa_verified)) { navigate("admin-login"); return; }

  renderChrome();
  const root = document.getElementById("viewRoot");
  try {
    if (route === "landing") { root.innerHTML = viewLanding(); bindLanding(); }
    else if (route === "login") { root.innerHTML = viewLogin(); bindLogin(); }
    else if (route === "signup") { root.innerHTML = viewSignup(); bindSignup(); }
    else if (route === "admin-login") { root.innerHTML = viewAdminLogin(); bindAdminLogin(); }
    else if (route === "forgot-password") { root.innerHTML = viewForgot(); bindForgot(); }
    else if (route === "dashboard") { root.innerHTML = await viewDashboard(); await bindDashboard(); }
    else if (route === "create") { root.innerHTML = viewCreate(); bindCreate(); }
    else if (route === "analysis") { root.innerHTML = viewAnalysis(); bindAnalysis(); }
    else if (route === "clarify") { root.innerHTML = viewClarify(); bindClarify(); }
    else if (route === "workspace") { if (param) state.activeProject = await api(`/api/projects/${param}`); root.innerHTML = viewWorkspace(); bindWorkspace(); }
    else if (route === "history") { root.innerHTML = await viewHistory(); bindHistory(); }
    else if (route === "profile") { root.innerHTML = viewProfile(); bindProfile(); }
    else if (route === "settings") { root.innerHTML = await viewSettings(); bindSettings(); }
    else if (route === "admin") { root.innerHTML = await viewAdmin(); bindAdmin(); }
    else if (route === "admin-users") { root.innerHTML = await viewAdminUsers(); }
    else if (route === "admin-analytics") { root.innerHTML = await viewAdminAnalytics(); }
    else if (route === "privacy") { root.innerHTML = viewPrivacy(); }
    else if (route === "terms") { root.innerHTML = viewTerms(); }
    else if (route === "share") { root.innerHTML = await viewShare(param || ""); bindShare(); }
    else { root.innerHTML = view404(); }
  } catch (err) {
    root.innerHTML = `<div class="notice n-err"><b>Error loading view:</b> ${esc(err.message)}</div>`;
  }
}

async function refreshMe() {
  const me = await api("/api/auth/me");
  state.user = me.authenticated ? me.user : null;
  state.csrfToken = me.csrf_token || null;
}

async function bootstrap() {
  document.getElementById("mobileMenuBtn").onclick = () => document.getElementById("sidebar").classList.toggle("open");
  window.addEventListener("hashchange", renderRoute);
  try { state.config = await api("/api/config/public"); } catch {}
  try { await refreshMe(); } catch {}
  if (!window.location.hash) window.location.hash = state.user ? "#dashboard" : "#landing";
  await renderRoute();
}

bootstrap();
