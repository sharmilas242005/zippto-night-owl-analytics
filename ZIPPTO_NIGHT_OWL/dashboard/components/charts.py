"""Enterprise Plotly chart builders with consistent Bloomberg/Stripe visual styling."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from dashboard.components.styling import PALETTE


def base_layout(
    title: str = "",
    height: int = 355,
    y_title: str = "",
    x_title: str = "",
) -> dict:
    return dict(
        title=dict(
            text=f"<b>{title}</b>" if title else "",
            font=dict(size=13.5, family="Inter, sans-serif", color="#172033"),
            x=0,
            xanchor="left",
            y=0.96,
        ),
        height=height,
        margin=dict(l=16, r=18, t=54 if title else 22, b=36),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", size=11.5, color="#475569"),
        hovermode="x unified",
        hoverlabel=dict(
            bgcolor="#101C2C",
            bordercolor="#1D3557",
            font=dict(family="Inter, sans-serif", size=11.5, color="#F8FAFC"),
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            title=None,
            font=dict(size=11, color="#475569"),
        ),
        xaxis=dict(
            title=dict(text=x_title, font=dict(size=11, color="#64748B")),
            showgrid=False,
            linecolor="#E2E8F0",
            linewidth=1,
            zeroline=False,
            tickfont=dict(size=10.5, color="#64748B"),
        ),
        yaxis=dict(
            title=dict(text=y_title, font=dict(size=11, color="#64748B")),
            gridcolor="#EDF2F7",
            gridwidth=1,
            zeroline=True,
            zerolinecolor="#CBD5E1",
            zerolinewidth=1,
            tickfont=dict(size=10.5, color="#64748B"),
        ),
    )


def waterfall_chart(labels: list[str], values: list[float], measures: list[str], title: str) -> go.Figure:
    fig = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=measures,
            x=labels,
            y=values,
            text=[f"₹{v:+,.1f}" if m == "relative" else f"₹{v:,.1f}" for v, m in zip(values, measures)],
            textposition="outside",
            textfont=dict(size=11, color="#172033", family="Inter, sans-serif"),
            connector=dict(line=dict(color="#CBD5E1", width=1.1, dash="dot")),
            increasing=dict(marker=dict(color=PALETTE["teal"])),
            decreasing=dict(marker=dict(color=PALETTE["negative"])),
            totals=dict(marker=dict(color=PALETTE["primary"])),
            hovertemplate="<b>%{x}</b><br>₹%{y:,.2f} / order<extra></extra>",
        )
    )
    fig.update_layout(**base_layout(title=title, height=390, y_title="INR per order"))
    return fig


def ci_forest_chart(
    df: pd.DataFrame,
    label_col: str,
    est_col: str,
    low_col: str,
    high_col: str,
    title: str,
    x_title: str,
) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df[est_col],
            y=df[label_col],
            mode="markers",
            marker=dict(
                size=10,
                color=[PALETTE["teal"] if v >= 0 else PALETTE["negative"] for v in df[est_col]],
                line=dict(color="#FFFFFF", width=1.2),
            ),
            error_x=dict(
                type="data",
                symmetric=False,
                array=(df[high_col] - df[est_col]).tolist(),
                arrayminus=(df[est_col] - df[low_col]).tolist(),
                color="#64748B",
                thickness=1.6,
                width=5,
            ),
            hovertemplate="<b>%{y}</b><br>Diff: %{x:+.4f}<extra></extra>",
            showlegend=False,
        )
    )
    fig.add_vline(x=0, line_dash="dash", line_color="#94A3B8", line_width=1.2)
    fig.update_layout(**base_layout(title=title, height=max(320, 44 * len(df)), x_title=x_title))
    fig.update_layout(hovermode="closest", margin=dict(l=20, r=20, t=54, b=42))
    return fig
