"""Execute DuckDB SQL queries for all 12 business questions and cross-check with Pandas."""

from __future__ import annotations

import json
import os
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from src.config import DATA_OUTPUTS, DATA_PROCESSED, REPORTS_DIR, ROOT


def _connect_db() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(database=":memory:")
    # Use forward slashes for DuckDB cross-platform safety
    def p(path: Path) -> str:
        return str(path.resolve()).replace("\\", "/")

    raw_orders = p(ROOT / "data" / "raw" / "orders.csv")
    cleaned_orders = p(DATA_PROCESSED / "cleaned_orders.parquet")
    cleaned_refunds = p(DATA_PROCESSED / "cleaned_refunds.parquet")
    cleaned_assignments = p(DATA_PROCESSED / "cleaned_assignments.parquet")
    orders_enriched = p(DATA_PROCESSED / "orders_enriched.parquet")
    store_nights = p(DATA_OUTPUTS / "store_night_costs.csv")

    con.execute(f"CREATE OR REPLACE VIEW raw_orders AS SELECT * FROM read_csv_auto('{raw_orders}', header=true, sample_size=-1, types={{'created_at': 'VARCHAR'}})")
    con.execute(f"CREATE OR REPLACE VIEW orders AS SELECT * FROM read_parquet('{cleaned_orders}')")
    con.execute(f"CREATE OR REPLACE VIEW refunds AS SELECT * FROM read_parquet('{cleaned_refunds}')")
    con.execute(f"CREATE OR REPLACE VIEW assignments AS SELECT * FROM read_parquet('{cleaned_assignments}')")
    con.execute(f"CREATE OR REPLACE VIEW delivered AS SELECT * FROM read_parquet('{cleaned_orders}') WHERE status = 'DELIVERED'")
    con.execute(f"CREATE OR REPLACE VIEW enriched AS SELECT * FROM read_parquet('{orders_enriched}')")
    con.execute(f"CREATE OR REPLACE VIEW store_nights AS SELECT * FROM read_csv_auto('{store_nights}', header=true)")
    return con


