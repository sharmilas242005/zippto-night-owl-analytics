"""Enterprise design system, SVG icons, and CSS tokens for Zippto Night Owl.

Palette: Bloomberg / Stripe / modern enterprise SaaS corporate theme.
Light analytical canvas (#F8FAFC) + deep navy sidebar (#101C2C) + royal blue (#2563EB).
"""

from __future__ import annotations

import streamlit as st

PALETTE = {
    "bg": "#F8FAFC",
    "sidebar_bg": "#101C2C",
    "sidebar_secondary": "#1D3557",
    "primary": "#2563EB",
    "secondary_blue": "#3B82F6",
    "teal": "#0F766E",
    "text_main": "#172033",
    "text_muted": "#64748B",
    "card_bg": "#FFFFFF",
    "border": "#E2E8F0",
    "positive": "#0F766E",
    "negative": "#DC2626",
    "warning": "#D97706",
    "neutral": "#64748B",
    "neutral_light": "#94A3B8",
    "night": "#1D3557",
    "day": "#3B82F6",
    "cities": {
        "Bengaluru": "#2563EB",
        "Mumbai": "#0F766E",
        "Gurugram": "#D97706",
        "Hyderabad": "#64748B",
    },
}


def svg_icon(name: str, color: str = "currentColor", size: int = 16) -> str:
    """Crisp Lucide-style inline SVG icons (zero external CDN dependency)."""
    paths = {
        "orders": '<path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z"/><path d="M3 6h18"/><path d="M16 10a4 4 0 0 1-8 0"/>',
        "revenue": '<path d="M12 2v20"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>',
        "margin": '<path d="M3 3v18h18"/><path d="m19 9-5 5-4-4-3 3"/>',
        "moon": '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
        "flask": '<path d="M10 2v7.31"/><path d="M14 9.3V1.99"/><path d="M8.5 2h7"/><path d="M14 9.3a6.5 6.5 0 1 1-4 0"/><path d="M5.52 16h12.96"/>',
        "overview": '<rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/>',
        "shield": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>',
        "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
        "building": '<rect width="16" height="20" x="4" y="2" rx="2"/><path d="M9 22v-4h6v4"/><path d="M8 6h.01"/><path d="M16 6h.01"/><path d="M12 6h.01"/><path d="M12 10h.01"/><path d="M12 14h.01"/><path d="M16 10h.01"/><path d="M16 14h.01"/><path d="M8 10h.01"/><path d="M8 14h.01"/>',
        "wallet": '<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>',
        "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
        "trending": '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/>',
        "terminal": '<path d="m4 17 6-6-6-6"/><path d="M12 19h8"/>',
        "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
        "check": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="m9 11 3 3L22 4"/>',
        "calendar": '<rect width="18" height="18" x="3" y="4" rx="2"/><line x1="16" x2="16" y1="2" y2="6"/><line x1="8" x2="8" y1="2" y2="6"/><line x1="3" x2="21" y1="10" y2="10"/>',
        "database": '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/>',
        "percent": '<line x1="19" x2="5" y1="5" y2="19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/>',
        "arrow_right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
        "chat": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
        "owl": '<path d="M12 3c-4.5 0-7 3.2-7 8 0 4.5 2.5 9 7 10 4.5-1 7-5.5 7-10 0-4.8-2.5-8-7-8Z"/><circle cx="9.2" cy="10.2" r="1.4"/><circle cx="14.8" cy="10.2" r="1.4"/><path d="m10.8 13 1.2 1.5 1.2-1.5"/>',
    }
    body = paths.get(name, paths["overview"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round" style="display:block;flex-shrink:0;">'
        f"{body}</svg>"
    )


def inject_global_css() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        /* ---- Base Canvas & Typography ---- */
        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            color: #172033;
        }
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
            background-color: #F8FAFC !important;
            color: #172033 !important;
        }
        header[data-testid="stHeader"] {
            background: rgba(248, 250, 252, 0.85) !important;
            backdrop-filter: blur(8px);
            border-bottom: 1px solid #E2E8F0;
        }
        .block-container {
            padding-top: 1.75rem !important;
            padding-bottom: 3rem !important;
            padding-left: 2.2rem !important;
            padding-right: 2.2rem !important;
            max-width: 1420px !important;
        }
        h1, h2, h3, h4 {
            color: #172033 !important;
            letter-spacing: -0.025em;
            font-weight: 700 !important;
        }
        p, li, label, span {
            color: #172033;
        }
        [data-testid="stCaptionContainer"] p {
            color: #64748B !important;
            font-size: 0.8rem !important;
        }

        /* ---- Deep Navy Enterprise Sidebar ---- */
        section[data-testid="stSidebar"] {
            background-color: #101C2C !important;
            border-right: 1px solid #1D3557 !important;
            min-width: 278px !important;
            max-width: 292px !important;
        }
        section[data-testid="stSidebar"] > div:first-child {
            padding-top: 1.05rem !important;
            padding-left: 0.9rem !important;
            padding-right: 0.9rem !important;
        }
        /* Targeted sidebar text color (never wildcard `*` — avoids white text inside white inputs!) */
        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] span {
            color: #E2E8F0;
        }
        section[data-testid="stSidebar"] label p {
            color: #94A3B8 !important;
            font-size: 0.72rem !important;
            font-weight: 600 !important;
            text-transform: uppercase !important;
            letter-spacing: 0.055em !important;
        }
        section[data-testid="stSidebar"] hr {
            border-color: rgba(148, 163, 184, 0.16) !important;
            margin: 0.8rem 0 !important;
        }
        /* Hide default Streamlit page nav (we render custom numbered nav) */
        [data-testid="stSidebarNav"] {
            display: none !important;
        }
        /* Sidebar Brand Wordmark */
        .zno-sb-brand {
            display: flex;
            align-items: center;
            gap: 0.65rem;
            padding: 0.55rem 0.5rem 0.85rem 0.45rem;
            border-bottom: 1px solid rgba(148, 163, 184, 0.16);
            margin-bottom: 0.7rem;
        }
        .zno-sb-logo {
            width: 34px;
            height: 34px;
            border-radius: 9px;
            background: #2563EB;
            display: flex;
            align-items: center;
            justify-content: center;
            box-shadow: 0 2px 8px rgba(37, 99, 235, 0.35);
            flex-shrink: 0;
        }
        .zno-sb-wordmark {
            font-size: 0.96rem;
            font-weight: 800;
            letter-spacing: 0.02em;
            color: #FFFFFF !important;
            line-height: 1.1;
        }
        .zno-sb-sub {
            font-size: 0.68rem;
            color: #94A3B8 !important;
            letter-spacing: 0.03em;
            margin-top: 0.12rem;
        }
        .zno-sb-section {
            font-size: 0.66rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.09em;
            color: #64748B !important;
            padding: 0.35rem 0.5rem 0.25rem 0.5rem;
            margin-top: 0.15rem;
        }
        /* Sidebar Navigation Links */
        section[data-testid="stSidebar"] [data-testid="stPageLink"] {
            margin-bottom: 0.14rem !important;
        }
        section[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] {
            border-radius: 8px !important;
            padding: 0.42rem 0.65rem !important;
            border: 1px solid transparent !important;
            transition: background-color 0.14s ease, border-color 0.14s ease !important;
            min-height: 35px !important;
        }
        section[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] p {
            color: #CBD5E1 !important;
            font-size: 0.82rem !important;
            font-weight: 500 !important;
            letter-spacing: -0.005em !important;
        }
        section[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"]:hover {
            background-color: #1D3557 !important;
            border-color: rgba(59, 130, 246, 0.25) !important;
        }
        section[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"]:hover p {
            color: #FFFFFF !important;
        }
        /* Active Page Highlight (Royal Blue) */
        section[data-testid="stSidebar"] a[aria-current="page"],
        section[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"][aria-current="page"],
        .zno-nav-active [data-testid="stPageLink-NavLink"] {
            background-color: #2563EB !important;
            border-color: #3B82F6 !important;
            box-shadow: 0 2px 10px rgba(37, 99, 235, 0.35) !important;
        }
        section[data-testid="stSidebar"] a[aria-current="page"] p,
        .zno-nav-active [data-testid="stPageLink-NavLink"] p {
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }
        /* Radio labels inside dark navy sidebar */
        section[data-testid="stSidebar"] [data-testid="stRadio"] label span,
        section[data-testid="stSidebar"] [data-testid="stRadio"] p {
            color: #CBD5E1 !important;
            font-size: 0.8rem !important;
            text-transform: none !important;
            letter-spacing: 0 !important;
        }

        /* ==============================================================
           GLOBAL FORM CONTROLS & HIGH-CONTRAST TEXT VISIBILITY
           Applies identically in dark navy sidebar AND light main canvas
           ============================================================== */

        /* 1. All Text Input Fields, Date Inputs & BaseWeb Input Boxes */
        .stTextInput [data-baseweb="input"],
        .stTextInput [data-baseweb="base-input"],
        .stDateInput [data-baseweb="input"],
        .stDateInput [data-baseweb="base-input"],
        .stNumberInput [data-baseweb="input"],
        .stNumberInput [data-baseweb="base-input"],
        [data-baseweb="input"],
        [data-baseweb="base-input"],
        section[data-testid="stSidebar"] [data-baseweb="input"],
        section[data-testid="stSidebar"] [data-baseweb="input"] > div,
        section[data-testid="stSidebar"] [data-baseweb="base-input"] {
            background-color: #FFFFFF !important;
            color: #172033 !important;
            border-color: #CBD5E1 !important;
            border-radius: 8px !important;
        }
        .stTextInput input,
        .stDateInput input,
        .stNumberInput input,
        [data-baseweb="input"] input,
        [data-baseweb="base-input"] input,
        section[data-testid="stSidebar"] input {
            background-color: #FFFFFF !important;
            color: #172033 !important;
            caret-color: #2563EB !important;
            -webkit-text-fill-color: #172033 !important;
        }
        .stTextInput input::placeholder,
        .stDateInput input::placeholder,
        .stNumberInput input::placeholder,
        [data-baseweb="input"] input::placeholder,
        section[data-testid="stSidebar"] input::placeholder {
            color: #64748B !important;
            opacity: 1 !important;
            -webkit-text-fill-color: #64748B !important;
        }

        /* 2. All Selectboxes & Dropdown Controls */
        .stSelectbox [data-baseweb="select"] > div,
        .stMultiSelect [data-baseweb="select"] > div,
        [data-baseweb="select"] > div,
        section[data-testid="stSidebar"] [data-baseweb="select"] > div {
            background-color: #FFFFFF !important;
            color: #172033 !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 8px !important;
        }
        .stSelectbox [data-baseweb="select"] > div:hover,
        .stMultiSelect [data-baseweb="select"] > div:hover,
        [data-baseweb="select"] > div:hover,
        section[data-testid="stSidebar"] [data-baseweb="select"] > div:hover {
            border-color: #94A3B8 !important;
        }
        .stSelectbox [data-baseweb="select"] > div:focus-within,
        .stMultiSelect [data-baseweb="select"] > div:focus-within,
        [data-baseweb="input"]:focus-within,
        [data-baseweb="textarea"]:focus-within,
        section[data-testid="stSidebar"] [data-baseweb="select"] > div:focus-within {
            border-color: #2563EB !important;
            box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.18) !important;
        }
        /* Selected text & inner value containers inside selectboxes */
        .stSelectbox [data-baseweb="select"] span,
        .stSelectbox [data-baseweb="select"] div[value],
        [data-baseweb="select"] input,
        [data-baseweb="select"] input[role="combobox"],
        section[data-testid="stSidebar"] [data-baseweb="select"] input,
        section[data-testid="stSidebar"] [data-baseweb="select"] input[role="combobox"],
        section[data-testid="stSidebar"] .stSelectbox [data-baseweb="select"] div,
        section[data-testid="stSidebar"] .stSelectbox [data-baseweb="select"] span {
            color: #172033 !important;
            caret-color: #2563EB !important;
            -webkit-text-fill-color: #172033 !important;
        }
        [data-baseweb="select"] input::placeholder,
        section[data-testid="stSidebar"] [data-baseweb="select"] input::placeholder {
            color: #64748B !important;
            opacity: 1 !important;
            -webkit-text-fill-color: #64748B !important;
        }
        /* Visible dropdown arrows, search icons & clear buttons */
        [data-baseweb="select"] svg,
        [data-baseweb="input"] svg,
        .stDateInput svg,
        section[data-testid="stSidebar"] [data-baseweb="select"] svg,
        section[data-testid="stSidebar"] [data-baseweb="input"] svg,
        section[data-testid="stSidebar"] .stDateInput svg {
            fill: #475569 !important;
            color: #475569 !important;
        }
        [data-baseweb="select"] svg:hover,
        section[data-testid="stSidebar"] [data-baseweb="select"] svg:hover {
            fill: #172033 !important;
            color: #172033 !important;
        }

        /* Dropdown Popover Menu & Option Rows (rendered in portal outside sidebar) */
        [data-baseweb="popover"],
        [data-baseweb="popover"] > div,
        [data-baseweb="popover"] ul,
        [data-baseweb="menu"],
        [role="listbox"] {
            background-color: #FFFFFF !important;
            color: #172033 !important;
            border-color: #E2E8F0 !important;
        }
        [data-baseweb="popover"] li,
        [data-baseweb="menu"] li,
        [role="option"],
        [role="option"] div,
        [role="option"] span {
            background-color: #FFFFFF !important;
            color: #172033 !important;
        }
        [role="option"]:hover,
        [role="option"]:hover div,
        [role="option"]:hover span,
        [role="option"][aria-selected="true"]:hover,
        [role="option"][data-highlighted="true"],
        [role="option"][data-highlighted="true"] div,
        [role="option"][data-highlighted="true"] span,
        [data-baseweb="menu"] li:hover {
            background-color: #E2E8F0 !important;
            color: #172033 !important;
        }
        [role="option"][aria-selected="true"],
        [role="option"][aria-selected="true"] div,
        [role="option"][aria-selected="true"] span {
            background-color: #EFF6FF !important;
            color: #172033 !important;
            font-weight: 600 !important;
        }

        /* 3. All Multiselect Selected Tags (White on Royal Blue #2563EB) */
        .stMultiSelect [data-baseweb="tag"],
        [data-baseweb="tag"],
        section[data-testid="stSidebar"] [data-baseweb="tag"] {
            background-color: #2563EB !important;
            border: 1px solid #1D4ED8 !important;
            border-radius: 6px !important;
            color: #FFFFFF !important;
        }
        .stMultiSelect [data-baseweb="tag"] span,
        [data-baseweb="tag"] span,
        section[data-testid="stSidebar"] [data-baseweb="tag"] span {
            color: #FFFFFF !important;
            -webkit-text-fill-color: #FFFFFF !important;
            font-size: 0.72rem !important;
            font-weight: 600 !important;
        }
        .stMultiSelect [data-baseweb="tag"] svg,
        [data-baseweb="tag"] svg,
        section[data-testid="stSidebar"] [data-baseweb="tag"] svg {
            fill: #FFFFFF !important;
            color: #FFFFFF !important;
        }
        .stMultiSelect [data-baseweb="tag"]:hover,
        [data-baseweb="tag"]:hover,
        section[data-testid="stSidebar"] [data-baseweb="tag"]:hover {
            background-color: #1D4ED8 !important;
        }
        /* Keep multiselect text input itself clearly readable inside white field */
        .stMultiSelect [data-baseweb="select"] input,
        section[data-testid="stSidebar"] .stMultiSelect [data-baseweb="select"] input {
            background-color: transparent !important;
            color: #172033 !important;
            caret-color: #2563EB !important;
            -webkit-text-fill-color: #172033 !important;
        }

        /* 4. All Textareas & Chat Input Fields (Ask the Data) */
        .stTextArea [data-baseweb="textarea"],
        .stTextArea [data-baseweb="base-input"],
        [data-baseweb="textarea"],
        [data-testid="stChatInput"],
        [data-testid="stChatInput"] > div,
        [data-testid="stChatInput"] [data-baseweb="textarea"] {
            background-color: #FFFFFF !important;
            border-color: #CBD5E1 !important;
            border-radius: 10px !important;
            color: #172033 !important;
        }
        .stTextArea textarea,
        [data-baseweb="textarea"] textarea,
        [data-testid="stChatInput"] textarea,
        [data-testid="stChatInput"] input {
            background-color: #FFFFFF !important;
            color: #172033 !important;
            caret-color: #2563EB !important;
            -webkit-text-fill-color: #172033 !important;
        }
        .stTextArea textarea::placeholder,
        [data-baseweb="textarea"] textarea::placeholder,
        [data-testid="stChatInput"] textarea::placeholder,
        [data-testid="stChatInput"] input::placeholder {
            color: #64748B !important;
            opacity: 1 !important;
            -webkit-text-fill-color: #64748B !important;
        }
        [data-testid="stChatInput"] button svg {
            fill: #2563EB !important;
            color: #2563EB !important;
        }

        /* Sidebar Reset Button */
        section[data-testid="stSidebar"] .stButton > button {
            background-color: #1D3557 !important;
            color: #F8FAFC !important;
            border: 1px solid rgba(148, 163, 184, 0.28) !important;
            border-radius: 8px !important;
            font-size: 0.79rem !important;
            font-weight: 600 !important;
            padding: 0.42rem 0.75rem !important;
            transition: all 0.14s ease !important;
        }
        section[data-testid="stSidebar"] .stButton > button:hover {
            background-color: #2563EB !important;
            border-color: #3B82F6 !important;
            color: #FFFFFF !important;
        }
        section[data-testid="stSidebar"] .stButton > button p {
            color: #F8FAFC !important;
        }
        section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
            color: #94A3B8 !important;
            font-size: 0.72rem !important;
        }

        /* ---- Main Area Header & Hero ---- */
        .zno-hero {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-top: 3px solid #2563EB;
            border-radius: 14px;
            padding: 1.55rem 1.85rem;
            margin-bottom: 1.25rem;
            box-shadow: 0 1px 3px rgba(16, 28, 44, 0.04), 0 4px 12px -4px rgba(16, 28, 44, 0.04);
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1.5rem;
            flex-wrap: wrap;
        }
        .zno-hero-left {
            min-width: 280px;
            flex: 1;
        }
        .zno-hero-badge {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            background: #EFF6FF;
            border: 1px solid #BFDBFE;
            color: #2563EB !important;
            font-size: 0.69rem;
            font-weight: 700;
            letter-spacing: 0.07em;
            text-transform: uppercase;
            padding: 0.24rem 0.7rem;
            border-radius: 999px;
            margin-bottom: 0.65rem;
        }
        .zno-hero-title {
            font-size: 1.9rem;
            font-weight: 800;
            color: #172033;
            letter-spacing: -0.03em;
            line-height: 1.15;
            margin: 0;
        }
        .zno-hero-sub {
            font-size: 0.96rem;
            color: #64748B;
            margin: 0.35rem 0 0 0;
            line-height: 1.45;
        }
        .zno-hero-right {
            display: flex;
            flex-direction: column;
            align-items: flex-end;
            gap: 0.45rem;
        }
        .zno-period-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.42rem;
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 8px;
            padding: 0.42rem 0.78rem;
            font-size: 0.78rem;
            font-weight: 600;
            color: #172033;
        }
        .zno-wordmark-chip {
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            font-size: 0.76rem;
            font-weight: 700;
            color: #101C2C;
            letter-spacing: 0.04em;
        }

        /* ---- Inner Page Header ---- */
        .zno-page-header {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 4px solid #2563EB;
            border-radius: 12px;
            padding: 1.15rem 1.45rem;
            margin-bottom: 1.25rem;
            box-shadow: 0 1px 2px rgba(16, 28, 44, 0.03);
        }
        .zno-page-kicker {
            font-size: 0.7rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.085em;
            color: #2563EB;
            margin-bottom: 0.22rem;
        }
        .zno-page-title {
            font-size: 1.52rem;
            font-weight: 800;
            color: #172033;
            margin: 0;
            letter-spacing: -0.025em;
            line-height: 1.2;
        }
        .zno-page-sub {
            font-size: 0.9rem;
            color: #64748B;
            margin: 0.28rem 0 0 0;
            line-height: 1.45;
        }

        /* ---- Enterprise KPI Card ---- */
        .zno-kpi-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 1.05rem 1.15rem;
            box-shadow: 0 1px 3px rgba(16, 28, 44, 0.04);
            height: 100%;
            transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }
        .zno-kpi-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 8px 20px -8px rgba(16, 28, 44, 0.12);
            border-color: #CBD5E1;
        }
        .zno-kpi-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.5rem;
            margin-bottom: 0.55rem;
        }
        .zno-kpi-label {
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.055em;
            color: #64748B;
            line-height: 1.25;
        }
        .zno-kpi-icon {
            width: 30px;
            height: 30px;
            border-radius: 8px;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }
        .zno-icon-blue { background: #EFF6FF; border: 1px solid #DBEAFE; }
        .zno-icon-teal { background: #F0FDFA; border: 1px solid #CCFBF1; }
        .zno-icon-red  { background: #FEF2F2; border: 1px solid #FEE2E2; }
        .zno-icon-amber{ background: #FFFBEB; border: 1px solid #FEF3C7; }
        .zno-icon-slate{ background: #F1F5F9; border: 1px solid #E2E8F0; }
        .zno-kpi-value {
            font-size: 1.5rem;
            font-weight: 800;
            color: #172033;
            letter-spacing: -0.025em;
            line-height: 1.15;
            margin-bottom: 0.45rem;
            font-variant-numeric: tabular-nums;
        }
        .zno-kpi-value-pos { color: #0F766E; }
        .zno-kpi-value-neg { color: #DC2626; }
        .zno-kpi-delta {
            font-size: 0.74rem;
            font-weight: 600;
            display: inline-flex;
            align-items: center;
            padding: 0.16rem 0.52rem;
            border-radius: 999px;
            width: fit-content;
        }
        .zno-delta-pos { background: #F0FDFA; color: #0F766E; border: 1px solid #99F6E4; }
        .zno-delta-neg { background: #FEF2F2; color: #DC2626; border: 1px solid #FECACA; }
        .zno-delta-warn{ background: #FFFBEB; color: #D97706; border: 1px solid #FDE68A; }
        .zno-delta-neu { background: #F1F5F9; color: #475569; border: 1px solid #E2E8F0; }

        /* ---- Executive Decision Panel ---- */
        .zno-decision-panel {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 5px solid #D97706;
            border-radius: 14px;
            padding: 1.25rem 1.45rem;
            margin: 1.1rem 0 1.4rem 0;
            box-shadow: 0 2px 8px -2px rgba(16, 28, 44, 0.06);
        }
        .zno-decision-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.75rem;
            margin-bottom: 0.7rem;
        }
        .zno-decision-badge {
            display: inline-flex;
            align-items: center;
            gap: 0.42rem;
            background: #FFFBEB;
            border: 1px solid #FCD34D;
            color: #B45309 !important;
            font-size: 0.74rem;
            font-weight: 800;
            letter-spacing: 0.07em;
            text-transform: uppercase;
            padding: 0.28rem 0.78rem;
            border-radius: 999px;
        }
        .zno-decision-title {
            font-size: 1.12rem;
            font-weight: 700;
            color: #172033;
            margin: 0;
        }
        .zno-decision-body {
            font-size: 0.89rem;
            color: #475569;
            line-height: 1.55;
            margin-bottom: 1rem;
        }
        .zno-evidence-grid {
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 0.75rem;
        }
        @media (max-width: 1100px) {
            .zno-evidence-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }
        .zno-ev-item {
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.72rem 0.85rem;
        }
        .zno-ev-label {
            font-size: 0.68rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.045em;
            color: #64748B;
            margin-bottom: 0.22rem;
        }
        .zno-ev-val {
            font-size: 1.12rem;
            font-weight: 800;
            font-variant-numeric: tabular-nums;
            line-height: 1.2;
        }
        .zno-ev-sub {
            font-size: 0.7rem;
            color: #64748B;
            margin-top: 0.16rem;
        }

        /* ---- Chart Surface Panel ---- */
        .zno-chart-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.9rem 1rem 0.4rem 1rem;
            box-shadow: 0 1px 3px rgba(16, 28, 44, 0.03);
            margin-bottom: 0.85rem;
        }

        /* ---- Callout Banners ---- */
        .zno-callout {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 4px solid #2563EB;
            border-radius: 10px;
            padding: 0.88rem 1.1rem;
            margin: 0.85rem 0 1.05rem 0;
            font-size: 0.88rem;
            color: #334155;
            line-height: 1.55;
            box-shadow: 0 1px 2px rgba(16, 28, 44, 0.03);
        }
        .zno-callout strong { color: #172033; }
        .zno-callout-warn { border-left-color: #D97706; background: #FFFDF7; }
        .zno-callout-neg  { border-left-color: #DC2626; background: #FFFCFC; }
        .zno-callout-pos  { border-left-color: #0F766E; background: #F7FEFC; }

        /* ---- Analysis Module Cards (3-column grid) ---- */
        .zno-mod-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 1.1rem 1.15rem 0.65rem 1.15rem;
            box-shadow: 0 1px 3px rgba(16, 28, 44, 0.03);
            transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease;
            margin-bottom: 0.25rem;
            min-height: 126px;
        }
        .zno-mod-card:hover {
            transform: translateY(-2px);
            border-color: #2563EB;
            box-shadow: 0 10px 22px -12px rgba(37, 99, 235, 0.22);
        }
        .zno-mod-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 0.55rem;
        }
        .zno-mod-num {
            font-size: 0.68rem;
            font-weight: 700;
            color: #2563EB;
            background: #EFF6FF;
            border: 1px solid #DBEAFE;
            padding: 0.14rem 0.48rem;
            border-radius: 6px;
            letter-spacing: 0.05em;
        }
        .zno-mod-title {
            font-size: 0.98rem;
            font-weight: 700;
            color: #172033;
            margin-bottom: 0.24rem;
        }
        .zno-mod-desc {
            font-size: 0.8rem;
            color: #64748B;
            line-height: 1.45;
        }
        /* Style main-area page_link attached beneath module card */
        [data-testid="stMain"] [data-testid="stPageLink-NavLink"] {
            background: #F8FAFC !important;
            border: 1px solid #E2E8F0 !important;
            border-radius: 8px !important;
            padding: 0.36rem 0.72rem !important;
            margin-bottom: 0.8rem !important;
            transition: all 0.14s ease !important;
        }
        [data-testid="stMain"] [data-testid="stPageLink-NavLink"]:hover {
            background: #2563EB !important;
            border-color: #2563EB !important;
        }
        [data-testid="stMain"] [data-testid="stPageLink-NavLink"] p {
            color: #2563EB !important;
            font-size: 0.8rem !important;
            font-weight: 600 !important;
        }
        [data-testid="stMain"] [data-testid="stPageLink-NavLink"]:hover p {
            color: #FFFFFF !important;
        }

        /* ---- Main Buttons & Downloads ---- */
        [data-testid="stMain"] .stButton > button,
        [data-testid="stMain"] .stDownloadButton > button {
            background: #FFFFFF !important;
            color: #172033 !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 8px !important;
            font-size: 0.82rem !important;
            font-weight: 600 !important;
            padding: 0.45rem 0.9rem !important;
            transition: all 0.14s ease !important;
        }
        [data-testid="stMain"] .stButton > button:hover,
        [data-testid="stMain"] .stDownloadButton > button:hover {
            background: #EFF6FF !important;
            border-color: #2563EB !important;
            color: #2563EB !important;
        }
        [data-testid="stMain"] .stButton > button:hover p,
        [data-testid="stMain"] .stDownloadButton > button:hover p {
            color: #2563EB !important;
        }

        /* ---- Section Title ---- */
        .zno-section-head {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin: 1.15rem 0 0.65rem 0;
            padding-bottom: 0.42rem;
            border-bottom: 1px solid #E2E8F0;
        }
        .zno-section-title {
            font-size: 1.05rem;
            font-weight: 700;
            color: #172033;
            letter-spacing: -0.015em;
        }
        .zno-section-meta {
            font-size: 0.76rem;
            color: #64748B;
            font-weight: 500;
        }

        /* ---- Tables & Expanders ---- */
        div[data-testid="stDataFrame"] {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            overflow: hidden;
            box-shadow: 0 1px 2px rgba(16, 28, 44, 0.03);
        }
        div[data-testid="stExpander"] {
            background: #FFFFFF;
            border: 1px solid #E2E8F0 !important;
            border-radius: 10px !important;
        }

        /* ---- Chat Bubble Styling (Ask the Data) ---- */
        .zno-chat-user {
            background: #EFF6FF;
            border: 1px solid #BFDBFE;
            border-radius: 12px 12px 2px 12px;
            padding: 0.78rem 1rem;
            margin: 0.5rem 0 0.65rem auto;
            max-width: 78%;
            font-size: 0.9rem;
            font-weight: 500;
            color: #172033;
        }
        .zno-chat-bot {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 4px solid #0F766E;
            border-radius: 2px 12px 12px 12px;
            padding: 0.85rem 1.05rem;
            margin: 0.25rem 0 0.85rem 0;
            font-size: 0.88rem;
            color: #334155;
            line-height: 1.5;
            box-shadow: 0 1px 3px rgba(16, 28, 44, 0.04);
        }
        .zno-chat-meta {
            font-size: 0.7rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #64748B;
            margin-bottom: 0.28rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def page_header(kicker: str, title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="zno-page-header">
            <div class="zno-page-kicker">{kicker}</div>
            <div class="zno-page-title">{title}</div>
            <div class="zno-page-sub">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_heading(title: str, meta: str = "") -> None:
    meta_html = f'<span class="zno-section-meta">{meta}</span>' if meta else ""
    st.markdown(
        f'<div class="zno-section-head"><span class="zno-section-title">{title}</span>{meta_html}</div>',
        unsafe_allow_html=True,
    )


def callout(text: str, tone: str = "info") -> None:
    cls = {
        "info": "zno-callout",
        "warn": "zno-callout zno-callout-warn",
        "neg": "zno-callout zno-callout-neg",
        "pos": "zno-callout zno-callout-pos",
    }.get(tone, "zno-callout")
    st.markdown(f'<div class="{cls}">{text}</div>', unsafe_allow_html=True)
