"""Page 09: Ask the Data — Enterprise Read-Only DuckDB Analytics Assistant."""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import duckdb
import pandas as pd
import streamlit as st

from dashboard.components.filters import load_output_csv, render_sidebar_nav
from dashboard.components.styling import inject_global_css, page_header, section_heading, svg_icon

st.set_page_config(page_title="Ask the Data | Zippto Night Owl", page_icon="💬", layout="wide")
inject_global_css()

render_sidebar_nav(active_page="pages/09_Ask_the_Data.py")
st.sidebar.markdown("---")
st.sidebar.markdown(
    f'<div style="font-size:0.75rem;color:#94A3B8;line-height:1.5;">'
    f'<strong style="color:#E2E8F0;">Security Policy</strong><br/>'
    f'Read-only DuckDB views only. Destructive SQL (DROP, DELETE, UPDATE, INSERT, ALTER, CREATE, COPY, ATTACH) is strictly blocked.'
    f'</div>',
    unsafe_allow_html=True,
)

DATA_PROCESSED = ROOT / "data" / "processed"
DATA_OUTPUTS = ROOT / "data" / "outputs"


def _p(path: Path) -> str:
    return str(path.resolve()).replace("\\", "/")


def run_safe_sql(sql: str) -> tuple[pd.DataFrame, float]:
    cleaned = sql.strip().rstrip(";")
    forbidden = re.compile(
        r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|CREATE|TRUNCATE|ATTACH|COPY|PRAGMA|EXPORT|INSTALL|LOAD)\b",
        re.IGNORECASE,
    )
    if forbidden.search(cleaned):
        raise ValueError("Blocked: only read-only SELECT / WITH queries are permitted.")
    if not re.match(r"^(SELECT|WITH)\b", cleaned, re.IGNORECASE):
        raise ValueError("Query must begin with SELECT or WITH.")

    t0 = time.perf_counter()
    con = duckdb.connect(database=":memory:")
    con.execute(f"CREATE VIEW orders AS SELECT * FROM read_parquet('{_p(DATA_PROCESSED / 'cleaned_orders.parquet')}')")
    con.execute(f"CREATE VIEW delivered AS SELECT * FROM read_parquet('{_p(DATA_PROCESSED / 'cleaned_orders.parquet')}') WHERE status = 'DELIVERED'")
    con.execute(f"CREATE VIEW refunds AS SELECT * FROM read_parquet('{_p(DATA_PROCESSED / 'cleaned_refunds.parquet')}')")
    con.execute(f"CREATE VIEW assignments AS SELECT * FROM read_parquet('{_p(DATA_PROCESSED / 'cleaned_assignments.parquet')}')")
    con.execute(f"CREATE VIEW enriched AS SELECT * FROM read_parquet('{_p(DATA_PROCESSED / 'orders_enriched.parquet')}')")
    con.execute(f"CREATE VIEW store_nights AS SELECT * FROM read_csv_auto('{_p(DATA_OUTPUTS / 'store_night_costs.csv')}', header=true)")
    con.execute(f"CREATE VIEW forecast AS SELECT * FROM read_csv_auto('{_p(DATA_OUTPUTS / 'forecast.csv')}', header=true)")
    res = con.execute(cleaned).df()
    con.close()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return res, elapsed_ms


