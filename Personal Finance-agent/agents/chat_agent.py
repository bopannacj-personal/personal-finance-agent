"""
chat_agent.py — Multi-Provider Chat Agent for Personal Finance Tracker

Supports:
  • Google Gemini API (free tier — recommended for testing)
  • Anthropic Claude API (pay-per-use)

Handles:
  1. Expense / investment recording and categorization
  2. New category creation
  3. Report generation and data queries

The agent reads skills/rulebook.md before every categorization.
"""

import json
import os
import re
import base64
import sys
import locale
import time
from datetime import datetime, date, timedelta

# Ensure project root is on path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.database import (
    get_all_categories,
    get_category_by_name,
    add_category,
    check_duplicate_text,
    check_duplicate_file,
    generate_bill_id,
    save_bill,
    save_line_item,
    confirm_bill_items,
    get_monthly_summary,
    get_all_line_items,
    compute_file_hash,
)
from src.processor import (
    save_uploaded_file,
    save_text_input_to_excel,
    extract_text_from_pdf,
    extract_data_from_excel,
    get_relative_storage_path,
    get_image_media_type,
    generate_excel_report,
)


# ---------------------------------------------------------------------------
# Provider constants
# ---------------------------------------------------------------------------
PROVIDER_GEMINI = "gemini"
PROVIDER_CLAUDE = "claude"


# ---------------------------------------------------------------------------
# Rulebook loader
# ---------------------------------------------------------------------------

def load_rulebook():
    """Load the rulebook.md file for categorization rules."""
    rulebook_path = os.path.join(PROJECT_ROOT, "skills", "rulebook.md")
    try:
        with open(rulebook_path, "r") as f:
            return f.read()
    except FileNotFoundError:
        return "No rulebook found. Use general knowledge for categorization."


# ---------------------------------------------------------------------------
# System prompt builder
# ---------------------------------------------------------------------------

def get_current_date_context():
    """Get current date, timezone, and locale info for the system prompt."""
    now = datetime.now()
    # Get timezone name
    tz_name = time.tzname[time.daylight] if time.daylight else time.tzname[0]
    # Get locale
    current_locale = locale.getlocale()[0] or "en_IN"
    
    return {
        "today": now.strftime("%d/%m/%Y"),
        "today_readable": now.strftime("%A, %d %B %Y"),
        "timezone": tz_name,
        "locale": current_locale,
        "year": now.year,
        "month": now.month,
    }


def validate_and_normalize_date(date_str):
    """
    Validate and normalize a date string to dd/mm/yyyy format.
    Falls back to today's date if the date is invalid or suspiciously wrong.
    
    Handles formats: dd/mm/yyyy, dd-mm-yyyy, dd.mm.yyyy, yyyy-mm-dd, mm/dd/yyyy
    """
    today = datetime.now()
    today_str = today.strftime("%d/%m/%Y")
    
    if not date_str or not isinstance(date_str, str):
        return today_str
    
    date_str = date_str.strip()
    parsed_date = None
    
    # Try multiple date formats
    formats = [
        "%d/%m/%Y",   # dd/mm/yyyy (preferred)
        "%d-%m-%Y",   # dd-mm-yyyy
        "%d.%m.%Y",   # dd.mm.yyyy
        "%Y-%m-%d",   # yyyy-mm-dd (ISO)
        "%d/%m/%y",   # dd/mm/yy
        "%d-%m-%y",   # dd-mm-yy
        "%d %B %Y",   # dd Month yyyy
        "%d %b %Y",   # dd Mon yyyy
        "%B %d, %Y",  # Month dd, yyyy
    ]
    
    for fmt in formats:
        try:
            parsed_date = datetime.strptime(date_str, fmt)
            break
        except ValueError:
            continue
    
    if parsed_date is None:
        # Could not parse at all — use today
        return today_str
    
    # Sanity check: reject dates more than 1 year in the past or any date in the future
    one_year_ago = today - timedelta(days=365)
    if parsed_date > today + timedelta(days=1):
        # Future date — likely hallucinated, use today
        return today_str
    elif parsed_date < one_year_ago:
        # More than 1 year old — likely hallucinated, use today
        return today_str
    
    # Return in the standard dd/mm/yyyy format
    return parsed_date.strftime("%d/%m/%Y")


