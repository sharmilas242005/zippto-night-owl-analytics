"""End-to-end orchestrator for Zippto Night Owl analytics pipeline."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import duckdb
import pandas as pd

from src.customer_analysis import run_customer_analysis
from src.data_cleaning import run_cleaning
from src.data_loader import (
    load_processed,
    load_raw_assignments,
    load_raw_customers,
    load_raw_orders,
    load_raw_riders,
    load_raw_stores,
)
from src.experiment import run_experiment
from src.forecasting import run_forecast
from src.metrics import build_answer_table
from src.unit_economics import run_unit_economics
from src.validation import validate_cleaned_data, validate_unit_economics


def verify_sql_scripts() -> list[str]:
    con = duckdb.connect(database=":memory:")
    executed = []
    for sql_file in sorted((ROOT / "sql").glob("*.sql")):
        con.execute(sql_file.read_text(encoding="utf-8"))
        executed.append(sql_file.name)
    con.close()
    return executed


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Zippto Night Owl analytics pipeline")
    parser.add_argument("--skip-reports", action="store_true", help="Skip PDF report generation")
    args = parser.parse_args()

    t0 = time.perf_counter()
    print("[1/7] Cleaning raw data...")
    clean_stats = run_cleaning(load_raw_orders(), load_raw_customers(), load_raw_assignments())

    orders = load_processed("cleaned_orders.parquet")
    refunds = load_processed("cleaned_refunds.parquet")
    customers = load_processed("cleaned_customers.parquet")
    assignments = load_processed("cleaned_assignments.parquet")
    stores = load_raw_stores()
    riders = load_raw_riders()

    print("[2/7] Running data quality assertions...")
    v_clean = validate_cleaned_data(orders, refunds, customers, assignments, stores, riders)
    print(f"      Passed {len(v_clean)} cleaning assertions.")

    print("[3/7] Computing unit economics & store-night calendar...")
    ue_summary = run_unit_economics(orders, refunds, assignments)
    margins = load_processed("orders_enriched.parquet")
    store_nights = pd.read_csv(ROOT / "data" / "outputs" / "store_night_costs.csv")
    v_ue = validate_unit_economics(margins, store_nights, refunds)
    print(f"      Passed {len(v_ue)} financial reconciliation assertions.")

    print("[4/7] Running intention-to-treat experiment analysis...")
    exp_summary = run_experiment(assignments, margins, customers)

    print("[5/7] Analyzing cross-day customer behaviour...")
    users = pd.read_parquet(ROOT / "data" / "outputs" / "experiment_users.parquet")
    run_customer_analysis(users)

    print("[6/7] Forecasting next 4 weeks of night demand...")
    run_forecast(margins)

    print("[7/7] Executing DuckDB SQL for 12 business questions...")
    build_answer_table(orders, refunds, assignments, margins, store_nights, clean_stats, exp_summary)
    executed_sql = verify_sql_scripts()
    print(f"      Executed SQL scripts: {', '.join(executed_sql)}")

    if not args.skip_reports:
        from src.report_generator import generate_all_reports

        print("[PDF] Generating final_report.pdf and cfo_memo.pdf...")
        generate_all_reports()

    elapsed = time.perf_counter() - t0
    print(f"Pipeline completed successfully in {elapsed:.1f}s.")
    print(
        f"Summary: {clean_stats['delivered_orders']:,} delivered orders | "
        f"Night CM/order: INR {ue_summary['since_launch_night']['fully_loaded_contribution_per_order']:.2f} | "
        f"Day CM/order: INR {ue_summary['since_launch_day']['fully_loaded_contribution_per_order']:.2f} | "
        f"Exp lift: {exp_summary['night_orders_percent_lift']:+.2f}%"
    )


if __name__ == "__main__":
    main()

