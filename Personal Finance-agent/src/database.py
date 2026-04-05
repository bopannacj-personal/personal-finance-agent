"""
database.py — SQLite Database Layer for Personal Finance Tracker

Handles schema creation, default category seeding, and all CRUD operations.
Uses WAL mode, busy_timeout, retry logic, and RLock to prevent
"database is locked" errors.
"""

import sqlite3
import os
import hashlib
import threading
import time
import functools
import logging
from datetime import datetime, date
from contextlib import contextmanager

logger = logging.getLogger(__name__)

# Database file path (project root)
DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "finance_tracker.db",
)

# Default categories seeded on first run
DEFAULT_CATEGORIES = {
    "expense": [
        "Grocery",
        "Non-Grocery",
        "Coaching",
        "Healthcare",
        "Insurance",
        "Restaurant/Food",
    ],
    "investment": [
        "Mutual Funds",
        "Stocks/Equity",
        "Fixed/Recurring Deposits",
        "PPF/NPS",
        "Gold",
        "Real Estate",
    ],
}

# RLock allows the same thread to re-acquire (prevents deadlocks in nested calls)
_db_lock = threading.RLock()

# WAL mode only needs to be set once per database file, not every connection
_wal_configured = False


# ---------------------------------------------------------------------------
# Retry decorator for database lock resilience
# ---------------------------------------------------------------------------

def retry_on_lock(max_retries=3, base_delay=0.1):
    """
    Decorator that retries a function on sqlite3.OperationalError
    (e.g., 'database is locked') with exponential backoff.
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            last_error = None
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except sqlite3.OperationalError as e:
                    last_error = e
                    if "locked" in str(e).lower() and attempt < max_retries:
                        delay = base_delay * (2 ** attempt)  # 0.1s, 0.2s, 0.4s
                        logger.warning(
                            f"DB locked on {func.__name__} (attempt {attempt + 1}/{max_retries + 1}), "
                            f"retrying in {delay:.1f}s..."
                        )
                        time.sleep(delay)
                    else:
                        raise
            raise last_error
        return wrapper
    return decorator


# ---------------------------------------------------------------------------
# Connection helper with context manager
# ---------------------------------------------------------------------------

@contextmanager
def get_connection():
    """
    Context manager for database connections.
    - 30-second timeout to wait for SQLite-level locks
    - busy_timeout PRAGMA as an additional safety net
    - WAL mode configured once on first use
    - Automatically closes connection on exit
    """
    global _wal_configured

    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")  # 30-second busy wait at SQLite level

    if not _wal_configured:
        conn.execute("PRAGMA journal_mode=WAL")
        _wal_configured = True

    try:
        yield conn
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Schema & Initialization
# ---------------------------------------------------------------------------

_initialized = False

def initialize_database():
    """Create tables and seed default categories if they don't exist."""
    global _initialized
    if _initialized:
        return

    with _db_lock:
        with get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS categories (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    name        TEXT UNIQUE NOT NULL,
                    type        TEXT NOT NULL CHECK(type IN ('expense', 'investment')),
                    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS bills (
                    bill_id      TEXT PRIMARY KEY,
                    bill_date    TEXT NOT NULL,
                    vendor       TEXT,
                    total_amount REAL NOT NULL,
                    source_type  TEXT NOT NULL CHECK(source_type IN ('text', 'pdf', 'excel', 'image')),
                    file_hash    TEXT,
                    file_name    TEXT,
                    file_path    TEXT,
                    created_at   DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS line_items (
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
                )
            """)

            # Seed default categories
            for cat_type, categories in DEFAULT_CATEGORIES.items():
                for cat_name in categories:
                    cursor.execute(
                        "INSERT OR IGNORE INTO categories (name, type) VALUES (?, ?)",
                        (cat_name, cat_type),
                    )

            conn.commit()
        _initialized = True


# ---------------------------------------------------------------------------
# Category Operations
# ---------------------------------------------------------------------------

def get_all_categories():
    """Return all categories as a list of dicts."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, name, type FROM categories ORDER BY type, name"
        ).fetchall()
        return [dict(row) for row in rows]


def get_category_by_name(name):
    """Find a category by name (case-insensitive). Returns dict or None."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, name, type FROM categories WHERE LOWER(name) = LOWER(?)",
            (name,),
        ).fetchone()
        return dict(row) if row else None


@retry_on_lock()
def add_category(name, cat_type):
    """Add a new category. Returns the category dict, or None if duplicate."""
    with _db_lock:
        with get_connection() as conn:
            try:
                conn.execute(
                    "INSERT INTO categories (name, type) VALUES (?, ?)",
                    (name, cat_type),
                )
                conn.commit()
            except sqlite3.IntegrityError:
                return None
    return get_category_by_name(name)


# ---------------------------------------------------------------------------
# Duplicate Detection
# ---------------------------------------------------------------------------

def compute_file_hash(file_bytes):
    """Compute SHA-256 hash of file bytes for duplicate detection."""
    return hashlib.sha256(file_bytes).hexdigest()


def check_duplicate_file(file_hash):
    """Check if a file with this hash has already been processed."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT bill_id, vendor, total_amount FROM bills WHERE file_hash = ?",
            (file_hash,),
        ).fetchone()
        return dict(row) if row else None


