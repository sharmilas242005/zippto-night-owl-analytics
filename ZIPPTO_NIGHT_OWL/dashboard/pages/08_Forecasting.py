"""Page 08: Four-Week Night Demand Forecasting."""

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
    download_csv_button,
    load_enriched_orders,
    load_output_csv,
    load_output_json,
    render_sidebar_filters,
)
from dashboard.components.kpi_cards import render_kpi_row
from dashboard.components.styling import PALETTE, callout, inject_global_css, page_header, section_heading

st.set_page_config(page_title="Forecasting | Zippto Night Owl", page_icon="📈", layout="wide")
inject_global_css()

orders = load_enriched_orders()
fc = load_output_csv("forecast.csv")
fc_eval = load_output_csv("forecast_evaluation.csv")
fc_hr = load_output_csv("forecast_hourly.csv")
fc_sum = load_output_json("forecast_summary.json")

flt = render_sidebar_filters(orders, default_since_launch=True, active_page="pages/08_Forecasting.py")

scopes = sorted(fc["scope"].unique().tolist())
# Sync default scope when user picks a single city in global sidebar filter
default_scope = flt["cities"][0] if len(flt["cities"]) == 1 and flt["cities"][0] in scopes else "All cities"
st.sidebar.markdown('<div class="zno-sb-section" style="margin-top:0.5rem;">Forecast Scope</div>', unsafe_allow_html=True)
selected_scope = st.sidebar.selectbox("Market Forecast Series", options=scopes, index=scopes.index(default_scope))

page_header(
    "Module 08 · Four-Week Demand Forecast (Bonus)",
    f"28-Day Night Order Forecast — {selected_scope}",
    "Chronological 14-day holdout comparison of Seasonal Naive, Holt-Winters, and Ridge Regression trained on full 56-day post-launch night history.",
)

scope_fc = fc.loc[fc["scope"] == selected_scope].copy()
scope_fc["date"] = pd.to_datetime(scope_fc["date"])
selected_model = scope_fc.loc[scope_fc["is_selected_model"], "model"].iloc[0]
sel_fc = scope_fc.loc[scope_fc["model"] == selected_model].sort_values("date")
scope_eval = fc_eval.loc[fc_eval["scope"] == selected_scope].sort_values("wape")

hist = orders.loc[orders["since_launch"] & orders["is_night"]]
if selected_scope != "All cities":
    hist = hist.loc[hist["city"] == selected_scope]
if flt["exp_group"] != "All":
    hist = hist.loc[hist["experiment_group"] == flt["exp_group"]]
hist_daily = hist.groupby("order_date", as_index=False).size().rename(columns={"order_date": "date", "size": "orders"}).sort_values("date")

total_28d = float(sel_fc["predicted_orders"].sum())
best_row = scope_eval.iloc[0]
render_kpi_row(
    [
        {"label": "Selected Model", "value": selected_model.replace("_", " ").title(), "delta": "Lowest holdout WAPE", "tone": "pos", "icon": "check"},
        {"label": "28-Day Forecast", "value": f"{total_28d:,.0f}", "delta": f"{total_28d/28:.1f} orders / night", "tone": "blue", "icon": "trending"},
        {"label": "Holdout WAPE", "value": f"{100*best_row['wape']:.2f}%", "delta": "Last 14 days (chrono)", "tone": "neu", "icon": "percent"},
        {"label": "Holdout RMSE", "value": f"{best_row['rmse']:.2f}", "delta": f"MAE: {best_row['mae']:.2f}", "tone": "neu", "icon": "margin"},
    ]
)

