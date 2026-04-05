# Business Requirement Document: Agentic Personal Finance Tracker (MVP1)

## 1. Project Overview
Build a local, AI-powered personal finance tracker that extracts data from various formats (Text, PDF, Excel, Images) and categorizes them into high-level expense or investment heads. The system is powered by a **multi-agent architecture** where an orchestrator agent delegates tasks to specialist agents.

---

## 2. Core Features

### **Multimodal Ingestion**
Must process structured (Excel, PDF) and unstructured (Images, Text) data.

| Input Type | Format Details |
|:---|:---|
| **Excel** | Columns: Date (dd/mm/yyyy), Amount (₹), Description |
| **PDF** | Scanned receipts (OCR), digital invoices, bank statements |
| **Image** | Phone photos of physical receipts/bills |
| **Text** | Natural language, e.g., *"Spent ₹450 at DMart on 28-Mar for groceries"* |

### **High-Level Categorization**
Classify every transaction as either an **Expense** or an **Investment**, then assign a sub-category:

**Expense Categories:**
* Grocery
* Non-Grocery
* Coaching
* Healthcare
* Insurance
* Restaurant/Food

**Investment Categories:**
* Mutual Funds
* Stocks/Equity
* Fixed/Recurring Deposits
* PPF / NPS
* Gold
* Real Estate

> **Note:** Categories are **dynamic** — the user can ask the agent to add new categories via the chat interface.

### **Smart Bill Splitting**
A single bill (e.g., Amazon) can contain multiple categories. The **user will tell the AI** how to split the amounts. The system must create separate database entries for each category but link them to the original **Reference Bill ID**.

### **Duplicate Detection**
Prevent double-entry by checking:
* **File Hashes:** For file uploads (PDF, Excel, Image)
* **Text Matches:** Date + Amount + Vendor matches for text entries

### **Natural Language Rulebook**
All category logic must live in a Markdown file (`skills/rulebook.md`). The AI reads this to decide where an expense goes.

### **Pause-for-Clarity**
If the AI is not confident (e.g., **<80% match**), it must:
1. **Stop processing**
2. **Show a preview** of the proposed categorization
3. **Wait for user confirmation** before saving to the database

---

## 3. Data & Currency
* **Currency:** INR (₹) only for MVP1
* **Payment method tracking:** Out of scope for MVP1

---

## 4. Dashboard & Reporting
* **Default view:** Current month's spend summary grouped by category
* **On-demand reporting:** User can ask the agent to generate custom reports
* **Downloadable Excel:** User can request a downloadable Excel file for any data view
* **MVP2:** Advanced visualizations (bar/pie charts, monthly trends, drill-down)

---

## 5. File Storage
* **PDF and Excel uploads:** Stored locally at `~/Documents/Expenses/{Month}/{Year}/`
* **Image uploads:** Stored locally at `~/Documents/Expenses/{Month}/{Year}/`
* **Text inputs:** Appended to `~/Documents/Expenses/TextInputExpense.xlsx` with columns:
  - Date (dd/mm/yyyy)
  - Amount (₹)
  - Description
  - Type (Expense / Investment)
  - Category
* **MVP2:** Migrate file storage to Google Cloud

> The database must store the **file name** and **folder path** (Month/Year) for every record to trace back to the source file.

---

## 6. Multi-Agent Architecture

The system uses **multiple specialist agents** coordinated by an **orchestrator**:

| Agent | Responsibility |
|:---|:---|
| **Orchestrator Agent** | User's primary interface. Routes requests to the correct specialist agent |
| **PRD Agent** | Manages and updates the PRD document |
| **Architecture Agent** | Makes technical architecture decisions |
| **Dev Agent** | Builds the web app based on constraints |
| **Test Agent** | Tests the solutions |
| **Expense Recorder Agent** | Records transactions and classifies them as expense/investment + sub-category |
| **Category Creator Agent** | Creates new categories when user requests via chat |
| **Reporting Agent** | Generates reports, dashboards, and downloadable Excel files |

### Agent Interaction Flow:
```
User (Chat Interface)
    │
    ▼
Orchestrator Agent ──→ Determines intent
    │
    ├── "Record an expense"     → Expense Recorder Agent
    ├── "Add a new category"    → Category Creator Agent
    ├── "Show me this month"    → Reporting Agent
    ├── "Update the PRD"        → PRD Agent
    └── "Change architecture"   → Architecture Agent
```

---

## 7. MVP1 Scope Summary

| In Scope | Out of Scope (MVP2+) |
|:---|:---|
| 7 expense + 6 investment categories | Payment method tracking |
| Dynamic category creation via chat | Google Cloud file storage |
| Natural language text input | Advanced chart visualizations |
| PDF, Excel, Image upload | Multi-currency support |
| SQLite local database | User authentication |
| Local file storage (Month/Year) | Scheduled/recurring expense tracking |
| Current month summary + Excel download | Mobile app |
| Multi-agent architecture | |
| Preview & confirm before saving | |

---

*Last updated: 2026-04-01 | Version: 2.0*