QA_LIBRARY = [
    {
        "tag": "Volume",
        "keywords": ["how many delivered night", "delivered night orders", "night order count", "total night orders"],
        "question": "How many delivered night orders were there?",
        "definition": "Count of cleaned delivered orders placed between 00:00 and 03:59 IST on or after 2026-09-28 00:00 IST (all 16 weeks contain 0 pre-launch night orders).",
        "sql": """SELECT COUNT(*) AS delivered_night_orders,
       ROUND(SUM(gmv), 2) AS gross_gmv_inr,
       ROUND(AVG(gmv), 2) AS night_aov_inr
FROM delivered
WHERE since_launch AND is_night;""",
        "source": "cleaned_orders.parquet (DELIVERED)",
    },
    {
        "tag": "Profitability",
        "keywords": ["loses the most", "worst city", "worst night contribution", "negative contribution", "most money", "worst margin"],
        "question": "Which city has the worst night contribution margin?",
        "definition": "Fully loaded contribution margin per night order = (variable contribution − city store-night fixed cost) / night orders.",
        "sql": """SELECT city,
       COUNT(*) AS night_orders,
       ROUND(SUM(variable_contribution) - (SELECT SUM(store_night_cost) FROM store_nights s WHERE s.city = enriched.city), 2) AS total_night_cm,
       ROUND((SUM(variable_contribution) - (SELECT SUM(store_night_cost) FROM store_nights s WHERE s.city = enriched.city)) / COUNT(*), 2) AS cm_per_night_order
FROM enriched
WHERE since_launch AND is_night
GROUP BY city
ORDER BY cm_per_night_order ASC;""",
        "source": "orders_enriched.parquet + store_night_costs.csv",
    },
    {
        "tag": "Unit Economics",
        "keywords": [
            "why is night",
            "why is fully loaded",
            "contribution margin negative",
            "margin negative",
            "negative after store",
            "store cost",
            "variable vs",
            "break-even",
            "burn cash",
        ],
        "question": "Why is night contribution margin negative after store costs?",
        "definition": "Decomposition of post-launch night orders comparing variable contribution (Net Revenue − Rider − Packaging) against fixed night-store overhead across all 896 enabled store-nights (16 stores × 56 nights × ₹2,300).",
        "sql": """SELECT COUNT(*) AS night_orders,
       ROUND(AVG(net_revenue), 2) AS net_rev_per_order,
       ROUND(AVG(rider_cost), 2) AS rider_cost_per_order,
       ROUND(AVG(packaging_cost), 2) AS packaging_per_order,
       ROUND(AVG(variable_contribution), 2) AS variable_cm_per_order,
       ROUND((SELECT SUM(store_night_cost) FROM store_nights) / COUNT(*), 2) AS fixed_store_cost_per_order,
       ROUND((SUM(variable_contribution) - (SELECT SUM(store_night_cost) FROM store_nights)) / COUNT(*), 2) AS fully_loaded_cm_per_order
FROM enriched
WHERE since_launch AND is_night;""",
        "source": "orders_enriched.parquet + store_night_costs.csv",
    },
    {
        "tag": "Basket Size",
        "keywords": ["night aov", "day aov", "compare night and day aov", "average order value", "basket", "aov"],
        "question": "Compare night and day AOV.",
        "definition": "Mean delivered GMV (before refunds and discounts) since launch by operating period (Night = 00:00–03:59 IST; Day = 04:00–23:59 IST).",
        "sql": """SELECT CASE WHEN is_night THEN 'Night (00:00–03:59 IST)' ELSE 'Day (04:00–23:59 IST)' END AS period,
       COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS aov_inr
FROM delivered
WHERE since_launch
GROUP BY 1
ORDER BY 1;""",
        "source": "cleaned_orders.parquet (DELIVERED)",
    },
    {
        "tag": "Experiment",
        "keywords": ["free delivery", "free-delivery", "profitable", "experiment", "lift"],
        "question": "What is the free-delivery experiment lift?",
        "definition": "Intention-to-treat comparison of night orders and variable contribution per assigned user (all 42,000 users in denominators).",
        "sql": """WITH user_night AS (
    SELECT customer_id,
           COUNT(*) AS night_orders,
           SUM(variable_contribution) AS night_var_cm
    FROM enriched
    WHERE since_launch AND is_night
    GROUP BY customer_id
),
arms AS (
    SELECT a.experiment_group,
           COUNT(*) AS assigned_users,
           SUM(COALESCE(u.night_orders, 0)) * 1.0 / COUNT(*) AS night_orders_per_user,
           SUM(COALESCE(u.night_var_cm, 0)) * 1.0 / COUNT(*) AS night_var_cm_per_user
    FROM assignments a
    LEFT JOIN user_night u USING (customer_id)
    GROUP BY a.experiment_group
)
SELECT experiment_group,
       assigned_users,
       ROUND(night_orders_per_user, 4) AS night_orders_per_user,
       ROUND(night_var_cm_per_user, 2) AS night_var_cm_per_user,
       ROUND(100.0 * (night_orders_per_user / (SELECT night_orders_per_user FROM arms WHERE experiment_group = 'control') - 1), 2) AS lift_pct_vs_control
FROM arms
ORDER BY experiment_group;""",
        "source": "cleaned_assignments.parquet + orders_enriched.parquet",
    },
    {
        "tag": "Operations",
        "keywords": ["which hour", "lowest margin", "worst hour", "hourly"],
        "question": "Which hour has the lowest margin?",
        "definition": "Variable and store-cost-allocated contribution margin per delivered order by IST hour since launch.",
        "sql": """SELECT hour,
       is_night,
       COUNT(*) AS orders,
       ROUND(AVG(variable_contribution), 2) AS var_cm_per_order,
       ROUND(AVG(contribution_margin), 2) AS loaded_cm_per_order
FROM enriched
WHERE since_launch
GROUP BY hour, is_night
ORDER BY loaded_cm_per_order ASC
LIMIT 10;""",
        "source": "orders_enriched.parquet",
    },
    {
        "tag": "Retention",
        "keywords": ["repeat", "come back", "loyalty"],
        "question": "What percentage of night customers repeat?",
        "definition": "Percentage of distinct post-launch night buyers placing ≥2 delivered night orders since launch.",
        "sql": """WITH nc AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM delivered
    WHERE since_launch AND is_night
    GROUP BY customer_id
)
SELECT COUNT(*) AS night_customers,
       SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
       ROUND(100.0 * AVG(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END), 2) AS repeat_rate_pct
FROM nc;""",
        "source": "cleaned_orders.parquet (DELIVERED)",
    },
    {
        "tag": "Forecast",
        "keywords": ["forecast", "next month", "28 days", "next four weeks"],
        "question": "How many orders are forecast next month?",
        "definition": "Sum of predicted night orders over the next 28 days from the selected chronological holdout model.",
        "sql": """SELECT scope,
       model,
       ROUND(SUM(predicted_orders), 0) AS forecast_next_28_days,
       ROUND(AVG(predicted_orders), 1) AS avg_per_night
FROM forecast
WHERE is_selected_model = true
GROUP BY scope, model
ORDER BY forecast_next_28_days DESC;""",
        "source": "forecast.csv",
    },
    {
        "tag": "Refunds",
        "keywords": ["refund", "return"],
        "question": "What is the refund rate for night and day?",
        "definition": "Refunded GMV (attributed to parent order period) divided by delivered GMV since launch.",
        "sql": """WITH g AS (
    SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period, SUM(gmv) AS gmv
    FROM delivered WHERE since_launch GROUP BY 1
),
r AS (
    SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period, SUM(refund_amount) AS refunds
    FROM refunds WHERE since_launch GROUP BY 1
)
SELECT g.period,
       ROUND(g.gmv, 2) AS gmv,
       ROUND(r.refunds, 2) AS refunded_gmv,
       ROUND(100.0 * r.refunds / g.gmv, 2) AS refund_rate_pct
FROM g JOIN r USING (period);""",
        "source": "cleaned_orders.parquet + cleaned_refunds.parquet",
    },
    {
        "tag": "SLA",
        "keywords": ["on-time", "sla", "late", "delivery time"],
        "question": "What is the on-time delivery percentage?",
        "definition": "Share of post-launch delivered orders where delivered_minutes <= promised_minutes.",
        "sql": """SELECT CASE WHEN is_night THEN 'Night (15m SLA)' ELSE 'Day (10m SLA)' END AS period,
       COUNT(*) AS orders,
       ROUND(100.0 * AVG(CASE WHEN on_time THEN 1 ELSE 0 END), 2) AS on_time_pct,
       ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min
FROM delivered
WHERE since_launch
GROUP BY 1;""",
        "source": "cleaned_orders.parquet (DELIVERED)",
    },
]

