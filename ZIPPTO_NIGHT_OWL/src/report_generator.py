"""Generate publication-quality Matplotlib figures, final_report.pdf, and 1-page cfo_memo.pdf."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.config import DATA_OUTPUTS, DATA_PROCESSED, FIGURES_DIR, REPORTS_DIR

# Design palette (Stripe/Linear-inspired corporate slate + indigo)
C_DARK = colors.HexColor("#0F172A")
C_INDIGO = colors.HexColor("#4F46E5")
C_INDIGO_DARK = colors.HexColor("#312E81")
C_INDIGO_BG = colors.HexColor("#EEF2FF")
C_SKY = colors.HexColor("#0EA5E9")
C_GREEN = colors.HexColor("#059669")
C_GREEN_BG = colors.HexColor("#ECFDF5")
C_RED = colors.HexColor("#DC2626")
C_RED_BG = colors.HexColor("#FEF2F2")
C_AMBER = colors.HexColor("#D97706")
C_AMBER_BG = colors.HexColor("#FFFBEB")
C_SLATE = colors.HexColor("#475569")
C_MUTED = colors.HexColor("#64748B")
C_BORDER = colors.HexColor("#CBD5E1")
C_LIGHT_ROW = colors.HexColor("#F8FAFC")

HEX_INDIGO = "#4F46E5"
HEX_NIGHT = "#312E81"
HEX_SKY = "#0EA5E9"
HEX_GREEN = "#059669"
HEX_RED = "#DC2626"
HEX_AMBER = "#D97706"
HEX_SLATE = "#64748B"


def _load_all() -> dict:
    def rj(name: str) -> dict:
        with (DATA_OUTPUTS / name).open(encoding="utf-8") as f:
            return json.load(f)

    return {
        "dq": rj("data_quality_summary.json"),
        "dq_df": pd.read_csv(DATA_OUTPUTS / "data_quality_report.csv"),
        "ans_df": pd.read_csv(DATA_OUTPUTS / "answer_table.csv"),
        "ue": rj("unit_economics_summary.json"),
        "city_df": pd.read_csv(DATA_OUTPUTS / "city_margin.csv"),
        "hour_df": pd.read_csv(DATA_OUTPUTS / "hourly_margin.csv"),
        "exp": rj("experiment_summary.json"),
        "exp_df": pd.read_csv(DATA_OUTPUTS / "experiment_results.csv"),
        "rob_df": pd.read_csv(DATA_OUTPUTS / "experiment_robustness.csv"),
        "weekly_exp": pd.read_csv(DATA_OUTPUTS / "weekly_experiment_lift.csv"),
        "bal_df": pd.read_csv(DATA_OUTPUTS / "experiment_balance.csv"),
        "comp_df": pd.read_csv(DATA_OUTPUTS / "experiment_compliance.csv"),
        "cust": rj("customer_behaviour_summary.json"),
        "cust_df": pd.read_csv(DATA_OUTPUTS / "cross_day_behaviour.csv"),
        "fc": rj("forecast_summary.json"),
        "fc_df": pd.read_csv(DATA_OUTPUTS / "forecast.csv"),
        "fc_eval": pd.read_csv(DATA_OUTPUTS / "forecast_evaluation.csv"),
        "orders": pd.read_parquet(DATA_PROCESSED / "orders_enriched.parquet"),
    }


def _style_ax(ax, title: str, ylabel: str = "", xlabel: str = "") -> None:
    ax.set_title(title, loc="left", fontsize=10.5, fontweight="bold", color="#0F172A", pad=10)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=8.5, color="#475569")
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=8.5, color="#475569")
    ax.grid(axis="y", color="#E2E8F0", linewidth=0.7, linestyle="--")
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")
    ax.tick_params(colors="#475569", labelsize=8)


def _generate_figures(d: dict) -> dict[str, Path]:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    # 1. Waterfall per night order
    n = d["ue"]["since_launch_night"]
    gm_pct = d["ue"]["cost_sheet"]["gross_margin_on_goods"]
    n_ord = n["orders"]
    merch = gm_pct * (n["gmv"] - n["discounts"]) / n_ord
    fee = n["delivery_fees"] / n_ord
    net_rev = merch + fee
    rider = -n["rider_cost"] / n_ord
    pack = -n["packaging_cost"] / n_ord
    store = -n["store_night_cost"] / n_ord
    final = net_rev + rider + pack + store

    fig, ax = plt.subplots(figsize=(7.2, 3.2), dpi=200)
    labels = ["Merch Margin\n(22% Net)", "Delivery\nFee", "Net\nRevenue", "Rider\nCost", "Packaging", "Store-Night\nFixed Cost", "Fully Loaded\nCM"]
    heights = [merch, fee, net_rev, abs(rider), abs(pack), abs(store), abs(final)]
    bottoms = [0, merch, 0, net_rev + rider, net_rev + rider + pack, net_rev + rider + pack + store, min(final, 0)]
    bar_colors = [HEX_GREEN, HEX_GREEN, HEX_INDIGO, HEX_RED, HEX_RED, HEX_RED, HEX_RED if final < 0 else HEX_GREEN]
    bars = ax.bar(labels, heights, bottom=bottoms, color=bar_colors, width=0.58, edgecolor="white", linewidth=0.6)
    ax.axhline(0, color="#334155", linewidth=0.9)
    vals_txt = [f"+{merch:.1f}", f"+{fee:.1f}", f"{net_rev:.1f}", f"{rider:.1f}", f"{pack:.1f}", f"{store:.1f}", f"{final:+.1f}"]
    for b, bot, h, txt in zip(bars, bottoms, heights, vals_txt):
        y_pos = bot + h + 2.5 if txt[0] != "-" or bot >= 0 else bot - 8.5
        ax.text(b.get_x() + b.get_width() / 2, y_pos, f"INR {txt}", ha="center", va="bottom", fontsize=7.2, fontweight="bold", color="#0F172A")
    _style_ax(ax, "Night Order Unit Economics Waterfall (INR per Delivered Order)", "INR / order")
    ax.set_ylim(-38, 138)
    plt.tight_layout()
    p = FIGURES_DIR / "waterfall_night.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    paths["waterfall"] = p

    # 2. City profitability & density
    cdf = d["city_df"].sort_values("fully_loaded_contribution_per_order")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 2.95), dpi=200)
    y_pos = np.arange(len(cdf))
    ax1.barh(y_pos, cdf["fully_loaded_contribution_per_order"], color=HEX_RED, height=0.55)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(cdf["city"])
    ax1.axvline(0, color="#334155", linewidth=0.8)
    for i, v in enumerate(cdf["fully_loaded_contribution_per_order"]):
        ax1.text(v - 1.5, i, f"INR {v:.1f}", ha="right", va="center", fontsize=7.5, fontweight="bold", color="#0F172A")
    _style_ax(ax1, "Fully Loaded CM / Night Order", "", "INR / order")
    ax1.set_xlim(-76, 8)
    ax1.grid(axis="x", color="#E2E8F0", linewidth=0.7, linestyle="--")
    ax1.grid(axis="y", visible=False)

    orders_per_sn = cdf["orders"] / (4 * 56)
    ax2.barh(y_pos, orders_per_sn, color=HEX_INDIGO, height=0.55, label="Actual ord/sn")
    be_avg = cdf["break_even_orders_per_store_night"].mean()
    ax2.axvline(be_avg, color=HEX_AMBER, linestyle="--", linewidth=1.6, label=f"Break-even (~{be_avg:.1f})")
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(cdf["city"])
    for i, v in enumerate(orders_per_sn):
        ax2.text(v + 0.8, i, f"{v:.1f}", ha="left", va="center", fontsize=7.5, fontweight="bold", color="#0F172A")
    _style_ax(ax2, "Order Density vs Break-Even", "", "Orders / store-night")
    ax2.set_xlim(0, 60)
    ax2.legend(fontsize=6.8, loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=2, frameon=False)
    ax2.grid(axis="x", color="#E2E8F0", linewidth=0.7, linestyle="--")
    ax2.grid(axis="y", visible=False)
    plt.tight_layout()
    p = FIGURES_DIR / "city_profitability.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    paths["city"] = p

    # 3. Hourly demand & night/day contrast
    hdf = d["hour_df"].sort_values("hour")
    fig, ax = plt.subplots(figsize=(7.2, 2.75), dpi=200)
    bar_c = [HEX_INDIGO if bool(x) else HEX_SKY for x in hdf["is_night"]]
    ax.bar(hdf["hour"], hdf["orders"], color=bar_c, width=0.72)
    ax.axvspan(-0.5, 3.5, color="#EEF2FF", alpha=0.6, zorder=0, label="Night (00:00–03:59 IST)")
    ax.axvspan(3.5, 5.5, color="#F1F5F9", alpha=0.9, zorder=0, label="Closed (04:00–05:59 IST, Day window)")
    ax.set_xticks(range(0, 24))
    _style_ax(ax, "Post-Launch Hourly Delivered Orders (IST)", "Orders", "Hour of Day (IST)")
    ax.legend(fontsize=7.2, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=2)
    plt.tight_layout()
    p = FIGURES_DIR / "hourly_demand.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    paths["hourly"] = p

    # 4. Experiment Weekly Novelty Lift & Forest CI
    wdf = d["weekly_exp"].sort_values("week_number")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 2.95), dpi=200)
    x_w = [f"Wk {int(w)}" for w in wdf["week_number"]]
    y_l = wdf["percent_lift"].to_numpy()
    err_lo = y_l - wdf["lift_ci95_low"].to_numpy()
    err_hi = wdf["lift_ci95_high"].to_numpy() - y_l
    ax1.errorbar(range(len(x_w)), y_l, yerr=[err_lo, err_hi], fmt="-o", color=HEX_INDIGO, ecolor="#94A3B8", capsize=3, linewidth=2, markersize=5)
    ax1.axhline(0, color=HEX_RED, linestyle=":", linewidth=1.1)
    ax1.axhline(d["exp"]["night_orders_percent_lift"], color=HEX_SLATE, linestyle="--", linewidth=1.0, label="Overall +14.9%")
    ax1.set_xticks(range(len(x_w)))
    ax1.set_xticklabels(x_w, fontsize=7.5)
    _style_ax(ax1, "Weekly Novelty Decay (95% CI)", "% Lift vs Control")
    ax1.legend(fontsize=7, frameon=False)

    # Bar comparison of Night Var CM per order and per assigned user
    cats = ["Night Orders\n/ User", "Night Var CM\n/ User (INR)", "Night Var CM\n/ Order (INR)"]
    # Plot standardized % lift for clean side-by-side readability
    edf = d["exp_df"].set_index("metric")
    m_keys = [
        "night_conversion",
        "night_orders_per_assigned_user",
        "day_orders_per_assigned_user",
        "orders_per_assigned_user",
        "night_variable_contribution_per_assigned_user",
    ]
    m_labels = ["Night Conv.", "Night Ord/User", "Day Ord/User", "Total Ord/User", "Night CM/User"]
    lifts = [float(edf.loc[k, "percent_lift"]) for k in m_keys]
    l_lo = [lifts[i] - float(edf.loc[m_keys[i], "lift_ci95_low"]) for i in range(len(m_keys))]
    l_hi = [float(edf.loc[m_keys[i], "lift_ci95_high"]) - lifts[i] for i in range(len(m_keys))]
    y_m = np.arange(len(m_keys))
    colors_m = [HEX_GREEN if v >= 0 else HEX_RED for v in lifts]
    ax2.barh(y_m, lifts, color=colors_m, height=0.52, alpha=0.88)
    ax2.errorbar(lifts, y_m, xerr=[l_lo, l_hi], fmt="none", ecolor="#0F172A", capsize=3, linewidth=1.1)
    ax2.axvline(0, color="#334155", linewidth=0.9)
    ax2.set_yticks(y_m)
    ax2.set_yticklabels(m_labels, fontsize=7.5)
    _style_ax(ax2, "ITT % Lift with 95% Bootstrap CI", "", "% Lift vs Control")
    ax2.grid(axis="x", color="#E2E8F0", linewidth=0.7, linestyle="--")
    ax2.grid(axis="y", visible=False)
    plt.tight_layout()
    p = FIGURES_DIR / "experiment_novelty.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    paths["experiment"] = p

    # 5. Customer segment distribution
    cdf_s = d["cust_df"].loc[d["cust_df"]["segment"].isin(["Day only", "Night only", "Night and day", "No order since launch"])]
    fig, ax = plt.subplots(figsize=(6.8, 2.55), dpi=200)
    y_s = np.arange(len(cdf_s))
    ax.barh(y_s, cdf_s["customers"], color=[HEX_SKY, HEX_INDIGO, HEX_GREEN, "#94A3B8"], height=0.55)
    ax.set_yticks(y_s)
    ax.set_yticklabels(cdf_s["segment"], fontsize=8)
    for i, row in enumerate(cdf_s.itertuples()):
        ax.text(row.customers + 400, i, f"{row.customers:,} ({100*row.share_of_assigned_customers:.1f}%)", va="center", fontsize=7.5, color="#0F172A")
    ax.set_xlim(0, cdf_s["customers"].max() * 1.28)
    _style_ax(ax, "Assigned Customer Segments Since Launch (n = 42,000)", "", "Customers")
    ax.grid(axis="x", color="#E2E8F0", linewidth=0.7, linestyle="--")
    ax.grid(axis="y", visible=False)
    plt.tight_layout()
    p = FIGURES_DIR / "customer_segments.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    paths["customers"] = p

    # 6. 4-week forecast chart
    night_hist = d["orders"].loc[d["orders"]["since_launch"] & d["orders"]["is_night"]]
    hist_daily = night_hist.groupby("order_date", as_index=False).size().rename(columns={"order_date": "date", "size": "orders"}).sort_values("date")
    sel_fc = d["fc_df"].loc[d["fc_df"]["scope"].eq("All cities") & d["fc_df"]["is_selected_model"]].copy()
    sel_fc["date"] = pd.to_datetime(sel_fc["date"])
    sel_fc = sel_fc.sort_values("date")

    fig, ax = plt.subplots(figsize=(7.2, 2.8), dpi=200)
    ax.plot(hist_daily["date"], hist_daily["orders"], color=HEX_NIGHT, linewidth=1.8, label="Actual Historical")
    ax.plot(sel_fc["date"], sel_fc["predicted_orders"], color=HEX_INDIGO, linestyle="--", linewidth=1.9, label=f"Forecast ({d['fc']['selected_model_total'].replace('_', ' ').title()})")
    ax.fill_between(sel_fc["date"], sel_fc["lower_95"], sel_fc["upper_95"], color=HEX_INDIGO, alpha=0.16, label="95% Residual Band")
    ax.axvline(hist_daily["date"].max(), color="#64748B", linestyle=":", linewidth=1.1)
    _style_ax(ax, "Night Order Demand: 8-Week History & 4-Week Forecast (All Cities)", "Night Orders / Day")
    ax.legend(fontsize=7.2, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=3)
    fig.autofmt_xdate(rotation=20)
    plt.tight_layout()
    p = FIGURES_DIR / "forecast_28d.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    paths["forecast"] = p

    return paths


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "kicker": ParagraphStyle("kicker", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=7.5, textColor=C_INDIGO, spaceAfter=2, leading=10),
        "h1": ParagraphStyle("h1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=15, textColor=C_DARK, spaceBefore=10, spaceAfter=5, leading=18),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=11, textColor=C_INDIGO_DARK, spaceBefore=8, spaceAfter=3, leading=14),
        "body": ParagraphStyle("body", parent=base["Normal"], fontName="Helvetica", fontSize=8.5, textColor=C_DARK, leading=12.2, spaceAfter=5, alignment=TA_LEFT),
        "small": ParagraphStyle("small", parent=base["Normal"], fontName="Helvetica", fontSize=7.2, textColor=C_SLATE, leading=9.5),
        "sql": ParagraphStyle("sql", parent=base["Normal"], fontName="Courier", fontSize=5.8, textColor=C_DARK, leading=7.2),
        "tbl": ParagraphStyle("tbl", parent=base["Normal"], fontName="Helvetica", fontSize=6.8, textColor=C_DARK, leading=8.5),
        "tbl_h": ParagraphStyle("tbl_h", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=6.8, textColor=colors.white, leading=8.5),
        "cover_title": ParagraphStyle("cover_title", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=30, textColor=C_DARK, leading=34, spaceAfter=8),
        "cover_sub": ParagraphStyle("cover_sub", parent=base["Normal"], fontName="Helvetica", fontSize=14, textColor=C_INDIGO, leading=18, spaceAfter=6),
        "cover_meta": ParagraphStyle("cover_meta", parent=base["Normal"], fontName="Helvetica", fontSize=9.5, textColor=C_SLATE, leading=14),
        "callout": ParagraphStyle("callout", parent=base["Normal"], fontName="Helvetica", fontSize=8.3, textColor=C_DARK, leading=11.5),
    }


def _styled_table(headers: list[str], rows: list[list], col_widths: list[float], st: dict[str, ParagraphStyle], font_size: float = 6.8) -> Table:
    tbl_s = ParagraphStyle("tcell", parent=st["tbl"], fontSize=font_size, leading=font_size + 1.8)
    hdr_s = ParagraphStyle("thcell", parent=st["tbl_h"], fontSize=font_size, leading=font_size + 1.8)
    data = [[Paragraph(str(h), hdr_s) for h in headers]]
    for r in rows:
        data.append([Paragraph(str(c), tbl_s) if not isinstance(c, Paragraph) else c for c in r])
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), C_DARK),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, C_LIGHT_ROW]),
                ("GRID", (0, 0), (-1, -1), 0.35, C_BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ]
        )
    )
    return t


def _callout_box(html: str, width: float, bg=C_INDIGO_BG, border=C_INDIGO, st: dict | None = None) -> Table:
    style = st["callout"] if st else ParagraphStyle("cb", fontName="Helvetica", fontSize=8.3, leading=11.5, textColor=C_DARK)
    t = Table([[Paragraph(html, style)]], colWidths=[width])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("LINEBEFORE", (0, 0), (0, -1), 3.5, border),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return t


def _footer_header(canvas, doc):
    canvas.saveState()
    w, h = A4
    if doc.page > 1:
        canvas.setStrokeColor(C_BORDER)
        canvas.setLineWidth(0.5)
        canvas.line(16 * mm, h - 12 * mm, w - 16 * mm, h - 12 * mm)
        canvas.setFont("Helvetica-Bold", 7)
        canvas.setFillColor(C_INDIGO)
        canvas.drawString(16 * mm, h - 10 * mm, "ZIPPTO NIGHT OWL")
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(C_MUTED)
        canvas.drawRightString(w - 16 * mm, h - 10 * mm, "Demand, Profitability & Experiment Evaluation")
        canvas.line(16 * mm, 12 * mm, w - 16 * mm, 12 * mm)
        canvas.drawString(16 * mm, 8.2 * mm, "Confidential Analytics Challenge Submission  |  Data: Zippto Night Owl v1.1")
        canvas.drawRightString(w - 16 * mm, 8.2 * mm, f"Page {doc.page}")
    canvas.restoreState()


def generate_final_report(d: dict, figs: dict[str, Path]) -> Path:
    out_path = REPORTS_DIR / "final_report.pdf"
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=17 * mm,
        bottomMargin=17 * mm,
        title="Zippto Night Owl — Final Analytical Report",
    )
    W = A4[0] - 32 * mm
    st = _styles()
    story = []

    dq = d["dq"]
    ue = d["ue"]
    n = ue["since_launch_night"]
    day = ue["since_launch_day"]
    exp = d["exp"]
    cust = d["cust"]
    fc = d["fc"]
    assoc = cust["association_model"]

    # ---------------- COVER PAGE ----------------
    story.append(Spacer(1, 22 * mm))
    story.append(Paragraph("INDIA AI OPEN  •  ROUND 2  •  DATA ANALYST BUILD", st["kicker"]))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("ZIPPTO NIGHT OWL", st["cover_title"]))
    story.append(Paragraph("Data-Driven Analysis of Midnight Grocery Delivery", st["cover_sub"]))
    story.append(Paragraph("Demand, Profitability and Experiment Evaluation", ParagraphStyle("sub2", parent=st["body"], fontSize=11, textColor=C_SLATE)))
    story.append(Spacer(1, 8 * mm))
    story.append(HRFlowable(width="100%", thickness=2, color=C_INDIGO))
    story.append(Spacer(1, 8 * mm))

    kpi_strip = Table(
        [
            [
                Paragraph("<b>316,981</b><br/><font size=7 color='#64748B'>CLEANED DELIVERED ORDERS</font>", st["body"]),
                Paragraph(f"<b>INR {n['fully_loaded_contribution_per_order']:.2f}</b><br/><font size=7 color='#64748B'>NIGHT CM / ORDER (LOADED)</font>", st["body"]),
                Paragraph(f"<b>+{exp['night_orders_percent_lift']:.2f}%</b><br/><font size=7 color='#64748B'>FREE-DELIVERY LIFT (ITT)</font>", st["body"]),
                Paragraph(f"<b>{fc['forecast_orders_next_28_days']:,.0f}</b><br/><font size=7 color='#64748B'>28-DAY NIGHT FORECAST</font>", st["body"]),
            ]
        ],
        colWidths=[W / 4] * 4,
    )
    kpi_strip.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), C_INDIGO_BG),
                ("BOX", (0, 0), (-1, -1), 0.75, C_INDIGO),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, C_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(kpi_strip)
    story.append(Spacer(1, 14 * mm))

    story.append(
        _callout_box(
            "<b>CENTRAL DECISION: MODIFY NIGHT OPERATIONS — DO NOT SHUT DOWN OR BLINDLY SCALE.</b><br/>"
            "Night delivery is <b>variable-margin positive (+INR 48.71/order)</b>, but INR 20.61L in fixed store-night costs push "
            "fully loaded margin to <b>-INR 21.52/order</b> (-INR 6.32L over 8 weeks). Keep Bengaluru and Mumbai running with density "
            "optimization, pause/consolidate Gurugram and Hyderabad night stores, and <b>terminate unconditional free delivery</b> "
            "(lift faded from +36.6% in Wk 9 to -0.03% in Wk 16 while cutting profit by INR 12.48/assigned user).",
            W,
            bg=C_AMBER_BG,
            border=C_AMBER,
            st=st,
        )
    )
    story.append(Spacer(1, 42 * mm))
    story.append(
        Paragraph(
            "<b>Dataset:</b> Zippto Night Owl v1.1 (3 Aug – 22 Nov 2026, IST) &nbsp;|&nbsp; "
            "<b>Cities:</b> Bengaluru, Mumbai, Gurugram, Hyderabad<br/>"
            "<b>Stack:</b> Python 3.13, DuckDB, Pandas, SciPy, Statsmodels, Scikit-learn, Plotly, Streamlit, ReportLab, Pytest<br/>"
            "<b>Verification:</b> 18 data-quality assertions, 5 financial reconciliations, SQL = Pandas cross-checks",
            st["cover_meta"],
        )
    )
    story.append(PageBreak())

    # ---------------- EXECUTIVE SUMMARY & PROBLEM ----------------
    story.append(Paragraph("SECTION 01–03  •  EXECUTIVE BRIEFING", st["kicker"]))
    story.append(Paragraph("1. Executive Summary & Business Problem", st["h1"]))
    story.append(
        Paragraph(
            "Zippto launched midnight-to-4 AM grocery delivery (Night = 00:00–03:59 IST; Day = 04:00–23:59 IST, stores closed 04:00–05:59 IST) "
            "eight weeks ago (28 September 2026) "
            "across four Indian metro markets using 16 night-enabled dark stores (4 of 7 stores per city). Simultaneously, "
            "Zippto ran a randomized A/B test waiving the INR 25 night delivery fee for half of its 42,000 customers. "
            "The CFO suspects night operations burn cash; Growth believes midnight access builds enduring customer habits. "
            "This report evaluates both claims rigorously using audited transactional data.",
            st["body"],
        )
    )
    exec_rows = [
        ["Profitability (M2)", f"Night CM: INR {n['fully_loaded_contribution_per_order']:.2f}/order (Var: +INR {n['variable_contribution_per_order']:.2f}) vs Day: +INR {day['fully_loaded_contribution_per_order']:.2f}/order. Total 8-week night loss: INR {n['fully_loaded_contribution']:,.0f}."],
        ["City Dispersion", "Bengaluru (-INR 1.77/order, 45.0 orders/sn) & Mumbai (-INR 9.41/order, 40.1 orders/sn) are near break-even (47.2 orders/sn). Gurugram (-INR 50.65) & Hyderabad (-INR 52.14) operate at half density."],
        ["Free-Delivery Test (M4)", f"ITT night orders/user lift: +{exp['night_orders_percent_lift']:.2f}% (p=1.66e-10). Night conversion NOT significant (p=0.377). Variable CM/user fell INR {abs(exp['night_variable_cm_per_user_effect']):.2f} (-31.0%)."],
        ["Novelty Decay", f"Weekly order lift dropped from +{d['weekly_exp'].iloc[0]['percent_lift']:.1f}% (Wk 9) to {d['weekly_exp'].iloc[-1]['percent_lift']:+.2f}% (Wk 16), descriptive slope {exp['weekly_lift_slope']['lift_slope_per_week']:.2f} pp/week."],
        ["Customer Habits (Bonus)", f"Strong night repeat rate ({100*cust['night_repeat_rate']:.2f}%), but NO evidence of extra daytime halo: pre-launch-adjusted regression beta = {assoc['night_user_coefficient']:+.3f} day orders (p={assoc['p_value']:.3f})."],
        ["4-Week Forecast (Bonus)", f"Seasonal Naive wins chronological 14-day holdout (WAPE {100*fc['evaluation_total'][0]['wape']:.2f}%), projecting {fc['forecast_orders_next_28_days']:,.0f} night orders over the next 28 days (~3,538/week)."],
    ]
    story.append(_styled_table(["Dimension", "Verified Evidence & Key Metric"], exec_rows, [W * 0.25, W * 0.75], st, 7.5))

    # ---------------- DATASET & DATA QUALITY ----------------
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("SECTION 04–07  •  DATA ENGINEERING (M1)", st["kicker"]))
    story.append(Paragraph("2. Dataset Overview, Cleaning & Timezone Normalization", st["h1"]))
    story.append(
        Paragraph(
            f"Raw <b>orders.csv</b> holds <b>{dq['raw_order_rows']:,}</b> rows across 16 weeks (3 Aug – 22 Nov 2026 IST; "
            "plus 36 REFUNDED rows processed in the early hours of 23 Nov for prior delivered orders). Dimension tables cover "
            "42,000 customers, 28 stores (16 night-enabled), 240 riders, and 42,000 experiment assignments (1:1 match with customers; "
            "zero missing foreign keys after removing test accounts).",
            st["body"],
        )
    )
    story.append(
        _callout_box(
            f"<b>Timezone Rule (Applied BEFORE Night/Day Classification):</b> All <b>{dq['utc_stamped_raw_rows']:,}</b> "
            f"<code>legacy_pos</code> rows carry a trailing <code>Z</code> (UTC) and are converted to IST (+05:30; no DST). "
            f"All 238,025 <code>app</code> rows are naive IST and left unshifted. Failing to normalize UTC would misclassify "
            f"<b>{dq.get('utc_misclassified_post_launch_delivered', 0):,}</b> post-launch delivered orders between night and day.",
            W,
            st=st,
        )
    )
    story.append(Spacer(1, 3 * mm))
    dq_rows = [
        [r["Issue"], f"{r['Raw_Row_Count']:,}", f"{r['Affected_Rows']:,}", r["Cleaning_Action"], f"{r['Remaining_Rows']:,}", r["Validation_Status"]]
        for _, r in d["dq_df"].iterrows()
    ]
    story.append(_styled_table(["Issue", "Raw", "Affected", "Action Taken", "Remaining", "Status"], dq_rows, [W * 0.21, W * 0.09, W * 0.09, W * 0.44, W * 0.10, W * 0.07], st, 6.2))
    story.append(Spacer(1, 3 * mm))
    story.append(
        Paragraph(
            f"<b>Refund & Duplicate Notes:</b> Of {dq['duplicate_order_rows_removed']:,} duplicate order rows removed "
            f"({dq.get('duplicate_pairs_dual_utc_ist',0):,} UTC/IST cross-system pairs, {dq.get('duplicate_pairs_both_ist',0):,} IST–IST, "
            f"{dq.get('duplicate_pairs_both_utc',0):,} UTC–UTC), 1,133 are exact full-row copies. Refund rows ({dq['refund_rows_kept']:,} unique, "
            "ratio 20%–100% of parent GMV) are kept separate, linked via parent <code>order_id</code> (stripping <code>-R</code>), "
            "and attributed to their parent order's night/day and launch window — critical because 2,946 refund processing timestamps "
            "fall between 00–04 IST versus only 1,357 parent orders actually placed at night.",
            st["small"],
        )
    )

    story.append(PageBreak())

    # ---------------- 12 BUSINESS QUESTIONS ----------------
    story.append(Paragraph("SECTION 08–09  •  OFFICIAL ANSWER TABLE (M3)", st["kicker"]))
    story.append(Paragraph("3. All 12 Business Questions (DuckDB SQL, Cross-Validated in Pandas)", st["h1"]))
    ans_rows = []
    for _, r in d["ans_df"].iterrows():
        ans_rows.append(
            [
                Paragraph(f"<b>{r['Question_ID']}</b>", st["tbl"]),
                Paragraph(f"<b>{r['Business_Question']}</b><br/><font size=5.5 color='#64748B'>{r['Metric_Definition']}</font>", st["tbl"]),
                Paragraph(f"<b>{r['Result']}</b><br/><font size=5.5 color='#059669'>{r['Validation_Status']}</font>", st["tbl"]),
                Paragraph(r["SQL_Query"], st["sql"]),
            ]
        )
    story.append(_styled_table(["ID", "Question & Definition", "Result & Check", "DuckDB SQL Query"], ans_rows, [W * 0.05, W * 0.30, W * 0.25, W * 0.40], st, 6.0))

    story.append(PageBreak())

    # ---------------- UNIT ECONOMICS ----------------
    story.append(Paragraph("SECTION 10–13  •  FINANCIAL MODELLING (M2)", st["kicker"]))
    story.append(Paragraph("4. Unit Economics, Waterfall & Break-Even Analysis", st["h1"]))
    story.append(
        Paragraph(
            "Per <b>cost_sheet.json</b> and <b>cost_rider_by_hour.csv</b>: "
            "<i>Net Revenue = 22% × (GMV − Discount) + Delivery Fee</i>. "
            "Variable contribution subtracts rider cost (INR 58 night, INR 42 shoulder 22–23h, INR 34 daytime 06–21h) "
            "and packaging (INR 7/order). Fixed night store cost (INR 2,300/store-night) is applied to all 16 night-enabled "
            "stores across all 56 nights from 28 Sep to 22 Nov 2026 (<b>896 store-nights = INR 20,60,800</b>). "
            "All 896 store-nights recorded 10–66 orders (zero-order nights handled structurally and tested via Pytest). "
            "Refunds are tracked separately as net GMV and refund rate so they are never double-counted.",
            st["body"],
        )
    )
    story.append(Image(str(figs["waterfall"]), width=W, height=W * 3.2 / 7.2))
    story.append(Spacer(1, 3 * mm))
    story.append(Image(str(figs["city"]), width=W, height=W * 2.95 / 7.4))
    story.append(Spacer(1, 3 * mm))

    ue_rows = []
    for _, r in d["city_df"].sort_values("fully_loaded_contribution_per_order").iterrows():
        ue_rows.append(
            [
                r["city"],
                f"{int(r['orders']):,}",
                f"{r['orders']/(4*56):.1f}",
                f"{r['break_even_orders_per_store_night']:.1f}",
                f"INR {r['variable_contribution_per_order']:.2f}",
                f"INR {r['store_night_cost']:,.0f}",
                f"INR {r['fully_loaded_contribution_per_order']:.2f}",
                f"INR {r['fully_loaded_contribution']:,.0f}",
            ]
        )
    story.append(
        _styled_table(
            ["City", "Night Orders", "Ord/Store-Night", "Break-Even", "Var CM/Ord", "Store Cost", "Loaded CM/Ord", "Total Night CM"],
            ue_rows,
            [W * 0.13, W * 0.11, W * 0.13, W * 0.10, W * 0.12, W * 0.13, W * 0.13, W * 0.15],
            st,
            6.5,
        )
    )
    story.append(Spacer(1, 3 * mm))
    story.append(Image(str(figs["hourly"]), width=W, height=W * 2.75 / 7.2))
    story.append(
        Paragraph(
            f"<b>Refund Methodology (Primary vs Sensitivity):</b> The primary contribution margin follows <i>cost_sheet.json</i> "
            f"and does <b>not</b> deduct refunds (reported separately as Net GMV and Refund Rate). "
            f"Under the <b>alternative 22% gross-margin refund reversal sensitivity</b> "
            f"(deducting INR {n['refunds']*0.22:,.0f} night; INR {day['refunds']*0.22:,.0f} day), "
            f"night CM shifts from <b>INR {n['fully_loaded_contribution_per_order']:.2f}/order</b> (INR {n['fully_loaded_contribution']:,.0f}) "
            f"to <b>INR {n['contribution_after_refund_reversal']/n['orders']:.2f}/order</b> (INR {n['contribution_after_refund_reversal']:,.0f}), "
            f"and day CM shifts from <b>+INR {day['fully_loaded_contribution_per_order']:.2f}/order</b> to "
            f"<b>+INR {day['contribution_after_refund_reversal']/day['orders']:.2f}/order</b>. "
            "Hours 00–03 IST all show similar variable margin (~INR 48–49/order); fixed store cost spreads evenly over night volume, "
            "meaning hour 03 (2,963 orders) contributes minimal absolute volume relative to 00–01 (21,077 orders, 72% of night demand).",
            st["small"],
        )
    )
    story.append(Spacer(1, 3 * mm))
    hr_rows = [
        [
            f"{int(r['hour']):02d}:00–{int(r['hour'])+1:02d}:00",
            f"{int(r['orders']):,}",
            f"INR {r['aov']:.2f}",
            f"INR {r['rider_cost']/r['orders']:.2f}",
            f"INR {r['variable_contribution_per_order']:.2f}",
            f"INR {r['allocated_store_cost_per_order']:.2f}",
            f"INR {r['hour_contribution_with_allocated_store_cost']:.2f}",
        ]
        for _, r in d["hour_df"].loc[d["hour_df"]["is_night"]].sort_values("hour").iterrows()
    ]
    story.append(Paragraph("Night Hour-by-Hour Profitability Breakdown (00:00–04:00 IST)", st["h2"]))
    story.append(
        _styled_table(
            ["Hour (IST)", "Orders", "AOV", "Rider/Ord", "Var CM/Ord", "Alloc. Store/Ord", "Loaded CM/Ord"],
            hr_rows,
            [W * 0.14, W * 0.11, W * 0.13, W * 0.13, W * 0.15, W * 0.17, W * 0.17],
            st,
            6.8,
        )
    )
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("Day vs Night P&amp;L Reconciliation (Post-Launch, 28 Sep – 22 Nov 2026)", st["h2"]))
    pnl_rows = [
        ["Delivered Orders", f"{n['orders']:,}", f"{day['orders']:,}"],
        ["Gross GMV", f"INR {n['gmv']:,.0f}", f"INR {day['gmv']:,.0f}"],
        ["Less: Discounts", f"INR {n['discounts']:,.0f}", f"INR {day['discounts']:,.0f}"],
        ["Net Revenue (22% net goods + fee)", f"INR {n['net_revenue']:,.0f}", f"INR {day['net_revenue']:,.0f}"],
        ["Less: Rider Cost", f"INR {n['rider_cost']:,.0f}", f"INR {day['rider_cost']:,.0f}"],
        ["Less: Packaging Cost", f"INR {n['packaging_cost']:,.0f}", f"INR {day['packaging_cost']:,.0f}"],
        ["Variable Contribution", f"INR {n['variable_contribution']:,.0f} (+INR {n['variable_contribution_per_order']:.2f}/ord)", f"INR {day['variable_contribution']:,.0f} (+INR {day['variable_contribution_per_order']:.2f}/ord)"],
        ["Less: Night Store Fixed Cost (896 store-nights)", f"INR {n['store_night_cost']:,.0f} (INR 70.23/ord)", "INR 0"],
        ["Fully Loaded Contribution (Primary, cost_sheet.json)", f"INR {n['fully_loaded_contribution']:,.0f} (INR {n['fully_loaded_contribution_per_order']:.2f}/ord)", f"INR {day['fully_loaded_contribution']:,.0f} (+INR {day['fully_loaded_contribution_per_order']:.2f}/ord)"],
        ["Sensitivity: 22% Refund Margin Reversal", f"-INR {n['refunds']*0.22:,.0f} (-INR {n['refunds']*0.22/n['orders']:.2f}/ord)", f"-INR {day['refunds']*0.22:,.0f} (-INR {day['refunds']*0.22/day['orders']:.2f}/ord)"],
        ["Sensitivity: CM After 22% Refund Reversal", f"INR {n['contribution_after_refund_reversal']:,.0f} (INR {n['contribution_after_refund_reversal']/n['orders']:.2f}/ord)", f"INR {day['contribution_after_refund_reversal']:,.0f} (+INR {day['contribution_after_refund_reversal']/day['orders']:.2f}/ord)"],
        ["Memo: Refunded GMV (linked to parent)", f"INR {n['refunds']:,.0f} (2.72%)", f"INR {day['refunds']:,.0f} (1.81%)"],
    ]
    story.append(_styled_table(["Line Item", "Night (00:00–03:59 IST)", "Day (04:00–23:59 IST)"], pnl_rows, [W * 0.42, W * 0.29, W * 0.29], st, 6.8))

    story.append(PageBreak())

    # ---------------- EXPERIMENT ANALYSIS ----------------
    story.append(Paragraph("SECTION 14–18  •  EXPERIMENT EVALUATION (M4)", st["kicker"]))
    story.append(Paragraph("5. Free-Delivery A/B Experiment (Intention-to-Treat)", st["h1"]))
    story.append(
        Paragraph(
            f"All 42,000 assigned customers are analyzed at the user level (zero-order customers retained in every ITT denominator; "
            f"<b>{exp['bootstrap_draws']:,}-draw</b> percentile bootstrap, seed {exp['seed']}). "
            "Compliance is <b>100%</b>: all 15,754 night orders in <i>free_delivery</i> paid INR 0 fee; all 13,589 night orders in "
            "<i>control</i> paid INR 25. Randomization checks pass on assignment split (50.23% vs 49.77%), city distribution (p=0.492), "
            "and pre-launch orders/user (p=0.826). Note a small imbalance in signup tenure (253.6 vs 256.6 days, p=0.009), "
            "which does not invalidate randomization; covariate adjustment below confirms conclusions hold. "
            f"<i>Note:</i> Because night store costs are fixed across arms, causal profit effect uses variable CM; "
            f"order-allocated night CM/user (descriptive only) is INR {exp['night_allocated_cm_descriptive_treatment']:.2f} (T) vs "
            f"INR {exp['night_allocated_cm_descriptive_control']:.2f} (C).",
            st["body"],
        )
    )
    story.append(Image(str(figs["experiment"]), width=W, height=W * 2.65 / 7.4))
    story.append(Spacer(1, 3 * mm))

    exp_rows = []
    for _, r in d["exp_df"].iterrows():
        cond = "Cond." if r["conditional_on_purchase"] else "ITT"
        p_txt = f"{r['p_value']:.2e}" if r["p_value"] < 0.001 else f"{r['p_value']:.3f}"
        exp_rows.append(
            [
                r["metric"].replace("_", " "),
                cond,
                f"{r['treatment_mean']:.4f}",
                f"{r['control_mean']:.4f}",
                f"{r['percent_lift']:+.2f}%",
                f"[{r['ci95_low']:+.4f}, {r['ci95_high']:+.4f}]",
                p_txt,
            ]
        )
    story.append(
        _styled_table(
            ["Metric", "Type", "Treatment", "Control", "% Lift", "95% Bootstrap CI (Diff)", "p-value"],
            exp_rows,
            [W * 0.31, W * 0.07, W * 0.11, W * 0.11, W * 0.09, W * 0.21, W * 0.10],
            st,
            6.1,
        )
    )
    story.append(Spacer(1, 2.5 * mm))
    story.append(
        _callout_box(
            "<b>Novelty Effect & Commercial Verdict:</b> Weekly lift decayed monotonically from <b>+36.6% (Wk 9, p=5.6e-17)</b> "
            "to <b>-0.03% (Wk 16, p=0.994)</b> (descriptive slope -4.26 pp/week across 8 repeated-measure weeks; interpret cautiously). "
            "Crucially, <b>night conversion did not move significantly</b> (+0.35 pp, p=0.377). Free delivery simply subsidized repeat "
            "night orders by waiving INR 25/order, reducing night variable CM by <b>INR 12.48/assigned user (-31.0%)</b>.",
            W,
            bg=C_RED_BG,
            border=C_RED,
            st=st,
        )
    )
    story.append(Spacer(1, 2.5 * mm))
    rob_meta = exp.get("regression_robustness", {})
    rob_rows = []
    for _, r in d["rob_df"].iterrows():
        up = f"{r['unadjusted_p_value']:.2e}" if r["unadjusted_p_value"] < 0.001 else f"{r['unadjusted_p_value']:.3f}"
        ap = f"{r['adjusted_p_value']:.2e}" if r["adjusted_p_value"] < 0.001 else f"{r['adjusted_p_value']:.3f}"
        rob_rows.append(
            [
                r["outcome"].replace("_", " "),
                f"{r['unadjusted_coef']:+.4f} ({up})",
                f"{r['adjusted_coef']:+.4f} ({ap})",
                f"[{r['adjusted_ci95_low']:+.4f}, {r['adjusted_ci95_high']:+.4f}]",
                f"{r['pct_change_in_estimate']:+.2f}%",
            ]
        )
    story.append(Paragraph("Tenure Imbalance Robustness Check (OLS HC3: City, Pre-Launch Orders &amp; Signup Tenure)", st["h2"]))
    story.append(
        _styled_table(
            ["Outcome (ITT)", "Unadjusted (p)", "Adjusted (p)", "Adjusted 95% CI", "Shift %"],
            rob_rows,
            [W * 0.31, W * 0.19, W * 0.19, W * 0.22, W * 0.09],
            st,
            5.9,
        )
    )
    if rob_meta:
        story.append(Paragraph(f"<b>Assessment:</b> {rob_meta['interpretation']}", st["small"]))

    # ---------------- CUSTOMER BEHAVIOUR & FORECAST ----------------
    story.append(PageBreak())
    story.append(Paragraph("SECTION 19–20  •  BONUS ANALYSES", st["kicker"]))
    story.append(Paragraph("6. Cross-Day Customer Behaviour & Four-Week Demand Forecast", st["h1"]))
    story.append(Image(str(figs["customers"]), width=W * 0.92, height=W * 0.92 * 2.55 / 6.8))
    story.append(
        Paragraph(
            f"Of 42,000 assigned users, <b>{cust['night_customers']:,}</b> placed at least one night order since launch "
            f"(<b>{cust['customers_with_both_night_and_day']:,}</b> shopped both night and day; night repeat rate <b>{100*cust['night_repeat_rate']:.2f}%</b>). "
            f"However, night customers placed <b>{cust['day_orders_per_night_customer']:.3f}</b> day orders vs <b>{cust['day_orders_per_non_night_customer']:.3f}</b> "
            f"for non-night users. Holding pre-launch order count constant (OLS R² = {assoc['r_squared']:.3f}), the night-user coefficient is "
            f"<b>{assoc['night_user_coefficient']:+.3f} day orders</b> (95% CI [{assoc['ci95_low']:+.3f}, {assoc['ci95_high']:+.3f}], p = {assoc['p_value']:.3f}). "
            "Descriptive association only — no evidence supports a daytime habit halo.",
            st["body"],
        )
    )
    story.append(Image(str(figs["forecast"]), width=W, height=W * 2.8 / 7.2))
    fc_rows = [
        [r["scope"], r["model"].replace("_", " ").title(), f"{r['mae']:.2f}", f"{r['rmse']:.2f}", f"{100*r['wape']:.2f}%"]
        for _, r in d["fc_eval"].loc[d["fc_eval"]["scope"].eq("All cities")].sort_values("wape").iterrows()
    ]
    story.append(_styled_table(["Scope", "Model (14-Day Chronological Holdout)", "MAE", "RMSE", "WAPE"], fc_rows, [W * 0.18, W * 0.37, W * 0.15, W * 0.15, W * 0.15], st, 6.8))
    story.append(Paragraph(f"<b>Short-History Limitation:</b> {fc['limitations']}", st["small"]))

    story.append(PageBreak())

    # ---------------- RECOMMENDATIONS, RISKS, AI JUDGMENT ----------------
    story.append(Paragraph("SECTION 21–24  •  STRATEGY, GOVERNANCE & AI JUDGMENT (M7)", st["kicker"]))
    story.append(Paragraph("7. Strategic Recommendations & Roadmap", st["h1"]))
    rec_rows = [
        ["1. End Unconditional Free Delivery", "Immediate (Day 1)", "Restore INR 25 night fee across all cohorts; saves ~INR 2.6L per 8 weeks in waived fee margin with minimal long-run demand loss (Wk 16 lift = -0.03%)."],
        ["2. Consolidate Hyderabad & Gurugram", "Weeks 1–2", "At 22.6 and 23.4 orders/store-night (~half of break-even 47.2), cut from 4 to 2 night hubs per city or pause 02–04 IST. Targets INR 5.15L/8-wk fixed-cost reduction."],
        ["3. Protect & Optimize Bengaluru & Mumbai", "Weeks 2–6", "Already at 45.0 (-INR 1.77/ord) and 40.1 (-INR 9.41/ord). Push +2 to +8 orders/store-night via higher minimum basket / smart bundling (e.g., free delivery above INR 599) to cross break-even."],
        ["4. Trim Hour 03 & Tighten Refund Controls", "Weeks 3–8", "Hour 03 drives only 10% of night orders. Investigate why night refund rate (2.72%) is 1.5× day (1.81%) — cold-chain/picking errors erode an extra INR 83K+ in margin."],
        ["5. Test Targeted Habit Mechanics", "Q1 Next Cycle", "Replace flat fee waivers with basket-threshold incentives and track true 12-week retention & contribution/user before expanding to new cities."],
    ]
    story.append(_styled_table(["Action", "Timeline", "Data-Backed Rationale & Expected Impact"], rec_rows, [W * 0.27, W * 0.14, W * 0.59], st, 7.2))

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("8. Key Risks & Limitations", st["h1"]))
    story.append(
        Paragraph(
            "• <b>Short Observation Window:</b> Only 8 post-launch weeks (56 nights); forecast intervals cannot capture seasonal holidays, competitor promos, or policy changes.<br/>"
            "• <b>Repeat-Measure Weekly Tests:</b> The novelty-decay linear slope uses 8 correlated weekly points on the same customers and should be treated as directional.<br/>"
            "• <b>Small Tenure Imbalance:</b> Treatment users signed up ~3 days later on average (p=0.009), though pre-launch orders are balanced (p=0.826).<br/>"
            "• <b>Unobserved Costs:</b> Dark-store electricity, security, shrinkage, and customer support overhead beyond cost_sheet.json are not modeled; true night loss could be higher.<br/>"
            "• <b>Causal Limits on Cross-Day Habits:</b> Night vs non-night comparison is observational; even controlling for pre-launch frequency cannot rule out unobserved selection.",
            st["body"],
        )
    )

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("9. Honest AI Usage & Validation Log (M7)", st["h1"]))
    story.append(
        Paragraph(
            "AI coding assistance accelerated pipeline scaffolding, SQL drafting, Streamlit layout, and ReportLab formatting. "
            "Every analytical number was independently cross-validated via DuckDB SQL vs Pandas, automated Pytest suites, "
            "and direct inspection of raw CSV distributions. Below are <b>four real errors caught and corrected</b> during execution:",
            st["body"],
        )
    )
    ai_rows = [
        ["Operator Precedence Bug", "src/data_cleaning.py", "Execution raised ValueError: -325643 unexpected status because ~ applied to .sum() instead of boolean mask. Fixed with (~mask).sum()."],
        ["DuckDB UTC Type Inference", "src/metrics.py & sql/*.sql", "Q11 SQL==Pandas cross-check FAILED (SQL returned 0 vs Pandas 102,224) because read_csv_auto parsed ISO timestamps and stripped trailing Z. Fixed with types={'created_at':'VARCHAR'}."],
        ["Premature UI Callout Wording", "dashboard/*.py", "Early dashboard draft assumed negative variable margin; actual outputs proved variable CM is +INR 48.71/order (fixed cost drives loss). Updated all UI text to match real data."],
        ["Store-Night Calendar Note", "src/unit_economics.py", "Prior comment claimed operating orders spilled into Nov 23. Raw check showed all 36 Nov 23 rows are REFUNDED rows; calendar verified at exactly 56 nights (896 store-nights)."],
    ]
    story.append(_styled_table(["Issue Caught", "Location", "How Detected & Corrected"], ai_rows, [W * 0.25, W * 0.21, W * 0.54], st, 6.8))

    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("10. Conclusion", st["h1"]))
    story.append(
        _callout_box(
            "Zippto Night Owl is <b>neither an unfixable cash incinerator nor a proven habit engine</b>. "
            "Core unit economics work (+INR 48.71 variable margin/order) and night buyers repeat heavily (85.7%). "
            "The business loses money today for two fixable reasons: <b>under-dense night stores in Hyderabad and Gurugram</b> "
            "and an <b>unprofitable, decaying free-delivery subsidy</b>. Executing the targeted restructuring immediately converts "
            "Bengaluru and Mumbai toward profitability while protecting Zippto's core daytime margin engine (+INR 97.17/order).",
            W,
            bg=C_GREEN_BG,
            border=C_GREEN,
            st=st,
        )
    )

    doc.build(story, onFirstPage=_footer_header, onLaterPages=_footer_header)
    return out_path


def generate_cfo_memo(d: dict, figs: dict[str, Path]) -> Path:
    """Generate a crisp, strictly ONE-PAGE executive CFO decision memo."""
    out_path = REPORTS_DIR / "cfo_memo.pdf"
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title="Zippto Night Owl — One-Page CFO Decision Memo",
    )
    W = A4[0] - 28 * mm
    st = _styles()
    n = d["ue"]["since_launch_night"]
    day = d["ue"]["since_launch_day"]
    exp = d["exp"]
    cust = d["cust"]
    assoc = cust["association_model"]
    story = []

    # Header banner
    hdr = Table(
        [
            [
                Paragraph("<font color='#A5B4FC' size=7><b>EXECUTIVE DECISION MEMORANDUM</b></font><br/><font color='white' size=15><b>ZIPPTO NIGHT OWL — PROFITABILITY VERDICT</b></font>", st["body"]),
                Paragraph("<font color='#CBD5E1' size=7.2><b>TO:</b> Chief Financial Officer<br/><b>FROM:</b> Analytics Team<br/><b>PERIOD:</b> 28 Sep – 22 Nov 2026 (8 Wks)</font>", ParagraphStyle("hr", parent=st["body"], alignment=TA_RIGHT, leading=9.5)),
            ]
        ],
        colWidths=[W * 0.65, W * 0.35],
    )
    hdr.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), C_DARK),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 11),
                ("RIGHTPADDING", (0, 0), (-1, -1), 11),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.append(hdr)
    story.append(Spacer(1, 3.5 * mm))

    # Decision box
    story.append(
        _callout_box(
            "<b>DECISION: MODIFY — DO NOT SHUT DOWN, DO NOT SCALE.</b> "
            "Night delivery is <b>variable-margin positive (+INR 48.71/order)</b> but loses <b>INR 6.32L over 8 weeks (-INR 21.52/order)</b> "
            "due to INR 20.61L in fixed dark-store costs. Immediately <b>(1) end free delivery</b>, <b>(2) halve or pause night stores in Hyderabad &amp; Gurugram</b>, "
            "and <b>(3) retain &amp; optimize Bengaluru &amp; Mumbai</b> (already near break-even).",
            W,
            bg=C_AMBER_BG,
            border=C_AMBER,
            st=st,
        )
    )
    story.append(Spacer(1, 3 * mm))

    # KPI strip
    k_t = Table(
        [
            [
                Paragraph(f"<font size=12 color='#DC2626'><b>INR {n['fully_loaded_contribution_per_order']:.2f}</b></font><br/><font size=6.5 color='#64748B'>NIGHT CM / ORDER (LOADED)</font>", ParagraphStyle("k", alignment=TA_CENTER, leading=11)),
                Paragraph(f"<font size=12 color='#059669'><b>+INR {day['fully_loaded_contribution_per_order']:.2f}</b></font><br/><font size=6.5 color='#64748B'>DAY CM / ORDER</font>", ParagraphStyle("k", alignment=TA_CENTER, leading=11)),
                Paragraph(f"<font size=12 color='#4F46E5'><b>47.2</b></font><br/><font size=6.5 color='#64748B'>BREAK-EVEN ORD / STORE-NIGHT</font>", ParagraphStyle("k", alignment=TA_CENTER, leading=11)),
                Paragraph(f"<font size=12 color='#DC2626'><b>-INR {abs(exp['night_variable_cm_per_user_effect']):.2f}</b></font><br/><font size=6.5 color='#64748B'>FREE-DELIV. PROFIT / USER</font>", ParagraphStyle("k", alignment=TA_CENTER, leading=11)),
            ]
        ],
        colWidths=[W / 4] * 4,
    )
    k_t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), C_LIGHT_ROW),
                ("BOX", (0, 0), (-1, -1), 0.6, C_BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, C_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(k_t)
    story.append(Spacer(1, 3 * mm))

    # 3 Evidence Blocks
    ev_style = ParagraphStyle("ev", parent=st["body"], fontSize=7.7, leading=10.3, spaceAfter=3)
    story.append(Paragraph("<b>EVIDENCE 1 — UNIT ECONOMICS (NIGHT VS DAY)</b>", ParagraphStyle("eh", parent=st["kicker"], fontSize=7.2, spaceBefore=2)))
    story.append(
        Paragraph(
            f"Across <b>29,343 night orders</b> (16.9% share) and 896 store-nights (16 stores × 56 nights × INR 2,300), "
            f"each night order generates INR 113.71 net revenue against INR 58.00 rider and INR 7.00 packaging = <b>+INR 48.71 variable CM</b>. "
            f"Fixed store-night overhead (INR 70.23/order) turns <b>primary</b> fully loaded night CM to <b>-INR 21.52/order</b> (-INR 6.32L total). "
            f"Under the <b>alternative 22% refund reversal sensitivity</b> (-INR 0.83L), night CM is <b>-INR 24.36/order</b> (-INR 7.15L). "
            f"Night refund rate (2.72%) is 1.5× day (1.81%). Day orders earn <b>+INR 97.17/order</b> primary (+INR 94.88/order after 22% refund reversal).",
            ev_style,
        )
    )
    story.append(Image(str(figs["waterfall"]), width=W * 0.90, height=W * 0.90 * 2.7 / 7.2))
    story.append(Spacer(1, 2 * mm))

    story.append(Paragraph("<b>EVIDENCE 2 — CITY & HOURLY PROFITABILITY</b>", ParagraphStyle("eh", parent=st["kicker"], fontSize=7.2)))
    c_rows = [
        [
            r["city"],
            f"{int(r['orders']):,}",
            f"{r['orders']/(4*56):.1f}",
            f"INR {r['fully_loaded_contribution_per_order']:.2f}",
            f"INR {r['fully_loaded_contribution']:,.0f}",
            "Keep & Optimize" if r["city"] in ("Bengaluru", "Mumbai") else "Consolidate / Pause",
        ]
        for _, r in d["city_df"].sort_values("fully_loaded_contribution_per_order", ascending=False).iterrows()
    ]
    story.append(_styled_table(["City", "Orders", "Ord/Store-Night", "Loaded CM/Ord", "8-Wk Loss", "Recommended Action"], c_rows, [W * 0.16, W * 0.11, W * 0.15, W * 0.16, W * 0.16, W * 0.26], st, 6.9))
    story.append(Spacer(1, 2 * mm))
    story.append(
        Paragraph(
            "Hours 00:00–02:00 generate <b>72% of night demand</b> (21,077 orders), whereas hour 03:00 delivers only 2,963 orders (10%). "
            "Fixed cost spreads evenly across low-density stores; consolidating Gurugram and Hyderabad from 4→2 night hubs eliminates "
            "half of their INR 10.30L combined store-night bill (~<b>INR 5.15L saved per 8 weeks</b>).",
            ev_style,
        )
    )

    story.append(Paragraph("<b>EVIDENCE 3 — FREE-DELIVERY EXPERIMENT & GROWTH HALO</b>", ParagraphStyle("eh", parent=st["kicker"], fontSize=7.2)))
    story.append(
        Paragraph(
            f"<b>Free delivery buys temporary volume, not profitable customers.</b> Across 42,000 randomized users (100% fee compliance), "
            f"free delivery lifted night orders/user by <b>+{exp['night_orders_percent_lift']:.2f}%</b> (p=1.66e-10) — but <b>did NOT significantly lift "
            f"new night conversion</b> (21.5% vs 21.2%, p=0.377). Waiving INR 25/order destroyed <b>-INR 12.48/assigned user</b> in night variable CM (-31.0%), "
            f"and the weekly lift faded from <b>+36.6% (Wk 9) to -0.03% (Wk 16)</b>. Meanwhile, Growth's daytime habit hypothesis is unsupported: "
            f"night buyers order 3.44 day orders vs 3.44 for non-night buyers (pre-launch-adjusted regression beta = <b>{assoc['night_user_coefficient']:+.3f}</b>, p=0.241). "
            f"Night buyers do repeat at night (85.7%), which we can retain without giving away delivery fees.",
            ev_style,
        )
    )
    story.append(Spacer(1, 2 * mm))

    # Next actions & risks side by side
    left = Paragraph(
        "<b>RECOMMENDED NEXT ACTIONS (NEXT 30 DAYS)</b><br/>"
        "• <b>Day 1:</b> End unconditional free delivery; restore INR 25 night fee.<br/>"
        "• <b>Wk 1–2:</b> Cut Gurugram &amp; Hyderabad from 4 → 2 night hubs (or pause).<br/>"
        "• <b>Wk 2–4:</b> Test INR 599+ basket threshold in Bengaluru &amp; Mumbai to lift orders/store-night past 47.2 break-even.<br/>"
        "• <b>Wk 4:</b> Audit 2.72% night refund rate &amp; evaluate trimming 03:00–04:00 slot.",
        ParagraphStyle("act", parent=st["body"], fontSize=7.4, leading=10.0),
    )
    right = Paragraph(
        "<b>KEY RISKS &amp; MONITORING</b><br/>"
        "• Demand forecast (~14,152 orders next 28d) reflects only 8 weeks of data.<br/>"
        "• Unmodeled night costs (power, shrinkage, support) could worsen true loss.<br/>"
        "• Ending free delivery may cause short-term churn among price-sensitive repeaters.<br/>"
        "• <b>Gate:</b> Re-evaluate night P&amp;L at Week 24; exit any city still &lt;40 ord/store-night.",
        ParagraphStyle("rsk", parent=st["body"], fontSize=7.4, leading=10.0),
    )
    two_col = Table([[left, right]], colWidths=[W * 0.52, W * 0.48])
    two_col.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), C_GREEN_BG),
                ("BACKGROUND", (1, 0), (1, 0), C_LIGHT_ROW),
                ("LINEBEFORE", (0, 0), (0, 0), 3, C_GREEN),
                ("LINEBEFORE", (1, 0), (1, 0), 3, C_SLATE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(two_col)
    story.append(Spacer(1, 2.5 * mm))
    story.append(
        Paragraph(
            "All figures reconciled to Zippto Night Owl v1.1 (cleaned_orders.parquet, orders_enriched.parquet, DuckDB SQL M3). "
            "Full methodology, SQL queries, statistical intervals, and 4-week forecast appear in <i>final_report.pdf</i>.",
            ParagraphStyle("ft", parent=st["small"], fontSize=6.6, alignment=TA_CENTER),
        )
    )

    doc.build(story)
    return out_path


def generate_all_reports() -> dict[str, Path]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    d = _load_all()
    figs = _generate_figures(d)
    final_pdf = generate_final_report(d, figs)
    memo_pdf = generate_cfo_memo(d, figs)
    return {"final_report": final_pdf, "cfo_memo": memo_pdf}


if __name__ == "__main__":
    res = generate_all_reports()
    for k, v in res.items():
        print(f"Generated {k}: {v}")
