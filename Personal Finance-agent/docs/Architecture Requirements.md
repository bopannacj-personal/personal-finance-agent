# Architecture Requirements: Agentic Personal Finance Tracker (MVP1)

> This document defines the technical architecture and component design for the Personal Finance Tracker.

---

## 1. Technology Stack

| Component | Specification |
| :--- | :--- |
| **UI** | Streamlit Web Interface (Chat + Dashboard) |
| **Database** | SQLite (Local) |
| **AI Engine** | Claude Sonnet via Anthropic Python SDK |
| **IDE** | Google Antigravity (Editor Mode) |
| **Version Control** | Automated GitHub commits via Claude Code CLI |
| **File Processing** | pdfplumber, pandas, openpyxl, Claude Vision |

---

## 2. Architecture Overview

### 2.1 Runtime Architecture — Single Chat Agent

At runtime, the Streamlit app uses **one unified Chat Agent** powered by Claude. The agent handles three types of user requests:

```
┌─────────────────────────────────────────────────────────┐
│               USER (Streamlit Chat UI)                  │
│         Text Input  |  File Upload  |  Questions        │
└───────────────────────────┬─────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│                   CHAT AGENT (Claude API)                │
│                                                         │
│   Reads: skills/rulebook.md                             │
│   Reads: categories from SQLite                         │
│                                                         │
│   ┌─────────────┐ ┌─────────────┐ ┌─────────────┐      │
│   │  Record     │ │  Create     │ │  Generate   │      │
│   │  Expense /  │ │  New        │ │  Reports &  │      │
│   │  Investment │ │  Category   │ │  Downloads  │      │
│   └──────┬──────┘ └──────┬──────┘ └──────┬──────┘      │
└──────────┼───────────────┼───────────────┼──────────────┘
           │               │               │
           ▼               ▼               ▼
┌─────────────────────────────────────────────────────────┐
│              SQLite Database (finance_tracker.db)        │
│    categories  |  bills  |  line_items                  │
└─────────────────────────────────────────────────────────┘
           │
           ▼
┌─────────────────────────────────────────────────────────┐
│          ~/Documents/Expenses/{Month}/{Year}/           │
│   Uploaded files + TextInputExpense.xlsx                │
└─────────────────────────────────────────────────────────┘
```

### 2.2 Development Architecture — Separation of Responsibility

During development, the following conceptual agents guide the build process:

| Dev Agent | Role | Responsible For |
|:---|:---|:---|
| **PRD Agent** | Requirements manager | Maintains `docs/PRD.md` |
| **Architecture Agent** | Technical architect | Maintains this document |
| **Dev Agent** | Builder | Writes source code in `src/` and `agents/` |
| **Test Agent** | Quality assurance | Tests functionality and validates logic |

> These are NOT runtime agents. They represent separation of concerns during development.

---

## 3. Data Architecture

### 3.1 SQLite Schema

```sql
-- Dynamic categories (user can add via chat)
CREATE TABLE categories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT UNIQUE NOT NULL,
    type        TEXT NOT NULL CHECK(type IN ('expense', 'investment')),
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Bills / source records
CREATE TABLE bills (
    bill_id      TEXT PRIMARY KEY,
    bill_date    TEXT NOT NULL,
    vendor       TEXT,
    total_amount REAL NOT NULL,
    source_type  TEXT NOT NULL CHECK(source_type IN ('text', 'pdf', 'excel', 'image')),
    file_hash    TEXT,
    file_name    TEXT,
    file_path    TEXT,
    created_at   DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Line items (one bill → many items, linked by bill_id)
CREATE TABLE line_items (
    item_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_id          TEXT NOT NULL,
    category_id      INTEGER NOT NULL,
    entry_type       TEXT NOT NULL CHECK(entry_type IN ('expense', 'investment')),
    description      TEXT,
    amount           REAL NOT NULL,
    confidence_score REAL,
    confirmed        INTEGER DEFAULT 0,
    created_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (bill_id) REFERENCES bills(bill_id),
    FOREIGN KEY (category_id) REFERENCES categories(id)
);
```

### 3.2 Default Categories (Seeded on First Run)

| Type | Categories |
|:---|:---|
| **Expense** | Grocery, Non-Grocery, Coaching, Healthcare, Insurance, Restaurant/Food |
| **Investment** | Mutual Funds, Stocks/Equity, Fixed/Recurring Deposits, PPF/NPS, Gold, Real Estate |

---

## 4. File Storage Architecture

```
~/Documents/Expenses/                    ← Outside the project
├── March/2026/
│   ├── amazon_order_28032026.pdf
│   ├── dmart_receipt.jpg
│   └── bank_statement_march.xlsx
├── April/2026/
│   └── ...
└── TextInputExpense.xlsx                ← All text inputs logged here
        Columns: Date | Amount (₹) | Description | Type | Category
```

