"""Zippto Night Owl — Enterprise Midnight Delivery Intelligence Platform (Executive Overview)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import plotly.graph_objects as go
import streamlit as st

from dashboard.components.charts import base_layout
from dashboard.components.filters import (
    HOUR_BANDS,
    apply_filters,
    load_enriched_orders,
    load_output_json,
    load_store_nights,
    render_sidebar_filters,
)
from dashboard.components.kpi_cards import fmt_inr, fmt_inr_compact, render_kpi_row
from dashboard.components.styling import PALETTE, inject_global_css, section_heading, svg_icon

st.set_page_config(
    page_title="Zippto Night Owl | Midnight Delivery Intelligence",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_global_css()

orders = load_enriched_orders()
store_nights = load_store_nights()
ue = load_output_json("unit_economics_summary.json")
exp = load_output_json("experiment_summary.json")
dq = load_output_json("data_quality_summary.json")

flt = render_sidebar_filters(orders, default_since_launch=True, active_page="app.py")
filtered = apply_filters(orders, flt)

start_lbl = flt["date_range"][0].strftime("%d %b %Y")
end_lbl = flt["date_range"][1].strftime("%d %b %Y")

# ---- Enterprise Hero Header ----
st.markdown(
    f"""
    <div class="zno-hero">
        <div class="zno-hero-left">
            <div class="zno-hero-badge">ZIPPTO ANALYTICS &nbsp;|&nbsp; ROUND 2 CHALLENGE</div>
            <div class="zno-hero-title">Midnight Delivery Intelligence</div>
            <div class="zno-hero-sub">Turning Night-Time Demand into Profitable Growth.</div>
        </div>
        <div class="zno-hero-right">
            <div class="zno-wordmark-chip">
                <span style="display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;border-radius:6px;background:#101C2C;">
                    {svg_icon('owl', '#FFFFFF', 14)}
                </span>
                ZIPPTO NIGHT OWL
            </div>
            <div class="zno-period-pill">
                {svg_icon('calendar', '#2563EB', 14)}
                <span>{start_lbl} – {end_lbl} (IST)</span>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if filtered.empty:
    st.warning("No orders match the current filter selection. Use **Reset All Filters** in the sidebar.")
    st.stop()

# ---- Dynamic KPI Calculations ----
night_orders = filtered.loc[filtered["is_night"] & filtered["since_launch"]]
full_band_selected = len(flt["bands"]) == len(HOUR_BANDS)
if flt["day_night"] != "Day (04–24 IST)" and flt["exp_group"] == "All" and full_band_selected and not night_orders.empty:
    night_cost_pool = float(
        store_nights.loc[
            store_nights["city"].isin(flt["cities"])
            & (store_nights["night_date"].dt.date >= flt["date_range"][0])
            & (store_nights["night_date"].dt.date <= flt["date_range"][1]),
            "store_night_cost",
        ].sum()
    )
else:
    night_cost_pool = float(filtered["allocated_night_store_cost"].sum())

n_orders = len(filtered)
net_gmv = float(filtered["net_gmv"].sum())
aov = float(filtered["gmv"].mean())
var_cm = float(filtered["variable_contribution"].sum())
loaded_cm = var_cm - night_cost_pool
cm_per_order = loaded_cm / n_orders if n_orders else 0.0
night_share = 100.0 * float(filtered["is_night"].mean())

render_kpi_row(
    [
        {
            "label": "Filtered Orders",
            "value": f"{n_orders:,}",
            "delta": f"{len(flt['cities'])} market(s) · {flt['exp_group']}",
            "tone": "blue",
            "icon": "orders",
        },
        {
            "label": "Net GMV",
            "value": fmt_inr_compact(net_gmv),
            "delta": f"AOV {fmt_inr(aov, 2)}",
            "tone": "blue",
            "icon": "revenue",
        },
        {
            "label": "Contribution / Order",
            "value": fmt_inr(cm_per_order, 2, signed=True),
            "delta": "Profitable slice" if cm_per_order >= 0 else "Loss-making slice",
            "tone": "pos" if cm_per_order >= 0 else "neg",
            "value_tone": "pos" if cm_per_order >= 0 else "neg",
            "icon": "margin",
        },
        {
            "label": "Night Order Share",
            "value": f"{night_share:.2f}%",
            "delta": f"{len(filtered.loc[filtered['is_night']]):,} night orders",
            "tone": "neu",
            "icon": "moon",
        },
        {
            "label": "Exp. Night Lift (ITT)",
            "value": f"{exp['night_orders_percent_lift']:+.2f}%",
            "delta": f"p = {exp['night_orders_p_value']:.1e}",
            "tone": "pos",
            "value_tone": "pos",
            "icon": "flask",
        },
    ]
)

