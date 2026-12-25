"""Page 01: Executive Overview."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import plotly.graph_objects as go
import streamlit as st

from dashboard.components.charts import base_layout
from dashboard.components.filters import (
    apply_filters,
    download_csv_button,
    load_enriched_orders,
    render_order_drilldown,
    render_sidebar_filters,
)
from dashboard.components.kpi_cards import fmt_inr, fmt_inr_compact, render_kpi_row
from dashboard.components.styling import PALETTE, callout, inject_global_css, page_header, section_heading

st.set_page_config(page_title="Executive Overview | Zippto Night Owl", page_icon="📊", layout="wide")
inject_global_css()

orders = load_enriched_orders()
flt = render_sidebar_filters(orders, default_since_launch=True, active_page="pages/01_Executive_Overview.py")
df = apply_filters(orders, flt)

page_header(
    "Module 01 · Executive Overview",
    "Midnight Delivery Performance at a Glance",
    "Live KPIs, weekly order trajectory, market net GMV ranking, and contribution margin trends.",
)

if df.empty:
    st.warning("No orders match the current filter selection. Click **Reset All Filters** in the sidebar.")
    st.stop()

n_orders = len(df)
gmv = float(df["gmv"].sum())
net_gmv = float(df["net_gmv"].sum())
aov = float(df["gmv"].mean())
on_time_pct = 100.0 * float(df["on_time"].mean())
night_share = 100.0 * float(df["is_night"].mean())

night_df = df.loc[df["is_night"]]
night_buyers = night_df["customer_id"].value_counts()
repeat_rate = 100.0 * float((night_buyers >= 2).mean()) if len(night_buyers) else 0.0

var_cm = float(df["variable_contribution"].sum())
alloc_store = float(df["allocated_night_store_cost"].sum())
loaded_cm = var_cm - alloc_store
cm_per_order = loaded_cm / n_orders if n_orders else 0.0

render_kpi_row(
    [
        {"label": "Delivered Orders", "value": f"{n_orders:,}", "delta": f"{len(flt['cities'])} cities active", "tone": "blue", "icon": "orders"},
        {"label": "Gross GMV", "value": fmt_inr_compact(gmv), "delta": f"Refunds {fmt_inr_compact(df['refund_amount'].sum())}", "tone": "neu", "icon": "revenue"},
        {"label": "Net GMV", "value": fmt_inr_compact(net_gmv), "delta": "GMV − linked refunds", "tone": "pos", "value_tone": "pos", "icon": "trending"},
        {"label": "Avg. Order Value", "value": fmt_inr(aov, 2), "delta": "Before discounts", "tone": "neu", "icon": "wallet"},
    ]
)
st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)
render_kpi_row(
    [
        {
            "label": "Contribution / Order",
            "value": fmt_inr(cm_per_order, 2, signed=True),
            "delta": f"Total {fmt_inr_compact(loaded_cm, signed=True)}",
            "tone": "pos" if cm_per_order >= 0 else "neg",
            "value_tone": "pos" if cm_per_order >= 0 else "neg",
            "icon": "margin",
        },
        {"label": "Night Order Share", "value": f"{night_share:.2f}%", "delta": f"{len(night_df):,} night orders", "tone": "blue", "icon": "moon"},
        {"label": "Night Repeat Rate", "value": f"{repeat_rate:.2f}%" if len(night_buyers) else "N/A", "delta": "≥2 night orders", "tone": "pos" if repeat_rate >= 50 else "neu", "icon": "users"},
        {"label": "On-Time Delivery", "value": f"{on_time_pct:.2f}%", "delta": "vs SLA promise", "tone": "pos" if on_time_pct >= 80 else "warn", "icon": "clock"},
    ]
)

top_city_df = df.groupby("city")["net_gmv"].sum().sort_values(ascending=False)
top_city = top_city_df.index[0]
top_city_share = 100.0 * top_city_df.iloc[0] / net_gmv if net_gmv else 0.0
callout(
    f"<strong>Dynamic Executive Insight:</strong> Across the filtered selection (<strong>{n_orders:,}</strong> orders), "
    f"<strong>{top_city}</strong> contributes <strong>{top_city_share:.1f}%</strong> of net GMV ({fmt_inr_compact(top_city_df.iloc[0])}). "
    f"Contribution margin averages <strong>{fmt_inr(cm_per_order, 2, signed=True)}/order</strong> with <strong>{on_time_pct:.1f}%</strong> on-time delivery "
    f"and a <strong>{night_share:.2f}%</strong> night order share.",
    tone="pos" if cm_per_order >= 0 else "warn",
)

weekly = (
    df.groupby(["week_number", "is_night"], as_index=False)
    .agg(orders=("order_id", "size"), net_gmv=("net_gmv", "sum"), cm=("contribution_margin", "sum"))
)
section_heading("Volume & Revenue Breakdown")
c1, c2 = st.columns((1.35, 1.0), gap="medium")
with c1:
    fig = go.Figure()
    for is_n, label, color in [(False, "Day (04–24 IST)", PALETTE["secondary_blue"]), (True, "Night (00–04 IST)", PALETTE["sidebar_secondary"])]:
        sub = weekly.loc[weekly["is_night"] == is_n].sort_values("week_number")
        if not sub.empty:
            fig.add_trace(go.Bar(x=[f"Wk {w}" for w in sub["week_number"]], y=sub["orders"], name=label, marker_color=color))
    fig.update_layout(**base_layout("Weekly Delivered Orders (Night vs Day)", height=350, y_title="Orders"))
    fig.update_layout(barmode="stack")
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

with c2:
    city_gmv = df.groupby("city", as_index=False).agg(net_gmv=("net_gmv", "sum")).sort_values("net_gmv", ascending=True)
    fig2 = go.Figure(
        go.Bar(
            x=city_gmv["net_gmv"],
            y=city_gmv["city"],
            orientation="h",
            marker_color=[PALETTE["cities"].get(c, PALETTE["primary"]) for c in city_gmv["city"]],
            text=[fmt_inr_compact(v) for v in city_gmv["net_gmv"]],
            textposition="outside",
            textfont=dict(size=10.5, color="#172033"),
        )
    )
    fig2.update_layout(**base_layout("Net GMV Ranking by City", height=350, x_title="Net GMV (INR)"))
    fig2.update_layout(margin=dict(l=16, r=58, t=54, b=36), hovermode="closest")
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig2, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

w_tot = (
    df.groupby("week_number", as_index=False)
    .agg(net_gmv=("net_gmv", "sum"), cm=("contribution_margin", "sum"), orders=("order_id", "size"))
    .sort_values("week_number")
)
w_tot["cm_per_order"] = w_tot["cm"] / w_tot["orders"]

section_heading("Financial Trajectory")
c3, c4 = st.columns(2, gap="medium")
with c3:
    fig3 = go.Figure(
        go.Scatter(
            x=[f"Wk {w}" for w in w_tot["week_number"]],
            y=w_tot["net_gmv"],
            mode="lines+markers",
            line=dict(color=PALETTE["primary"], width=2.4),
            marker=dict(size=6, color=PALETTE["primary"]),
            fill="tozeroy",
            fillcolor="rgba(37,99,235,0.08)",
            name="Net GMV",
        )
    )
    fig3.update_layout(**base_layout("Weekly Net GMV Trajectory", height=325, y_title="Net GMV (INR)"))
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig3, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

with c4:
    fig4 = go.Figure(
        go.Bar(
            x=[f"Wk {w}" for w in w_tot["week_number"]],
            y=w_tot["cm_per_order"],
            marker_color=[PALETTE["teal"] if v >= 0 else PALETTE["negative"] for v in w_tot["cm_per_order"]],
            text=[f"₹{v:+.1f}" for v in w_tot["cm_per_order"]],
            textposition="outside",
            textfont=dict(size=10, color="#172033"),
            name="CM / order",
        )
    )
    fig4.update_layout(**base_layout("Weekly Contribution Margin per Order", height=325, y_title="INR / order"))
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig4, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

section_heading("Weekly Summary Table")
st.dataframe(w_tot.round(2), width="stretch", hide_index=True)
download_csv_button(w_tot, "executive_weekly_summary.csv", "Weekly Summary CSV")

with st.expander("Order-Level Drill-Down (Filtered Delivered Orders)", expanded=False):
    render_order_drilldown(df, key_prefix="exec")
