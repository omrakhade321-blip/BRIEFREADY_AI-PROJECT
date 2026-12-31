"""BriefReady Smart Requirement Analysis Engine (analyzer.py).

Pure Python rule-based analysis engine with optional spaCy NLP integration.
Requires NO paid APIs, NO external API keys, and NO LLM calls.
All unknown information is explicitly marked as "To be confirmed".
"""

from __future__ import annotations

import html
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Optional spaCy integration (strictly optional; graceful fallback)
# ---------------------------------------------------------------------------
SPACY_AVAILABLE = False
_SPACY_NLP = None
try:
    import spacy  # type: ignore

    for _model in ("en_core_web_sm", "en_core_web_md"):
        try:
            _SPACY_NLP = spacy.load(_model)
            SPACY_AVAILABLE = True
            break
        except Exception:
            continue
except Exception:
    SPACY_AVAILABLE = False

# ---------------------------------------------------------------------------
# Configurable Dictionaries
# ---------------------------------------------------------------------------

VAGUE_WORDS_DICT: Dict[str, Dict[str, str]] = {
    # Design & UX
    "modern": {
        "category": "Design & UX",
        "reason": "Subjective design descriptor without visual references, colors, or layout style.",
        "clarification": "Share 2–3 reference websites/apps, preferred color palette, and layout style (minimal, bold, corporate, etc.).",
    },
    "attractive": {
        "category": "Design & UX",
        "reason": "Aesthetic preference varies per stakeholder and cannot be objectively tested.",
        "clarification": "Specify brand guidelines, typography, imagery style, and visual examples you like.",
    },
    "nice": {
        "category": "Design & UX",
        "reason": "Generic positive adjective that gives no concrete acceptance criteria.",
        "clarification": "Define what makes the result acceptable (layout, visual hierarchy, interactions, tone).",
    },
    "beautiful": {
        "category": "Design & UX",
        "reason": "Subjective visual expectation with no measurable styling criteria.",
        "clarification": "Provide design mockups, brand colors, or reference inspirations.",
    },
    "sleek": {
        "category": "Design & UX",
        "reason": "Subjective styling term that lacks specific UI/UX standards.",
        "clarification": "Describe desired spacing, theme (dark/light), and visual style references.",
    },
    "stunning": {
        "category": "Design & UX",
        "reason": "Subjective aesthetic expectation without clear design deliverables.",
        "clarification": "Share concrete examples or approve a wireframe/style guide before build.",
    },
    "cool": {
        "category": "Design & UX",
        "reason": "Informal adjective without actionable design or feature meaning.",
        "clarification": "Explain which visual effects, interactions, or features you actually want.",
    },
    "clean": {
        "category": "Design & UX",
        "reason": "Commonly means uncluttered, but exact layout density and styling remain undefined.",
        "clarification": "Confirm preferred layout density, whitespace, navigation structure, and theme.",
    },
    "professional": {
        "category": "Design & UX",
        "reason": "Broad descriptor that differs across industries and target audiences.",
        "clarification": "Specify target industry tone, brand assets (logo/colors), and competitor benchmarks.",
    },
    "engaging": {
        "category": "Design & UX",
        "reason": "Does not define which interactive elements or engagement metrics matter.",
        "clarification": "Specify needed engagement features (animations, gamification, notifications, comments, etc.).",
    },
    "eye-catching": {
        "category": "Design & UX",
        "reason": "Subjective design goal with no concrete visual specification.",
        "clarification": "Define focal elements, call-to-action styling, and color contrast preferences.",
    },
    # Usability
    "easy to use": {
        "category": "Usability",
        "reason": "Does not specify user skill level, accessibility standards, or task-flow targets.",
        "clarification": "Describe the primary user group, key user journeys, and any accessibility needs (e.g., WCAG).",
    },
    "user-friendly": {
        "category": "Usability",
        "reason": "Broad usability phrase without measurable workflow or device expectations.",
        "clarification": "List top user tasks, target technical literacy, and mobile/desktop priority.",
    },
    "user friendly": {
        "category": "Usability",
        "reason": "Broad usability phrase without measurable workflow or device expectations.",
        "clarification": "List top user tasks, target technical literacy, and mobile/desktop priority.",
    },
    "simple": {
        "category": "Scope / Usability",
        "reason": "Ambiguous scope word — could mean minimal UI, fewer features, or simplified workflows.",
        "clarification": "Clarify exact essential features (MVP) vs. features to exclude.",
    },
    "intuitive": {
        "category": "Usability",
        "reason": "Subjective UX goal lacking concrete onboarding or navigation criteria.",
        "clarification": "Outline preferred navigation layout and any onboarding/help tooltips needed.",
    },
    "smooth": {
        "category": "Performance / UX",
        "reason": "Does not specify expected animations, transition speed, or performance targets.",
        "clarification": "Define target load times, animation expectations, and supported devices.",
    },
    "seamless": {
        "category": "Performance / Integration",
        "reason": "Implies frictionless flow or integration without defining technical boundaries.",
        "clarification": "Specify exact handoffs, external APIs, SSO/login flows, and error-handling expectations.",
    },
    "mobile-friendly": {
        "category": "Platform / UX",
        "reason": "Unclear whether responsive web design, PWA, or native mobile apps are expected.",
        "clarification": "Confirm target devices/screen sizes and whether mobile browser support is sufficient.",
    },
    # Timeline & Speed
    "quickly": {
        "category": "Timeline",
        "reason": "No concrete calendar date, milestone, or duration is specified.",
        "clarification": "Provide a target launch date, MVP deadline, or expected duration in weeks.",
    },
    "asap": {
        "category": "Timeline",
        "reason": "Urgency term without a realistic or measurable delivery date.",
        "clarification": "Specify exact required launch date and whether phased MVP delivery is acceptable.",
    },
    "urgent": {
        "category": "Timeline",
        "reason": "Signals high priority but does not define deadline or scope trade-offs.",
        "clarification": "State exact deadline and which core features must ship first.",
    },
    "urgently": {
        "category": "Timeline",
        "reason": "Signals urgency without specifying a delivery date or milestone schedule.",
        "clarification": "Provide the exact target date and essential launch scope.",
    },
    "soon": {
        "category": "Timeline",
        "reason": "Relative time word with no verifiable due date.",
        "clarification": "Replace with a concrete date or duration (e.g., within 6 weeks).",
    },
    "fast": {
        "category": "Performance / Timeline",
        "reason": "Ambiguous — may refer to rapid development delivery OR page/API response speed.",
        "clarification": "Clarify whether this means fast delivery deadline, fast page load target (e.g., <2s), or both.",
    },
    "load fast": {
        "category": "Performance",
        "reason": "No measurable load-time threshold or network condition is defined.",
        "clarification": "Specify target load time (e.g., under 2–3 seconds on 4G mobile) and expected media sizes.",
    },
    "high speed": {
        "category": "Performance",
        "reason": "Unmeasured performance requirement without traffic or latency benchmarks.",
        "clarification": "Define expected concurrent users, response-time targets, and hosting region.",
    },
    # Quality & Capability
    "good": {
        "category": "Quality",
        "reason": "Generic adjective that provides zero testable acceptance criteria.",
        "clarification": "State specific quality benchmarks, features, or measurable outcomes expected.",
    },
    "great": {
        "category": "Quality",
        "reason": "Subjective praise word without actionable specification.",
        "clarification": "Define what success looks like for this project.",
    },
    "best": {
        "category": "Quality",
        "reason": "Relative superlative with no comparison metric or standard.",
        "clarification": "Specify concrete evaluation criteria (speed, usability, cost, SEO, etc.).",
    },
    "better": {
        "category": "Quality",
        "reason": "Comparative term without identifying the baseline or improvement metric.",
        "clarification": "Describe the current system/process and exactly what needs to improve.",
    },
    "advanced": {
        "category": "Scope / Features",
        "reason": "Broad descriptor implying complex features without naming them.",
        "clarification": "List the exact advanced features needed (e.g., analytics, automation, AI, role permissions).",
    },
    "smart": {
        "category": "Scope / Features",
        "reason": "Buzzword that could mean rule-based automation, analytics, or AI/ML.",
        "clarification": "Clarify which automated, intelligent, or recommendation behaviors are actually required.",
    },
    "robust": {
        "category": "Reliability / Architecture",
        "reason": "Does not define uptime, backup, failover, or error-recovery expectations.",
        "clarification": "Specify uptime targets, data backup rules, and expected traffic volume.",
    },
    "scalable": {
        "category": "Architecture",
        "reason": "No current or projected scale metrics (users, records, transactions) are stated.",
        "clarification": "Estimate launch users/data volume and 12-month growth expectations.",
    },
    "flexible": {
        "category": "Scope / Architecture",
        "reason": "Unclear what must be configurable by admins vs. custom-coded.",
        "clarification": "List which fields, workflows, or settings must be editable without code changes.",
    },
    "powerful": {
        "category": "Scope / Features",
        "reason": "Does not explain which specific capabilities make the product powerful.",
        "clarification": "Break down the exact high-impact workflows and reports required.",
    },
    "high quality": {
        "category": "Quality",
        "reason": "Subjective quality term lacking QA criteria or testing standards.",
        "clarification": "Define testing scope (unit, browser, security, UAT) and acceptance checklist.",
    },
    "top quality": {
        "category": "Quality",
        "reason": "Subjective quality term lacking measurable acceptance criteria.",
        "clarification": "Define concrete review checkpoints and QA standards.",
    },
    "securely": {
        "category": "Security",
        "reason": "Mentions security generally without defining auth, encryption, or compliance needs.",
        "clarification": "Specify authentication rules, role-based access, encryption, backups, and compliance standards.",
    },
    "secure": {
        "category": "Security",
        "reason": "Security standard is unspecified (SSL, RBAC, 2FA, encryption, audit logs, compliance).",
        "clarification": "Define exact security controls, sensitive data types, and compliance needs.",
    },
    # Budget
    "reasonable budget": {
        "category": "Budget",
        "reason": "Provides no numeric budget range or currency.",
        "clarification": "Specify an approximate budget range and currency (e.g., INR 80,000–1,20,000).",
    },
    "affordable": {
        "category": "Budget",
        "reason": "Relative pricing descriptor without a concrete cost ceiling.",
        "clarification": "State your target total budget and ongoing monthly hosting/maintenance limit.",
    },
    "cheap": {
        "category": "Budget",
        "reason": "Undefined cost constraint that may conflict with requested scope.",
        "clarification": "Provide a concrete budget cap and identify lower-priority features that can wait.",
    },
    "low cost": {
        "category": "Budget",
        "reason": "No numeric budget range or trade-off priority is specified.",
        "clarification": "Confirm exact budget limit and whether open-source/free-tier hosting is preferred.",
    },
    "reasonable": {
        "category": "Budget / Scope",
        "reason": "Vague qualifier that cannot be estimated objectively.",
        "clarification": "Provide a measurable range (cost, time, or quantity).",
    },
    # Scope & Open-endedness
    "similar to": {
        "category": "Scope / Reference",
        "reason": "Referencing another product leaves exact feature parity and scope undefined.",
        "clarification": "List which specific features from the reference platform are required vs. excluded.",
    },
    "somehow": {
        "category": "Scope / Integration",
        "reason": "Delivery mechanism or workflow is completely undecided.",
        "clarification": "Specify the exact channel or workflow (e.g., email, SMS, WhatsApp, parent portal).",
    },
    "something": {
        "category": "Scope",
        "reason": "Placeholder wording indicating an unformed requirement.",
        "clarification": "Replace with the concrete feature, page, or outcome expected.",
    },
    "etc": {
        "category": "Scope",
        "reason": "Open-ended phrasing hides potentially major unquoted requirements.",
        "clarification": "Replace 'etc.' with an explicit complete list of required items/features.",
    },
    "and more": {
        "category": "Scope",
        "reason": "Leaves additional expected features completely unspecified.",
        "clarification": "Enumerate every remaining feature required for this release.",
    },
    "all features": {
        "category": "Scope",
        "reason": "Undefined blanket scope that frequently causes budget and timeline disputes.",
        "clarification": "List must-have features for Phase 1 and nice-to-have features for later phases.",
    },
    "everything": {
        "category": "Scope",
        "reason": "Unbounded scope wording with no clear boundary.",
        "clarification": "Define the exact in-scope modules and out-of-scope exclusions.",
    },
    "maybe": {
        "category": "Decision Pending",
        "reason": "Signals uncertainty — cannot be committed as confirmed scope.",
        "clarification": "Confirm whether this item is required for launch or deferred to Phase 2.",
    },
    "probably": {
        "category": "Decision Pending",
        "reason": "Uncertain phrasing that needs explicit client confirmation.",
        "clarification": "Decide Yes/No on including this in the current scope.",
    },
    "possibly": {
        "category": "Decision Pending",
        "reason": "Tentative wording — treat as optional until formally confirmed.",
        "clarification": "Confirm inclusion priority and budget impact.",
    },
    "various": {
        "category": "Scope",
        "reason": "Does not quantify or name the exact items expected.",
        "clarification": "List each specific item, category, or integration required.",
    },
    "several": {
        "category": "Scope",
        "reason": "Unquantified count makes effort estimation unreliable.",
        "clarification": "Give an exact or estimated count (e.g., 5 pages, 3 user roles).",
    },
    "many": {
        "category": "Scope / Scale",
        "reason": "Unquantified volume creates uncertainty for UX, performance, and storage.",
        "clarification": "Provide concrete estimates (number of users, products, or records).",
    },
    "nicely": {
        "category": "Design & UX",
        "reason": "Subjective qualifier without concrete layout or responsive acceptance criteria.",
        "clarification": "Specify target mobile viewports, key screens, and visual test criteria.",
    },
    "basic": {
        "category": "Scope",
        "reason": "Different teams interpret 'basic' differently.",
        "clarification": "List the exact minimal fields, screens, and actions expected.",
    },
    "standard": {
        "category": "Scope / Quality",
        "reason": "Does not specify which industry or product standard is assumed.",
        "clarification": "Define the exact standard, template, or workflow expected.",
    },
    "dynamic": {
        "category": "Scope / Technical",
        "reason": "Unclear whether dynamic means CMS-editable content, real-time updates, or animations.",
        "clarification": "Clarify which data should update dynamically and how admins manage it.",
    },
    "interactive": {
        "category": "Design & UX",
        "reason": "Does not define which interactive widgets, filters, or feedback behaviors are needed.",
        "clarification": "List the exact interactive elements expected.",
    },
}

