"""Cached data access, unified deep-navy sidebar navigation, and global filters."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard.components.styling import svg_icon

ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
DATA_OUTPUTS = ROOT / "data" / "outputs"

HOUR_BANDS = {
    "00–04 Night": (0, 1, 2, 3),
    "04–06 Early Morning (Day)": (4, 5),
    "06–10 Morning (Day)": (6, 7, 8, 9),
    "10–14 Midday (Day)": (10, 11, 12, 13),
    "14–18 Afternoon (Day)": (14, 15, 16, 17),
    "18–22 Evening (Day)": (18, 19, 20, 21),
    "22–24 Late Eve (Day)": (22, 23),
}

OPERATING_WINDOW_OPTIONS = ["All", "Night (00–04 IST)", "Day (04–24 IST)"]

NAV_ITEMS = [
    ("app.py", "01 Executive Overview", "overview"),
    ("pages/02_Data_Quality.py", "02 Data Quality", "shield"),
    ("pages/03_Night_vs_Day.py", "03 Night vs Day", "moon"),
    ("pages/04_City_Analysis.py", "04 City Analysis", "building"),
    ("pages/05_Unit_Economics.py", "05 Unit Economics", "wallet"),
    ("pages/06_Experiment_Analysis.py", "06 Experiment Analysis", "flask"),
    ("pages/07_Customer_Behaviour.py", "07 Customer Behaviour", "users"),
    ("pages/08_Forecasting.py", "08 Forecasting", "trending"),
    ("pages/09_Ask_the_Data.py", "09 Ask the Data", "terminal"),
]


@st.cache_data(show_spinner=False)
def load_enriched_orders() -> pd.DataFrame:
    df = pd.read_parquet(DATA_PROCESSED / "orders_enriched.parquet")
    df["order_date"] = pd.to_datetime(df["order_date"])
    df["created_at_ist"] = pd.to_datetime(df["created_at_ist"])
    return df


@st.cache_data(show_spinner=False)
def load_cleaned_refunds() -> pd.DataFrame:
    return pd.read_parquet(DATA_PROCESSED / "cleaned_refunds.parquet")


@st.cache_data(show_spinner=False)
def load_store_nights() -> pd.DataFrame:
    df = pd.read_csv(DATA_OUTPUTS / "store_night_costs.csv")
    df["night_date"] = pd.to_datetime(df["night_date"])
    return df


@st.cache_data(show_spinner=False)
def load_output_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA_OUTPUTS / name)


@st.cache_data(show_spinner=False)
def load_output_json(name: str) -> dict:
    with (DATA_OUTPUTS / name).open(encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(show_spinner=False)
def load_users() -> pd.DataFrame:
    return pd.read_parquet(DATA_OUTPUTS / "experiment_users.parquet")


def render_sidebar_nav(active_page: str = "app.py") -> None:
    """Render Zippto Night Owl wordmark and numbered enterprise navigation in the dark navy sidebar."""
    st.sidebar.markdown(
        f"""
        <div class="zno-sb-brand">
            <div class="zno-sb-logo">{svg_icon('owl', '#FFFFFF', 19)}</div>
            <div>
                <div class="zno-sb-wordmark">ZIPPTO</div>
                <div class="zno-sb-sub">Night Owl BI Platform</div>
            </div>
        </div>
        <div class="zno-sb-section">Navigation</div>
        """,
        unsafe_allow_html=True,
    )

    for page_path, label, _icon in NAV_ITEMS:
        st.sidebar.page_link(page_path, label=label, width="stretch")


def render_sidebar_filters(
    df: pd.DataFrame,
    default_since_launch: bool = True,
    active_page: str = "app.py",
) -> dict:
    """Render unified dark-navy sidebar navigation plus global filter controls."""
    render_sidebar_nav(active_page=active_page)

    cities = sorted(df["city"].unique().tolist())
    min_date = df["order_date"].min().date()
    max_date = df["order_date"].max().date()
    launch_date = pd.Timestamp("2026-09-28").date()
    weeks = sorted(df["week_number"].unique().tolist())
    groups = sorted(df["experiment_group"].unique().tolist())
    band_names = list(HOUR_BANDS.keys())

    st.sidebar.markdown('<div class="zno-sb-section" style="margin-top:0.75rem;">Global Filters</div>', unsafe_allow_html=True)

    selected_cities = st.sidebar.multiselect(
        "Markets (City)",
        options=cities,
        default=st.session_state.get("flt_cities", cities),
        key="flt_cities",
    )

    scope_mode = st.sidebar.radio(
        "Analysis Period",
        options=["Since Launch (Wk 9–16)", "All 16 Weeks (Wk 1–16)", "Custom Date Range"],
        index=0 if default_since_launch else 1,
        key="flt_period",
    )

    if scope_mode == "Since Launch (Wk 9–16)":
        date_range = (launch_date, max_date)
        week_range = (9, max(weeks))
    elif scope_mode == "All 16 Weeks (Wk 1–16)":
        date_range = (min_date, max_date)
        week_range = (min(weeks), max(weeks))
    else:
        date_range = st.sidebar.date_input(
            "Date range (IST)",
            value=(launch_date, max_date),
            min_value=min_date,
            max_value=max_date,
        )
        if not isinstance(date_range, tuple) or len(date_range) != 2:
            date_range = (launch_date, max_date)
        week_range = st.sidebar.slider(
            "Week filter",
            min_value=min(weeks),
            max_value=max(weeks),
            value=(min(weeks), max(weeks)),
            key="flt_week_range",
        )

    day_night = st.sidebar.selectbox(
        "Operating Window",
        options=OPERATING_WINDOW_OPTIONS,
        index=0,
        key="flt_day_night",
    )

    selected_bands = st.sidebar.multiselect(
        "Hour Band",
        options=band_names,
        default=st.session_state.get("flt_bands", band_names),
        key="flt_bands",
        help="All 24 IST hours covered exactly once. Night = 00:00–03:59; Day = 04:00–23:59 (stores closed 04:00–05:59).",
    )

    exp_group = st.sidebar.selectbox(
        "Experiment Arm",
        options=["All"] + groups,
        index=0,
        key="flt_group",
    )

    st.sidebar.markdown("")
    if st.sidebar.button("Reset All Filters", width="stretch"):
        for k in ["flt_cities", "flt_period", "flt_week_range", "flt_day_night", "flt_bands", "flt_group"]:
            st.session_state.pop(k, None)
        st.rerun()

    st.sidebar.markdown("---")
    st.sidebar.caption("Zippto Night Owl v1.1 • IST Normalized • DuckDB Verified")

    return {
        "cities": selected_cities,
        "date_range": date_range,
        "week_range": week_range,
        "day_night": day_night,
        "bands": selected_bands,
        "exp_group": exp_group,
    }


def apply_filters(df: pd.DataFrame, flt: dict) -> pd.DataFrame:
    out = df.copy()
    if flt["cities"]:
        out = out.loc[out["city"].isin(flt["cities"])]
    else:
        return out.iloc[0:0]

    start_d, end_d = flt["date_range"]
    out = out.loc[(out["order_date"].dt.date >= start_d) & (out["order_date"].dt.date <= end_d)]

    w_lo, w_hi = flt["week_range"]
    out = out.loc[(out["week_number"] >= w_lo) & (out["week_number"] <= w_hi)]

    if flt["day_night"] == "Night (00–04 IST)":
        out = out.loc[out["is_night"]]
    elif flt["day_night"] == "Day (04–24 IST)":
        out = out.loc[~out["is_night"]]

    if flt["bands"]:
        allowed_hours = {h for b in flt["bands"] for h in HOUR_BANDS[b]}
        out = out.loc[out["hour"].isin(allowed_hours)]
    else:
        return out.iloc[0:0]

    if flt["exp_group"] != "All":
        out = out.loc[out["experiment_group"].eq(flt["exp_group"])]
    return out


def download_csv_button(df: pd.DataFrame, filename: str, label: str = "Download CSV") -> None:
    st.download_button(
        label=f"Export {label}",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
    )


def render_order_drilldown(df: pd.DataFrame, key_prefix: str = "drill", max_rows_default: int = 200) -> None:
    """Reusable searchable order-level drill-down table for filtered slices."""
    cols_wanted = [
        "order_id",
        "city",
        "created_at_ist",
        "hour",
        "is_night",
        "experiment_group",
        "gmv",
        "discount",
        "delivery_fee",
        "refund_amount",
        "rider_cost",
        "packaging_cost",
        "allocated_night_store_cost",
        "variable_contribution",
        "contribution_margin",
        "contribution_after_refund_reversal",
    ]
    available = [c for c in cols_wanted if c in df.columns]
    if df.empty:
        st.info("No orders available for drill-down under the current filters.")
        return

    c1, c2, c3 = st.columns((1.6, 1.0, 0.9))
    with c1:
        search_id = st.text_input(
            "Search order_id or customer_id",
            value="",
            placeholder="e.g. O0001234 or C000552",
            key=f"{key_prefix}_search",
        ).strip()
    with c2:
        sort_col = st.selectbox(
            "Sort by",
            options=["created_at_ist", "contribution_margin", "gmv", "refund_amount"],
            index=0,
            key=f"{key_prefix}_sort",
        )
    with c3:
        row_limit = st.selectbox(
            "Preview rows",
            options=[50, 200, 500, 1000],
            index=[50, 200, 500, 1000].index(max_rows_default) if max_rows_default in [50, 200, 500, 1000] else 1,
            key=f"{key_prefix}_limit",
        )

    view = df
    if search_id:
        mask = view["order_id"].astype(str).str.contains(search_id, case=False, na=False)
        if "customer_id" in view.columns:
            mask = mask | view["customer_id"].astype(str).str.contains(search_id, case=False, na=False)
        view = view.loc[mask]

    if view.empty:
        st.info(f"No orders matched `{search_id}`.")
        return

    asc = sort_col == "contribution_margin"
    preview = view[available].sort_values(sort_col, ascending=asc).head(row_limit).copy()
    rename_map = {
        "order_id": "Order ID",
        "city": "City",
        "created_at_ist": "Timestamp (IST)",
        "hour": "Hour",
        "is_night": "Night",
        "experiment_group": "Exp. Group",
        "gmv": "GMV",
        "discount": "Discount",
        "delivery_fee": "Delivery Fee",
        "refund_amount": "Refund",
        "rider_cost": "Rider Cost",
        "packaging_cost": "Packaging",
        "allocated_night_store_cost": "Alloc. Store Cost",
        "variable_contribution": "Var. CM",
        "contribution_margin": "CM (Primary)",
        "contribution_after_refund_reversal": "CM (After 22% Refund Rev.)",
    }
    st.caption(
        f"Showing **{len(preview):,}** of **{len(view):,}** matching delivered orders. "
        "Note: `CM (Primary)` follows `cost_sheet.json`; `CM (After 22% Refund Rev.)` is the supplementary refund sensitivity."
    )
    num_cols = preview.select_dtypes(include="number").columns
    preview[num_cols] = preview[num_cols].round(2)
    st.dataframe(preview.rename(columns=rename_map), width="stretch", hide_index=True)
    export_df = view[available].head(50000)
    download_csv_button(
        export_df,
        f"{key_prefix}_orders_sample.csv",
        f"Drill-Down CSV ({len(export_df):,} rows max 50K)",
    )