callout(
    f"<strong>Fixed Training Window &amp; Filter Scope (Important):</strong> "
    f"Forecast curves and holdout metrics are <strong>precomputed</strong> on the full <strong>{fc_sum['history_days']}-day post-launch night series "
    f"({fc_sum['history_start']} to {fc_sum['history_end']}, 00:00–03:59 IST, all experiment arms combined)</strong> for <strong>{selected_scope}</strong> "
    f"with a <strong>{fc_sum['holdout_days']}-day chronological holdout</strong> and <strong>{fc_sum['horizon_days']}-day horizon</strong>.<br/>"
    f"• <strong>Market Scope / single-city filter:</strong> Switches the displayed forecast series.<br/>"
    f"• <strong>Experiment Arm filter:</strong> Updates the <em>Actual Historical</em> overlay line only (does <em>not</em> retrain the forecast).<br/>"
    f"• <strong>Analysis Period / Operating Window / Hour Band filters:</strong> Do <em>not</em> affect the precomputed night forecast.<br/>"
    f"<span style='color:#64748B;font-size:0.82rem;'><strong>Limitation:</strong> {fc_sum['limitations']}</span>",
    tone="warn",
)

section_heading("Historical Demand & 28-Day Projection")
fig = go.Figure()
fig.add_trace(
    go.Scatter(
        x=hist_daily["date"],
        y=hist_daily["orders"],
        mode="lines+markers",
        name=f"Actual Historical ({flt['exp_group']})",
        line=dict(color=PALETTE["sidebar_secondary"], width=2.2),
        marker=dict(size=4),
    )
)
fig.add_trace(go.Scatter(x=sel_fc["date"], y=sel_fc["upper_95"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
fig.add_trace(
    go.Scatter(
        x=sel_fc["date"],
        y=sel_fc["lower_95"],
        mode="lines",
        line=dict(width=0),
        fill="tonexty",
        fillcolor="rgba(37,99,235,0.14)",
        name="95% Residual Band",
        hoverinfo="skip",
    )
)
fig.add_trace(
    go.Scatter(
        x=sel_fc["date"],
        y=sel_fc["predicted_orders"],
        mode="lines+markers",
        name=f"Forecast ({selected_model.replace('_', ' ').title()})",
        line=dict(color=PALETTE["primary"], width=2.4, dash="dash"),
        marker=dict(size=4),
    )
)
fig.update_layout(**base_layout(f"Historical Night Orders & 28-Day Forecast ({selected_scope})", height=390, y_title="Night Orders / Day"))
st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
st.plotly_chart(fig, width="stretch")
st.markdown("</div>", unsafe_allow_html=True)

c1, c2 = st.columns(2, gap="medium")
with c1:
    wk_fc = sel_fc.groupby("forecast_week", as_index=False)["predicted_orders"].sum()
    fig_wk = go.Figure(
        go.Bar(
            x=[f"Forecast Wk {int(w)}" for w in wk_fc["forecast_week"]],
            y=wk_fc["predicted_orders"],
            marker_color=PALETTE["primary"],
            text=[f"{v:,.0f}" for v in wk_fc["predicted_orders"]],
            textposition="outside",
        )
    )
    fig_wk.update_layout(**base_layout("Forecast by Week", height=320, y_title="Orders"))
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig_wk, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

with c2:
    fig_cmp = go.Figure()
    for m, color in [("seasonal_naive", PALETTE["neutral_light"]), ("holt_winters", PALETTE["teal"]), ("ridge_regression", PALETTE["primary"])]:
        sub = scope_fc.loc[scope_fc["model"] == m].sort_values("date")
        fig_cmp.add_trace(go.Scatter(x=sub["date"], y=sub["predicted_orders"], mode="lines", name=m.replace("_", " ").title(), line=dict(color=color, width=2.1)))
    fig_cmp.update_layout(**base_layout("Model Trajectory Comparison (Next 28 Days)", height=320, y_title="Orders / Day"))
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig_cmp, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

section_heading("Chronological Holdout Evaluation")
st.dataframe(scope_eval.round(3), width="stretch", hide_index=True)

if selected_scope == "All cities":
    section_heading("Hourly Forecast Mix", "Scaled by observed 00–04 IST share")
    hr_agg = fc_hr.groupby("hour", as_index=False).agg(predicted_28d_orders=("predicted_orders", "sum"), historical_share=("historical_hour_share", "first"))
    st.dataframe(hr_agg.round(3), width="stretch", hide_index=True)

download_csv_button(scope_fc, f"forecast_{selected_scope.lower().replace(' ', '_')}.csv", "Forecast CSV")