# Project-related keyword taxonomy
PROJECT_KEYWORDS_DICT: Dict[str, List[str]] = {
    "Platform": [
        "website", "web app", "web application", "web portal", "portal", "platform",
        "mobile app", "android", "ios", "desktop app", "desktop software", "pwa",
        "saas", "api", "backend", "rest api", "graphql", "cli", "command line",
        "chrome extension", "browser extension", "microservice", "script", "bot",
        "chatbot", "whatsapp bot", "telegram bot", "plugin",
    ],
    "Domain": [
        "e-commerce", "ecommerce", "online store", "shop", "marketplace", "business",
        "college", "school", "university", "institute", "education", "edtech", "learning",
        "lms", "hospital", "clinic", "healthcare", "pharmacy", "restaurant", "food",
        "hotel", "booking", "travel", "fitness", "gym", "real estate", "inventory",
        "warehouse", "finance", "accounting", "banking", "hr", "payroll", "crm", "erp",
        "blog", "portfolio", "news", "event", "ticketing", "ngo", "freelance", "agency",
        "library", "transport", "logistics", "grocery", "salon",
    ],
    "Core Features": [
        "products", "catalog", "catalogue", "search", "filter", "sort", "cart",
        "shopping cart", "checkout", "orders", "track orders", "order tracking",
        "purchase", "buy", "sell", "wishlist", "coupons", "discounts", "reviews",
        "ratings", "stock", "prices", "attendance", "marks", "grades", "exam",
        "results", "timetable", "notices", "announcements", "fees", "video", "lectures",
        "pdf", "notes", "quizzes", "quiz", "assignments", "certificates", "certificate",
        "courses", "enroll", "enrollment", "progress", "dashboard", "reports",
        "analytics", "charts", "export", "import", "upload", "download", "calendar",
        "schedule", "appointments", "booking", "notifications", "alerts", "reminders",
        "messaging", "chat", "email notifications", "sms", "whatsapp", "invoices",
        "billing", "receipts", "forms", "survey", "feedback", "kanban", "tasks",
        "projects", "comments", "profile", "settings", "history", "logs", "audit",
        "qr code", "barcode", "maps", "gps", "location", "tracking", "dark mode",
        "multilingual", "language", "seo", "blog", "contact form", "cms", "gallery",
        "resume", "subscription", "membership", "referral", "support ticket",
    ],
    "User Roles & Auth": [
        "admin", "administrator", "admin panel", "super admin", "customer", "customers",
        "user", "users", "student", "students", "teacher", "teachers", "faculty",
        "instructor", "instructors", "parent", "parents", "principal", "staff",
        "employee", "employees", "manager", "doctor", "patient", "vendor", "seller",
        "buyer", "guest", "member", "login", "sign in", "log in", "signup", "sign up",
        "register", "registration", "authentication", "oauth", "google login", "otp",
        "2fa", "mfa", "password", "role", "roles", "permissions", "rbac", "access control",
    ],
    "Payments": [
        "payment", "payments", "pay", "paid", "payment gateway", "razorpay", "stripe",
        "paypal", "upi", "credit card", "debit card", "wallet", "checkout", "purchase",
        "fee", "fees", "invoice", "billing", "refund", "subscription", "pricing",
    ],
    "Data & Storage": [
        "database", "sqlite", "mysql", "postgresql", "postgres", "mongodb", "firebase",
        "supabase", "redis", "cloud storage", "s3", "backup", "records", "storage",
        "data", "csv", "excel", "spreadsheet", "registers", "archive",
    ],
    "Technical Stack": [
        "python", "django", "flask", "fastapi", "streamlit", "react", "next.js",
        "nextjs", "vue", "angular", "html", "css", "javascript", "typescript",
        "node", "node.js", "express", "java", "spring", "php", "laravel", "wordpress",
        "shopify", "flutter", "react native", "kotlin", "swift", "docker", "aws",
        "azure", "gcp", "vercel", "netlify", "heroku", "render", "git", "github",
    ],
    "Design & UX": [
        "design", "ui", "ux", "layout", "theme", "color", "colour", "branding", "logo",
        "wireframe", "mockup", "figma", "responsive", "mobile", "tablet", "desktop",
        "accessibility", "wcag", "animation", "typography", "font", "template",
        "dark theme", "light theme",
    ],
    "Integrations": [
        "integration", "integrate", "third-party", "third party", "webhook", "smtp",
        "email service", "sendgrid", "twilio", "whatsapp api", "google maps",
        "google analytics", "stripe", "razorpay", "paypal", "crm", "erp", "zoom",
        "calendar api", "social media", "instagram", "facebook", "slack", "jira",
    ],
    "Security & Compliance": [
        "security", "secure", "securely", "encryption", "ssl", "https", "gdpr",
        "privacy", "compliance", "hipaa", "pci", "backup", "firewall", "captcha",
        "rate limit", "jwt", "session", "data protection", "audit trail",
    ],
}

# Regex patterns for structured entity extraction
CURRENCY_PATTERNS = [
    r"(?:rs\.?|inr|₹)\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:k|lakh|lakhs|cr|crore|crores|thousand))?",
    r"(?:\$|usd|€|eur|£|gbp)\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:k|m|million|thousand))?",
    r"\b\d[\d,]*(?:\.\d+)?\s*(?:k|lakh|lakhs|crore|crores)?\s*(?:inr|usd|eur|gbp|rupees|dollars|euros|pounds|rs\.?)\b",
    r"(?:budget(?:\s+of|\s+is|\s*:)?\s*(?:around|about|approx\.?|approximately|up\s+to|under|max)?\s*(?:rs\.?|inr|₹|\$|usd|€|£)?\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:k|lakh|lakhs|cr|crore|thousand))?)",
]

DATE_PATTERNS = [
    r"\b\d{4}-\d{2}-\d{2}\b",
    r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
    r"\b(?:\d{1,2}(?:st|nd|rd|th)?\s+)?(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s*\d{4})?\b",
    r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:\s+\d{4})?\b",
    r"\b(?:by|before)\s+(?:next\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|week|month|quarter|semester|year|end\s+of\s+(?:the\s+)?(?:week|month|year|quarter))\b",
]

