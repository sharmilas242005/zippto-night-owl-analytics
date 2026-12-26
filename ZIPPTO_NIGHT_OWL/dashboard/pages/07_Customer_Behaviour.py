"""Page 07: Customer Behaviour & Cross-Day Habits."""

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
from dashboard.components.filters import (
    apply_filters,
    download_csv_button,
    load_enriched_orders,
    load_output_json,
    load_users,
    render_order_drilldown,
    render_sidebar_filters,
)
from dashboard.components.kpi_cards import render_kpi_row
from dashboard.components.styling import PALETTE, callout, inject_global_css, page_header, section_heading

st.set_page_config(page_title="Customer Behaviour | Zippto Night Owl", page_icon="👥", layout="wide")
inject_global_css()

orders = load_enriched_orders()
users_full = load_users()
cs = load_output_json("customer_behaviour_summary.json")
assoc = cs["association_model"]

flt = render_sidebar_filters(orders, default_since_launch=True, active_page="pages/07_Customer_Behaviour.py")
df_ord = apply_filters(orders, flt)

page_header(
    "Module 07 · Customer Behaviour (Bonus)",
    "Do Night Shoppers Also Order More During the Day?",
    "Segment comparison, repeat rates, and pre-launch-adjusted regression — separating association from causation.",
)

# Dynamically recompute customer cohorts under city / experiment-arm / date filters
u = users_full.loc[users_full["city"].isin(flt["cities"])].copy() if flt["cities"] else users_full.iloc[0:0].copy()
if flt["exp_group"] != "All":
    u = u.loc[u["experiment_group"].eq(flt["exp_group"])]

if u.empty:
    st.warning("No customers match the current filter selection.")
    st.stop()

# Re-aggregate filtered orders onto those customers (respecting date, week, hour-band)
ord_n = df_ord.loc[df_ord["is_night"]]
ord_d = df_ord.loc[~df_ord["is_night"]]
u["flt_night_orders"] = u["customer_id"].map(ord_n.groupby("customer_id").size()).fillna(0.0)
u["flt_day_orders"] = u["customer_id"].map(ord_d.groupby("customer_id").size()).fillna(0.0)
u["flt_total_orders"] = u["flt_night_orders"] + u["flt_day_orders"]
u["flt_day_gmv"] = u["customer_id"].map(ord_d.groupby("customer_id")["gmv"].sum()).fillna(0.0)

u["segment"] = "No order in slice"
u.loc[(u["flt_day_orders"] > 0) & (u["flt_night_orders"] == 0), "segment"] = "Day only"
u.loc[(u["flt_night_orders"] > 0) & (u["flt_day_orders"] == 0), "segment"] = "Night only"
u.loc[(u["flt_night_orders"] > 0) & (u["flt_day_orders"] > 0), "segment"] = "Night and day"

all_seg_options = ["Day only", "Night only", "Night and day", "No order in slice"]
st.sidebar.markdown('<div class="zno-sb-section" style="margin-top:0.5rem;">Customer Segment</div>', unsafe_allow_html=True)
selected_segs = st.sidebar.multiselect(
    "Segment Filter",
    options=all_seg_options,
    default=all_seg_options,
    key="cust_seg_flt",
)

u_view = u.loc[u["segment"].isin(selected_segs)].copy() if selected_segs else u.iloc[0:0].copy()
if u_view.empty:
    st.warning("No customers match the selected segment filter.")
    st.stop()

night_u = u_view.loc[u_view["flt_night_orders"] > 0]
non_night_u = u_view.loc[u_view["flt_night_orders"] == 0]
repeat_pct = 100.0 * float((night_u["flt_night_orders"] >= 2).mean()) if len(night_u) else 0.0
day_per_night = float(night_u["flt_day_orders"].mean()) if len(night_u) else 0.0
day_per_other = float(non_night_u["flt_day_orders"].mean()) if len(non_night_u) else 0.0
df_ord_view = df_ord.loc[df_ord["customer_id"].isin(set(u_view["customer_id"]))]

render_kpi_row(
    [
        {"label": "Customers (Filtered)", "value": f"{len(u_view):,}", "delta": f"{len(flt['cities'])} cities · {len(selected_segs)} segs", "tone": "neu", "icon": "users"},
        {"label": "Night Customers", "value": f"{len(night_u):,}", "delta": f"{100*len(night_u)/len(u_view):.1f}% of cohort", "tone": "blue", "icon": "moon"},
        {"label": "Night & Day Buyers", "value": f"{int((u_view['segment']=='Night and day').sum()):,}", "delta": "Cross-period shoppers", "tone": "pos", "icon": "check"},
        {"label": "Night Repeat Rate", "value": f"{repeat_pct:.2f}%" if len(night_u) else "N/A", "delta": "≥2 night orders", "tone": "pos" if repeat_pct >= 50 else "neu", "value_tone": "pos" if repeat_pct >= 50 else None, "icon": "trending"},
        {"label": "Day Ord / Night User", "value": f"{day_per_night:.2f}", "delta": f"vs {day_per_other:.2f} non-night", "tone": "neu", "icon": "orders"},
    ]
)

