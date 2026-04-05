"""
app.py — Streamlit Web Interface for Personal Finance Tracker

Layout: Sidebar (settings + dashboard + upload) | Main (chat interface)
Features:
  • Switch between Gemini (free) and Claude API via dropdown
  • Chat with the AI agent for expense recording, category creation, reports
  • File upload (PDF, Excel, Image)
  • Current month summary in sidebar
  • Downloadable Excel reports
"""

import streamlit as st
import os
import sys
from datetime import datetime, date

# ---------------------------------------------------------------------------
# Project path setup
# ---------------------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.database import initialize_database, get_monthly_summary, get_all_categories
from src.processor import (
    extract_text_from_pdf,
    extract_data_from_excel,
    get_image_media_type,
    compute_file_hash,
    generate_excel_report,
)
from agents.chat_agent import ChatAgent, PROVIDER_GEMINI, PROVIDER_CLAUDE

# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="💰 Personal Finance Tracker",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    /* ===== BASE / MAIN BACKGROUND ===== */
    .stApp {
        background-color: #F5F6FA !important;
        font-family: 'Inter', sans-serif;
        color: #1A1A2E;
    }

    /* ===== SIDEBAR ===== */
    section[data-testid="stSidebar"] {
        background-color: #FFFFFF !important;
        border-right: 1px solid #E8ECF4;
    }
    section[data-testid="stSidebar"] .stMarkdown,
    section[data-testid="stSidebar"] .stMarkdown p,
    section[data-testid="stSidebar"] label {
        color: #1A1A2E !important;
    }

    /* ===== CHAT MESSAGES ===== */
    .stChatMessage {
        background: #FFFFFF !important;
        border: 1px solid #E8ECF4 !important;
        border-radius: 12px !important;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
    }
    .stChatMessage p, .stChatMessage li, .stChatMessage span {
        color: #1A1A2E !important;
    }

    /* ===== METRIC CARDS ===== */
    [data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #E8ECF4;
        border-radius: 12px;
        padding: 16px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
    }
    [data-testid="stMetric"] label {
        color: #7C8DB5 !important;
        font-size: 0.85em;
        font-weight: 500;
    }
    [data-testid="stMetric"] [data-testid="stMetricValue"] {
        color: #1A1A2E !important;
        font-weight: 700;
    }

    /* ===== PRIMARY BUTTONS ===== */
    .stButton > button[kind="primary"] {
        border-radius: 10px;
        background: linear-gradient(135deg, #4C7BF4 0%, #6B9BFF 100%);
        color: white !important;
        border: none;
        font-weight: 600;
        padding: 8px 20px;
        transition: all 0.3s ease;
        box-shadow: 0 4px 12px rgba(76, 123, 244, 0.3);
    }
    .stButton > button[kind="primary"]:hover {
        transform: translateY(-1px);
        box-shadow: 0 6px 20px rgba(76, 123, 244, 0.4);
        background: linear-gradient(135deg, #3A6AE3 0%, #5A8AEE 100%);
    }

    /* ===== REGULAR BUTTONS ===== */
    .stButton > button {
        border-radius: 10px;
        border: 1px solid #E8ECF4;
        background: #FFFFFF;
        color: #1A1A2E !important;
        font-weight: 500;
        transition: all 0.3s ease;
        box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
    }
    .stButton > button:hover {
        background: #F0F4FF;
        border-color: #4C7BF4;
        transform: translateY(-1px);
        box-shadow: 0 4px 12px rgba(76, 123, 244, 0.15);
    }

    /* ===== PREVIEW CARD (Confirm transactions) ===== */
    .preview-card {
        background: #F0F9F1;
        border: 1px solid #C8E6C9;
        border-radius: 12px;
        padding: 16px 20px;
        margin: 8px 0;
        color: #1A1A2E;
        box-shadow: 0 2px 6px rgba(76, 175, 80, 0.08);
    }
    .preview-card strong {
        color: #2E7D32;
    }

    /* ===== SUMMARY CARD ===== */
    .summary-card {
        background: #FFFFFF;
        border: 1px solid #E8ECF4;
        border-radius: 12px;
        padding: 14px 18px;
        margin: 6px 0;
        color: #1A1A2E;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.04);
        transition: all 0.2s ease;
    }
    .summary-card:hover {
        border-color: #4C7BF4;
        box-shadow: 0 4px 12px rgba(76, 123, 244, 0.1);
    }
    .summary-card strong {
        color: #1A1A2E;
        font-weight: 600;
    }

    /* ===== FEATURED CARD (blue gradient like Figma's Total Revenue) ===== */
    .featured-card {
        background: linear-gradient(135deg, #4C7BF4 0%, #6B9BFF 100%);
        border: none;
        border-radius: 14px;
        padding: 20px;
        margin: 8px 0;
        color: white;
        box-shadow: 0 6px 20px rgba(76, 123, 244, 0.3);
    }
    .featured-card strong, .featured-card span {
        color: white !important;
    }

    /* ===== PROVIDER BADGES ===== */
    .provider-badge {
        display: inline-block;
        padding: 4px 14px;
        border-radius: 20px;
        font-size: 0.75em;
        font-weight: 600;
        letter-spacing: 0.5px;
    }
    .provider-gemini {
        background: #E8F0FE;
        border: 1px solid #D2E3FC;
        color: #1967D2;
    }
    .provider-claude {
        background: #FFF3E6;
        border: 1px solid #FFE0B2;
        color: #E65100;
    }

    /* ===== HIDE STREAMLIT CHROME ===== */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}

    /* ===== TITLE ===== */
    .main-title {
        text-align: center;
        font-size: 1.8em;
        font-weight: 700;
        color: #1A1A2E;
        margin-bottom: 0;
    }
    .main-title-icon {
        background: linear-gradient(135deg, #4C7BF4, #6B9BFF);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    .sub-title {
        text-align: center;
        color: #7C8DB5;
        font-size: 0.85em;
        margin-top: 4px;
    }

    /* ===== SIDEBAR SECTION HEADERS ===== */
    .sidebar-header {
        font-size: 0.75em;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 1.5px;
        color: #7C8DB5;
        margin-top: 16px;
        margin-bottom: 8px;
    }

    /* ===== INPUT FIELDS ===== */
    .stTextInput input, .stSelectbox select {
        background: #FFFFFF !important;
        border: 1px solid #E8ECF4 !important;
        border-radius: 10px !important;
        color: #1A1A2E !important;
    }
    .stTextInput input:focus, .stSelectbox select:focus {
        border-color: #4C7BF4 !important;
        box-shadow: 0 0 0 2px rgba(76, 123, 244, 0.15) !important;
    }

    /* ===== CHAT INPUT ===== */
    .stChatInput {
        border-color: #E8ECF4 !important;
    }
    .stChatInput textarea {
        color: #1A1A2E !important;
    }

    /* ===== FILE UPLOADER ===== */
    [data-testid="stFileUploader"] {
        background: #FFFFFF;
        border: 2px dashed #D2E3FC;
        border-radius: 12px;
        padding: 12px;
    }
    [data-testid="stFileUploader"]:hover {
        border-color: #4C7BF4;
    }

    /* ===== EXPANDER ===== */
    .streamlit-expanderHeader {
        background: #FFFFFF !important;
        border: 1px solid #E8ECF4 !important;
        border-radius: 10px !important;
        color: #1A1A2E !important;
        font-weight: 500;
    }

    /* ===== DOWNLOAD BUTTON ===== */
    .stDownloadButton > button {
        background: #F0F4FF !important;
        color: #4C7BF4 !important;
        border: 1px solid #D2E3FC !important;
        border-radius: 10px;
        font-weight: 600;
    }
    .stDownloadButton > button:hover {
        background: #4C7BF4 !important;
        color: white !important;
    }

    /* ===== ALERTS / INFO BOXES ===== */
    .stAlert {
        border-radius: 10px !important;
    }

    /* ===== DIVIDER ===== */
    hr {
        border-color: #E8ECF4 !important;
    }

    /* ===== POSITIVE/NEGATIVE INDICATORS ===== */
    .positive-change {
        color: #34C759;
        font-weight: 600;
    }
    .negative-change {
        color: #FF3B30;
        font-weight: 600;
    }

    /* ===== SCROLLBAR (subtle) ===== */
    ::-webkit-scrollbar {
        width: 6px;
    }
    ::-webkit-scrollbar-track {
        background: #F5F6FA;
    }
    ::-webkit-scrollbar-thumb {
        background: #D1D5DB;
        border-radius: 3px;
    }
    ::-webkit-scrollbar-thumb:hover {
        background: #9CA3AF;
    }

</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Initialize database
# ---------------------------------------------------------------------------
initialize_database()


# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------
if "agent" not in st.session_state:
    st.session_state.agent = ChatAgent()
if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending" not in st.session_state:
    st.session_state.pending = None
if "pending_file" not in st.session_state:
    st.session_state.pending_file = None
if "api_key_saved" not in st.session_state:
    st.session_state.api_key_saved = False


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        '<p class="main-title">💰 Finance Tracker</p>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<p class="sub-title">AI-Powered • Local • Private</p>',
        unsafe_allow_html=True,
    )
    st.markdown("---")

    # ---- AI Provider Settings ----
    st.markdown('<p class="sidebar-header">⚙️ AI Provider</p>', unsafe_allow_html=True)

    provider_map = {"🟢 Gemini (Free)": PROVIDER_GEMINI, "🟠 Claude (API Key)": PROVIDER_CLAUDE}
    selected_label = st.selectbox(
        "Choose AI Provider",
        options=list(provider_map.keys()),
        index=0,
        label_visibility="collapsed",
    )
    provider = provider_map[selected_label]

    # API Key input
    key_label = "Gemini API Key" if provider == PROVIDER_GEMINI else "Claude API Key"
    key_help = (
        "Get free at aistudio.google.com/apikey"
        if provider == PROVIDER_GEMINI
        else "Get at console.anthropic.com → API Keys"
    )
    api_key = st.text_input(
        key_label,
        type="password",
        help=key_help,
        placeholder="Paste your API key here...",
    )

    if api_key:
        agent = st.session_state.agent
        if (
            not agent.is_ready()
            or agent.provider != provider
            or agent.api_key != api_key
        ):
            agent.switch_provider(provider, api_key)
            if agent.is_ready():
                badge_class = "provider-gemini" if provider == PROVIDER_GEMINI else "provider-claude"
                badge_name = "GEMINI" if provider == PROVIDER_GEMINI else "CLAUDE"
                model_name = "Gemini 2.0 Flash" if provider == PROVIDER_GEMINI else "Claude Sonnet 4.6"
                st.markdown(
                    f'<span class="provider-badge {badge_class}">✓ {badge_name} CONNECTED</span>',
                    unsafe_allow_html=True,
                )
                st.caption(f"🤖 Model: **{model_name}**")
                st.session_state.api_key_saved = True
            elif agent.error_message:
                st.error(agent.error_message)
    elif not st.session_state.api_key_saved:
        st.info(f"Enter your {key_label} to start chatting.")

    st.markdown("---")

    # ---- Current Month Summary ----
    now = datetime.now()
    month_name = now.strftime("%B %Y")
    st.markdown(f'<p class="sidebar-header">📊 {month_name}</p>', unsafe_allow_html=True)

    summary = get_monthly_summary()
    if summary:
        expenses = [s for s in summary if s["category_type"] == "expense"]
        investments = [s for s in summary if s["category_type"] == "investment"]

        if expenses:
            total_exp = sum(s["total_amount"] for s in expenses)
            st.markdown(f"**💸 Expenses: ₹{total_exp:,.2f}**")
            for s in expenses:
                st.markdown(
                    f'<div class="summary-card">'
                    f'<strong>{s["category"]}</strong><br>'
                    f'₹{s["total_amount"]:,.2f} · {s["item_count"]} items'
                    f"</div>",
                    unsafe_allow_html=True,
                )

        if investments:
            total_inv = sum(s["total_amount"] for s in investments)
            st.markdown(f"**📈 Investments: ₹{total_inv:,.2f}**")
            for s in investments:
                st.markdown(
                    f'<div class="summary-card">'
                    f'<strong>{s["category"]}</strong><br>'
                    f'₹{s["total_amount"]:,.2f} · {s["item_count"]} items'
                    f"</div>",
                    unsafe_allow_html=True,
                )

        if not expenses and not investments:
            st.info("No transactions this month yet.")
    else:
        st.info("No transactions yet. Start by typing an expense!")

    st.markdown("---")

    # ---- File Upload ----
    st.markdown('<p class="sidebar-header">📎 Upload File</p>', unsafe_allow_html=True)
    uploaded_file = st.file_uploader(
        "PDF, Excel, CSV, or Image",
        type=["pdf", "xlsx", "xls", "csv", "jpg", "jpeg", "png", "webp"],
        help="Upload a bill, receipt, bank statement, or expense sheet",
        label_visibility="collapsed",
    )

    if uploaded_file is not None:
        if st.button("🚀 Process File", use_container_width=True):
            agent = st.session_state.agent
            if not agent.is_ready():
                st.warning("Please enter your API key first.")
            else:
                file_bytes = uploaded_file.read()
                file_name = uploaded_file.name
                file_ext = file_name.lower().rsplit(".", 1)[-1]

                with st.spinner("Processing file..."):
                    if file_ext in ("jpg", "jpeg", "png", "webp", "gif"):
                        media_type = get_image_media_type(file_name)
                        result = agent.process_image(
                            "Extract and categorize all expenses from this receipt/bill.",
                            file_bytes,
                            media_type,
                        )
                        source_type = "image"

                    elif file_ext == "pdf":
                        text = extract_text_from_pdf(file_bytes)
                        if text and len(text.strip()) > 20:
                            result = agent.process_message(
                                "Process and categorize these expenses.",
                                file_content=text,
                                file_type="PDF",
                            )
                        else:
                            media_type = "image/png"
                            result = agent.process_image(
                                "This is a scanned PDF. Extract and categorize expenses.",
                                file_bytes,
                                media_type,
                            )
                        source_type = "pdf"

                    elif file_ext in ("xlsx", "xls", "csv"):
                        text = extract_data_from_excel(file_bytes, file_name)
                        result = agent.process_message(
                            "Process and categorize these expenses.",
                            file_content=text,
                            file_type="Excel/CSV",
                        )
                        source_type = "excel"
                    else:
                        result = {"intent": "error", "message": f"Unsupported: {file_ext}"}
                        source_type = "text"

                if result.get("intent") == "record_expense" and result.get("transactions"):
                    st.session_state.pending = result
                    st.session_state.pending_file = {
                        "bytes": file_bytes,
                        "name": file_name,
                        "source_type": source_type,
                    }
                    st.session_state.messages.append(
                        {"role": "assistant", "content": result.get("message", "File processed.")}
                    )
                    st.rerun()
                elif result.get("intent") == "error":
                    st.error(result["message"])
                else:
                    st.session_state.messages.append(
                        {"role": "assistant", "content": result.get("message", "File processed.")}
                    )
                    st.rerun()

    st.markdown("---")

    # ---- Download Report ----
    st.markdown('<p class="sidebar-header">📥 Download</p>', unsafe_allow_html=True)
    if st.button("Generate Excel Report", use_container_width=True):
        agent = st.session_state.agent
        excel_bytes = agent.generate_report_excel()
        if excel_bytes:
            st.download_button(
                label="⬇️ Download Excel",
                data=excel_bytes,
                file_name=f"expense_report_{month_name.replace(' ', '_')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        else:
            st.warning("No data to export yet.")

    # ---- Categories ----
    with st.expander("🏷️ Categories"):
        cats = get_all_categories()
        expense_cats = [c["name"] for c in cats if c["type"] == "expense"]
        invest_cats = [c["name"] for c in cats if c["type"] == "investment"]
        st.markdown("**Expense:** " + ", ".join(expense_cats))
        st.markdown("**Investment:** " + ", ".join(invest_cats))


# ---------------------------------------------------------------------------
# Main: Chat Interface
# ---------------------------------------------------------------------------
st.markdown(
    '<p class="main-title">💬 Chat with your Finance Agent</p>',
    unsafe_allow_html=True,
)
st.markdown(
    '<p class="sub-title">Type an expense, ask a question, or request a report</p>',
    unsafe_allow_html=True,
)
st.markdown("")

# ---- Display chat history ----
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ---- Display pending transactions (preview → confirm) ----
if st.session_state.pending:
    result = st.session_state.pending
    transactions = result.get("transactions", [])

    if transactions:
        with st.chat_message("assistant"):
            st.markdown("### 📋 Preview — Please Confirm")

            for i, txn in enumerate(transactions):
                confidence = txn.get("confidence", 0)
                conf_color = (
                    "🟢" if confidence >= 0.8 else "🟡" if confidence >= 0.5 else "🔴"
                )

                st.markdown(
                    f"""<div class="preview-card">
                    <strong>#{i + 1}</strong>&nbsp;
                    📅 {txn.get('date', 'N/A')} &nbsp;|&nbsp;
                    🏪 {txn.get('vendor', 'Unknown')} &nbsp;|&nbsp;
                    💰 ₹{txn.get('amount', 0):,.2f}<br>
                    📝 {txn.get('description', '')}<br>
                    🏷️ <strong>{txn.get('category', 'Unknown')}</strong>
                    ({txn.get('entry_type', 'expense')}) &nbsp;
                    {conf_color} {confidence * 100:.0f}% confidence
                    </div>""",
                    unsafe_allow_html=True,
                )

                if txn.get("needs_clarification"):
                    st.warning(
                        f"⚠️ Low confidence for item #{i + 1}. "
                        f"Please confirm or type a correction."
                    )

            col1, col2, col3 = st.columns([1, 1, 2])

            with col1:
                if st.button("✅ Confirm All", use_container_width=True, type="primary"):
                    agent = st.session_state.agent
                    pf = st.session_state.pending_file

                    if pf:
                        msg = agent.save_transactions(
                            transactions,
                            source_type=pf["source_type"],
                            file_bytes=pf["bytes"],
                            file_name=pf["name"],
                        )
                    else:
                        msg = agent.save_transactions(transactions, source_type="text")

                    st.session_state.messages.append({"role": "assistant", "content": msg})
                    st.session_state.pending = None
                    st.session_state.pending_file = None
                    st.rerun()

            with col2:
                if st.button("❌ Cancel", use_container_width=True):
                    st.session_state.messages.append(
                        {"role": "assistant", "content": "🚫 Transaction cancelled."}
                    )
                    st.session_state.pending = None
                    st.session_state.pending_file = None
                    st.rerun()


# ---------------------------------------------------------------------------
# Chat input
# ---------------------------------------------------------------------------
if prompt := st.chat_input("💬 Type an expense, ask a question, or request a report..."):
    # Add user message
    st.session_state.messages.append({"role": "user", "content": prompt})

    with st.chat_message("user"):
        st.markdown(prompt)

    # Check if agent is ready
    agent = st.session_state.agent
    if not agent.is_ready():
        err_msg = "⚠️ Please enter your API key in the sidebar to start chatting."
        st.session_state.messages.append({"role": "assistant", "content": err_msg})
        with st.chat_message("assistant"):
            st.warning(err_msg)
    else:
        # Process with agent
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                result = agent.process_message(prompt)

            intent = result.get("intent", "conversation")

            if intent == "record_expense" and result.get("transactions"):
                st.session_state.pending = result
                st.session_state.pending_file = None
                st.session_state.messages.append(
                    {"role": "assistant", "content": result.get("message", "Expense detected.")}
                )
                st.rerun()

            elif intent == "create_category":
                cat_name = result.get("category_name", "")
                cat_type = result.get("category_type", "expense")
                msg = agent.create_new_category(cat_name, cat_type)
                st.markdown(msg)
                st.session_state.messages.append({"role": "assistant", "content": msg})

            elif intent == "report":
                month = result.get("month", datetime.now().month)
                year = result.get("year", datetime.now().year)
                summary = agent.get_summary(month, year)

                if summary:
                    report_msg = f"### 📊 Summary for {datetime(year, month, 1).strftime('%B %Y')}\n\n"
                    total_exp = 0
                    total_inv = 0

                    report_msg += "| Category | Type | Amount (₹) | Items |\n"
                    report_msg += "|:---|:---|---:|---:|\n"

                    for s in summary:
                        report_msg += (
                            f"| {s['category']} | {s['category_type']} "
                            f"| ₹{s['total_amount']:,.2f} | {s['item_count']} |\n"
                        )
                        if s["category_type"] == "expense":
                            total_exp += s["total_amount"]
                        else:
                            total_inv += s["total_amount"]

                    report_msg += f"\n**Total Expenses:** ₹{total_exp:,.2f}\n"
                    report_msg += f"**Total Investments:** ₹{total_inv:,.2f}\n"

                    st.markdown(report_msg)
                    st.session_state.messages.append({"role": "assistant", "content": report_msg})

                    excel_bytes = agent.generate_report_excel(month, year)
                    if excel_bytes:
                        st.download_button(
                            label="📥 Download as Excel",
                            data=excel_bytes,
                            file_name=f"report_{month}_{year}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        )
                else:
                    msg = result.get("message", "No data found for this period.")
                    st.markdown(msg)
                    st.session_state.messages.append({"role": "assistant", "content": msg})

            elif intent == "error":
                st.error(result["message"])
                st.session_state.messages.append(
                    {"role": "assistant", "content": result["message"]}
                )

            else:
                msg = result.get("message", "I'm here to help!")
                st.markdown(msg)
                st.session_state.messages.append({"role": "assistant", "content": msg})
