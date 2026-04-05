"""
processor.py — Multimodal File Processor for Personal Finance Tracker

Handles extraction and storage of data from PDF, Excel/CSV, Images, and Text.
Files are stored in ~/Documents/Expenses/{Month}/{Year}/ structure.
Text inputs are appended to ~/Documents/Expenses/TextInputExpense.xlsx.
"""

import os
import hashlib
from datetime import datetime

# ---------------------------------------------------------------------------
# Storage paths
# ---------------------------------------------------------------------------

UPLOAD_BASE_PATH = os.path.expanduser("~/Documents/Expenses")
TEXT_INPUT_FILE = os.path.join(UPLOAD_BASE_PATH, "TextInputExpense.xlsx")


# ---------------------------------------------------------------------------
# File Storage
# ---------------------------------------------------------------------------

def get_upload_folder():
    """
    Get the upload folder for the current month/year.
    Creates the folder if it doesn't exist.
    Returns: absolute path like ~/Documents/Expenses/March/2026/
    """
    now = datetime.now()
    month_name = now.strftime("%B")    # e.g., "March"
    year = now.strftime("%Y")          # e.g., "2026"
    folder = os.path.join(UPLOAD_BASE_PATH, month_name, year)
    os.makedirs(folder, exist_ok=True)
    return folder


def get_relative_storage_path():
    """Get the relative path string (Month/Year) for database storage."""
    now = datetime.now()
    return f"{now.strftime('%B')}/{now.strftime('%Y')}"


def save_uploaded_file(file_name, file_bytes):
    """
    Save an uploaded file to the Month/Year folder.
    Handles duplicate file names by adding a counter suffix.
    Returns: the full saved file path.
    """
    folder = get_upload_folder()
    file_path = os.path.join(folder, file_name)

    # Avoid overwriting existing files
    base, ext = os.path.splitext(file_name)
    counter = 1
    while os.path.exists(file_path):
        file_path = os.path.join(folder, f"{base}_{counter}{ext}")
        counter += 1

    with open(file_path, "wb") as f:
        f.write(file_bytes)

    return file_path


def compute_file_hash(file_bytes):
    """Compute SHA-256 hash for duplicate detection."""
    return hashlib.sha256(file_bytes).hexdigest()


# ---------------------------------------------------------------------------
# Text Input → Excel Log
# ---------------------------------------------------------------------------

def save_text_input_to_excel(date_str, amount, description, entry_type, category):
    """
    Append a text-input record to TextInputExpense.xlsx.
    Creates the file with headers if it doesn't exist.
    """
    import openpyxl

    os.makedirs(UPLOAD_BASE_PATH, exist_ok=True)

    if os.path.exists(TEXT_INPUT_FILE):
        wb = openpyxl.load_workbook(TEXT_INPUT_FILE)
        ws = wb.active
    else:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Text Input Expenses"
        headers = ["Date", "Amount (₹)", "Description", "Type", "Category"]
        ws.append(headers)
        # Bold headers
        for cell in ws[1]:
            cell.font = openpyxl.styles.Font(bold=True)

    ws.append([date_str, amount, description, entry_type, category])
    wb.save(TEXT_INPUT_FILE)


# ---------------------------------------------------------------------------
# PDF Extraction
# ---------------------------------------------------------------------------

def extract_text_from_pdf(file_bytes):
    """
    Extract text content from a PDF file.
    Uses pdfplumber for text-based PDFs.
    For scanned PDFs, returns empty string (handled by Claude Vision).
    """
    import pdfplumber
    import io

    text_content = []

    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                # Extract plain text
                page_text = page.extract_text()
                if page_text:
                    text_content.append(page_text)

                # Extract tables if present
                tables = page.extract_tables()
                for table in tables:
                    for row in table:
                        row_text = " | ".join(
                            [str(cell).strip() for cell in row if cell]
                        )
                        if row_text:
                            text_content.append(row_text)
    except Exception as e:
        return f"[PDF extraction error: {str(e)}]"

    return "\n".join(text_content)


# ---------------------------------------------------------------------------
# Excel / CSV Extraction
# ---------------------------------------------------------------------------

def extract_data_from_excel(file_bytes, file_name):
    """
    Extract data from an Excel or CSV file into a readable string.
    Returns the data as a formatted string for Claude to process.
    """
    import pandas as pd
    import io

    try:
        if file_name.lower().endswith(".csv"):
            df = pd.read_csv(io.BytesIO(file_bytes))
        else:
            df = pd.read_excel(io.BytesIO(file_bytes))

        # Return as formatted string
        return df.to_string(index=False)
    except Exception as e:
        return f"[Excel extraction error: {str(e)}]"


# ---------------------------------------------------------------------------
# Image Processing
# ---------------------------------------------------------------------------

def get_image_media_type(file_name):
    """Determine the media type from file extension."""
    ext = file_name.lower().rsplit(".", 1)[-1] if "." in file_name else ""
    media_types = {
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
        "gif": "image/gif",
        "webp": "image/webp",
    }
    return media_types.get(ext, "image/jpeg")


# ---------------------------------------------------------------------------
# Report Generation
# ---------------------------------------------------------------------------

def generate_excel_report(data, sheet_name="Report"):
    """
    Generate an Excel file from a list of dicts.
    Returns bytes that can be downloaded via Streamlit.
    """
    import pandas as pd
    from io import BytesIO

    df = pd.DataFrame(data)
    output = BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet_name)

    output.seek(0)
    return output.getvalue()