# ---- Executive Decision Panel (All Dynamic Values) ----
n_ue = ue["since_launch_night"]
d_ue = ue["since_launch_day"]
var_cm_night = float(n_ue["variable_contribution_per_order"])
loaded_cm_night = float(n_ue["fully_loaded_contribution_per_order"])
fixed_cost_lakhs = float(n_ue["store_night_cost"]) / 1e5
be_orders = float(n_ue["break_even_orders_per_store_night"])
exp_lift = float(exp["night_orders_percent_lift"])
worst_city = ue["worst_night_city"]

st.markdown(
    f"""
    <div class="zno-decision-panel">
        <div class="zno-decision-header">
            <div style="display:flex;align-items:center;gap:0.75rem;flex-wrap:wrap;">
                <span class="zno-decision-badge">{svg_icon('alert', '#B45309', 13)} DECISION: MODIFY</span>
                <span class="zno-decision-title">Restructure Low-Density Markets &amp; End Unconditional Free Delivery</span>
            </div>
            <span style="font-size:0.74rem;color:#64748B;font-weight:600;">Post-Launch Benchmark · 28 Sep – 22 Nov 2026</span>
        </div>
        <div class="zno-decision-body">
            Night delivery is <strong style="color:#0F766E;">unit-positive on variable margin</strong>, meaning every incremental order covers its rider and packaging cost.
            However, fixed dark-store overhead across <strong>{n_ue['store_nights']} enabled store-nights</strong> converts positive unit economics into a
            <strong style="color:#DC2626;">fully loaded net loss ({fmt_inr_compact(n_ue['fully_loaded_contribution'], signed=True)})</strong> — deepest in
            <strong>{worst_city['city']}</strong> ({fmt_inr(worst_city['fully_loaded_contribution_per_order'], 2)}/order).
            Retain <strong>Bengaluru &amp; Mumbai</strong> (near break-even), consolidate <strong>Gurugram &amp; Hyderabad</strong>, and restore the ₹25 night fee since the free-delivery lift decayed from +36.6% (Wk 9) to −0.03% (Wk 16).
        </div>
        <div class="zno-evidence-grid">
            <div class="zno-ev-item">
                <div class="zno-ev-label">Night Variable CM</div>
                <div class="zno-ev-val" style="color:#0F766E;">+{fmt_inr(var_cm_night, 2)}/order</div>
                <div class="zno-ev-sub">Before fixed store overhead</div>
            </div>
            <div class="zno-ev-item">
                <div class="zno-ev-label">Fully Loaded Night CM</div>
                <div class="zno-ev-val" style="color:#DC2626;">{fmt_inr(loaded_cm_night, 2, signed=True)}/order</div>
                <div class="zno-ev-sub">vs +{fmt_inr(d_ue['fully_loaded_contribution_per_order'], 2)} day/order</div>
            </div>
            <div class="zno-ev-item">
                <div class="zno-ev-label">Fixed Store-Night Costs</div>
                <div class="zno-ev-val" style="color:#172033;">₹{fixed_cost_lakhs:.2f} lakh</div>
                <div class="zno-ev-sub">{n_ue['enabled_stores'] if 'enabled_stores' in n_ue else ue['enabled_stores']} stores × {ue['night_count']} nights</div>
            </div>
            <div class="zno-ev-item">
                <div class="zno-ev-label">Break-Even Density</div>
                <div class="zno-ev-val" style="color:#D97706;">{be_orders:.1f} ord/sn</div>
                <div class="zno-ev-sub">Orders per store-night</div>
            </div>
            <div class="zno-ev-item">
                <div class="zno-ev-label">Experiment Lift (ITT)</div>
                <div class="zno-ev-val" style="color:#0F766E;">{exp_lift:+.2f}%</div>
                <div class="zno-ev-sub">Var. CM/user: {fmt_inr(exp['night_variable_cm_per_user_effect'], 2, signed=True)}</div>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---- Compact Executive Snapshot Charts ----
section_heading("Executive Performance Snapshot", "Responds live to sidebar global filters")
c_left, c_right = st.columns((1.35, 1.0), gap="medium")

weekly = (
    filtered.groupby(["week_number", "is_night"], as_index=False)
    .agg(orders=("order_id", "size"))
    .sort_values("week_number")
)
with c_left:
    fig_w = go.Figure()
    for is_n, label, color in [
        (False, "Day (04–24 IST)", PALETTE["secondary_blue"]),
        (True, "Night (00–04 IST)", PALETTE["sidebar_secondary"]),
    ]:
        sub = weekly.loc[weekly["is_night"] == is_n]
        if not sub.empty:
            fig_w.add_trace(go.Bar(x=[f"Wk {w}" for w in sub["week_number"]], y=sub["orders"], name=label, marker_color=color))
    fig_w.update_layout(**base_layout("Weekly Delivered Orders — Night vs Day", height=315, y_title="Delivered Orders"))
    fig_w.update_layout(barmode="stack")
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig_w, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

with c_right:
    city_gmv = (
        filtered.groupby("city", as_index=False)
        .agg(net_gmv=("net_gmv", "sum"))
        .sort_values("net_gmv", ascending=True)
    )
    fig_c = go.Figure(
        go.Bar(
            x=city_gmv["net_gmv"],
            y=city_gmv["city"],
            orientation="h",
            marker_color=[PALETTE["cities"].get(c, PALETTE["primary"]) for c in city_gmv["city"]],
            text=[fmt_inr_compact(v) for v in city_gmv["net_gmv"]],
            textposition="outside",
            textfont=dict(size=10.5, color="#172033"),
            hovertemplate="<b>%{y}</b><br>Net GMV: ₹%{x:,.0f}<extra></extra>",
        )
    )
    fig_c.update_layout(**base_layout("Net GMV by Market", height=315, x_title="Net GMV (INR)"))
    fig_c.update_layout(hovermode="closest", margin=dict(l=16, r=58, t=54, b=36))
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig_c, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

# ---- 3-Column Analysis Module Cards ----
section_heading("Explore Analysis Modules", "9 integrated analytical suites • DuckDB SQL & Pytest verified")

modules = [
    ("01", "overview", "Executive Overview", "Headline KPIs, weekly revenue trends, city net GMV rankings, and executive synthesis.", "pages/01_Executive_Overview.py"),
    ("02", "shield", "Data Quality", f"End-to-end audit from {dq['raw_order_rows']:,} raw rows to {dq['delivered_orders']:,} delivered orders, UTC & duplicate fixes.", "pages/02_Data_Quality.py"),
    ("03", "moon", "Night vs Day", "Hourly order curve, AOV basket gaps, SLA on-time delivery %, and refund rates.", "pages/03_Night_vs_Day.py"),
    ("04", "building", "City Analysis", "Market benchmarking across Bengaluru, Mumbai, Gurugram, and Hyderabad profitability.", "pages/04_City_Analysis.py"),
    ("05", "wallet", "Unit Economics", "Contribution margin waterfall, 896 store-night calendar, and break-even order density.", "pages/05_Unit_Economics.py"),
    ("06", "flask", "Experiment Analysis", "Intention-to-treat A/B test, bootstrap 95% CIs, fee compliance, and novelty decay.", "pages/06_Experiment_Analysis.py"),
    ("07", "users", "Customer Behaviour", "Night repeat rates, cross-day shopping segments, and tenure-adjusted OLS regression.", "pages/07_Customer_Behaviour.py"),
    ("08", "trending", "Forecasting", "Chronological 14-day holdout comparing 3 models with 28-day demand prediction bands.", "pages/08_Forecasting.py"),
    ("09", "terminal", "Ask the Data", "Enterprise natural-language assistant powered by read-only DuckDB SQL validation.", "pages/09_Ask_the_Data.py"),
]

for row_start in range(0, len(modules), 3):
    cols = st.columns(3, gap="medium")
    for col, (num, icon, title, desc, target) in zip(cols, modules[row_start : row_start + 3]):
        with col:
            st.markdown(
                f"""
                <div class="zno-mod-card">
                    <div class="zno-mod-top">
                        <span class="zno-mod-num">MODULE {num}</span>
                        <span class="zno-kpi-icon zno-icon-blue">{svg_icon(icon, '#2563EB', 15)}</span>
                    </div>
                    <div class="zno-mod-title">{title}</div>
                    <div class="zno-mod-desc">{desc}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.page_link(target, label=f"Open {title}  →", width="stretch")

st.markdown("---")
st.caption(
    "All metrics are computed dynamically from cleaned parquet artifacts and cross-validated against DuckDB SQL. "
    "Use the navy sidebar to switch modules or apply global filters."
)
