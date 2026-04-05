# CLAUDE.md — Agent Instructions for Personal Finance Tracker

This file defines the operating instructions for the Claude Code agent working on this project.

---

## Project Structure

```
Personal Finance-agent/
├── agents/        # Agent definitions and configurations
├── docs/          # PRD, architecture, and project documentation
├── skills/        # Rulebook and learning log (the AI's brain)
└── src/           # Application source code
```

---

## Rules

1. **Always check `/skills/rulebook.md` before categorizing.**
   Read and apply the natural language rules defined in the rulebook for every expense categorization task. Do not rely on assumptions.

2. **Pause and ask for clarification if confidence is below 80%.**
   If the category match confidence is less than 80%, stop processing and ask the user in the chat interface before saving any data to the database.

3. **Use a Reference-Linked database model (one bill → multiple line items).**
   A single bill (e.g., an Amazon order) must be split into multiple database entries — one per expense category — but all entries must share and reference the same original **Reference Bill ID**.

4. **Automatically commit and push changes to GitHub after every task.**
   After completing any task (categorization, new rule added, schema update, etc.), stage all changes, write a meaningful commit message, and push to the remote GitHub repository.

---

## Folder Responsibilities

| Folder     | Purpose                                              |
|------------|------------------------------------------------------|
| `/docs`    | PRD, architecture diagrams, and design decisions     |
| `/skills`  | `rulebook.md` (category rules) + `learning_log.md`  |
| `/src`     | Streamlit UI, processor logic, and database module   |
| `/agents`  | Agent definitions, prompts, and configurations       |

---

## Commit Message Convention

Use the following format for all auto-commits:

```
[agent] <action>: <short description>

Examples:
[agent] categorize: Processed Amazon bill #INV-2024-001
[agent] rule-update: Added new rule for Insurance in rulebook.md
[agent] schema: Updated expense_items table with new vendor column
```

---

*This file is read by the Claude Code agent at the start of every session.*
