"""Page 05: Unit Economics & Contribution Margin Waterfall."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.charts import base_layout, waterfall_chart
from dashboard.components.filters import (
    HOUR_BANDS,
    apply_filters,
    download_csv_button,
    load_enriched_orders,
    load_output_json,
    load_store_nights,
    render_order_drilldown,
    render_sidebar_filters,
)
from dashboard.components.kpi_cards import fmt_inr, fmt_inr_compact, render_kpi_row
from dashboard.components.styling import PALETTE, callout, inject_global_css, page_header, section_heading

st.set_page_config(page_title="Unit Economics | Zippto Night Owl", page_icon="💰", layout="wide")
inject_global_css()

orders = load_enriched_orders()
ue = load_output_json("unit_economics_summary.json")
sn = load_store_nights()

flt = render_sidebar_filters(orders, default_since_launch=True, active_page="pages/05_Unit_Economics.py")
df = apply_filters(orders, flt)

margin_mode = st.sidebar.radio(
    "Margin Basis",
    ["Primary (cost_sheet.json)", "Sensitivity (After 22% Refund Reversal)"],
    index=0,
    help="Primary excludes refunds from CM (reported separately as Net GMV). Sensitivity deducts 22% × refunded GMV.",
)
use_refund_sens = margin_mode.startswith("Sensitivity")

page_header(
    "Module 05 · Unit Economics & Profitability",
    "Contribution Margin Waterfall & Break-Even Analysis",
    "Primary formula: Net Revenue = 22% × (GMV − Discount) + Delivery Fee; fixed store-night costs cover all 896 enabled store-nights. Refund reversal sensitivity shown separately.",
)

if df.empty:
    st.warning("No orders match the current filter selection. Click **Reset All Filters** in the sidebar.")
    st.stop()

# Filter store-night calendar consistently when applicable
sn_flt = sn.loc[
    sn["city"].isin(flt["cities"])
    & (sn["night_date"].dt.date >= flt["date_range"][0])
    & (sn["night_date"].dt.date <= flt["date_range"][1])
]
full_band = len(flt["bands"]) == len(HOUR_BANDS)
is_full_arm = flt["exp_group"] == "All"

night_df = df.loc[df["is_night"] & df["since_launch"]]
day_df = df.loc[~df["is_night"]]

if flt["day_night"] != "Day (04–24 IST)" and is_full_arm and full_band and not night_df.empty:
    fixed_night_cost = float(sn_flt["store_night_cost"].sum())
    sn_count = int(len(sn_flt))
    zero_sn = int(sn_flt["zero_order_night"].sum())
else:
    fixed_night_cost = float(night_df["allocated_night_store_cost"].sum())
    sn_count = int(sn_flt["night_date"].nunique() * sn_flt["store_id"].nunique()) if not night_df.empty else 0
    zero_sn = int(sn_flt["zero_order_night"].sum()) if (not night_df.empty and is_full_arm and full_band) else 0

gm_pct = float(ue["cost_sheet"]["gross_margin_on_goods"])
sel_n = len(df)
tot_gmv = float(df["gmv"].sum())
tot_disc = float(df["discount"].sum())
tot_fee = float(df["delivery_fee"].sum())
tot_rider = float(df["rider_cost"].sum())
tot_pack = float(df["packaging_cost"].sum())
tot_ref_rev = float(df["refund_margin_reversal"].sum())
tot_var_cm = float(df["variable_contribution"].sum())
tot_loaded_primary = tot_var_cm - fixed_night_cost
tot_loaded_sens = tot_loaded_primary - tot_ref_rev

sel_cm_total = tot_loaded_sens if use_refund_sens else tot_loaded_primary
sel_cm_per_ord = sel_cm_total / sel_n if sel_n else 0.0

# Night & Day benchmark KPIs for current slice
n_var_per_ord = float(night_df["variable_contribution"].mean()) if len(night_df) else 0.0
n_loaded_prim = (float(night_df["variable_contribution"].sum()) - fixed_night_cost) / len(night_df) if len(night_df) else 0.0
n_loaded_sens = n_loaded_prim - (float(night_df["refund_margin_reversal"].sum()) / len(night_df)) if len(night_df) else 0.0
d_cm_prim = float(day_df["variable_contribution"].mean()) if len(day_df) else 0.0
d_cm_sens = float((day_df["variable_contribution"] - day_df["refund_margin_reversal"]).mean()) if len(day_df) else 0.0

display_night_cm = n_loaded_sens if use_refund_sens else n_loaded_prim
display_day_cm = d_cm_sens if use_refund_sens else d_cm_prim

render_kpi_row(
    [
        {
            "label": "Night CM / Ord (Sens.)" if use_refund_sens else "Night CM / Ord (Primary)",
            "value": fmt_inr(display_night_cm, 2, signed=True) if len(night_df) else "N/A",
            "delta": f"Var: {fmt_inr(n_var_per_ord, 2, signed=True)}" if len(night_df) else "No night orders",
            "tone": "neg" if display_night_cm < 0 else "pos",
            "value_tone": "neg" if display_night_cm < 0 else "pos",
            "icon": "margin",
        },
        {
            "label": "Day CM / Ord (Sens.)" if use_refund_sens else "Day CM / Ord (Primary)",
            "value": fmt_inr(display_day_cm, 2, signed=True) if len(day_df) else "N/A",
            "delta": f"{len(day_df):,} day orders",
            "tone": "pos" if display_day_cm >= 0 else "neg",
            "value_tone": "pos" if display_day_cm >= 0 else "neg",
            "icon": "trending",
        },
        {
            "label": "Night Store Fixed Cost",
            "value": fmt_inr_compact(fixed_night_cost),
            "delta": f"{sn_count} sn ({zero_sn} zero)" if is_full_arm and full_band else "Allocated share",
            "tone": "neu",
            "icon": "building",
        },
        {
            "label": "Filtered Total CM",
            "value": fmt_inr_compact(sel_cm_total, signed=True),
            "delta": f"{fmt_inr(sel_cm_per_ord, 2, signed=True)}/order",
            "tone": "pos" if sel_cm_total >= 0 else "neg",
            "value_tone": "pos" if sel_cm_total >= 0 else "neg",
            "icon": "wallet",
        },
        {
            "label": "22% Refund Reversal",
            "value": f"−{fmt_inr_compact(tot_ref_rev)}",
            "delta": f"Night: ₹{float(night_df['refund_margin_reversal'].sum()):,.0f}" if len(night_df) else "Day only",
            "tone": "warn",
            "icon": "percent",
        },
    ]
)

callout(
    "<strong>Accounting Basis — Zero Double Counting:</strong> "
    "<strong>Primary CM (cost_sheet.json)</strong> = <code>0.22 × (GMV − Discount) + Delivery Fee − Rider − Packaging − Night Store Fixed Cost</code> "
    "(refunds tracked separately via Net GMV &amp; Refund Rate). "
    "<strong>Alternative Sensitivity (After 22% Refund Reversal)</strong> deducts <code>0.22 × Refunded GMV</code> "
    f"({fmt_inr_compact(tot_ref_rev)} across the selected orders). "
    f"Currently displaying: <strong>{margin_mode}</strong>.",
    tone="info",
)

# Waterfall chart responsive to ALL filters & margin basis toggle
wf_labels = ["Merch. Margin\n(22% net goods)", "Delivery\nFee", "Net\nRevenue", "Rider\nCost", "Packaging\nCost", "Night Store\nCost"]
wf_vals = [gm_pct * (tot_gmv - tot_disc) / sel_n, tot_fee / sel_n, 0.0, -tot_rider / sel_n, -tot_pack / sel_n, -fixed_night_cost / sel_n]
wf_meas = ["relative", "relative", "total", "relative", "relative", "relative"]
if use_refund_sens:
    wf_labels.append("22% Refund\nReversal")
    wf_vals.append(-tot_ref_rev / sel_n)
    wf_meas.append("relative")
wf_labels.append("Contribution\nMargin")
wf_vals.append(0.0)
wf_meas.append("total")

section_heading(f"Filtered Per-Order Financial Waterfall ({margin_mode})")
wf = waterfall_chart(
    labels=wf_labels,
    values=wf_vals,
    measures=wf_meas,
    title=f"Per-Order Contribution Margin Waterfall ({sel_n:,} filtered orders)",
)
st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
st.plotly_chart(wf, width="stretch")
st.markdown("</div>", unsafe_allow_html=True)

# Break-even readout for night slice
if len(night_df) and n_var_per_ord > 0:
    cost_per_sn = float(ue["cost_sheet"]["night_store_cost_per_store_per_night_inr"])
    be = cost_per_sn / n_var_per_ord
    callout(
        f"<strong>Break-Even Density (Filtered Night Slice):</strong> Variable CM averages "
        f"<strong style='color:#0F766E;'>+{fmt_inr(n_var_per_ord, 2)}/order</strong> before ₹{cost_per_sn:,.0f}/store-night overhead "
        f"→ break-even requires <strong>{be:.1f} orders per store-night</strong> "
        f"(full benchmark: 47.2 ord/sn; Bengaluru 45.0, Mumbai 40.1, Gurugram 23.4, Hyderabad 22.6).",
        tone="warn",
    )

# Side-by-side Primary vs Refund-Reversal Sensitivity Table
section_heading("Primary vs Refund-Reversal Sensitivity Comparison (Filtered)")
comp_rows = []
for lbl, sub, f_cost in [
    ("Night (00–03:59 IST)", night_df, fixed_night_cost),
    ("Day (04–23:59 IST)", day_df, 0.0),
    ("All Filtered Orders", df, fixed_night_cost),
]:
    if len(sub):
        vc = float(sub["variable_contribution"].sum())
        rr = float(sub["refund_margin_reversal"].sum())
        prim = vc - f_cost
        sens = prim - rr
        comp_rows.append(
            {
                "Period": lbl,
                "Orders": len(sub),
                "Var. CM / Ord": round(vc / len(sub), 2),
                "Store Fixed Cost": round(f_cost, 2),
                "CM Primary (Total)": round(prim, 2),
                "CM Primary / Ord": round(prim / len(sub), 2),
                "22% Refund Reversal": round(-rr, 2),
                "CM After Refund Rev. (Total)": round(sens, 2),
                "CM After Refund Rev. / Ord": round(sens / len(sub), 2),
            }
        )
st.dataframe(pd.DataFrame(comp_rows), width="stretch", hide_index=True)

# Hourly & City Profitability Charts
section_heading("Hourly & City Profitability (Filtered)")
c1, c2 = st.columns(2, gap="medium")
with c1:
    h_df = (
        df.groupby(["hour", "is_night"], as_index=False)
        .agg(
            orders=("order_id", "size"),
            var_cm=("variable_contribution", "mean"),
            alloc_cm=("contribution_margin", "mean"),
            sens_cm=("contribution_after_refund_reversal", "mean"),
        )
        .sort_values("hour")
    )
    y_col = "sens_cm" if use_refund_sens else "alloc_cm"
    fig_h = go.Figure()
    fig_h.add_trace(
        go.Bar(
            name="Var. CM / order",
            x=[f"{int(h):02d}:00" for h in h_df["hour"]],
            y=h_df["var_cm"],
            marker_color=PALETTE["teal"],
        )
    )
    fig_h.add_trace(
        go.Bar(
            name="Loaded CM (Sens.)" if use_refund_sens else "Loaded CM (Primary)",
            x=[f"{int(h):02d}:00" for h in h_df["hour"]],
            y=h_df[y_col],
            marker_color=[PALETTE["negative"] if v < 0 else PALETTE["primary"] for v in h_df[y_col]],
        )
    )
    fig_h.update_layout(**base_layout("Contribution Margin by Hour (IST)", height=345, y_title="INR / order"))
    fig_h.update_layout(barmode="group")
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig_h, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

with c2:
    city_rows = []
    for c_name, grp in df.groupby("city"):
        c_night = grp.loc[grp["is_night"] & grp["since_launch"]]
        c_fixed = (
            float(sn_flt.loc[sn_flt["city"].eq(c_name), "store_night_cost"].sum())
            if (is_full_arm and full_band and flt["day_night"] != "Day (04–24 IST)" and len(c_night))
            else float(c_night["allocated_night_store_cost"].sum())
        )
        c_var = float(grp["variable_contribution"].sum())
        c_rr = float(grp["refund_margin_reversal"].sum())
        c_prim = c_var - c_fixed
        c_sens = c_prim - c_rr
        city_rows.append(
            {
                "city": c_name,
                "orders": len(grp),
                "var_cm_per_ord": c_var / len(grp),
                "store_night_cost": c_fixed,
                "cm_primary_per_ord": c_prim / len(grp),
                "cm_after_refund_rev_per_ord": c_sens / len(grp),
                "cm_primary_total": c_prim,
                "cm_after_refund_rev_total": c_sens,
            }
        )
    city_tbl = pd.DataFrame(city_rows).sort_values("cm_primary_per_ord")
    plot_col = "cm_after_refund_rev_per_ord" if use_refund_sens else "cm_primary_per_ord"
    fig_c = go.Figure(
        go.Bar(
            x=city_tbl["city"],
            y=city_tbl[plot_col],
            marker_color=[PALETTE["teal"] if v >= 0 else PALETTE["negative"] for v in city_tbl[plot_col]],
            text=[f"₹{v:+.1f}" for v in city_tbl[plot_col]],
            textposition="outside",
        )
    )
    fig_c.update_layout(
        **base_layout(
            f"City CM / Order ({'Sens.' if use_refund_sens else 'Primary'})",
            height=345,
            y_title="INR / order",
        )
    )
    st.markdown('<div class="zno-chart-card">', unsafe_allow_html=True)
    st.plotly_chart(fig_c, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

section_heading("Store-Level Night Density (Filtered Markets & Dates)")
store_agg = sn_flt.groupby(["store_id", "city"], as_index=False).agg(nights=("night_date", "nunique"), orders=("orders", "sum"), store_night_cost=("store_night_cost", "sum"))
if not store_agg.empty:
    store_agg["orders_per_night"] = store_agg["orders"] / store_agg["nights"]
    store_agg["store_cost_per_order"] = np.where(store_agg["orders"] > 0, store_agg["store_night_cost"] / store_agg["orders"], np.nan)
    st.dataframe(store_agg.sort_values("orders_per_night").round(2), width="stretch", hide_index=True)

section_heading("City Margin Breakdown (Filtered)")
st.dataframe(city_tbl.round(2), width="stretch", hide_index=True)
download_csv_button(city_tbl, "city_margin_filtered.csv", "City Margin CSV")

with st.expander("Order-Level Drill-Down (Filtered Delivered Orders)", expanded=True):
    render_order_drilldown(df, key_prefix="ue")
