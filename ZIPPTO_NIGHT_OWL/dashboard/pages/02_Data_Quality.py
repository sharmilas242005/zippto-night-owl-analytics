"""Page 02: Data Quality & Cleaning Audit."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.charts import base_layout
from dashboard.components.filters import download_csv_button, load_output_csv, load_output_json, render_sidebar_nav
from dashboard.components.kpi_cards import render_kpi_row
from dashboard.components.styling import PALETTE, callout, inject_global_css, page_header, section_heading

st.set_page_config(page_title="Data Quality | Zippto Night Owl", page_icon="🛡️", layout="wide")
inject_global_css()

render_sidebar_nav(active_page="pages/02_Data_Quality.py")
st.sidebar.markdown("---")
st.sidebar.markdown(
    '<div style="font-size:0.75rem;color:#94A3B8;line-height:1.5;padding:0.55rem 0.65rem;'
    'background:#1D3557;border-radius:8px;border:1px solid rgba(148,163,184,0.22);margin-top:0.65rem;">'
    '<strong style="color:#F8FAFC;">UNFILTERED AUDIT VIEW</strong><br/>'
    'Data-quality metrics intentionally reflect the complete raw → cleaned ETL pipeline and are not affected by analytical filters.'
    '</div>',
    unsafe_allow_html=True,
)

dq_df = load_output_csv("data_quality_report.csv")
dq = load_output_json("data_quality_summary.json")

page_header(
    "Module 02 · Data Quality & Governance",
    "Transparent Raw-to-Cleaned Audit Trail",
    "Every duplicate, test order, city spelling variant, UTC timestamp, and refund row reconciled to source files — UNFILTERED raw → cleaned ETL audit.",
)

render_kpi_row(
    [
        {"label": "Raw Rows", "value": f"{dq['raw_order_rows']:,}", "delta": "orders.csv unchanged", "tone": "neu", "icon": "database"},
        {"label": "Delivered Orders", "value": f"{dq['delivered_orders']:,}", "delta": "Analytical population", "tone": "pos", "value_tone": "pos", "icon": "check"},
        {"label": "Duplicates Removed", "value": f"{dq['duplicate_order_rows_removed']:,}", "delta": f"{dq['exact_full_row_duplicate_rows']:,} exact copies", "tone": "neg", "icon": "alert"},
        {"label": "Test Orders Removed", "value": f"{dq['test_orders_removed_after_dedup']:,}", "delta": f"{dq['test_rows_in_raw']:,} raw test rows", "tone": "warn", "icon": "shield"},
        {"label": "UTC-Stamped Raw Rows", "value": f"{dq['utc_stamped_raw_rows']:,}", "delta": "legacy_pos (trailing Z)", "tone": "blue", "icon": "clock"},
    ]
)

callout(
    f"<strong>Timezone Normalization Impact:</strong> All <strong>{dq['utc_stamped_raw_rows']:,}</strong> "
    f"<code>legacy_pos</code> rows arrive in UTC (ending in <code>Z</code>) and were converted to IST (+05:30). "
    f"Skipping conversion would misclassify <strong>{dq.get('utc_misclassified_post_launch_delivered', 0):,}</strong> "
    f"post-launch delivered orders between night and day. "
    f"City spellings were standardized on <strong>{dq['city_spelling_rows_changed']:,}</strong> raw rows.",
    tone="info",
)

steps = [
    ("Raw Extract", dq["raw_order_rows"]),
    ("After Deduplication", dq["raw_order_rows"] - dq["duplicate_order_rows_removed"]),
    ("After Test Removal", dq["raw_order_rows"] - dq["duplicate_order_rows_removed"] - dq["test_orders_removed_after_dedup"]),
    ("After Refund Split", dq["cleaned_order_rows"]),
    ("Delivered Set", dq["delivered_orders"]),
]
section_heading("Cleaning Funnel & Duplicate Diagnostics")
c1, c2 = st.columns((1.25, 1.0), gap="medium")
with c1:
    fig = go.Figure(
        go.Bar(
            x=[s[0] for s in steps],
            y=[s[1] for s in steps],
            marker_color=[PALETTE["neutral_light"], PALETTE["secondary_blue"], PALETTE["primary"], PALETTE["sidebar_secondary"], PALETTE["teal"]],
            text=[f"{s[1]:,}" for s in steps],
            textposition="outside",
            textfont=dict(size=10.5, color="#172033"),
        )
    )
    fig.update_layout(**base_layout("Row Reconciliation: Raw → Delivered", height=350, y_title="Rows"))
    fig.update_layout(yaxis_range=[0, dq["raw_order_rows"] * 1.16])
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

with c2:
    dup_pairs = pd.DataFrame(
        [
            {"Duplicate Type": "Dual IST–IST (app)", "Pairs": dq.get("duplicate_pairs_both_ist", 0)},
            {"Duplicate Type": "Dual UTC–IST (cross)", "Pairs": dq.get("duplicate_pairs_dual_utc_ist", 0)},
            {"Duplicate Type": "Dual UTC–UTC (legacy)", "Pairs": dq.get("duplicate_pairs_both_utc", 0)},
        ]
    )
    fig2 = go.Figure(
        go.Bar(
            x=dup_pairs["Duplicate Type"],
            y=dup_pairs["Pairs"],
            marker_color=[PALETTE["secondary_blue"], PALETTE["primary"], PALETTE["sidebar_secondary"]],
            text=[f"{v:,}" for v in dup_pairs["Pairs"]],
            textposition="outside",
            textfont=dict(size=10.5, color="#172033"),
        )
    )
    fig2.update_layout(**base_layout("Breakdown of Duplicate order_id Pairs", height=350, y_title="Pairs Removed"))
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig2, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

c3, c4 = st.columns(2, gap="medium")
with c3:
    section_heading("Duplicate Rows by Status")
    status_dup = pd.DataFrame([{"Status": k, "Duplicates Removed": v} for k, v in dq.get("duplicate_rows_by_status", {}).items()])
    st.dataframe(status_dup, width="stretch", hide_index=True)
with c4:
    section_heading("Timezone & Boundary Metadata")
    meta = pd.DataFrame(
        [
            {"Rule": "Launch Boundary (IST)", "Value": dq["launch_boundary_ist"]},
            {"Rule": "Night Hours (IST)", "Value": str(dq["night_hours"])},
            {"Rule": "Cleaned Min Timestamp", "Value": dq["min_created_at_ist"]},
            {"Rule": "Cleaned Max Timestamp", "Value": dq["max_created_at_ist"]},
            {"Rule": "Refund Rows Separated", "Value": f"{dq['refund_rows_kept']:,}"},
            {"Rule": "Cancelled Orders Retained", "Value": f"{dq['cancelled_orders']:,}"},
        ]
    )
    st.dataframe(meta, width="stretch", hide_index=True)

section_heading("Complete Data Quality Audit Log")
st.dataframe(dq_df, width="stretch", hide_index=True)
download_csv_button(dq_df, "data_quality_report.csv", "Data Quality Report CSV")
