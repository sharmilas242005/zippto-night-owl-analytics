"""Page 06: A/B Experiment Analysis (Free Delivery vs Control) with Robustness Sensitivity."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import plotly.graph_objects as go
import streamlit as st

from dashboard.components.charts import base_layout, ci_forest_chart
from dashboard.components.filters import (
    apply_filters,
    download_csv_button,
    load_enriched_orders,
    load_output_csv,
    load_output_json,
    load_users,
    render_order_drilldown,
    render_sidebar_filters,
)
from dashboard.components.kpi_cards import fmt_inr, render_kpi_row
from dashboard.components.styling import PALETTE, callout, inject_global_css, page_header, section_heading

st.set_page_config(page_title="Experiment Analysis | Zippto Night Owl", page_icon="🧪", layout="wide")
inject_global_css()

orders = load_enriched_orders()
users = load_users()
exp = load_output_json("experiment_summary.json")
res = load_output_csv("experiment_results.csv")
rob = load_output_csv("experiment_robustness.csv")
weekly = load_output_csv("weekly_experiment_lift.csv")
bal = load_output_csv("experiment_balance.csv")
comp = load_output_csv("experiment_compliance.csv")

flt = render_sidebar_filters(orders, default_since_launch=True, active_page="pages/06_Experiment_Analysis.py")
df_ord = apply_filters(orders, flt)

page_header(
    "Module 06 · Randomized Experiment (A/B Test)",
    "Free-Delivery Experiment: Demand Lift vs Commercial Value",
    f"Intention-to-treat evaluation across {exp['assigned_users']:,} randomized customers with {exp['bootstrap_draws']:,}-draw percentile bootstrap CIs (seed {exp['seed']}) and covariate-adjusted robustness checks.",
)

# Full benchmark KPIs (clearly labeled ITT across all 42,000 assigned users)
render_kpi_row(
    [
        {"label": "Assigned Users (Full ITT)", "value": f"{exp['assigned_users']:,}", "delta": f"{exp['free_delivery_users']:,} T / {exp['control_users']:,} C", "tone": "neu", "icon": "users"},
        {"label": "Night Orders / User (T)", "value": f"{exp['night_orders_per_user_treatment']:.4f}", "delta": f"Control: {exp['night_orders_per_user_control']:.4f}", "tone": "blue", "icon": "orders"},
        {"label": "Relative Lift (ITT)", "value": f"{exp['night_orders_percent_lift']:+.2f}%", "delta": f"p = {exp['night_orders_p_value']:.1e}", "tone": "pos", "value_tone": "pos", "icon": "trending"},
        {"label": "Night Conversion (T vs C)", "value": f"{100*exp['night_conversion_treatment']:.2f}% vs {100*exp['night_conversion_control']:.2f}%", "delta": f"p = {exp['night_conversion_p_value']:.3f} (n.s.)", "tone": "warn", "icon": "percent"},
        {
            "label": "Night Var. CM / User",
            "value": fmt_inr(exp["night_variable_cm_per_user_effect"], 2, signed=True),
            "delta": f"p = {exp['night_variable_cm_per_user_p_value']:.1e}",
            "tone": "neg" if exp["night_variable_cm_per_user_effect"] < 0 else "pos",
            "value_tone": "neg" if exp["night_variable_cm_per_user_effect"] < 0 else "pos",
            "icon": "margin",
        },
    ]
)

# Filtered City/Slice Live Readout (when user narrows sidebar filters)
if flt["cities"]:
    u_city = users.loc[users["city"].isin(flt["cities"])]
    if flt["exp_group"] != "All":
        u_city = u_city.loc[u_city["experiment_group"].eq(flt["exp_group"])]
    n_ord_map = df_ord.groupby("customer_id").size()
    vcm_map = df_ord.groupby("customer_id")["variable_contribution"].sum()
    u_eval = u_city[["customer_id", "experiment_group"]].copy()
    u_eval["flt_orders"] = u_eval["customer_id"].map(n_ord_map).fillna(0.0)
    u_eval["flt_var_cm"] = u_eval["customer_id"].map(vcm_map).fillna(0.0)
    if len(u_eval["experiment_group"].unique()) == 2:
        t_o = float(u_eval.loc[u_eval["experiment_group"] == "free_delivery", "flt_orders"].mean())
        c_o = float(u_eval.loc[u_eval["experiment_group"] == "control", "flt_orders"].mean())
        t_cm = float(u_eval.loc[u_eval["experiment_group"] == "free_delivery", "flt_var_cm"].mean())
        c_cm = float(u_eval.loc[u_eval["experiment_group"] == "control", "flt_var_cm"].mean())
        lift_s = (t_o - c_o) / c_o * 100.0 if c_o else 0.0
        callout(
            f"<strong>Filtered ITT Slice ({len(flt['cities'])} city/cities, {flt['day_night']}, Wk {flt['week_range'][0]}–{flt['week_range'][1]}):</strong> "
            f"Free delivery averages <strong>{t_o:.4f}</strong> orders/user vs control <strong>{c_o:.4f}</strong> "
            f"(<strong>{lift_s:+.2f}%</strong>) and variable CM <strong>{fmt_inr(t_cm, 2)}</strong> vs <strong>{fmt_inr(c_cm, 2)}</strong>/user "
            f"(diff <strong>{fmt_inr(t_cm - c_cm, 2, signed=True)}</strong>) across <strong>{len(u_eval):,}</strong> assigned users.",
            tone="info",
        )

callout(
    f"<strong>Statistical Significance ≠ Business Profitability (and Frequency ≠ Conversion):</strong> "
    f"Free delivery drives a statistically significant <strong>{exp['night_orders_percent_lift']:+.2f}%</strong> lift in night orders per assigned user "
    f"(95% CI: [{exp['night_orders_ci95'][0]:+.4f}, {exp['night_orders_ci95'][1]:+.4f}]), "
    f"while new night buyer conversion is <em>not</em> significant ({100*(exp['night_conversion_treatment']-exp['night_conversion_control']):+.2f} pp, p = {exp['night_conversion_p_value']:.3f}). "
    f"Waiving the ₹25 fee cuts causal variable CM by <strong style='color:#DC2626;'>{fmt_inr(abs(exp['night_variable_cm_per_user_effect']), 2)}/assigned user</strong> (−31.0%), "
    f"and short-term weekly lift faded from <strong>{weekly.iloc[0]['percent_lift']:+.1f}% (Wk {int(weekly.iloc[0]['week_number'])})</strong> "
    f"to <strong>{weekly.iloc[-1]['percent_lift']:+.2f}% (Wk {int(weekly.iloc[-1]['week_number'])})</strong> — do not treat Week 9 novelty as permanent. "
    f"<br/><span style='font-size:0.82rem;color:#64748B;'><strong>Fixed-cost note:</strong> Descriptive order-allocated night CM/user (non-causal) is "
    f"{fmt_inr(exp.get('night_allocated_cm_descriptive_treatment', 0.0), 2, signed=True)} (treatment) vs "
    f"{fmt_inr(exp.get('night_allocated_cm_descriptive_control', 0.0), 2, signed=True)} (control). Fixed store cost does not vary with assignment, so causal profit impact uses variable CM.</span>",
    tone="neg",
)

section_heading("Treatment Effect Intervals & Weekly Novelty Decay")
itt_only = res.loc[~res["conditional_on_purchase"]].copy()
c1, c2 = st.columns(2, gap="medium")
with c1:
    fig_ci = ci_forest_chart(
        itt_only,
        label_col="metric",
        est_col="absolute_effect",
        low_col="ci95_low",
        high_col="ci95_high",
        title="ITT Treatment Effects (95% Bootstrap CI, Full Sample)",
        x_title="Absolute Difference (Treatment − Control)",
    )
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig_ci, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

with c2:
    fig_wk = go.Figure()
    fig_wk.add_trace(
        go.Scatter(
            x=[f"Wk {int(w)}" for w in weekly["week_number"]],
            y=weekly["percent_lift"],
            mode="lines+markers",
            name="Weekly % Lift",
            line=dict(color=PALETTE["primary"], width=2.5),
            marker=dict(size=7, color=PALETTE["primary"]),
            error_y=dict(
                type="data",
                symmetric=False,
                array=(weekly["lift_ci95_high"] - weekly["percent_lift"]).tolist(),
                arrayminus=(weekly["percent_lift"] - weekly["lift_ci95_low"]).tolist(),
                color="#94A3B8",
            ),
        )
    )
    fig_wk.add_hline(y=0, line_dash="dot", line_color=PALETTE["negative"], line_width=1.2)
    fig_wk.add_hline(y=exp["night_orders_percent_lift"], line_dash="dash", line_color=PALETTE["neutral"], annotation_text="8-wk overall lift")
    fig_wk.update_layout(**base_layout("Weekly Novelty Check: Night Orders Lift % (95% CI)", height=365, y_title="% Lift vs Control"))
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig_wk, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

if exp.get("weekly_lift_slope"):
    sl = exp["weekly_lift_slope"]
    st.caption(
        f"Descriptive linear slope across 8 launch weeks: **{sl['lift_slope_per_week']:+.2f} percentage points/week** "
        f"(p = {sl['slope_p_value']:.3f}). {sl['interpretation']}"
    )

# ---- Regression-Adjusted Robustness Panel (Priority 3) ----
section_heading("Robustness Check: Unadjusted vs Covariate-Adjusted ITT", "OLS with HC3 robust SEs · controls: city, pre-launch orders, signup tenure")
rob_meta = exp.get("regression_robustness", {})
if rob_meta:
    callout(
        f"<strong>Tenure Imbalance Sensitivity (Honest Assessment):</strong> {rob_meta['interpretation']} "
        f"For night orders/user, unadjusted ITT = <strong>{rob_meta['night_orders_unadjusted_coef']:+.4f}</strong> vs "
        f"adjusted = <strong>{rob_meta['night_orders_adjusted_coef']:+.4f}</strong> "
        f"(shift: <strong>{rob_meta['night_orders_pct_change']:+.2f}%</strong>, p = {rob_meta['night_orders_adjusted_p_value']:.2e}).",
        tone="pos",
    )
rob_display = rob[[
    "outcome",
    "unadjusted_coef",
    "unadjusted_ci95_low",
    "unadjusted_ci95_high",
    "unadjusted_p_value",
    "adjusted_coef",
    "adjusted_ci95_low",
    "adjusted_ci95_high",
    "adjusted_p_value",
    "pct_change_in_estimate",
    "tenure_p_value",
]].copy()
st.dataframe(rob_display.round(4), width="stretch", hide_index=True)
download_csv_button(rob, "experiment_robustness.csv", "Robustness Table CSV")

c3, c4 = st.columns(2, gap="medium")
with c3:
    section_heading("Randomization Balance Checks")
    st.dataframe(bal.round(4), width="stretch", hide_index=True)
with c4:
    section_heading("Night Delivery Fee Compliance")
    st.dataframe(comp.round(4), width="stretch", hide_index=True)

section_heading("Full Experiment Results", "ITT & explicitly labeled conditional metrics")
display_cols = ["metric", "conditional_on_purchase", "treatment_mean", "control_mean", "absolute_effect", "percent_lift", "ci95_low", "ci95_high", "p_value", "test"]
st.dataframe(res[display_cols].round(4), width="stretch", hide_index=True)
download_csv_button(res, "experiment_results.csv", "Experiment Results CSV")

with st.expander("Order-Level Drill-Down (Filtered Delivered Orders)", expanded=False):
    render_order_drilldown(df_ord, key_prefix="exp")