callout(
    f"<strong>Full-Cohort Regression (Unfiltered, n = 42,000, Associational — Not Causal):</strong> Controlling for pre-launch order count, night customers place "
    f"<strong>{assoc['night_user_coefficient']:+.3f}</strong> more day orders since launch "
    f"(95% CI: [{assoc['ci95_low']:+.3f}, {assoc['ci95_high']:+.3f}], p = {assoc['p_value']:.3f}, R² = {assoc['r_squared']:.3f}). "
    f"<em>{assoc['reading']}</em>",
    tone="warn",
)

rows = []
for label, sub in [
    ("Night customers", night_u),
    ("Customers with no night order", non_night_u),
    ("Day only", u_view.loc[u_view["segment"] == "Day only"]),
    ("Night only", u_view.loc[u_view["segment"] == "Night only"]),
    ("Night and day", u_view.loc[u_view["segment"] == "Night and day"]),
    ("No order in slice", u_view.loc[u_view["segment"] == "No order in slice"]),
]:
    rows.append(
        {
            "segment": label,
            "customers": len(sub),
            "share_pct": 100.0 * len(sub) / len(u_view) if len(u_view) else 0.0,
            "day_orders_per_customer": float(sub["flt_day_orders"].mean()) if len(sub) else 0.0,
            "night_orders_per_customer": float(sub["flt_night_orders"].mean()) if len(sub) else 0.0,
            "day_gmv_per_customer": float(sub["flt_day_gmv"].mean()) if len(sub) else 0.0,
            "total_orders_per_customer": float(sub["flt_total_orders"].mean()) if len(sub) else 0.0,
            "pre_launch_orders_per_customer": float(sub["pre_orders"].mean()) if len(sub) else 0.0,
            "repeat_purchase_rate_pct": 100.0 * float((sub["flt_total_orders"] >= 2).mean()) if len(sub) else 0.0,
        }
    )
table = pd.DataFrame(rows)

section_heading("Segment Mix & Order Frequency Comparison (Filtered)")
c1, c2 = st.columns(2, gap="medium")
seg_only = table.loc[table["segment"].isin(["Day only", "Night only", "Night and day", "No order in slice"])]
with c1:
    fig_pie = go.Figure(
        go.Pie(
            labels=seg_only["segment"],
            values=seg_only["customers"],
            hole=0.56,
            marker=dict(colors=[PALETTE["secondary_blue"], PALETTE["sidebar_secondary"], PALETTE["teal"], "#CBD5E1"], line=dict(color="#FFFFFF", width=2)),
            textinfo="label+percent",
            textfont=dict(size=11),
        )
    )
    fig_pie.update_layout(**base_layout("Customer Segment Distribution (Filtered)", height=360))
    fig_pie.update_layout(showlegend=False)
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig_pie, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

with c2:
    comp_df = table.loc[table["segment"].isin(["Night customers", "Customers with no night order"])]
    fig_bar = go.Figure()
    for col, name, color in [
        ("pre_launch_orders_per_customer", "Pre-Launch Orders / User", PALETTE["neutral_light"]),
        ("day_orders_per_customer", "Day Orders / User (Filtered)", PALETTE["secondary_blue"]),
        ("total_orders_per_customer", "Total Orders / User (Filtered)", PALETTE["teal"]),
    ]:
        fig_bar.add_trace(
            go.Bar(
                name=name,
                x=comp_df["segment"],
                y=comp_df[col],
                marker_color=color,
                text=[f"{v:.2f}" for v in comp_df[col]],
                textposition="outside",
            )
        )
    fig_bar.update_layout(**base_layout("Order Frequency: Night vs Non-Night Customers", height=360, y_title="Orders / Customer"))
    fig_bar.update_layout(barmode="group")
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig_bar, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

section_heading("Segment Metrics Table (Filtered)")
st.dataframe(table.round(3), width="stretch", hide_index=True)
download_csv_button(table, "cross_day_behaviour_filtered.csv", "Customer Behaviour CSV")

with st.expander("Order-Level Drill-Down (Filtered Delivered Orders)", expanded=False):
    render_order_drilldown(df_ord_view, key_prefix="cust")