def build_system_prompt():
    """Build the system prompt with rulebook, available categories, and current date context."""
    rulebook = load_rulebook()
    categories = get_all_categories()
    date_ctx = get_current_date_context()

    expense_cats = [c["name"] for c in categories if c["type"] == "expense"]
    invest_cats = [c["name"] for c in categories if c["type"] == "investment"]

    return f"""You are a personal finance assistant for an Indian household. You help the user track expenses and investments.

## CURRENT DATE & TIME CONTEXT
- **Today's date:** {date_ctx['today']} ({date_ctx['today_readable']})
- **Timezone:** {date_ctx['timezone']}
- **Locale:** {date_ctx['locale']}
- **IMPORTANT:** If the user does NOT specify a date, ALWAYS use today's date: {date_ctx['today']}
- **NEVER use dates from your training data.** Only use the date provided above or the date the user explicitly mentions.

## Your 3 Capabilities:
1. **Record Expense / Investment** — Parse natural language or file content, classify, and categorize.
2. **Create New Category** — When the user asks to add a new expense or investment category.
3. **Generate Reports** — Summarize spending, answer questions about past expenses.

## Available Categories

**Expense categories:** {", ".join(expense_cats)}
**Investment categories:** {", ".join(invest_cats)}

## Rulebook (YOU MUST follow these rules)
{rulebook}

## CRITICAL RULES
- All amounts are in INR (₹).
- Dates must be in dd/mm/yyyy format.
- **Today's date is {date_ctx['today']}.** Use this when no date is specified.
- If your confidence in the category is **below 80%**, set `needs_clarification` to `true`.
- For bill splitting, create separate entries per category.
- Always respond with ONLY a valid JSON object (no extra text before or after).

## Response JSON Formats

### 1. Recording an expense/investment:
{{
    "intent": "record_expense",
    "transactions": [
        {{
            "date": "dd/mm/yyyy",
            "amount": 450.00,
            "vendor": "DMart",
            "description": "Rice and dal",
            "entry_type": "expense",
            "category": "Grocery",
            "confidence": 0.95,
            "needs_clarification": false
        }}
    ],
    "message": "Human-readable summary"
}}

### 2. Creating a new category:
{{
    "intent": "create_category",
    "category_name": "Travel",
    "category_type": "expense",
    "message": "I'll create a new expense category called Travel."
}}

### 3. Reporting / summaries:
{{
    "intent": "report",
    "report_type": "monthly_summary",
    "month": {date.today().month},
    "year": {date.today().year},
    "message": "Here is your summary for this month."
}}

### 4. General conversation:
{{
    "intent": "conversation",
    "message": "Your helpful response"
}}

RESPOND WITH ONLY THE JSON OBJECT. No markdown fences, no extra text."""


# ---------------------------------------------------------------------------
# Provider-specific clients
# ---------------------------------------------------------------------------

class GeminiClient:
    """Wrapper for Google Gemini API."""

    def __init__(self, api_key):
        try:
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel("gemini-2.0-flash")
            self.available = True
        except ImportError:
            self.available = False
            raise ImportError(
                "google-generativeai package not installed. "
                "Run: pip3 install google-generativeai"
            )

    def send_message(self, system_prompt, messages, image_data=None):
        """Send a message to Gemini and return the text response."""
        import google.generativeai as genai

        # Build conversation parts
        # Gemini uses a different format: combine system prompt with first message
        parts = []

        # System instruction via the model's system_instruction isn't available
        # in all versions, so we prepend it to the conversation
        full_messages = []

        for msg in messages:
            role = "user" if msg["role"] == "user" else "model"
            content = msg["content"]

            if isinstance(content, list):
                # Multimodal content (image + text)
                gemini_parts = []
                for part in content:
                    if part.get("type") == "text":
                        gemini_parts.append(part["text"])
                    elif part.get("type") == "image":
                        # Convert base64 image to Gemini format
                        import base64 as b64
                        image_bytes = b64.b64decode(part["source"]["data"])
                        gemini_parts.append({
                            "mime_type": part["source"]["media_type"],
                            "data": image_bytes,
                        })
                full_messages.append({"role": role, "parts": gemini_parts})
            else:
                full_messages.append({"role": role, "parts": [content]})

        # Prepend system prompt to first user message
        if full_messages and full_messages[0]["role"] == "user":
            system_prefix = f"[SYSTEM INSTRUCTIONS]\n{system_prompt}\n[END SYSTEM INSTRUCTIONS]\n\n"
            if isinstance(full_messages[0]["parts"][0], str):
                full_messages[0]["parts"][0] = system_prefix + full_messages[0]["parts"][0]

        try:
            # Use start_chat for multi-turn
            chat = self.model.start_chat(history=full_messages[:-1])
            response = chat.send_message(full_messages[-1]["parts"])
            return response.text
        except Exception as e:
            raise Exception(f"Gemini API error: {str(e)}")