DURATION_PATTERNS = [
    r"\b(?:in|within|about|around|approx\.?|over|next)?\s*\d+(?:\s*[-–to]+\s*\d+)?\s*(?:hour|hours|hr|hrs|day|days|week|weeks|wk|wks|month|months|year|years)\b",
]

EMAIL_PATTERN = r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b"
URL_PATTERN = r"\bhttps?://[^\s<>\"']+|www\.[^\s<>\"']+\b"
QUANTITY_PATTERN = r"\b\d[\d,]*(?:\+)?\s+(?:users?|customers?|students?|teachers?|instructors?|pages?|screens?|products?|items?|courses?|roles?|admins?|branches?|doctors?|patients?|employees?|orders?|modules?|features?|languages?|members?|listings?|tables?|rooms?|vehicles?|stores?|vendors?|gb|mb|tb|ms|sec|seconds?)\b"

# Action / requirement cue verbs
REQUIREMENT_CUE_RE = re.compile(
    r"\b(should|must|need|needs|needed|want|wants|wanted|require|requires|required|"
    r"allow|allows|enable|enables|include|includes|including|build|create|develop|"
    r"design|implement|support|supports|provide|provides|handle|handles|track|tracks|"
    r"upload|download|manage|display|show|send|receive|integrate|generate|export|"
    r"import|search|filter|book|purchase|buy|sell|register|login|log\s+in|sign\s+up|"
    r"update|edit|delete|add|enroll|earn|rate|review|mark|check|replace|launch|accept)\b",
    re.IGNORECASE,
)

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "then", "else", "for", "to", "of",
    "in", "on", "at", "by", "with", "from", "as", "is", "are", "was", "were", "be",
    "been", "being", "it", "its", "this", "that", "these", "those", "we", "i", "my",
    "our", "your", "their", "they", "them", "should", "must", "need", "needs", "want",
    "wants", "can", "could", "will", "would", "also", "very", "just", "able", "make",
}


# ---------------------------------------------------------------------------
# 1. Text Preprocessing
# ---------------------------------------------------------------------------

def preprocess_text(text: str) -> str:
    """Normalize whitespace and smart punctuation for analysis without mutating original input."""
    if not isinstance(text, str):
        return ""
    cleaned = text.replace("\u2018", "'").replace("\u2019", "'")
    cleaned = cleaned.replace("\u201c", '"').replace("\u201d", '"')
    cleaned = cleaned.replace("\u2013", "-").replace("\u2014", "-")
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse excessive spaces/tabs on each line while preserving newlines
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in cleaned.split("\n")]
    return "\n".join(line for line in lines if line)


# ---------------------------------------------------------------------------
# 2. Sentence Splitting
# ---------------------------------------------------------------------------

def split_sentences(text: str) -> List[str]:
    """Split preprocessed text into clean sentences while protecting abbreviations, decimals, and URLs."""
    normalized = preprocess_text(text)
    if not normalized:
        return []

    protected = normalized
    # Protect common abbreviations using word boundaries so e.g. "vendors." or "fast." never match "Rs."/"St."
    abbrevs = ["e.g.", "i.e.", "etc.", "vs.", "Mr.", "Mrs.", "Ms.", "Dr.", "Prof.", "Rs.", "No.", "approx.", "St."]
    placeholders: Dict[str, str] = {}
    for idx, abbr in enumerate(abbrevs):
        token = f"__ABBR{idx}__"
        abbr_pattern = r"\b" + re.escape(abbr)
        if re.search(abbr_pattern, protected, flags=re.IGNORECASE):
            protected = re.sub(abbr_pattern, token, protected, flags=re.IGNORECASE)
            placeholders[token] = abbr

    # Protect decimals and numbers like 1.5 or 2.0
    protected = re.sub(r"(\d)\.(\d)", r"\1__DOT__\2", protected)
    # Protect URLs and emails
    url_tokens: Dict[str, str] = {}

    def _mask_url(match: re.Match) -> str:
        tok = f"__URL{len(url_tokens)}__"
        url_tokens[tok] = match.group(0)
        return tok

    protected = re.sub(URL_PATTERN, _mask_url, protected, flags=re.IGNORECASE)
    protected = re.sub(EMAIL_PATTERN, _mask_url, protected)

    # Split on sentence-ending punctuation or bullet/newline boundaries
    raw_parts = re.split(r"(?<=[.!?])\s+|\n+|(?:^|\s)[-•*]\s+", protected)

    sentences: List[str] = []
    for part in raw_parts:
        s = part.strip(" \t•*-")
        if not s:
            continue
        for tok, orig in url_tokens.items():
            s = s.replace(tok, orig)
        s = s.replace("__DOT__", ".")
        for tok, orig in placeholders.items():
            s = s.replace(tok, orig)
        # Skip pure punctuation fragments
        if re.search(r"[A-Za-z0-9]", s):
            sentences.append(s)

    return sentences


# ---------------------------------------------------------------------------
# Regex Fact Extraction
# ---------------------------------------------------------------------------

def extract_regex_findings(text: str) -> Dict[str, List[str]]:
    """Extract budgets, dates, durations, emails, URLs, and quantified metrics via regex."""
    normalized = preprocess_text(text)

    budgets: List[str] = []
    for pat in CURRENCY_PATTERNS:
        for m in re.finditer(pat, normalized, flags=re.IGNORECASE):
            val = m.group(0).strip(" ,.;:")
            if val and not any(val.lower() in existing.lower() or existing.lower() in val.lower() for existing in budgets):
                budgets.append(val)

    dates: List[str] = []
    for pat in DATE_PATTERNS:
        for m in re.finditer(pat, normalized, flags=re.IGNORECASE):
            val = m.group(0).strip(" ,.;:")
            if val and val.lower() not in {d.lower() for d in dates}:
                dates.append(val)

    durations: List[str] = []
    for pat in DURATION_PATTERNS:
        for m in re.finditer(pat, normalized, flags=re.IGNORECASE):
            val = m.group(0).strip(" ,.;:")
            # Avoid false matches like "in 2 pages" (already filtered by unit list)
            if val and val.lower() not in {d.lower() for d in durations}:
                durations.append(val)

    emails = sorted(set(re.findall(EMAIL_PATTERN, normalized)))
    urls = sorted(set(re.findall(URL_PATTERN, normalized, flags=re.IGNORECASE)))

    quantities: List[str] = []
    for m in re.finditer(QUANTITY_PATTERN, normalized, flags=re.IGNORECASE):
        val = m.group(0).strip(" ,.;:")
        # Avoid duplicating duration strings as quantities
        if val.lower() not in {q.lower() for q in quantities}:
            quantities.append(val)

    return {
        "budgets": budgets,
        "dates": dates,
        "durations": durations,
        "emails": emails,
        "urls": urls,
        "quantities": quantities,
    }


# ---------------------------------------------------------------------------
# 3. Keyword Identification
# ---------------------------------------------------------------------------

def identify_keywords(text: str) -> Dict[str, List[str]]:
    """Identify project-related keywords grouped by configurable categories."""
    lowered = preprocess_text(text).lower()
    matched: Dict[str, List[str]] = {}

    for category, terms in PROJECT_KEYWORDS_DICT.items():
        found: List[str] = []
        for term in terms:
            pattern = r"\b" + re.escape(term) + r"\b"
            if re.search(pattern, lowered):
                found.append(term)
        if found:
            matched[category] = found

    return matched


# ---------------------------------------------------------------------------
# 9. Duplicate Detection Utility
# ---------------------------------------------------------------------------

def _token_set(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if len(w) > 2 and w not in STOPWORDS}


def deduplicate_items(
    items: List[Dict[str, Any]],
    key_field: str,
    similarity_threshold: float = 0.80,
) -> Tuple[List[Dict[str, Any]], int]:
    """Remove exact and near-duplicate dict items using normalized text and Jaccard similarity."""
    unique: List[Dict[str, Any]] = []
    seen_exact: set[str] = set()
    seen_tokens: List[set[str]] = []
    removed_count = 0

    for item in items:
        raw = str(item.get(key_field, "")).strip()
        norm = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", raw.lower())).strip()
        if not norm:
            removed_count += 1
            continue

        if norm in seen_exact:
            removed_count += 1
            continue

        tokens = _token_set(raw)
        is_dup = False
        if len(tokens) >= 2:
            for prev_tokens in seen_tokens:
                union = tokens | prev_tokens
                if not union:
                    continue
                jaccard = len(tokens & prev_tokens) / len(union)
                if jaccard >= similarity_threshold:
                    is_dup = True
                    break

        if is_dup:
            removed_count += 1
            continue

        seen_exact.add(norm)
        seen_tokens.append(tokens)
        unique.append(item)

    return unique, removed_count


# ---------------------------------------------------------------------------
# Helpers for Requirement Classification
# ---------------------------------------------------------------------------

def _classify_sentence_category(sentence: str, matched_kws: List[str]) -> str:
    lower = sentence.lower()
    if any(w in lower for w in ("payment", "pay ", "paid", "purchase", "checkout", "cart", "fee", "fees", "razorpay", "stripe", "paypal", "upi", "invoice", "billing")):
        return "Payment & Commerce"
    if any(w in lower for w in ("login", "log in", "sign in", "sign up", "register", "authentication", "otp", "2fa", "mfa", "password", "role", "permissions", "rbac")):
        return "User Roles & Auth"
    if any(w in lower for w in ("budget", "rs.", "inr", "₹", "$", "usd", "€", "£", "cost", "deadline", "launch", "weeks", "months", "days", "semester")):
        return "Timeline & Budget"
    if any(w in lower for w in ("secure", "security", "encryption", "ssl", "https", "gdpr", "privacy", "backup", "compliance")):
        return "Security & Privacy"
    if any(w in lower for w in ("integrate", "integration", "api", "webhook", "smtp", "whatsapp", "sms", "google maps", "third-party", "third party")):
        return "Integration"
    if any(w in lower for w in ("mobile", "responsive", "android", "ios", "desktop", "website", "web app", "portal", "platform")):
        if any(w in lower for w in ("design", "theme", "color", "colour", "ui", "ux", "layout", "attractive", "modern", "clean", "dark mode")):
            return "Design & UX"
        return "Platform & Delivery"
    if any(w in lower for w in ("database", "sqlite", "mysql", "postgresql", "mongodb", "firebase", "supabase", "records", "storage")):
        return "Data & Storage"
    if any(w in lower for w in ("report", "reports", "analytics", "dashboard", "charts", "export", "csv", "excel")):
        return "Reporting & Analytics"
    if any(w in lower for w in ("@", "http://", "https://", "www.")):
        return "Contact & Reference"
    if matched_kws:
        return "Core Feature"
    return "General Statement"


