"""Page 03: Night vs Day Comparison."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import plotly.graph_objects as go
import streamlit as st

from dashboard.components.charts import base_layout
from dashboard.components.filters import apply_filters, download_csv_button, load_enriched_orders, render_order_drilldown, render_sidebar_filters
from dashboard.components.kpi_cards import fmt_inr, render_kpi_row
from dashboard.components.styling import PALETTE, callout, inject_global_css, page_header, section_heading

st.set_page_config(page_title="Night vs Day | Zippto Night Owl", page_icon="🌙", layout="wide")
inject_global_css()

orders = load_enriched_orders()
flt = render_sidebar_filters(orders, default_since_launch=True, active_page="pages/03_Night_vs_Day.py")
df = apply_filters(orders, flt)

page_header(
    "Module 03 · Night vs Day Operations",
    "Demand Profile, Service Levels & Basket Differences",
    "Comparing Night (00:00–03:59 IST, 15-min SLA) against Day (04:00–23:59 IST, 10-min SLA; stores closed 04:00–05:59 IST).",
)

if df.empty:
    st.warning("No orders match the current filter selection.")
    st.stop()

n = df.loc[df["is_night"]]
d = df.loc[~df["is_night"]]

def _safe(s, fn, default=0.0):
    return float(fn(s)) if len(s) else default

n_aov, d_aov = _safe(n["gmv"], lambda x: x.mean()), _safe(d["gmv"], lambda x: x.mean())
n_ot, d_ot = 100 * _safe(n["on_time"], lambda x: x.mean()), 100 * _safe(d["on_time"], lambda x: x.mean())
n_ref = 100 * _safe(n["refund_amount"], lambda x: x.sum()) / _safe(n["gmv"], lambda x: x.sum(), 1.0) if len(n) else 0.0
d_ref = 100 * _safe(d["refund_amount"], lambda x: x.sum()) / _safe(d["gmv"], lambda x: x.sum(), 1.0) if len(d) else 0.0

render_kpi_row(
    [
        {"label": "Night AOV", "value": fmt_inr(n_aov, 2), "delta": f"{len(n):,} orders", "tone": "blue", "icon": "moon"},
        {"label": "Day AOV", "value": fmt_inr(d_aov, 2), "delta": f"{len(d):,} orders", "tone": "neu", "icon": "wallet"},
        {"label": "Night On-Time %", "value": f"{n_ot:.2f}%", "delta": "15-min SLA", "tone": "pos" if n_ot >= 80 else "warn", "value_tone": "pos" if n_ot >= 80 else None, "icon": "clock"},
        {"label": "Day On-Time %", "value": f"{d_ot:.2f}%", "delta": "10-min SLA", "tone": "pos" if d_ot >= 80 else "warn", "icon": "check"},
        {"label": "Refund Rate (N / D)", "value": f"{n_ref:.2f}% / {d_ref:.2f}%", "delta": "Refunded GMV %", "tone": "neg" if n_ref > d_ref else "pos", "icon": "percent"},
    ]
)

if len(n) and len(d):
    callout(
        f"<strong>Operational Contrast:</strong> Night baskets are <strong>{fmt_inr(d_aov - n_aov, 2)}</strong> smaller than day baskets "
        f"and refund at <strong>{n_ref:.2f}%</strong> vs <strong>{d_ref:.2f}%</strong> day — compressing realized margin. "
        f"On-time delivery is higher at night (<strong>{n_ot:.1f}%</strong> vs <strong>{d_ot:.1f}%</strong>), aided by the 15-minute night SLA and lower traffic.",
        tone="info",
    )

hourly = (
    df.groupby(["hour", "is_night"], as_index=False)
    .agg(orders=("order_id", "size"), aov=("gmv", "mean"), on_time_pct=("on_time", lambda s: 100.0 * s.mean()), refund_gmv=("refund_amount", "sum"), gmv=("gmv", "sum"))
    .sort_values("hour")
)
hourly["refund_rate_pct"] = 100.0 * hourly["refund_gmv"] / hourly["gmv"]

section_heading("Hourly Demand & Service Quality (IST)")
fig_h = go.Figure(
    go.Bar(
        x=hourly["hour"],
        y=hourly["orders"],
        marker_color=[PALETTE["sidebar_secondary"] if x else PALETTE["secondary_blue"] for x in hourly["is_night"]],
        text=[f"{v:,}" for v in hourly["orders"]],
        textposition="outside",
        textfont=dict(size=9.5, color="#172033"),
        hovertemplate="Hour %{x:02d}:00 IST<br>Orders: %{y:,}<extra></extra>",
    )
)
fig_h.update_layout(**base_layout("Hourly Order Distribution (IST) — Stores Closed 04:00–05:59", height=350, y_title="Delivered Orders", x_title="Hour of Day (IST)"))
fig_h.update_layout(xaxis=dict(tickmode="linear", tick0=0, dtick=1))
st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
st.plotly_chart(fig_h, width="stretch")
st.markdown("</div>", unsafe_allow_html=True)

c1, c2 = st.columns(2, gap="medium")
with c1:
    fig_ot = go.Figure(
        go.Scatter(
            x=hourly["hour"],
            y=hourly["on_time_pct"],
            mode="lines+markers",
            line=dict(color=PALETTE["teal"], width=2.4),
            marker=dict(size=7, color=[PALETTE["sidebar_secondary"] if x else PALETTE["secondary_blue"] for x in hourly["is_night"]]),
            name="On-Time %",
        )
    )
    fig_ot.update_layout(**base_layout("On-Time Delivery % by Hour", height=320, y_title="On-Time %", x_title="Hour (IST)"))
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig_ot, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

with c2:
    fig_rf = go.Figure(
        go.Bar(
            x=hourly["hour"],
            y=hourly["refund_rate_pct"],
            marker_color=[PALETTE["negative"] if x else PALETTE["neutral_light"] for x in hourly["is_night"]],
            name="Refund Rate %",
        )
    )
    fig_rf.update_layout(**base_layout("Refund Rate % by Hour (Attributed to Parent Order)", height=320, y_title="Refund Rate %", x_title="Hour (IST)"))
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig_rf, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

w = df.groupby(["week_number", "is_night"], as_index=False).agg(orders=("order_id", "size"), aov=("gmv", "mean"))
c3, c4 = st.columns(2, gap="medium")
with c3:
    fig_wa = go.Figure()
    for is_n, label, color in [(True, "Night", PALETTE["sidebar_secondary"]), (False, "Day", PALETTE["secondary_blue"])]:
        sub = w.loc[w["is_night"] == is_n].sort_values("week_number")
        if not sub.empty:
            fig_wa.add_trace(go.Scatter(x=[f"Wk {k}" for k in sub["week_number"]], y=sub["aov"], mode="lines+markers", name=label, line=dict(color=color, width=2.4)))
    fig_wa.update_layout(**base_layout("Weekly AOV Trend (Night vs Day)", height=310, y_title="AOV (INR)"))
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig_wa, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

with c4:
    rep_rows = []
    for label, sub in [("Night", n), ("Day", d)]:
        if len(sub):
            cnt = sub.groupby("customer_id").size()
            rep_rows.append(
                {
                    "Period": label,
                    "Unique Customers": int(len(cnt)),
                    "Orders": int(len(sub)),
                    "Repeat Rate (≥2)": round(100.0 * (cnt >= 2).mean(), 2),
                    "Orders / Customer": round(float(cnt.mean()), 2),
                }
            )
    section_heading("Repeat Buyer Summary")
    st.dataframe(rep_rows, width="stretch", hide_index=True)

section_heading("Hourly Metrics Table")
st.dataframe(hourly.drop(columns=["gmv", "refund_gmv"]).round(2), width="stretch", hide_index=True)
download_csv_button(hourly, "night_vs_day_hourly.csv", "Hourly Data CSV")

with st.expander("Order-Level Drill-Down (Filtered Delivered Orders)", expanded=False):
    render_order_drilldown(df, key_prefix="nvd")