def check_duplicate_text(bill_date, amount, vendor):
    """Check for duplicate text entry: same date + amount + vendor."""
    with get_connection() as conn:
        row = conn.execute(
            """SELECT bill_id FROM bills
               WHERE bill_date = ? AND total_amount = ?
                 AND LOWER(vendor) = LOWER(?)
                 AND source_type = 'text'""",
            (bill_date, amount, vendor),
        ).fetchone()
        return dict(row) if row else None


# ---------------------------------------------------------------------------
# Bill & Line Item Operations
# ---------------------------------------------------------------------------

def generate_bill_id(source_type, vendor=None):
    """Generate a unique bill ID like 'DMART-TEXT-20260328143022'."""
    prefix = (vendor or "BILL").upper().replace(" ", "")[:6]
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    return f"{prefix}-{source_type.upper()}-{timestamp}"


@retry_on_lock()
def save_bill(bill_id, bill_date, vendor, total_amount, source_type,
              file_hash=None, file_name=None, file_path=None):
    """Insert a new bill record."""
    with _db_lock:
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO bills
                   (bill_id, bill_date, vendor, total_amount, source_type,
                    file_hash, file_name, file_path)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (bill_id, bill_date, vendor, total_amount, source_type,
                 file_hash, file_name, file_path),
            )
            conn.commit()


@retry_on_lock()
def save_line_item(bill_id, category_id, entry_type, description, amount,
                   confidence_score=None, confirmed=0):
    """Insert a line item linked to a bill. Returns the item_id."""
    with _db_lock:
        with get_connection() as conn:
            cursor = conn.execute(
                """INSERT INTO line_items
                   (bill_id, category_id, entry_type, description, amount,
                    confidence_score, confirmed)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (bill_id, category_id, entry_type, description, amount,
                 confidence_score, confirmed),
            )
            item_id = cursor.lastrowid
            conn.commit()
            return item_id


@retry_on_lock()
def confirm_line_item(item_id):
    """Mark a line item as confirmed by the user."""
    with _db_lock:
        with get_connection() as conn:
            conn.execute(
                "UPDATE line_items SET confirmed = 1 WHERE item_id = ?", (item_id,)
            )
            conn.commit()


@retry_on_lock()
def confirm_bill_items(bill_id):
    """Confirm all line items for a given bill."""
    with _db_lock:
        with get_connection() as conn:
            conn.execute(
                "UPDATE line_items SET confirmed = 1 WHERE bill_id = ?", (bill_id,)
            )
            conn.commit()


# ---------------------------------------------------------------------------
# Reporting & Queries
# ---------------------------------------------------------------------------

def get_monthly_summary(month=None, year=None):
    """
    Get expense/investment summary for a month, grouped by category.
    Handles both dd/mm/yyyy and yyyy-mm-dd date formats.
    """
    if month is None:
        month = date.today().month
    if year is None:
        year = date.today().year

    month_str = f"{month:02d}"
    year_str = str(year)

    with get_connection() as conn:
        rows = conn.execute("""
            SELECT c.name   AS category,
                   c.type   AS category_type,
                   SUM(li.amount) AS total_amount,
                   COUNT(li.item_id) AS item_count
            FROM line_items li
            JOIN categories c ON li.category_id = c.id
            JOIN bills b      ON li.bill_id     = b.bill_id
            WHERE li.confirmed = 1
              AND (
                    (SUBSTR(b.bill_date, 4, 2) = ? AND SUBSTR(b.bill_date, 7, 4) = ?)
                 OR (SUBSTR(b.bill_date, 1, 4) = ? AND SUBSTR(b.bill_date, 6, 2) = ?)
              )
            GROUP BY c.name, c.type
            ORDER BY c.type, total_amount DESC
        """, (month_str, year_str, year_str, month_str)).fetchall()
        return [dict(row) for row in rows]


def get_all_line_items(month=None, year=None, category=None, entry_type=None):
    """Get all confirmed line items with optional filters."""
    with get_connection() as conn:
        query = """
            SELECT li.item_id, li.bill_id, c.name AS category,
                   c.type AS category_type, li.entry_type,
                   li.description, li.amount, li.confidence_score,
                   li.confirmed, b.bill_date, b.vendor,
                   b.source_type, b.file_name
            FROM line_items li
            JOIN categories c ON li.category_id = c.id
            JOIN bills b      ON li.bill_id     = b.bill_id
            WHERE li.confirmed = 1
        """
        params = []

        if month and year:
            month_str = f"{month:02d}"
            year_str = str(year)
            query += """ AND (
                (SUBSTR(b.bill_date, 4, 2) = ? AND SUBSTR(b.bill_date, 7, 4) = ?)
                OR (SUBSTR(b.bill_date, 1, 4) = ? AND SUBSTR(b.bill_date, 6, 2) = ?)
            )"""
            params.extend([month_str, year_str, year_str, month_str])

        if category:
            query += " AND LOWER(c.name) = LOWER(?)"
            params.append(category)

        if entry_type:
            query += " AND li.entry_type = ?"
            params.append(entry_type)

        query += " ORDER BY b.bill_date DESC, li.item_id DESC"

        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def get_total_spend(month=None, year=None):
    """Get total confirmed spend for a month (expenses only)."""
    summary = get_monthly_summary(month, year)
    return sum(
        row["total_amount"]
        for row in summary
        if row["category_type"] == "expense"
    )