def _is_purely_vague_sentence(sentence: str) -> bool:
    """Return True if a sentence expresses only subjective aesthetic/speed wishes with no concrete feature."""
    lower = sentence.lower()
    # Concrete functional keywords override vagueness
    concrete_signals = [
        "product", "cart", "order", "purchase", "buy", "sell", "search", "filter", "pay",
        "login", "log in", "register", "sign up", "attendance", "mark", "grade", "exam",
        "result", "timetable", "notice", "announcement", "fee", "video", "lecture", "pdf",
        "note", "quiz", "certificate", "course", "enroll", "review", "rating", "price",
        "stock", "inventory", "dashboard", "report", "analytics", "upload", "download",
        "book", "appointment", "chat", "message", "notification", "alert", "email", "sms",
        "invoice", "billing", "api", "database", "export", "import", "profile", "backup",
        "admin", "student", "teacher", "parent", "principal", "instructor", "customer",
        "hospital", "patient", "doctor", "employee", "salary", "task", "project", "budget",
        "rs.", "inr", "₹", "$", "usd", "weeks", "months", "days", "@", "http", "www.",
        "mobile phone", "android", "ios", "website", "app", "portal", "system", "platform",
        "replace manual", "track", "calendar", "schedule", "map", "gps", "dark mode",
        "multilingual", "wordpress", "react", "django", "flask", "streamlit", "python",
        "sqlite", "mysql", "postgres", "mongodb", "firebase", "razorpay", "stripe", "paypal",
    ]
    vague_aesthetic = [
        "make it attractive", "make it modern", "make it nice", "make it clean",
        "make it simple", "make it easy", "make it good", "make it cool", "should be nice",
        "should be good", "should look good", "should look modern", "easy to use",
    ]
    if any(p in lower for p in vague_aesthetic) and not any(
        sig in lower for sig in concrete_signals if sig not in ("website", "app", "system", "platform")
    ):
        return True
    return False


def _is_tentative_sentence(sentence: str) -> bool:
    """Return True if sentence clearly expresses uncertainty (maybe/probably/possibly/might)."""
    return bool(re.search(r"\b(maybe|perhaps|probably|possibly|might|not sure|unsure|somehow)\b", sentence, re.IGNORECASE))


def _distill_requirement_label(sentence: str) -> str:
    """Create a concise, faithful requirement label strictly grounded in the original sentence."""
    cleaned = sentence.strip().rstrip(".")
    # Trim very long trailing fluff while preserving meaning
    if len(cleaned) > 135:
        words = cleaned.split()
        short = ""
        for w in words:
            if len(short) + len(w) + 1 > 130:
                break
            short = f"{short} {w}".strip()
        return f"{short}..."
    return cleaned


# ---------------------------------------------------------------------------
# 4. Confirmed Requirement Extraction
# ---------------------------------------------------------------------------

def extract_confirmed_requirements(
    sentences: Sequence[str],
    regex_findings: Optional[Dict[str, List[str]]] = None,
) -> Tuple[List[Dict[str, Any]], int]:
    """Extract ONLY requirements explicitly supported by evidence sentences from the request."""
    all_kw_terms = [t for terms in PROJECT_KEYWORDS_DICT.values() for t in terms]
    raw_reqs: List[Dict[str, Any]] = []

    for sent in sentences:
        s_clean = sent.strip()
        if len(s_clean) < 6 or not re.search(r"[A-Za-z]", s_clean):
            continue

        # Do NOT promote purely subjective or hesitant ("maybe", "somehow") sentences as confirmed
        if _is_purely_vague_sentence(s_clean):
            continue
        if _is_tentative_sentence(s_clean):
            continue

        lower = s_clean.lower()
        matched_kws = [t for t in all_kw_terms if re.search(r"\b" + re.escape(t) + r"\b", lower)]
        has_cue = bool(REQUIREMENT_CUE_RE.search(s_clean))
        has_budget = any(b.lower() in lower for b in (regex_findings or {}).get("budgets", []))
        has_date_or_dur = any(
            d.lower() in lower
            for d in ((regex_findings or {}).get("dates", []) + (regex_findings or {}).get("durations", []))
        )
        has_contact = any(
            c.lower() in lower
            for c in ((regex_findings or {}).get("emails", []) + (regex_findings or {}).get("urls", []))
        )

        # Require concrete evidence: cue verb + keyword, OR multiple project keywords, OR explicit budget/date/contact
        if (has_cue and matched_kws) or len(matched_kws) >= 2 or has_budget or has_date_or_dur or has_contact or (
            has_cue and len(s_clean.split()) >= 4
        ):
            category = _classify_sentence_category(s_clean, matched_kws)
            # If the sentence contains vague words alongside a concrete requirement, note it transparently
            vague_inside = [
                term for term in VAGUE_WORDS_DICT
                if re.search(r"\b" + re.escape(term) + r"\b", lower)
            ]
            # Prefer longest vague terms without sub-duplicates
            note = (
                f"Core scope is explicit; clarify subjective term(s): {', '.join(sorted(set(vague_inside))[:4])}."
                if vague_inside
                else "Explicitly stated in client request."
            )
            raw_reqs.append(
                {
                    "requirement": _distill_requirement_label(s_clean),
                    "original_sentence": s_clean,
                    "category": category,
                    "status": "Confirmed",
                    "keywords_matched": matched_kws[:8],
                    "note": note,
                }
            )

    unique_reqs, dup_removed = deduplicate_items(raw_reqs, key_field="original_sentence", similarity_threshold=0.78)
    for idx, req in enumerate(unique_reqs, start=1):
        req["id"] = f"REQ-{idx:03d}"

    return unique_reqs, dup_removed


# ---------------------------------------------------------------------------
# 5. Vague Statement Detection
# ---------------------------------------------------------------------------

def detect_vague_statements(sentences: Sequence[str]) -> Tuple[List[Dict[str, Any]], List[str], int]:
    """Detect vague/subjective terms per sentence and return detailed entries plus matched terms."""
    # Sort longest phrases first so "easy to use" matches before "easy", "reasonable budget" before "reasonable"
    ordered_terms = sorted(VAGUE_WORDS_DICT.keys(), key=len, reverse=True)
    raw_findings: List[Dict[str, Any]] = []
    matched_terms_global: List[str] = []

    for sent in sentences:
        lower = sent.lower()
        used_spans: List[Tuple[int, int]] = []

        for term in ordered_terms:
            pattern = r"\b" + re.escape(term) + r"\b"
            for m in re.finditer(pattern, lower):
                span = m.span()
                # Skip overlapping shorter matches
                if any(span[0] < end and span[1] > start for start, end in used_spans):
                    continue
                used_spans.append(span)
                meta = VAGUE_WORDS_DICT[term]
                raw_term = sent[span[0] : span[1]]
                raw_findings.append(
                    {
                        "term": raw_term,
                        "term_key": term,
                        "original_wording": sent.strip(),
                        "category": meta["category"],
                        "reason": meta["reason"],
                        "clarification_needed": meta["clarification"],
                        "dedup_key": f"{term}::{sent.strip().lower()}",
                    }
                )
                if term not in matched_terms_global:
                    matched_terms_global.append(term)

    # Deduplicate same term repeated in identical/near-identical sentences
    unique_vague: List[Dict[str, Any]] = []
    seen_term_per_sent: set[str] = set()
    dup_count = 0
    for item in raw_findings:
        key = item["dedup_key"]
        if key in seen_term_per_sent:
            dup_count += 1
            continue
        seen_term_per_sent.add(key)
        item.pop("dedup_key", None)
        unique_vague.append(item)

    # Also detect tentative sentences containing phrases like "maybe" / "somehow" / "similar to"
    for idx, item in enumerate(unique_vague, start=1):
        item["id"] = f"VAG-{idx:03d}"

    return unique_vague, matched_terms_global, dup_count


def highlight_vague_text_html(original_text: str, vague_terms: Sequence[str]) -> str:
    """Safely HTML-escape the original text and highlight detected vague terms inline."""
    if not original_text:
        return ""
    escaped = html.escape(original_text)
    if not vague_terms:
        return escaped.replace("\n", "<br/>")

    # Sort longest first so multi-word phrases wrap cleanly without nested marks
    unique_terms = sorted({t.strip() for t in vague_terms if t and t.strip()}, key=len, reverse=True)
    escaped_terms = [re.escape(html.escape(t)) for t in unique_terms]
    combined = r"\b(" + "|".join(escaped_terms) + r")\b"
    highlighted = re.sub(
        combined,
        lambda m: f'<mark class="vague-chip" title="Unclear / vague wording — needs clarification">{m.group(1)}</mark>',
        escaped,
        flags=re.IGNORECASE,
    )
    return highlighted.replace("\n", "<br/>")


# ---------------------------------------------------------------------------
# 6. Missing Information Detection (Context-Aware)
# ---------------------------------------------------------------------------

def _is_non_ui_project(text_lower: str, keywords: Dict[str, List[str]]) -> bool:
    platforms = set(keywords.get("Platform", []))
    non_ui = {"api", "rest api", "graphql", "cli", "command line", "script", "microservice", "backend"}
    ui_terms = {"website", "web app", "web application", "web portal", "portal", "mobile app", "android", "ios", "dashboard", "design", "ui", "ux"}
    return bool(platforms & non_ui) and not bool(re.search("|".join(ui_terms), text_lower))