def build_answer_table(
    orders: pd.DataFrame,
    refunds: pd.DataFrame,
    assignments: pd.DataFrame,
    margins: pd.DataFrame,
    store_nights: pd.DataFrame,
    cleaning_stats: dict,
    experiment_summary: dict,
) -> pd.DataFrame:
    """Compute Q1-Q12 via DuckDB SQL and cross-validate every metric in Pandas."""
    con = _connect_db()

    queries = {
        "Q1": "SELECT COUNT(*) AS val FROM delivered;",
        "Q2": """
            WITH g AS (
                SELECT city, SUM(gmv) AS gmv FROM delivered WHERE since_launch GROUP BY city
            ),
            r AS (
                SELECT parent_city AS city, SUM(refund_amount) AS refunds FROM refunds WHERE since_launch GROUP BY parent_city
            )
            SELECT g.city, ROUND(g.gmv - COALESCE(r.refunds, 0), 2) AS net_gmv
            FROM g LEFT JOIN r USING (city)
            ORDER BY net_gmv DESC;
        """,
        "Q3": "SELECT 100.0 * AVG(CASE WHEN is_night THEN 1 ELSE 0 END) AS val FROM delivered WHERE since_launch;",
        "Q4": "SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, AVG(gmv) AS aov FROM delivered WHERE since_launch GROUP BY 1 ORDER BY 1;",
        "Q5": "SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, 100.0 * AVG(CASE WHEN on_time THEN 1 ELSE 0 END) AS on_time_pct FROM delivered WHERE since_launch GROUP BY 1 ORDER BY 1;",
        "Q6": """
            SELECT 'night' AS period,
                   (SUM(variable_contribution) - (SELECT SUM(store_night_cost) FROM store_nights)) / COUNT(*) AS cm_per_order
            FROM enriched WHERE since_launch AND is_night
            UNION ALL
            SELECT 'day' AS period,
                   SUM(variable_contribution) / COUNT(*) AS cm_per_order
            FROM enriched WHERE since_launch AND NOT is_night;
        """,
        "Q7": """
            SELECT city,
                   (SUM(variable_contribution) - (SELECT SUM(store_night_cost) FROM store_nights s WHERE s.city = enriched.city)) / COUNT(*) AS cm_per_night_order
            FROM enriched WHERE since_launch AND is_night
            GROUP BY city
            ORDER BY cm_per_night_order ASC;
        """,
        "Q8": """
            WITH nc AS (
                SELECT customer_id, COUNT(*) AS cnt FROM delivered WHERE since_launch AND is_night GROUP BY customer_id
            )
            SELECT 100.0 * AVG(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) AS val FROM nc;
        """,
        "Q9": """
            WITH g AS (
                SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, SUM(gmv) AS gmv
                FROM delivered WHERE since_launch GROUP BY 1
            ),
            r AS (
                SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, SUM(refund_amount) AS refunds
                FROM refunds WHERE since_launch GROUP BY 1
            )
            SELECT g.period, 100.0 * r.refunds / g.gmv AS refund_rate_pct
            FROM g JOIN r USING (period) ORDER BY g.period;
        """,
        "Q10": "SELECT COUNT(*) - COUNT(DISTINCT order_id) AS val FROM raw_orders;",
        "Q11": "SELECT COUNT(*) AS val FROM raw_orders WHERE ends_with(CAST(created_at AS VARCHAR), 'Z');",
        "Q12": """
            WITH n AS (
                SELECT customer_id, COUNT(*) AS cnt FROM delivered WHERE since_launch AND is_night GROUP BY customer_id
            )
            SELECT a.experiment_group,
                   COUNT(*) AS assigned_users,
                   SUM(COALESCE(n.cnt, 0)) AS night_orders,
                   SUM(COALESCE(n.cnt, 0)) * 1.0 / COUNT(*) AS night_orders_per_user
            FROM assignments a LEFT JOIN n USING (customer_id)
            GROUP BY a.experiment_group
            ORDER BY a.experiment_group;
        """,
    }

    # --- Execute SQL ---
    sql_q1 = int(con.execute(queries["Q1"]).fetchone()[0])
    sql_q2 = con.execute(queries["Q2"]).df()
    sql_q3 = float(con.execute(queries["Q3"]).fetchone()[0])
    sql_q4 = con.execute(queries["Q4"]).df().set_index("period")["aov"].to_dict()
    sql_q5 = con.execute(queries["Q5"]).df().set_index("period")["on_time_pct"].to_dict()
    sql_q6 = con.execute(queries["Q6"]).df().set_index("period")["cm_per_order"].to_dict()
    sql_q7 = con.execute(queries["Q7"]).df()
    sql_q8 = float(con.execute(queries["Q8"]).fetchone()[0])
    sql_q9 = con.execute(queries["Q9"]).df().set_index("period")["refund_rate_pct"].to_dict()
    sql_q10 = int(con.execute(queries["Q10"]).fetchone()[0])
    sql_q11 = int(con.execute(queries["Q11"]).fetchone()[0])
    sql_q12 = con.execute(queries["Q12"]).df().set_index("experiment_group")

    con.close()

    # --- Independent Pandas cross-check ---
    deliv = orders.loc[orders["status"].eq("DELIVERED")]
    since = deliv.loc[deliv["since_launch"]]
    since_n = since.loc[since["is_night"]]
    since_d = since.loc[~since["is_night"]]
    ref_since = refunds.loc[refunds["since_launch"]]

    pd_q1 = int(len(deliv))
    pd_q2 = (
        since.groupby("city")["gmv"].sum()
        - ref_since.groupby("parent_city")["refund_amount"].sum().reindex(since["city"].unique(), fill_value=0.0)
    ).sort_values(ascending=False)
    pd_q3 = 100.0 * len(since_n) / len(since)
    pd_q4_n, pd_q4_d = float(since_n["gmv"].mean()), float(since_d["gmv"].mean())
    pd_q5_n, pd_q5_d = float(100.0 * since_n["on_time"].mean()), float(100.0 * since_d["on_time"].mean())

    m_since = margins.loc[margins["since_launch"]]
    m_n = m_since.loc[m_since["is_night"]]
    m_d = m_since.loc[~m_since["is_night"]]
    pd_q6_n = float((m_n["variable_contribution"].sum() - store_nights["store_night_cost"].sum()) / len(m_n))
    pd_q6_d = float(m_d["variable_contribution"].sum() / len(m_d))

    city_cm = {}
    for city, grp in m_n.groupby("city"):
        sc = float(store_nights.loc[store_nights["city"].eq(city), "store_night_cost"].sum())
        city_cm[city] = float((grp["variable_contribution"].sum() - sc) / len(grp))
    pd_q7_city = min(city_cm, key=city_cm.get)

    nc = since_n.groupby("customer_id").size()
    pd_q8 = float(100.0 * (nc >= 2).mean())

    pd_q9_n = float(100.0 * ref_since.loc[ref_since["is_night"], "refund_amount"].sum() / since_n["gmv"].sum())
    pd_q9_d = float(100.0 * ref_since.loc[~ref_since["is_night"], "refund_amount"].sum() / since_d["gmv"].sum())

    pd_q10 = int(cleaning_stats["duplicate_order_rows_removed"])
    pd_q11 = int(cleaning_stats["utc_stamped_raw_rows"])

    user_n = since_n.groupby("customer_id").size()
    a_eval = assignments.copy()
    a_eval["night_orders"] = a_eval["customer_id"].map(user_n).fillna(0.0)
    pd_q12 = a_eval.groupby("experiment_group")["night_orders"].mean().to_dict()

    def vcheck(cond: bool) -> str:
        return "PASS (SQL == Pandas)" if cond else "FAIL"

    q2_ok = all(np.isclose(row["net_gmv"], pd_q2[row["city"]], atol=0.05) for _, row in sql_q2.iterrows())
    q2_str = "; ".join(f"{i+1}. {r['city']}: INR {r['net_gmv']:,.2f}" for i, r in sql_q2.iterrows())
    q7_city = str(sql_q7.iloc[0]["city"])
    q7_val = float(sql_q7.iloc[0]["cm_per_night_order"])
    q7_all = "; ".join(f"{r['city']}: INR {r['cm_per_night_order']:.2f}" for _, r in sql_q7.iterrows())

    t_rate = float(sql_q12.loc["free_delivery", "night_orders_per_user"])
    c_rate = float(sql_q12.loc["control", "night_orders_per_user"])
    q12_lift = (t_rate - c_rate) / c_rate * 100.0

    rows = [
        {
            "Question_ID": "Q1",
            "Business_Question": "How many delivered orders are there after cleaning across all 16 weeks?",
            "Metric_Definition": "Count of unique non-test orders with status = DELIVERED (refund rows and cancelled orders excluded).",
            "SQL_Query": " ".join(queries["Q1"].split()),
            "Result": f"{sql_q1:,}",
            "Unit": "orders",
            "Business_Interpretation": f"Across the full 16-week window (3 Aug–22 Nov 2026), Zippto fulfilled {sql_q1:,} valid delivered orders after removing {sql_q10:,} duplicates, {cleaning_stats['test_orders_removed_after_dedup']:,} test orders, {cleaning_stats['refund_rows_kept']:,} refund rows, and {cleaning_stats['cancelled_orders']:,} cancelled orders.",
            "Validation_Status": vcheck(sql_q1 == pd_q1),
        },
        {
            "Question_ID": "Q2",
            "Business_Question": "What is net GMV (GMV minus refunds) by city since launch? Rank the cities.",
            "Metric_Definition": "Sum of delivered GMV minus linked refund_amount (attributed to parent order city and launch window) on or after 2026-09-28 00:00 IST.",
            "SQL_Query": " ".join(queries["Q2"].split()),
            "Result": q2_str,
            "Unit": "INR",
            "Business_Interpretation": f"{sql_q2.iloc[0]['city']} leads net GMV since launch at INR {sql_q2.iloc[0]['net_gmv']:,.2f}, ahead of {sql_q2.iloc[1]['city']} (INR {sql_q2.iloc[1]['net_gmv']:,.2f}). The top two cities generate {100.0 * (sql_q2.iloc[0]['net_gmv'] + sql_q2.iloc[1]['net_gmv']) / sql_q2['net_gmv'].sum():.1f}% of post-launch net GMV.",
            "Validation_Status": vcheck(q2_ok),
        },
        {
            "Question_ID": "Q3",
            "Business_Question": "What percentage of orders since launch are night orders?",
            "Metric_Definition": "Share of post-launch delivered orders placed between 00:00 and 03:59:59 IST.",
            "SQL_Query": " ".join(queries["Q3"].split()),
            "Result": f"{sql_q3:.2f}%",
            "Unit": "%",
            "Business_Interpretation": f"Night orders represent {sql_q3:.2f}% ({len(since_n):,} of {len(since):,}) of all delivered orders in the first 8 weeks after launch.",
            "Validation_Status": vcheck(np.isclose(sql_q3, pd_q3, atol=1e-4)),
        },
        {
            "Question_ID": "Q4",
            "Business_Question": "What is the average order value based on GMV for night and day orders since launch?",
            "Metric_Definition": "Mean delivered order GMV (before refunds and discounts) segmented by night (00–03 IST) and day.",
            "SQL_Query": " ".join(queries["Q4"].split()),
            "Result": f"Night: INR {sql_q4['night']:.2f}; Day: INR {sql_q4['day']:.2f}",
            "Unit": "INR",
            "Business_Interpretation": f"Night baskets are {sql_q4['day'] - sql_q4['night']:.2f} INR smaller than day baskets ({100.0 * (sql_q4['night']/sql_q4['day'] - 1):.1f}% difference), compressing gross margin rupees available to cover higher night rider and store costs.",
            "Validation_Status": vcheck(np.isclose(sql_q4["night"], pd_q4_n, atol=0.01) and np.isclose(sql_q4["day"], pd_q4_d, atol=0.01)),
        },
        {
            "Question_ID": "Q5",
            "Business_Question": "What is the on-time delivery percentage for night and day orders since launch?",
            "Metric_Definition": "Percentage of post-launch delivered orders where delivered_minutes <= promised_minutes (15 min night, 10 min day).",
            "SQL_Query": " ".join(queries["Q5"].split()),
            "Result": f"Night: {sql_q5['night']:.2f}%; Day: {sql_q5['day']:.2f}%",
            "Unit": "%",
            "Business_Interpretation": f"Night on-time performance ({sql_q5['night']:.2f}%) differs from day ({sql_q5['day']:.2f}%) by {sql_q5['night'] - sql_q5['day']:+.2f} percentage points, aided by a wider 15-minute night SLA versus 10 minutes by day.",
            "Validation_Status": vcheck(np.isclose(sql_q5["night"], pd_q5_n, atol=1e-4) and np.isclose(sql_q5["day"], pd_q5_d, atol=1e-4)),
        },
        {
            "Question_ID": "Q6",
            "Business_Question": "What is contribution margin per order for night and day orders since launch?",
            "Metric_Definition": "Per cost_sheet.json: (0.22*(GMV-discount) + delivery_fee - rider_cost - packaging_cost - night_store_cost) / delivered orders, where night store cost covers all 896 enabled store-nights (16 stores x 56 nights).",
            "SQL_Query": " ".join(queries["Q6"].split()),
            "Result": f"Night: INR {sql_q6['night']:.2f}; Day: INR {sql_q6['day']:.2f}",
            "Unit": "INR / order",
            "Business_Interpretation": f"Night delivery loses INR {abs(sql_q6['night']):.2f} per delivered order (fully loaded) whereas day delivery earns INR {sql_q6['day']:.2f} per order—a gap of INR {sql_q6['day'] - sql_q6['night']:.2f} per order.",
            "Validation_Status": vcheck(np.isclose(sql_q6["night"], pd_q6_n, atol=0.01) and np.isclose(sql_q6["day"], pd_q6_d, atol=0.01)),
        },
        {
            "Question_ID": "Q7",
            "Business_Question": "Which city has the most negative contribution margin per night order?",
            "Metric_Definition": "Minimum fully loaded contribution margin per delivered night order across the four cities, charging all 4 enabled stores x 56 nights per city.",
            "SQL_Query": " ".join(queries["Q7"].split()),
            "Result": f"{q7_city} (INR {q7_val:.2f}/order) | All: {q7_all}",
            "Unit": "INR / order",
            "Business_Interpretation": f"{q7_city} posts the deepest night unit loss at INR {q7_val:.2f} per order due to lower order density against fixed night-store overhead.",
            "Validation_Status": vcheck(q7_city == pd_q7_city and np.isclose(q7_val, city_cm[pd_q7_city], atol=0.01)),
        },
        {
            "Question_ID": "Q8",
            "Business_Question": "What is the night repeat rate among customers with at least one night order since launch?",
            "Metric_Definition": "Share of distinct post-launch night buyers placing 2 or more delivered night orders since launch.",
            "SQL_Query": " ".join(queries["Q8"].split()),
            "Result": f"{sql_q8:.2f}%",
            "Unit": "%",
            "Business_Interpretation": f"{sql_q8:.2f}% of night buyers ({int((nc >= 2).sum()):,} of {len(nc):,}) returned for a second or subsequent night order within the 8-week launch window.",
            "Validation_Status": vcheck(np.isclose(sql_q8, pd_q8, atol=1e-4)),
        },
        {
            "Question_ID": "Q9",
            "Business_Question": "What is the refund rate for night and day orders since launch?",
            "Metric_Definition": "Refunded GMV (sum of linked refund_amount, attributed by parent order timing) as a percentage of delivered GMV.",
            "SQL_Query": " ".join(queries["Q9"].split()),
            "Result": f"Night: {sql_q9['night']:.2f}%; Day: {sql_q9['day']:.2f}%",
            "Unit": "%",
            "Business_Interpretation": f"Night refund rate ({sql_q9['night']:.2f}%) is {sql_q9['night']/sql_q9['day']:.2f}x the day rate ({sql_q9['day']:.2f}%), adding extra unpriced drag beyond the core contribution margin formula.",
            "Validation_Status": vcheck(np.isclose(sql_q9["night"], pd_q9_n, atol=1e-4) and np.isclose(sql_q9["day"], pd_q9_d, atol=1e-4)),
        },
        {
            "Question_ID": "Q10",
            "Business_Question": "How many duplicate order rows were removed?",
            "Metric_Definition": "COUNT(*) - COUNT(DISTINCT order_id) across raw orders.csv (includes dual UTC/IST app+legacy_pos twins and exact copies across delivered, cancelled, refund, and test records).",
            "SQL_Query": " ".join(queries["Q10"].split()),
            "Result": f"{sql_q10:,}",
            "Unit": "rows",
            "Business_Interpretation": f"{sql_q10:,} duplicate rows were collapsed to one record per order_id ({cleaning_stats['exact_full_row_duplicate_rows']:,} exact full-row copies and {sql_q10 - cleaning_stats['exact_full_row_duplicate_rows']:,} cross-system/spelling twins).",
            "Validation_Status": vcheck(sql_q10 == pd_q10),
        },
        {
            "Question_ID": "Q11",
            "Business_Question": "How many raw rows have timestamps stamped in UTC?",
            "Metric_Definition": "Count of raw orders.csv rows whose created_at ends with 'Z' (1:1 match with source_system = 'legacy_pos').",
            "SQL_Query": " ".join(queries["Q11"].split()),
            "Result": f"{sql_q11:,}",
            "Unit": "rows",
            "Business_Interpretation": f"{sql_q11:,} raw rows ({100.0 * sql_q11 / cleaning_stats['raw_order_rows']:.1f}% of extract) arrived in UTC and were converted to IST (+05:30). Failing to convert would misclassify {cleaning_stats['utc_misclassified_post_launch_delivered']:,} post-launch delivered orders.",
            "Validation_Status": vcheck(sql_q11 == pd_q11),
        },
        {
            "Question_ID": "Q12",
            "Business_Question": "How many night orders per assigned user did free-delivery and control groups place since launch, and what is the % lift?",
            "Metric_Definition": "Intention-to-treat mean delivered night orders since launch per assigned customer (all zero-order users retained in denominators).",
            "SQL_Query": " ".join(queries["Q12"].split()),
            "Result": f"Free delivery: {t_rate:.4f}; Control: {c_rate:.4f}; Lift: {q12_lift:+.2f}%",
            "Unit": "orders / user (% lift)",
            "Business_Interpretation": f"Free delivery lifted night orders per assigned user by {q12_lift:+.2f}% (p={experiment_summary['night_orders_p_value']:.2e}), but because each incremental night order loses money on variable margin, higher volume widens total loss.",
            "Validation_Status": vcheck(
                np.isclose(t_rate, pd_q12["free_delivery"], atol=1e-6)
                and np.isclose(c_rate, pd_q12["control"], atol=1e-6)
            ),
        },
    ]

    answer_df = pd.DataFrame(rows)
    DATA_OUTPUTS.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    answer_df.to_csv(DATA_OUTPUTS / "answer_table.csv", index=False)
    answer_df.to_csv(REPORTS_DIR / "answer_table.csv", index=False)

    # Save structured JSON for downstream dashboard/PDF usage
    structured = {
        "q1_delivered_orders": sql_q1,
        "q2_net_gmv_by_city": sql_q2.to_dict(orient="records"),
        "q3_night_share_pct": sql_q3,
        "q4_aov": sql_q4,
        "q5_on_time_pct": sql_q5,
        "q6_cm_per_order": sql_q6,
        "q7_city_cm": sql_q7.to_dict(orient="records"),
        "q8_night_repeat_pct": sql_q8,
        "q9_refund_rate_pct": sql_q9,
        "q10_duplicates_removed": sql_q10,
        "q11_utc_raw_rows": sql_q11,
        "q12_experiment": {
            "free_delivery_rate": t_rate,
            "control_rate": c_rate,
            "percent_lift": q12_lift,
            "free_delivery_users": int(sql_q12.loc["free_delivery", "assigned_users"]),
            "control_users": int(sql_q12.loc["control", "assigned_users"]),
            "free_delivery_night_orders": int(sql_q12.loc["free_delivery", "night_orders"]),
            "control_night_orders": int(sql_q12.loc["control", "night_orders"]),
        },
    }
    with (DATA_OUTPUTS / "answers_summary.json").open("w", encoding="utf-8") as f:
        json.dump(structured, f, indent=2)
    return answer_df
