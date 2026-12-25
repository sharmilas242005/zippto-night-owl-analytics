"""Page 04: City Analysis & Profitability Ranking."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import plotly.graph_objects as go
import streamlit as st

from dashboard.components.charts import base_layout
from dashboard.components.filters import apply_filters, download_csv_button, load_enriched_orders, load_output_csv, render_order_drilldown, render_sidebar_filters
from dashboard.components.kpi_cards import fmt_inr, fmt_inr_compact, render_kpi_row
from dashboard.components.styling import PALETTE, callout, inject_global_css, page_header, section_heading

st.set_page_config(page_title="City Analysis | Zippto Night Owl", page_icon="🏙️", layout="wide")
inject_global_css()

orders = load_enriched_orders()
city_margin_full = load_output_csv("city_margin.csv")
flt = render_sidebar_filters(orders, default_since_launch=True, active_page="pages/04_City_Analysis.py")
df = apply_filters(orders, flt)

page_header(
    "Module 04 · City Benchmarking",
    "Market-by-Market Demand & Night Profitability",
    "Comparing Bengaluru, Mumbai, Gurugram, and Hyderabad on Net GMV, night share, AOV, and fully loaded margins.",
)

if df.empty:
    st.warning("No orders match the current filter selection.")
    st.stop()

city_stats = (
    df.groupby("city", as_index=False)
    .agg(
        orders=("order_id", "size"),
        night_orders=("is_night", "sum"),
        net_gmv=("net_gmv", "sum"),
        aov=("gmv", "mean"),
        on_time_pct=("on_time", lambda s: 100.0 * s.mean()),
        refund_amount=("refund_amount", "sum"),
        gmv=("gmv", "sum"),
        var_cm=("variable_contribution", "sum"),
        cm=("contribution_margin", "sum"),
    )
    .sort_values("net_gmv", ascending=False)
)
city_stats["night_share_pct"] = 100.0 * city_stats["night_orders"] / city_stats["orders"]
city_stats["refund_rate_pct"] = 100.0 * city_stats["refund_amount"] / city_stats["gmv"]
city_stats["cm_per_order"] = city_stats["cm"] / city_stats["orders"]

top = city_stats.iloc[0]
worst_night = city_margin_full.sort_values("fully_loaded_contribution_per_order").iloc[0]
best_night = city_margin_full.sort_values("fully_loaded_contribution_per_order", ascending=False).iloc[0]

render_kpi_row(
    [
        {"label": "#1 Net GMV Market", "value": str(top["city"]), "delta": fmt_inr_compact(top["net_gmv"]), "tone": "blue", "icon": "building"},
        {"label": "Highest Night Share", "value": str(city_stats.sort_values("night_share_pct", ascending=False).iloc[0]["city"]), "delta": f"{city_stats['night_share_pct'].max():.2f}%", "tone": "neu", "icon": "moon"},
        {"label": "Best Night Margin", "value": str(best_night["city"]), "delta": f"{fmt_inr(best_night['fully_loaded_contribution_per_order'], 2, signed=True)}/ord", "tone": "warn", "icon": "trending"},
        {"label": "Worst Night Margin", "value": str(worst_night["city"]), "delta": f"{fmt_inr(worst_night['fully_loaded_contribution_per_order'], 2, signed=True)}/ord", "tone": "neg", "value_tone": "neg", "icon": "alert"},
    ]
)

callout(
    f"<strong>Portfolio Read (Post-Launch Night Benchmark):</strong> All four cities lose money on fully loaded night delivery, "
    f"but losses split into two clear tiers. <strong>{best_night['city']}</strong> ({fmt_inr(best_night['fully_loaded_contribution_per_order'], 2)}/ord) "
    f"and Mumbai are near break-even (~40–45 ord/store-night), whereas <strong>{worst_night['city']}</strong> "
    f"({fmt_inr(worst_night['fully_loaded_contribution_per_order'], 2)}/ord, total {fmt_inr_compact(worst_night['fully_loaded_contribution'], signed=True)}) "
    f"and Gurugram run at ~half break-even density.",
    tone="warn",
)

section_heading("City Revenue & Margin Comparison")
c1, c2 = st.columns(2, gap="medium")
with c1:
    fig1 = go.Figure(
        go.Bar(
            x=city_stats["city"],
            y=city_stats["net_gmv"],
            marker_color=[PALETTE["cities"].get(c, PALETTE["primary"]) for c in city_stats["city"]],
            text=[fmt_inr_compact(v) for v in city_stats["net_gmv"]],
            textposition="outside",
            textfont=dict(size=10.5, color="#172033"),
        )
    )
    fig1.update_layout(**base_layout("Net GMV Ranking (Filtered Selection)", height=340, y_title="Net GMV (INR)"))
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig1, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

with c2:
    cm_plot = city_margin_full.sort_values("fully_loaded_contribution_per_order")
    fig2 = go.Figure()
    fig2.add_trace(
        go.Bar(
            name="Night (Fully Loaded)",
            x=cm_plot["city"],
            y=cm_plot["fully_loaded_contribution_per_order"],
            marker_color=PALETTE["negative"],
            text=[f"₹{v:+.1f}" for v in cm_plot["fully_loaded_contribution_per_order"]],
            textposition="outside",
        )
    )
    fig2.add_trace(
        go.Bar(
            name="Day (Variable)",
            x=cm_plot["city"],
            y=cm_plot["day_variable_contribution_per_order"],
            marker_color=PALETTE["teal"],
            text=[f"₹{v:+.1f}" for v in cm_plot["day_variable_contribution_per_order"]],
            textposition="outside",
        )
    )
    fig2.update_layout(**base_layout("Contribution Margin / Order: Night vs Day", height=340, y_title="INR / order"))
    fig2.update_layout(barmode="group")
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig2, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

c3, c4 = st.columns(2, gap="medium")
with c3:
    fig3 = go.Figure(
        go.Bar(
            x=city_stats["city"],
            y=city_stats["night_share_pct"],
            marker_color=PALETTE["sidebar_secondary"],
            text=[f"{v:.2f}%" for v in city_stats["night_share_pct"]],
            textposition="outside",
        )
    )
    fig3.update_layout(**base_layout("Night Order Share % by City", height=315, y_title="Night Share %"))
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig3, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

with c4:
    fig4 = go.Figure(
        go.Bar(
            x=city_stats["city"],
            y=city_stats["aov"],
            marker_color=PALETTE["primary"],
            text=[fmt_inr(v, 1) for v in city_stats["aov"]],
            textposition="outside",
        )
    )
    fig4.update_layout(**base_layout("Average Order Value (GMV) by City", height=315, y_title="AOV (INR)"))
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig4, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

section_heading("City Performance Table (Filtered)")
st.dataframe(city_stats.drop(columns=["refund_amount", "gmv"]).round(2), width="stretch", hide_index=True)
download_csv_button(city_stats, "city_analysis_filtered.csv", "City Table CSV")

with st.expander("Order-Level Drill-Down (Filtered Delivered Orders)", expanded=False):
    render_order_drilldown(df, key_prefix="city")