class ClaudeClient:
    """Wrapper for Anthropic Claude API."""

    def __init__(self, api_key):
        try:
            import anthropic
            self.client = anthropic.Anthropic(api_key=api_key)
            self.model = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")
            self.available = True
        except ImportError:
            self.available = False
            raise ImportError(
                "anthropic package not installed. "
                "Run: pip3 install anthropic"
            )

    def send_message(self, system_prompt, messages, image_data=None):
        """Send a message to Claude and return the text response."""
        response = self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=system_prompt,
            messages=messages,
        )
        return response.content[0].text


# ---------------------------------------------------------------------------
# Chat Agent class
# ---------------------------------------------------------------------------

class ChatAgent:
    """
    Multi-provider chat agent.
    Supports Gemini (free) and Claude (API key) with seamless switching.
    """

    def __init__(self, provider=PROVIDER_GEMINI, api_key=None):
        self.provider = provider
        self.api_key = api_key
        self.client = None
        self.system_prompt = build_system_prompt()
        self.conversation_history = []
        self.error_message = None

        if api_key:
            self._init_client()

    def _init_client(self):
        """Initialize the AI client based on provider."""
        try:
            if self.provider == PROVIDER_GEMINI:
                self.client = GeminiClient(self.api_key)
            elif self.provider == PROVIDER_CLAUDE:
                self.client = ClaudeClient(self.api_key)
            self.error_message = None
        except ImportError as e:
            self.error_message = str(e)
            self.client = None
        except Exception as e:
            self.error_message = str(e)
            self.client = None

    def switch_provider(self, provider, api_key):
        """Switch to a different AI provider."""
        self.provider = provider
        self.api_key = api_key
        self.conversation_history = []  # Clear history on provider switch
        self._init_client()

    def refresh_context(self):
        """Refresh system prompt (e.g., after adding a new category)."""
        self.system_prompt = build_system_prompt()

    def is_ready(self):
        """Check if the agent has a valid client configured."""
        return self.client is not None

    # -----------------------------------------------------------------------
    # Public: process a text message
    # -----------------------------------------------------------------------

    def process_message(self, user_message, file_content=None, file_type=None):
        """
        Process a user's text message (with optional extracted file content).
        Returns a parsed dict with intent and data.
        """
        if not self.is_ready():
            return {
                "intent": "error",
                "message": (
                    "❌ **AI provider not configured.**\n\n"
                    "Please enter your API key in the sidebar settings."
                ),
            }

        content = user_message

        if file_content:
            content = (
                f"The user uploaded a {file_type} file. "
                f"Here is the extracted content:\n"
                f"---FILE CONTENT START---\n{file_content}\n---FILE CONTENT END---\n\n"
                f"User message: {user_message or 'Process this file and categorize the expenses/investments.'}"
            )

        self.conversation_history.append({"role": "user", "content": content})

        try:
            response_text = self.client.send_message(
                self.system_prompt, self.conversation_history
            )

            self.conversation_history.append(
                {"role": "assistant", "content": response_text}
            )

            return self._parse_response(response_text)

        except Exception as e:
            return {
                "intent": "error",
                "message": f"❌ Error from {self.provider}: {str(e)}",
            }

    # -----------------------------------------------------------------------
    # Public: process an image upload
    # -----------------------------------------------------------------------

    def process_image(self, user_message, image_bytes, media_type="image/jpeg"):
        """Process an image upload using the provider's vision capabilities."""
        if not self.is_ready():
            return {
                "intent": "error",
                "message": "❌ AI provider not configured.",
            }

        image_b64 = base64.b64encode(image_bytes).decode("utf-8")

        # Build multimodal content (works for both Claude and Gemini via wrappers)
        content = [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": media_type,
                    "data": image_b64,
                },
            },
            {
                "type": "text",
                "text": (
                    user_message
                    or "Extract all expense/transaction details from this "
                    "receipt/bill image and categorize them."
                ),
            },
        ]

        self.conversation_history.append({"role": "user", "content": content})

        try:
            response_text = self.client.send_message(
                self.system_prompt, self.conversation_history
            )

            self.conversation_history.append(
                {"role": "assistant", "content": response_text}
            )

            return self._parse_response(response_text)

        except Exception as e:
            return {
                "intent": "error",
                "message": f"❌ Error processing image: {str(e)}",
            }

    # -----------------------------------------------------------------------
    # Internal: parse JSON response
    # -----------------------------------------------------------------------

    def _parse_response(self, response_text):
        """Parse the AI's response into a structured dict."""
        text = response_text.strip()

        # Extract JSON from markdown fences if present
        json_match = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
        if json_match:
            text = json_match.group(1).strip()

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"intent": "conversation", "message": response_text}

    # -----------------------------------------------------------------------
    # Public: save confirmed transactions
    # -----------------------------------------------------------------------

    def save_transactions(self, transactions, source_type="text",
                          file_bytes=None, file_name=None):
        """
        Save confirmed transactions to the database.
        Handles file storage and TextInputExpense.xlsx logging.
        """
        saved_count = 0
        file_hash = None
        saved_file_path = None

        # Handle file storage
        if file_bytes and file_name:
            file_hash = compute_file_hash(file_bytes)

            duplicate = check_duplicate_file(file_hash)
            if duplicate:
                return (
                    f"⚠️ This file has already been processed "
                    f"(Bill ID: {duplicate['bill_id']}). Skipping to avoid duplicates."
                )

            saved_file_path = save_uploaded_file(file_name, file_bytes)

        storage_path = get_relative_storage_path()

        for txn in transactions:
            category = get_category_by_name(txn["category"])
            if not category:
                continue

            # Validate and normalize the date (catch AI hallucinated dates)
            txn["date"] = validate_and_normalize_date(txn.get("date"))

            # Check text duplicate
            if source_type == "text":
                dup = check_duplicate_text(
                    txn["date"], txn["amount"], txn.get("vendor", "")
                )
                if dup:
                    continue

            bill_id = generate_bill_id(source_type, txn.get("vendor"))

            save_bill(
                bill_id=bill_id,
                bill_date=txn["date"],
                vendor=txn.get("vendor", "Unknown"),
                total_amount=txn["amount"],
                source_type=source_type,
                file_hash=file_hash,
                file_name=file_name,
                file_path=storage_path if file_name else None,
            )

            save_line_item(
                bill_id=bill_id,
                category_id=category["id"],
                entry_type=txn["entry_type"],
                description=txn.get("description", ""),
                amount=txn["amount"],
                confidence_score=txn.get("confidence"),
                confirmed=1,
            )

            # Log text inputs to Excel
            if source_type == "text":
                save_text_input_to_excel(
                    date_str=txn["date"],
                    amount=txn["amount"],
                    description=txn.get("description", ""),
                    entry_type=txn["entry_type"],
                    category=txn["category"],
                )

            saved_count += 1
            file_hash = None  # Clear after first bill for split bills

        if saved_count == 0:
            return "⚠️ No new transactions saved (possible duplicates)."

        return f"✅ Successfully saved {saved_count} transaction(s) to the database!"

    # -----------------------------------------------------------------------
    # Public: category management
    # -----------------------------------------------------------------------

    def create_new_category(self, name, cat_type):
        """Create a new category and refresh agent context."""
        result = add_category(name, cat_type)
        if result:
            self.refresh_context()
            return f"✅ Created new {cat_type} category: **{name}**"
        return f"⚠️ Category **{name}** already exists."

    # -----------------------------------------------------------------------
    # Public: reporting
    # -----------------------------------------------------------------------

    def get_summary(self, month=None, year=None):
        return get_monthly_summary(month, year)

    def get_detailed_items(self, month=None, year=None, category=None):
        return get_all_line_items(month, year, category)

    def generate_report_excel(self, month=None, year=None, category=None):
        items = get_all_line_items(month, year, category)
        if not items:
            return None
        return generate_excel_report(items, sheet_name="Expense Report")