page_header(
    "Module 09 · Ask the Data",
    "Enterprise Read-Only Analytics Assistant",
    "Ask verified business questions in plain English or execute safe SELECT / WITH SQL queries directly against DuckDB views.",
)

# ---- Suggested Question Cards (3x2 grid) ----
section_heading("Suggested Executive Questions", "Click any prompt card to run verified DuckDB SQL")
selected_prompt = None
for row_i in range(0, 6, 3):
    cols = st.columns(3, gap="small")
    for idx, (col, item) in enumerate(zip(cols, QA_LIBRARY[row_i : row_i + 3])):
        with col:
            st.markdown(
                f"""
                <div class="zno-mod-card" style="min-height:86px;padding:0.8rem 0.95rem 0.5rem 0.95rem;">
                    <div class="zno-mod-top" style="margin-bottom:0.3rem;">
                        <span class="zno-mod-num">{item['tag'].upper()}</span>
                        {svg_icon('chat', '#2563EB', 14)}
                    </div>
                    <div style="font-size:0.85rem;font-weight:600;color:#172033;line-height:1.3;">{item['question']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Run Question →", key=f"ask_card_{row_i + idx}", width="stretch"):
                selected_prompt = item["question"]

# ---- Chat Input Bar ----
user_q = st.chat_input("Ask a question about Zippto Night Owl (e.g., Which city loses the most money at night?)")
active_q = selected_prompt or user_q

if active_q:
    st.session_state["ask_active_q"] = active_q

display_q = st.session_state.get("ask_active_q", "")

if display_q:
    st.markdown(f'<div class="zno-chat-user"><div class="zno-chat-meta">You Asked</div>{display_q}</div>', unsafe_allow_html=True)
    ql = display_q.lower()
    matched = next((item for item in QA_LIBRARY if any(kw in ql for kw in item["keywords"])), None)
    if matched:
        try:
            with st.spinner("Executing verified read-only DuckDB query..."):
                df_res, elapsed_ms = run_safe_sql(matched["sql"])
            st.markdown(
                f'<div class="zno-chat-bot">'
                f'<div class="zno-chat-meta" style="color:#0F766E;">Verified DuckDB Response · {elapsed_ms:.0f} ms · Source: {matched["source"]}</div>'
                f'<strong>{matched["question"]}</strong><br/>'
                f'<span style="color:#64748B;font-size:0.82rem;">Definition: {matched["definition"]}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
            st.dataframe(df_res, width="stretch", hide_index=True)
            with st.expander("Inspect Verified SQL Query", expanded=True):
                st.code(matched["sql"], language="sql")
        except Exception as exc:
            st.error(f"Could not execute verified query: {exc}")
    else:
        st.markdown(
            '<div class="zno-chat-bot" style="border-left-color:#D97706;">'
            '<div class="zno-chat-meta" style="color:#D97706;">Honest Guardrail</div>'
            'I could not match that prompt to a verified metric definition without guessing. '
            'Try one of the suggested question cards above or run a custom read-only DuckDB <code>SELECT</code> query below.'
            '</div>',
            unsafe_allow_html=True,
        )
else:
    st.markdown(
        f'<div class="zno-callout" style="display:flex;align-items:center;gap:0.75rem;">'
        f'{svg_icon("terminal", "#2563EB", 18)}'
        f'<span><strong>Ready for Queries:</strong> Select a suggested question card above, type a business question in the chat bar, '
        f'or execute custom read-only SQL below against views <code>orders</code>, <code>delivered</code>, <code>refunds</code>, '
        f'<code>assignments</code>, <code>enriched</code>, <code>store_nights</code>, and <code>forecast</code>.</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

# ---- Custom Read-Only SQL Console ----
section_heading("Custom Read-Only DuckDB SQL Console", "SELECT / WITH queries only")
custom_sql = st.text_area(
    "SQL Editor:",
    value=(
        "SELECT city, COUNT(*) AS delivered_orders, ROUND(SUM(net_gmv), 2) AS net_gmv\n"
        "FROM enriched WHERE since_launch\n"
        "GROUP BY city ORDER BY net_gmv DESC;"
    ),
    height=115,
    label_visibility="collapsed",
)
if st.button("Execute Read-Only Query"):
    try:
        with st.spinner("Running DuckDB query..."):
            res_df, elapsed_ms = run_safe_sql(custom_sql)
        st.success(f"Query succeeded in {elapsed_ms:.0f} ms — {len(res_df):,} row(s) returned.")
        st.dataframe(res_df, width="stretch", hide_index=True)
    except Exception as exc:
        st.error(f"Query rejected or failed: {exc}")

st.markdown("---")
with st.expander("View Official 12-Question Answer Table (M3)"):
    ans_df = load_output_csv("answer_table.csv")
    st.dataframe(ans_df[["Question_ID", "Business_Question", "Result", "Unit", "Validation_Status"]], width="stretch", hide_index=True)