def detect_missing_information(
    text: str,
    keywords: Dict[str, List[str]],
    regex_findings: Dict[str, List[str]],
    confirmed_reqs: Sequence[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Identify contextually relevant missing project details marked 'To be confirmed'."""
    lower = preprocess_text(text).lower()
    missing: List[Dict[str, Any]] = []
    non_ui = _is_non_ui_project(lower, keywords)

    # 1. Budget (almost always relevant)
    if not regex_findings.get("budgets"):
        missing.append(
            {
                "category": "Budget",
                "status": "To be confirmed",
                "importance": "High",
                "reason": "No numeric budget, range, or currency is mentioned in the request.",
                "summary_label": "Budget: To be confirmed",
            }
        )

    # 2. Deadline / Timeline (almost always relevant)
    if not regex_findings.get("dates") and not regex_findings.get("durations"):
        missing.append(
            {
                "category": "Deadline / Timeline",
                "status": "To be confirmed",
                "importance": "High",
                "reason": "No specific launch date, milestone, or duration (weeks/months) is stated. Phrases like 'quickly' or 'soon' are not measurable deadlines.",
                "summary_label": "Deadline: To be confirmed",
            }
        )

    # 3. Target Audience
    audience_signals = (
        "customer", "customers", "student", "students", "teacher", "teachers",
        "parent", "parents", "principal", "patient", "doctor", "employee", "employees",
        "buyer", "seller", "vendor", "business owner", "small business", "enterprise",
        "consumer", "teen", "children", "b2b", "b2c", "public", "audience", "users in",
        "freelancer", "college", "school", "institute",
    )
    if not any(re.search(r"\b" + re.escape(sig) + r"\b", lower) for sig in audience_signals):
        missing.append(
            {
                "category": "Target Audience",
                "status": "To be confirmed",
                "importance": "High",
                "reason": "The request does not clearly specify who the primary end users or target audience are.",
                "summary_label": "Target Audience: To be confirmed",
            }
        )

    # 4. Platform (relevant when not clearly stated)
    if not keywords.get("Platform"):
        missing.append(
            {
                "category": "Platform",
                "status": "To be confirmed",
                "importance": "High",
                "reason": "Target platform (Web, Mobile Android/iOS, Desktop, API, etc.) is not clearly defined.",
                "summary_label": "Platform: To be confirmed",
            }
        )

    # 5. Functional Features (when request is too brief or lacks detailed features)
    feature_kws = keywords.get("Core Features", [])
    if len(feature_kws) < 2 and len(confirmed_reqs) < 2:
        missing.append(
            {
                "category": "Functional Features",
                "status": "To be confirmed",
                "importance": "High",
                "reason": "Specific functional features, workflows, and acceptance criteria are not broken down in enough detail.",
                "summary_label": "Functional Features: To be confirmed",
            }
        )

    # 6. Required Pages / Screens (only relevant for UI projects)
    page_signals = ("home page", "landing page", "about", "contact", "checkout", "dashboard", "pages", "screens", "catalog", "profile", "settings", "faq", "pricing page", "timetable", "results page")
    if not non_ui and not any(sig in lower for sig in page_signals):
        missing.append(
            {
                "category": "Required Pages / Screens",
                "status": "To be confirmed",
                "importance": "Medium",
                "reason": "Specific pages, screens, or navigation layout have not been listed.",
                "summary_label": "Required Pages: To be confirmed",
            }
        )

    # 7. Design Preferences (only relevant for UI projects)
    design_signals = ("color", "colour", "palette", "dark mode", "light mode", "brand", "logo", "figma", "mockup", "wireframe", "font", "typography", "minimal", "style guide")
    if not non_ui and not any(sig in lower for sig in design_signals):
        missing.append(
            {
                "category": "Design Preferences",
                "status": "To be confirmed",
                "importance": "Medium",
                "reason": "No brand guidelines, color palette, theme preference, or concrete visual references were provided.",
                "summary_label": "Design Preferences: To be confirmed",
            }
        )

    # 8. User Roles (relevant for multi-user / app / portal / SaaS / management / e-commerce projects)
    has_roles_context = bool(
        keywords.get("Payments")
        or any(w in lower for w in ("admin", "system", "portal", "platform", "management", "dashboard", "account", "login", "register", "store", "shop", "lms", "erp", "crm"))
    )
    explicit_roles = [r for r in keywords.get("User Roles & Auth", []) if r in {
        "admin", "administrator", "super admin", "customer", "customers", "student", "students",
        "teacher", "teachers", "instructor", "instructors", "parent", "parents", "principal",
        "staff", "employee", "employees", "manager", "doctor", "patient", "vendor", "seller", "buyer", "guest", "member",
    }]
    if has_roles_context and len(explicit_roles) < 2:
        missing.append(
            {
                "category": "User Roles",
                "status": "To be confirmed",
                "importance": "High",
                "reason": "Access roles and permissions (e.g., Admin, Staff, Customer/User, Guest) are not completely defined.",
                "summary_label": "User Roles: To be confirmed",
            }
        )

    # 9. Technical Requirements (stack, hosting, database)
    if not keywords.get("Technical Stack") and not keywords.get("Data & Storage"):
        missing.append(
            {
                "category": "Technical Requirements",
                "status": "To be confirmed",
                "importance": "Medium",
                "reason": "No preferred tech stack, database, hosting platform, or maintenance constraints are stated.",
                "summary_label": "Technical Requirements: To be confirmed",
            }
        )

    # 10. Security Requirements (contextually relevant when accounts, payments, personal data, or institutional data exist)
    security_context = bool(
        keywords.get("Payments")
        or keywords.get("User Roles & Auth")
        or any(w in lower for w in ("data", "records", "hospital", "patient", "student", "college", "bank", "finance", "fee", "fees", "order", "personal", "login", "register", "secure"))
    )
    concrete_security = any(w in lower for w in ("ssl", "https", "encryption", "2fa", "mfa", "otp", "gdpr", "hipaa", "pci", "oauth", "jwt", "rbac", "audit log", "backup"))
    if security_context and not concrete_security:
        missing.append(
            {
                "category": "Security Requirements",
                "status": "To be confirmed",
                "importance": "High" if (keywords.get("Payments") or "patient" in lower or "fee" in lower) else "Medium",
                "reason": "The project handles accounts, payments, or private records, but concrete security controls (auth, encryption, backups, compliance) are unspecified.",
                "summary_label": "Security Requirements: To be confirmed",
            }
        )

    # 11. Integration Requirements (contextually relevant for payments, notifications, maps, analytics, or external tools)
    integration_context = bool(
        keywords.get("Payments")
        or any(w in lower for w in ("email", "sms", "whatsapp", "updates", "notification", "track", "shipping", "delivery", "map", "gps", "zoom", "video", "analytics", "crm", "erp", "social", "google"))
    )
    concrete_integration = any(w in lower for w in ("razorpay", "stripe", "paypal", "twilio", "sendgrid", "smtp", "google maps", "whatsapp api", "zoom api", "webhook", "shopify"))
    if integration_context and not concrete_integration:
        missing.append(
            {
                "category": "Integration Requirements",
                "status": "To be confirmed",
                "importance": "Medium",
                "reason": "Referenced capabilities (payments, alerts, delivery tracking, media, or analytics) depend on third-party services not yet chosen.",
                "summary_label": "Integration Requirements: To be confirmed",
            }
        )

    for idx, item in enumerate(missing, start=1):
        item["id"] = f"MIS-{idx:03d}"

    return missing


# ---------------------------------------------------------------------------
# Decisions Still Required
# ---------------------------------------------------------------------------

def generate_decisions_required(
    text: str,
    keywords: Dict[str, List[str]],
    missing_info: Sequence[Dict[str, Any]],
    regex_findings: Dict[str, List[str]],
) -> List[Dict[str, Any]]:
    """Generate concrete pre-development decisions that remain 'To be confirmed'."""
    lower = preprocess_text(text).lower()
    decisions: List[Dict[str, Any]] = []

    if keywords.get("Payments"):
        if not any(g in lower for g in ("razorpay", "stripe", "paypal", "upi")):
            decisions.append(
                {
                    "decision": "Which payment gateway and payment methods (UPI, cards, net banking, COD, etc.) should be used?",
                    "category": "Payment & Commerce",
                    "status": "To be confirmed",
                    "impact": "High",
                    "options_hint": "e.g., Razorpay, Stripe, PayPal, Manual/COD",
                }
            )
        if any(w in lower for w in ("product", "purchase", "order", "cart", "shop", "store")):
            decisions.append(
                {
                    "decision": "How will shipping, taxes/GST, invoices, cancellations, and refunds be handled?",
                    "category": "Payment & Commerce",
                    "status": "To be confirmed",
                    "impact": "Medium",
                    "options_hint": "e.g., Flat rate, courier API, digital delivery only",
                }
            )

    if any(w in lower for w in ("product", "price", "stock", "update", "upload", "manage", "attendance", "notice", "course", "website", "portal", "store")):
        if not any(w in lower for w in ("admin panel", "admin dashboard", "principal needs a dashboard")):
            decisions.append(
                {
                    "decision": "Should the project include a dedicated admin panel for managing content, users, or records?",
                    "category": "Admin & Operations",
                    "status": "To be confirmed",
                    "impact": "High",
                    "options_hint": "Yes (full dashboard) / Lightweight CMS / Developer-managed",
                }
            )

    if not keywords.get("Platform"):
        decisions.append(
            {
                "decision": "Which platform(s) should be supported in the first release?",
                "category": "Platform",
                "status": "To be confirmed",
                "impact": "High",
                "options_hint": "Responsive Web / Android / iOS / Desktop / API only",
            }
        )
    elif "mobile" in lower and not any(w in lower for w in ("native", "flutter", "react native", "android", "ios", "responsive web", "pwa")):
        decisions.append(
            {
                "decision": "Is a mobile-responsive website sufficient, or are native Android/iOS apps also required?",
                "category": "Platform",
                "status": "To be confirmed",
                "impact": "High",
                "options_hint": "Responsive Web / PWA / Native Mobile App",
            }
        )

    if any(m["category"] == "User Roles" for m in missing_info) or keywords.get("User Roles & Auth"):
        if not any(w in lower for w in ("oauth", "google login", "otp", "sso", "2fa")):
            decisions.append(
                {
                    "decision": "Which user roles are required and how should users authenticate?",
                    "category": "User Roles & Auth",
                    "status": "To be confirmed",
                    "impact": "High",
                    "options_hint": "Email/password, OTP, Google SSO, role permissions matrix",
                }
            )

    if any(w in lower for w in ("somehow", "updates", "notification", "alert", "reminder", "parent")):
        if not any(w in lower for w in ("whatsapp api", "twilio", "sendgrid", "smtp")):
            decisions.append(
                {
                    "decision": "Which notification channels should be used for updates/alerts?",
                    "category": "Integrations",
                    "status": "To be confirmed",
                    "impact": "Medium",
                    "options_hint": "In-app only / Email / SMS / WhatsApp",
                }
            )

    if not keywords.get("Technical Stack"):
        decisions.append(
            {
                "decision": "Are there preferred technologies, databases, or hosting providers?",
                "category": "Technical Architecture",
                "status": "To be confirmed",
                "impact": "Medium",
                "options_hint": "Client preference vs. developer-recommended stack",
            }
        )

    if any(w in lower for w in ("video", "lecture", "pdf", "upload", "media", "image")):
        decisions.append(
            {
                "decision": "Where will uploaded videos, images, or documents be stored and streamed?",
                "category": "Data & Media",
                "status": "To be confirmed",
                "impact": "Medium",
                "options_hint": "Cloud storage (S3/Cloudinary), Vimeo/YouTube embed, local server",
            }
        )

    if not regex_findings.get("budgets"):
        decisions.append(
            {
                "decision": "What is the approved development budget and ongoing hosting/maintenance allowance?",
                "category": "Budget",
                "status": "To be confirmed",
                "impact": "High",
                "options_hint": "Fixed budget / Range / Phased MVP funding",
            }
        )

    if not regex_findings.get("dates") and not regex_findings.get("durations"):
        decisions.append(
            {
                "decision": "What is the target delivery date and is a phased MVP launch acceptable?",
                "category": "Timeline",
                "status": "To be confirmed",
                "impact": "High",
                "options_hint": "Target date / Milestone schedule",
            }
        )

    if any(w in lower for w in ("certificate", "certificates")):
        decisions.append(
            {
                "decision": "Should digital certificates include verification IDs/QR codes and a custom branded template?",
                "category": "Feature Details",
                "status": "To be confirmed",
                "impact": "Low",
                "options_hint": "Simple PDF vs. verifiable QR certificate",
            }
        )

    if not decisions:
        decisions.append(
            {
                "decision": "Confirm final MVP feature boundaries, acceptance criteria, and post-launch support ownership.",
                "category": "Scope Sign-Off",
                "status": "To be confirmed",
                "impact": "Medium",
                "options_hint": "Written sign-off prior to development",
            }
        )

    unique_decisions, _ = deduplicate_items(decisions, key_field="decision", similarity_threshold=0.80)
    for idx, dec in enumerate(unique_decisions, start=1):
        dec["id"] = f"DEC-{idx:03d}"

    return unique_decisions


# ---------------------------------------------------------------------------
# 8. Deliverables Extraction
# ---------------------------------------------------------------------------

def extract_deliverables(
    text: str,
    keywords: Dict[str, List[str]],
    confirmed_reqs: Sequence[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Generate a traceable deliverables checklist without claiming uncertain items as confirmed."""
    lower = preprocess_text(text).lower()
    non_ui = _is_non_ui_project(lower, keywords)
    items: List[Dict[str, Any]] = []

    def _find_ref(terms: Sequence[str], fallback: str) -> str:
        for req in confirmed_reqs:
            req_l = req["original_sentence"].lower()
            if any(t in req_l for t in terms):
                return f"{req['id']}: \"{req['original_sentence'][:85]}{'...' if len(req['original_sentence']) > 85 else ''}\""
        return fallback

    # Frontend / UI
    if not non_ui:
        is_web = any(w in lower for w in ("website", "web app", "web application", "portal", "platform", "store", "shop", "dashboard"))
        is_mobile = any(w in lower for w in ("mobile app", "android", "ios", "flutter", "react native"))
        if is_web:
            items.append(
                {
                    "task": "Responsive Website / Web App Frontend",
                    "checked": False,
                    "status": "Confirmed Scope",
                    "reference": _find_ref(("website", "web app", "portal", "platform", "store", "dashboard"), "Supported by request platform"),
                }
            )
        elif is_mobile:
            items.append(
                {
                    "task": "Mobile Application Frontend (Android/iOS)",
                    "checked": False,
                    "status": "Confirmed Scope",
                    "reference": _find_ref(("mobile app", "android", "ios"), "Supported by mobile app request"),
                }
            )
        else:
            items.append(
                {
                    "task": "User Interface / Frontend Layer",
                    "checked": False,
                    "status": "To be confirmed",
                    "reference": "Platform not explicitly stated — confirm UI type before build",
                }
            )

    # Backend / API
    if (
        keywords.get("Payments")
        or keywords.get("User Roles & Auth")
        or keywords.get("Data & Storage")
        or any(w in lower for w in ("api", "backend", "system", "platform", "manage", "track", "order", "attendance", "course", "upload", "purchase"))
    ):
        items.append(
            {
                "task": "Backend Application Logic / REST API",
                "checked": False,
                "status": "Confirmed Scope" if confirmed_reqs else "To be confirmed",
                "reference": _find_ref(("api", "backend", "purchase", "order", "attendance", "upload", "course", "manage"), "Inferred from dynamic functional requirements"),
            }
        )

    # Database
    if (
        keywords.get("Data & Storage")
        or keywords.get("User Roles & Auth")
        or keywords.get("Payments")
        or any(w in lower for w in ("product", "order", "stock", "price", "attendance", "marks", "result", "student", "course", "record", "user", "review", "rating", "fee"))
    ):
        items.append(
            {
                "task": "Database Schema & Persistent Data Storage",
                "checked": False,
                "status": "To be confirmed" if not keywords.get("Data & Storage") else "Confirmed Scope",
                "reference": _find_ref(("database", "records", "product", "order", "attendance", "course", "student", "fee"), "Required to store records; specific DB engine to be confirmed"),
            }
        )

    # Authentication
    if keywords.get("User Roles & Auth") or any(w in lower for w in ("login", "register", "sign up", "account", "student", "teacher", "customer", "role")):
        items.append(
            {
                "task": "User Authentication & Role-Based Access Control",
                "checked": False,
                "status": "Confirmed Scope" if any(w in lower for w in ("login", "log in", "register", "sign up", "authentication")) else "To be confirmed",
                "reference": _find_ref(("login", "log in", "register", "sign up", "role", "student", "teacher"), "Confirm required auth method and role permissions"),
            }
        )

    # Payment integration
    if keywords.get("Payments"):
        items.append(
            {
                "task": "Payment Gateway Integration & Order/Fee Confirmation",
                "checked": False,
                "status": "To be confirmed",
                "reference": _find_ref(("payment", "purchase", "pay", "fee", "paid", "checkout"), "Payment gateway provider still to be confirmed"),
            }
        )

    # Admin Panel
    if any(w in lower for w in ("admin", "principal", "update product", "prices", "stock", "manage", "announcement", "notice", "instructor", "dashboard")):
        explicit_admin = any(w in lower for w in ("admin panel", "admin dashboard", "principal needs a dashboard"))
        items.append(
            {
                "task": "Admin / Management Dashboard Panel",
                "checked": False,
                "status": "Confirmed Scope" if explicit_admin else "To be confirmed",
                "reference": _find_ref(("admin", "principal", "update", "stock", "prices", "manage", "dashboard"), "Confirm whether a dedicated admin UI is included"),
            }
        )

    # Notifications / Integrations
    if any(w in lower for w in ("notification", "alert", "reminder", "updates", "email", "sms", "whatsapp")):
        items.append(
            {
                "task": "Notification / Alert Integration",
                "checked": False,
                "status": "To be confirmed",
                "reference": _find_ref(("notification", "updates", "alert", "email", "sms", "whatsapp"), "Delivery channel (email/SMS/WhatsApp/in-app) to be confirmed"),
            }
        )

    # Media / Certificates / Reports
    if any(w in lower for w in ("video", "lecture", "pdf", "upload", "certificate", "report", "analytics")):
        if any(w in lower for w in ("report", "analytics")):
            items.append(
                {
                    "task": "Reporting & Analytics Module",
                    "checked": False,
                    "status": "Confirmed Scope",
                    "reference": _find_ref(("report", "analytics"), "Explicitly requested reporting capability"),
                }
            )
        if any(w in lower for w in ("certificate", "certificates")):
            items.append(
                {
                    "task": "Digital Certificate Generation Module",
                    "checked": False,
                    "status": "Confirmed Scope",
                    "reference": _find_ref(("certificate",), "Explicitly requested certificate output"),
                }
            )

    # Standard recommended deliverables (explicitly NOT marked Confirmed Scope!)
    items.append(
        {
            "task": "Quality Assurance & End-to-End Testing",
            "checked": False,
            "status": "Suggested Standard",
            "reference": "Recommended delivery practice — confirm testing scope with client",
        }
    )
    items.append(
        {
            "task": "Technical & User Handover Documentation",
            "checked": False,
            "status": "Suggested Standard",
            "reference": "Recommended delivery practice — confirm format and training needs",
        }
    )
    items.append(
        {
            "task": "Deployment & Basic Production Setup",
            "checked": False,
            "status": "To be confirmed",
            "reference": "Hosting environment, domain, and SSL ownership to be confirmed",
        }
    )

    unique_deliv, _ = deduplicate_items(items, key_field="task", similarity_threshold=0.82)
    for idx, item in enumerate(unique_deliv, start=1):
        item["id"] = f"DEL-{idx:03d}"

    return unique_deliv


# ---------------------------------------------------------------------------
# 7. Client Question Generation (Prioritized & Deduplicated)
# ---------------------------------------------------------------------------

def generate_client_questions(
    vague_statements: Sequence[Dict[str, Any]],
    missing_info: Sequence[Dict[str, Any]],
    decisions: Sequence[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], int]:
    """Generate actionable, prioritized, deduplicated questions for the client."""
    questions: List[Dict[str, Any]] = []

    missing_question_map = {
        "Budget": ("What is your expected total budget range (and currency) for this project, including hosting/maintenance?", "High"),
        "Deadline / Timeline": ("What is your target launch or completion deadline, and are phased milestones acceptable?", "High"),
        "Target Audience": ("Who are the primary users/target audience (age group, role, technical comfort, region)?", "High"),
        "Platform": ("Which platform(s) should be built first (Responsive Web, Android, iOS, Desktop, or API)?", "High"),
        "Functional Features": ("Which specific features are essential for version 1 (MVP) vs. optional for future phases?", "High"),
        "User Roles": ("Which user roles are required (e.g., Admin, Staff, Customer, Guest), and what can each role do?", "High"),
        "Security Requirements": ("What security, authentication, backup, or privacy compliance requirements apply to user/project data?", "High"),
        "Required Pages / Screens": ("Which exact pages or screens do you expect in the application?", "Medium"),
        "Design Preferences": ("Do you have brand colors, a logo, or 2–3 reference sites/apps whose design style you prefer?", "Medium"),
        "Technical Requirements": ("Do you have any preferred programming language, framework, database, or hosting provider?", "Medium"),
        "Integration Requirements": ("Which third-party services or APIs (payments, email, SMS, WhatsApp, maps, analytics) must be integrated?", "Medium"),
    }

    for mis in missing_info:
        cat = mis["category"]
        if cat in missing_question_map:
            q_text, default_prio = missing_question_map[cat]
            prio = mis.get("importance", default_prio)
            questions.append(
                {
                    "question": q_text,
                    "priority": prio,
                    "category": cat,
                    "source": f"Missing Information ({mis.get('id', '')})",
                }
            )

    for dec in decisions:
        impact = dec.get("impact", "Medium")
        # Avoid repeating budget/deadline/platform/tech questions if already covered
        if dec["category"] in {"Budget", "Timeline", "Platform", "Technical Architecture"} and any(
            m["category"].startswith(dec["category"].split()[0]) for m in missing_info
        ):
            continue
        questions.append(
            {
                "question": dec["decision"],
                "priority": impact if impact in ("High", "Medium", "Low") else "Medium",
                "category": dec["category"],
                "source": f"Decision Required ({dec.get('id', '')})",
            }
        )

    # Targeted questions from distinct vague terms (cap to avoid noisy floods)
    seen_vague_cats: set[str] = set()
    for vag in vague_statements:
        t_key = vag.get("term_key", vag["term"].lower())
        # Skip budget/timeline duplicates already asked via missing info
        if t_key in ("quickly", "asap", "soon", "urgent", "urgently", "reasonable budget", "affordable", "cheap", "low cost"):
            continue
        v_cat = vag["category"]
        if t_key in ("modern", "attractive", "nice", "beautiful", "sleek", "stunning", "clean", "professional", "nicely", "eye-catching", "cool"):
            if "Design & UX" in seen_vague_cats:
                continue
            seen_vague_cats.add("Design & UX")
            q_text = f"You described the product using \"{vag['term']}\" — could you share reference designs, color palette, or visual criteria to match that expectation?"
            prio = "Medium"
        elif t_key in ("easy to use", "user-friendly", "user friendly", "intuitive", "smooth", "simple"):
            if "Usability" in seen_vague_cats:
                continue
            seen_vague_cats.add("Usability")
            q_text = f"What specific usability expectations apply to \"{vag['term']}\" (target user skill level, accessibility, mobile vs. desktop priority)?"
            prio = "Low"
        elif t_key in ("fast", "load fast", "high speed", "scalable", "robust"):
            if "Performance" in seen_vague_cats:
                continue
            seen_vague_cats.add("Performance")
            q_text = f"You mentioned \"{vag['term']}\" — what measurable target applies (e.g., page load under 2–3 seconds, expected concurrent users, uptime)?"
            prio = "Medium"
        else:
            q_text = f"Could you clarify \"{vag['term']}\" in \"{vag['original_wording'][:75]}{'...' if len(vag['original_wording']) > 75 else ''}\"? {vag['clarification_needed']}"
            prio = "Low" if v_cat in ("Quality", "Scope") else "Medium"

        questions.append(
            {
                "question": q_text,
                "priority": prio,
                "category": v_cat,
                "source": f"Unclear Wording: \"{vag['term']}\"",
            }
        )

    unique_qs, dup_removed = deduplicate_items(questions, key_field="question", similarity_threshold=0.72)

    priority_rank = {"High": 0, "Medium": 1, "Low": 2}
    unique_qs.sort(key=lambda q: (priority_rank.get(q["priority"], 3), q["category"]))

    for idx, q in enumerate(unique_qs, start=1):
        q["id"] = f"Q-{idx:03d}"

    return unique_qs, dup_removed


# ---------------------------------------------------------------------------
# Completeness Indicator (Information Presence — NOT Project Readiness)
# ---------------------------------------------------------------------------

def calculate_completeness_score(
    confirmed_reqs: Sequence[Dict[str, Any]],
    vague_statements: Sequence[Dict[str, Any]],
    missing_info: Sequence[Dict[str, Any]],
    regex_findings: Dict[str, List[str]],
    keywords: Dict[str, List[str]],
    word_count: int,
) -> Dict[str, Any]:
    """Compute a transparent 0–100 information presence score across core brief dimensions."""
    checks: List[Tuple[str, bool, int]] = [
        ("Clear Project Request Length", word_count >= 15, 10),
        ("Confirmed Requirements Extracted", len(confirmed_reqs) >= 2, 20),
        ("Target Platform Stated", bool(keywords.get("Platform")), 10),
        ("Target Audience Identified", not any(m["category"] == "Target Audience" for m in missing_info), 10),
        ("Budget Specified", bool(regex_findings.get("budgets")), 12),
        ("Concrete Deadline / Duration", bool(regex_findings.get("dates") or regex_findings.get("durations")), 12),
        ("User Roles / Auth Clarity", not any(m["category"] == "User Roles" for m in missing_info), 8),
        ("Technical / Data Details", bool(keywords.get("Technical Stack") or keywords.get("Data & Storage")), 6),
        ("Low Vague-Language Ambiguity", len(vague_statements) <= 2, 6),
        ("Design / Page Clarity", not any(m["category"] in ("Design Preferences", "Required Pages / Screens") for m in missing_info), 6),
    ]

    score = 0
    present: List[str] = []
    absent: List[str] = []
    for label, passed, weight in checks:
        if passed:
            score += weight
            present.append(label)
        else:
            absent.append(label)

    # Extra penalty/adjustment when request is extremely short
    if word_count < 6:
        score = min(score, 15)

    score = max(0, min(100, score))
    if score >= 75:
        band = "Detailed Request"
    elif score >= 45:
        band = "Partially Specified"
    else:
        band = "Needs Clarification"

    return {
        "score": score,
        "band": band,
        "present_dimensions": present,
        "missing_dimensions": absent,
        "disclaimer": (
            "Note: This indicator measures the presence of requested project information in the text — "
            "NOT guaranteed project readiness, estimate accuracy, or technical feasibility."
        ),
    }


# ---------------------------------------------------------------------------
# 10. Project Summary Generation
# ---------------------------------------------------------------------------

def generate_project_summary(
    project_name: str,
    project_category: str,
    original_text: str,
    confirmed_reqs: Sequence[Dict[str, Any]],
    vague_statements: Sequence[Dict[str, Any]],
    missing_info: Sequence[Dict[str, Any]],
    decisions: Sequence[Dict[str, Any]],
    regex_findings: Dict[str, List[str]],
    keywords: Dict[str, List[str]],
) -> Dict[str, str]:
    """Generate a clear, non-inventive summary strictly grounded in the extracted facts."""
    platforms = keywords.get("Platform", [])
    domains = keywords.get("Domain", [])
    features = keywords.get("Core Features", [])

    platform_phrase = ", ".join(platforms[:2]) if platforms else "software solution (platform: To be confirmed)"
    domain_phrase = f" for the {domains[0]} domain" if domains else ""

    if project_name and project_name.strip():
        what_client_wants = (
            f"The client wants to build \"{project_name.strip()}\" — a {platform_phrase}{domain_phrase}."
        )
    else:
        what_client_wants = (
            f"The client wants to build a {platform_phrase}{domain_phrase}."
        )

    if confirmed_reqs:
        first_req = confirmed_reqs[0]["requirement"]
        main_objective = f"Primary stated goal: {first_req}."
    else:
        main_objective = "Primary objective is not yet clearly specified — To be confirmed with the client."

    if features:
        expected_outcome = (
            f"Deliver a functional solution supporting stated capabilities including {', '.join(features[:6])}"
            f"{' (plus additional details to be confirmed).' if len(features) > 6 or missing_info else '.'}"
        )
    elif confirmed_reqs:
        expected_outcome = (
            f"Deliver the {len(confirmed_reqs)} explicitly stated requirement(s) once open decisions and acceptance criteria are confirmed."
        )
    else:
        expected_outcome = "Expected outcome requires clarification before scope commitment — To be confirmed."

    budget_str = ", ".join(regex_findings["budgets"]) if regex_findings.get("budgets") else "To be confirmed"
    deadline_items = regex_findings.get("dates", []) + regex_findings.get("durations", [])
    deadline_str = ", ".join(deadline_items) if deadline_items else "To be confirmed"

    confirmed_scope = (
        f"{len(confirmed_reqs)} explicit requirement(s) identified directly from the original request. "
        f"Budget: {budget_str}. Deadline: {deadline_str}."
    )

    missing_cats = [m["category"] for m in missing_info]
    if missing_cats or vague_statements:
        awaiting_parts = []
        if missing_cats:
            awaiting_parts.append(f"Missing details ({', '.join(missing_cats[:7])}{'...' if len(missing_cats) > 7 else ''})")
        if vague_statements:
            uniq_terms = list(dict.fromkeys(v["term"] for v in vague_statements))
            awaiting_parts.append(f"{len(uniq_terms)} vague term(s) needing definition ({', '.join(uniq_terms[:6])})")
        if decisions:
            awaiting_parts.append(f"{len(decisions)} pre-development decision(s)")
        awaiting_confirmation = "; ".join(awaiting_parts) + " — all marked To be confirmed."
    else:
        awaiting_confirmation = "All core parameters appear addressed; final stakeholder review is still required."

    return {
        "what_client_wants": what_client_wants,
        "main_objective": main_objective,
        "expected_outcome": expected_outcome,
        "confirmed_scope": confirmed_scope,
        "awaiting_confirmation": awaiting_confirmation,
        "budget": budget_str,
        "deadline": deadline_str,
        "platform": ", ".join(platforms[:3]) if platforms else "To be confirmed",
        "category": (project_category or "").strip() or (domains[0].title() if domains else "To be confirmed"),
    }


# ---------------------------------------------------------------------------
# Master Entry Point
# ---------------------------------------------------------------------------

def validate_project_input(text: str, max_chars: int = 20000) -> Tuple[bool, str]:
    """Validate pasted project request before analysis."""
    if not isinstance(text, str) or not text.strip():
        return False, "Please paste or type a project request before clicking Analyze Requirements."
    stripped = text.strip()
    if len(stripped) > max_chars:
        return False, f"Input exceeds the safe maximum limit of {max_chars:,} characters. Please shorten the text."
    if not re.search(r"[A-Za-z0-9]", stripped):
        return False, "Input contains only symbols or punctuation. Please provide a meaningful project description."
    if len(stripped.split()) < 3:
        return False, "Please enter at least 3 words describing the project request so BriefReady can analyze it meaningfully."
    return True, ""


def analyze_project_request(
    text: str,
    project_name: str = "",
    project_category: str = "",
) -> Dict[str, Any]:
    """Run the full BriefReady requirement analysis pipeline on the exact client request."""
    is_valid, err_msg = validate_project_input(text)
    if not is_valid:
        raise ValueError(err_msg)

    # Preserve exact original text untouched!
    original_request = text
    preprocessed = preprocess_text(text)
    sentences = split_sentences(preprocessed)
    word_count = len(re.findall(r"\b\w+\b", preprocessed))

    # Optional spaCy noun-chunk & entity insights (never alters truth/facts)
    spacy_entities: List[Dict[str, str]] = []
    if SPACY_AVAILABLE and _SPACY_NLP is not None:
        try:
            doc = _SPACY_NLP(preprocessed[:10000])
            spacy_entities = [{"text": ent.text, "label": ent.label_} for ent in doc.ents[:25]]
        except Exception:
            spacy_entities = []

    regex_findings = extract_regex_findings(preprocessed)
    keywords = identify_keywords(preprocessed)

    confirmed_reqs, req_dups_removed = extract_confirmed_requirements(sentences, regex_findings)
    vague_statements, vague_terms_found, vague_dups_removed = detect_vague_statements(sentences)
    missing_info = detect_missing_information(preprocessed, keywords, regex_findings, confirmed_reqs)
    decisions = generate_decisions_required(preprocessed, keywords, missing_info, regex_findings)
    deliverables = extract_deliverables(preprocessed, keywords, confirmed_reqs)
    client_questions, q_dups_removed = generate_client_questions(vague_statements, missing_info, decisions)
    completeness = calculate_completeness_score(
        confirmed_reqs, vague_statements, missing_info, regex_findings, keywords, word_count
    )
    summary = generate_project_summary(
        project_name, project_category, original_request, confirmed_reqs,
        vague_statements, missing_info, decisions, regex_findings, keywords
    )

    analysis_notes: List[str] = []
    if word_count < 12:
        analysis_notes.append("Very short request detected — most project parameters are marked 'To be confirmed'.")
    if not confirmed_reqs:
        analysis_notes.append("No unambiguous functional requirements met the confirmation threshold. Review Original Request and clarify scope with the client.")
    if req_dups_removed > 0:
        analysis_notes.append(f"Duplicate detection merged/skipped {req_dups_removed} repeated requirement sentence(s).")
    if q_dups_removed > 0:
        analysis_notes.append(f"Duplicate detection removed {q_dups_removed} overlapping clarification question(s).")

    engine_mode = (
        "Rule-Based Python Engine + Optional spaCy NLP"
        if SPACY_AVAILABLE
        else "Rule-Based Python Analysis Engine (No LLM / No Paid APIs)"
    )

    return {
        "project_name": (project_name or "").strip() or "Untitled Project Brief",
        "project_category": (project_category or "").strip() or summary["category"],
        "original_request": original_request,
        "engine_mode": engine_mode,
        "analyzed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "sentences": sentences,
        "keywords": keywords,
        "regex_findings": regex_findings,
        "spacy_entities": spacy_entities,
        "vague_terms_found": vague_terms_found,
        "project_summary": summary,
        "confirmed_requirements": confirmed_reqs,
        "vague_statements": vague_statements,
        "missing_information": missing_info,
        "decisions_required": decisions,
        "deliverables": deliverables,
        "client_questions": client_questions,
        "completeness": completeness,
        "analysis_notes": analysis_notes,
        "stats": {
            "word_count": word_count,
            "sentence_count": len(sentences),
            "confirmed_count": len(confirmed_reqs),
            "vague_count": len(vague_statements),
            "missing_count": len(missing_info),
            "decisions_count": len(decisions),
            "deliverables_count": len(deliverables),
            "questions_count": len(client_questions),
            "duplicates_removed": req_dups_removed + vague_dups_removed + q_dups_removed,
        },
        "approval_status": "Draft",
        "disclaimer": (
            "BriefReady generates structured analysis suggestions using deterministic rules. "
            "All briefs must be reviewed and approved by a human before sharing or committing scope."
        ),
    }


# ---------------------------------------------------------------------------
# Formatting Helpers (TXT Export & Copy Functionality)
# ---------------------------------------------------------------------------

def format_section_as_text(brief: Dict[str, Any], section_key: str) -> str:
    """Format a single brief section cleanly for Copy Individual Section."""
    lines: List[str] = []

    if section_key == "summary":
        s = brief.get("project_summary", {})
        lines.append("PROJECT SUMMARY")
        lines.append("=" * 50)
        lines.append(f"What the Client Wants : {s.get('what_client_wants', 'To be confirmed')}")
        lines.append(f"Main Objective        : {s.get('main_objective', 'To be confirmed')}")
        lines.append(f"Expected Outcome      : {s.get('expected_outcome', 'To be confirmed')}")
        lines.append(f"Confirmed Scope       : {s.get('confirmed_scope', 'To be confirmed')}")
        lines.append(f"Awaiting Confirmation : {s.get('awaiting_confirmation', 'To be confirmed')}")
        lines.append(f"Budget                : {s.get('budget', 'To be confirmed')}")
        lines.append(f"Deadline              : {s.get('deadline', 'To be confirmed')}")
        lines.append(f"Platform              : {s.get('platform', 'To be confirmed')}")

    elif section_key == "confirmed":
        lines.append("A. CONFIRMED REQUIREMENTS")
        lines.append("=" * 50)
        reqs = brief.get("confirmed_requirements", [])
        if not reqs:
            lines.append("No confirmed requirements extracted. Review the original request.")
        for r in reqs:
            lines.append(f"[{r.get('id', 'REQ')}] ({r.get('category', 'General')}) — Status: {r.get('status', 'Confirmed')}")
            lines.append(f"  Requirement : {r.get('requirement', '')}")
            lines.append(f"  Source      : \"{r.get('original_sentence', '')}\"")
            lines.append("")

    elif section_key == "vague":
        lines.append("B. UNCLEAR / VAGUE STATEMENTS")
        lines.append("=" * 50)
        vags = brief.get("vague_statements", [])
        if not vags:
            lines.append("No common vague words detected.")
        for v in vags:
            lines.append(f"[{v.get('id', 'VAG')}] Term: \"{v.get('term', '')}\" ({v.get('category', 'General')})")
            lines.append(f"  Original Wording     : \"{v.get('original_wording', '')}\"")
            lines.append(f"  Why Unclear          : {v.get('reason', '')}")
            lines.append(f"  Clarification Needed : {v.get('clarification_needed', '')}")
            lines.append("")

    elif section_key == "missing":
        lines.append("C. MISSING INFORMATION")
        lines.append("=" * 50)
        miss = brief.get("missing_information", [])
        if not miss:
            lines.append("No major missing categories flagged.")
        for m in miss:
            lines.append(f"- {m.get('category', '')} [{m.get('importance', 'Medium')}]: {m.get('status', 'To be confirmed')}")
            lines.append(f"  Detail: {m.get('reason', '')}")

    elif section_key == "decisions":
        lines.append("D. DECISIONS STILL REQUIRED")
        lines.append("=" * 50)
        decs = brief.get("decisions_required", [])
        if not decs:
            lines.append("No pending decisions recorded.")
        for d in decs:
            lines.append(f"[{d.get('id', 'DEC')}] ({d.get('category', 'Scope')} | {d.get('status', 'To be confirmed')})")
            lines.append(f"  Decision: {d.get('decision', '')}")
            if d.get("options_hint"):
                lines.append(f"  Options : {d.get('options_hint')}")
            lines.append("")

    elif section_key == "original":
        lines.append("E. ORIGINAL CLIENT REQUEST (VERBATIM)")
        lines.append("=" * 50)
        lines.append(brief.get("original_request", ""))

    elif section_key == "deliverables":
        lines.append("F. DELIVERABLES CHECKLIST")
        lines.append("=" * 50)
        for d in brief.get("deliverables", []):
            box = "[x]" if d.get("checked") else "[ ]"
            lines.append(f"{box} {d.get('task', '')} ({d.get('status', 'To be confirmed')})")
            lines.append(f"    Ref: {d.get('reference', '')}")

    elif section_key == "questions":
        lines.append("G. QUESTIONS TO ASK THE CLIENT")
        lines.append("=" * 50)
        qs = brief.get("client_questions", [])
        if not qs:
            lines.append("No clarification questions generated.")
        for prio in ("High", "Medium", "Low"):
            group = [q for q in qs if q.get("priority") == prio]
            if group:
                lines.append(f"\n[{prio} Priority]")
                for q in group:
                    lines.append(f"  - [{q.get('id', 'Q')}] ({q.get('category', '')}) {q.get('question', '')}")

    return "\n".join(lines).strip()


def format_brief_as_text(brief: Dict[str, Any]) -> str:
    """Format the complete edited brief as clean plain text for TXT export and clipboard copy."""
    comp = brief.get("completeness", {})
    header = [
        "=" * 64,
        "BRIEFREADY — STRUCTURED PROJECT BRIEF",
        "Tagline: Smart Briefs. Clear Directions.",
        "=" * 64,
        f"Project Name     : {brief.get('project_name', 'Untitled Project Brief')}",
        f"Category         : {brief.get('project_category', 'To be confirmed')}",
        f"Approval Status  : {brief.get('approval_status', 'Draft')}",
        f"Completeness     : {comp.get('score', 0)}% ({comp.get('band', 'N/A')})",
        f"Engine           : {brief.get('engine_mode', 'Rule-Based Python Analysis Engine')}",
        f"Analyzed At      : {brief.get('analyzed_at', '')}",
        "",
        "NOTICE: " + brief.get("disclaimer", "Human review required before use."),
        "",
    ]
    sections = ["summary", "confirmed", "vague", "missing", "decisions", "original", "deliverables", "questions"]
    body = "\n\n".join(format_section_as_text(brief, key) for key in sections)
    footer = [
        "",
        "-" * 64,
        "Completeness Note: " + comp.get("disclaimer", "Measures information presence only."),
        "Generated by BriefReady | Team Code Warrior | CodeOfDuty Hackathon Round 2",
        "-" * 64,
    ]
    return "\n".join(header) + "\n" + body + "\n" + "\n".join(footer)
