"""Enterprise KPI card components with inline SVG icons and INR formatting."""

from __future__ import annotations

import streamlit as st

from dashboard.components.styling import svg_icon


def fmt_inr(value: float, decimals: int = 0, signed: bool = False) -> str:
    sign = ""
    if value < 0:
        sign = "−"
    elif signed and value > 0:
        sign = "+"
    abs_val = abs(value)
    if decimals == 0:
        return f"{sign}₹{abs_val:,.0f}"
    return f"{sign}₹{abs_val:,.{decimals}f}"


def fmt_inr_compact(value: float, signed: bool = False) -> str:
    sign = "−" if value < 0 else ("+" if signed and value > 0 else "")
    v = abs(value)
    if v >= 1e7:
        return f"{sign}₹{v / 1e7:.2f} Cr"
    if v >= 1e5:
        return f"{sign}₹{v / 1e5:.2f} L"
    if v >= 1e3:
        return f"{sign}₹{v / 1e3:.1f} K"
    return f"{sign}₹{v:,.0f}"


def kpi_card(
    label: str,
    value: str,
    delta: str | None = None,
    tone: str = "neu",
    icon: str | None = None,
    value_tone: str | None = None,
) -> str:
    icon_color_map = {
        "pos": ("zno-icon-teal", "#0F766E"),
        "neg": ("zno-icon-red", "#DC2626"),
        "warn": ("zno-icon-amber", "#D97706"),
        "blue": ("zno-icon-blue", "#2563EB"),
        "neu": ("zno-icon-slate", "#475569"),
    }
    cls_bg, stroke = icon_color_map.get(tone, icon_color_map["neu"])
    icon_html = (
        f'<div class="zno-kpi-icon {cls_bg}">{svg_icon(icon, stroke, 15)}</div>'
        if icon
        else ""
    )
    val_cls = {
        "pos": "zno-kpi-value zno-kpi-value-pos",
        "neg": "zno-kpi-value zno-kpi-value-neg",
    }.get(value_tone or "", "zno-kpi-value")

    delta_html = ""
    if delta:
        d_cls = {
            "pos": "zno-delta-pos",
            "neg": "zno-delta-neg",
            "warn": "zno-delta-warn",
            "blue": "zno-delta-neu",
            "neu": "zno-delta-neu",
        }.get(tone, "zno-delta-neu")
        delta_html = f'<span class="zno-kpi-delta {d_cls}">{delta}</span>'

    return (
        f'<div class="zno-kpi-card">'
        f'<div class="zno-kpi-top"><span class="zno-kpi-label">{label}</span>{icon_html}</div>'
        f'<div class="{val_cls}">{value}</div>'
        f'{delta_html}'
        f'</div>'
    )


def render_kpi_row(items: list[dict]) -> None:
    """Render a responsive row of enterprise KPI cards."""
    cols = st.columns(len(items), gap="small")
    for col, item in zip(cols, items):
        with col:
            st.markdown(
                kpi_card(
                    label=item["label"],
                    value=item["value"],
                    delta=item.get("delta"),
                    tone=item.get("tone", "neu"),
                    icon=item.get("icon"),
                    value_tone=item.get("value_tone"),
                ),
                unsafe_allow_html=True,
            )