---

## 5. Chat Agent Design

### 5.1 How Intent Detection Works

The Chat Agent sends every user message to Claude with:
- The full `skills/rulebook.md` as context
- The current list of categories from the database
- Instructions to respond with structured JSON

Claude classifies the user's intent and returns:

| Intent | Trigger Examples | Action |
|:---|:---|:---|
| `record_expense` | "Spent ₹450 at DMart" or file upload | Parse → Preview → Confirm → Save |
| `create_category` | "Add a new category called Travel" | Add to DB → Update rulebook → Confirm |
| `report` | "Show me this month's expenses" | Query DB → Format summary → Display |
| `conversation` | "What categories do you support?" | Respond in natural language |

### 5.2 Preview → Confirm Flow

```
User: "Spent ₹450 at DMart on 28-Mar for rice and dal"
                    │
                    ▼
           Claude processes message
                    │
                    ▼
            ┌── Confidence ≥ 80%? ──┐
            │ YES                   │ NO
            ▼                       ▼
     Show preview card        Ask clarifying question
     [Confirm] [Edit]        Wait for user reply
            │                       │
            ▼                       ▼
       Save to DB              Retry with context
       Save to TextInputExpense.xlsx
       Update dashboard
```

### 5.3 File Upload Processing

| File Type | Processing | Library |
|:---|:---|:---|
| **PDF (digital)** | Text extraction | `pdfplumber` |
| **PDF (scanned)** | OCR via Claude Vision | Anthropic SDK |
| **Excel / CSV** | Table parsing | `pandas` |
| **Image** | Receipt OCR via Claude Vision | Anthropic SDK |

---

## 6. Streamlit UI Layout

```
┌────────────────────────────────────────────────────────────┐
│  💰 Personal Finance Tracker                         [⚙️]   │
├──────────────────────┬─────────────────────────────────────┤
│  SIDEBAR             │  MAIN AREA                          │
│                      │                                     │
│  📊 March 2026       │  💬 Chat History                    │
│  ────────────        │                                     │
│  Expenses:           │  User: "Spent ₹450 at DMart..."    │
│   Grocery: ₹12,450   │                                     │
│   Non-Groc: ₹8,200   │  Agent: "I've classified this:"    │
│   Healthcare: ₹3,500  │  ┌── Preview ────────────────┐     │
│                      │  │ Date:     28/03/2026       │     │
│  Investments:        │  │ Vendor:   DMart            │     │
│   Mutual Funds: ₹5k  │  │ Amount:   ₹450             │     │
│                      │  │ Category: Grocery (95%)    │     │
│  ────────────        │  └────────────────────────────┘     │
│  📎 Upload File      │  [✅ Confirm]  [✏️ Edit]            │
│  [Browse files...]   │                                     │
│                      │  ───────────────────────────────    │
│  📥 Download Report  │  [💬 Type your message here...]     │
│  [Generate Excel]    │                                     │
└──────────────────────┴─────────────────────────────────────┘
```

---

## 7. Project File Structure

```
Personal Finance-agent/
├── agents/
│   ├── __init__.py
│   └── chat_agent.py              # Single AI agent (Claude API)
├── docs/
│   ├── PRD.md                     # Business requirements
│   └── Architecture Requirements.md
├── skills/
│   ├── rulebook.md                # Category rules (AI reads this)
│   └── learning_log.md            # Clarification history
├── src/
│   ├── __init__.py
│   ├── app.py                     # Streamlit UI
│   ├── database.py                # SQLite schema + CRUD
│   └── processor.py               # File processing
├── CLAUDE.md                      # Agent instructions
├── requirements.txt               # Python dependencies
└── .gitignore
```

---

## 8. Key Design Decisions

| Decision | Rationale |
| :--- | :--- |
| **Single chat agent over multi-agent** | Simpler runtime; one Claude call handles intent + action |
| **Claude API at runtime** | True AI reasoning; natural language understanding; Vision for images |
| **SQLite over PostgreSQL** | Fully local; no server; easy to backup |
| **Streamlit over React** | Rapid dev; native Python; built-in chat + file upload widgets |
| **Dynamic categories in DB** | User can add categories via chat without code changes |
| **Preview-before-save** | Reduces errors; user always confirms |
| **Files stored outside project** | Keeps Git repo clean; easy migration to GCS in MVP2 |
| **TextInputExpense.xlsx** | Paper trail for text inputs; auditable |

---

*Last updated: 2026-04-01 | Version: 3.0*
