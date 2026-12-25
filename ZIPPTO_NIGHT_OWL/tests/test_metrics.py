"""Tests for SQL answer table, DuckDB cross-checks, and dashboard data consistency."""

from __future__ import annotations

import json

import duckdb
import numpy as np
import pandas as pd

from src.config import DATA_OUTPUTS, DATA_PROCESSED, REPORTS_DIR, ROOT


def test_answer_table_complete_and_validated():
    ans = pd.read_csv(DATA_OUTPUTS / "answer_table.csv")
    rep_ans = pd.read_csv(REPORTS_DIR / "answer_table.csv")
    assert len(ans) == 12
    assert len(rep_ans) == 12
    assert ans["Question_ID"].tolist() == [f"Q{i}" for i in range(1, 13)]
    assert (ans["Validation_Status"] == "PASS (SQL == Pandas)").all()
    assert ans.loc[ans["Question_ID"] == "Q11", "Result"].iloc[0] == "102,224"
    assert ans.loc[ans["Question_ID"] == "Q10", "Result"].iloc[0] == "3,702"
    assert ans.loc[ans["Question_ID"] == "Q1", "Result"].iloc[0] == "316,981"


def test_all_sql_scripts_execute():
    con = duckdb.connect(":memory:")
    for name in [
        "01_data_quality.sql",
        "02_business_questions.sql",
        "03_unit_economics.sql",
        "04_experiment_analysis.sql",
    ]:
        sql_text = (ROOT / "sql" / name).read_text(encoding="utf-8")
        con.execute(sql_text)
    con.close()


def test_dashboard_outputs_reconcile_to_answers():
    orders = pd.read_parquet(DATA_PROCESSED / "orders_enriched.parquet")
    with (DATA_OUTPUTS / "answers_summary.json").open(encoding="utf-8") as f:
        ans = json.load(f)
    with (DATA_OUTPUTS / "unit_economics_summary.json").open(encoding="utf-8") as f:
        ue = json.load(f)
    with (DATA_OUTPUTS / "experiment_summary.json").open(encoding="utf-8") as f:
        exp = json.load(f)

    assert len(orders) == ans["q1_delivered_orders"]
    assert np.isclose(ans["q6_cm_per_order"]["night"], ue["since_launch_night"]["fully_loaded_contribution_per_order"], atol=1e-4)
    assert np.isclose(ans["q6_cm_per_order"]["day"], ue["since_launch_day"]["fully_loaded_contribution_per_order"], atol=1e-4)
    assert np.isclose(ans["q12_experiment"]["percent_lift"], exp["night_orders_percent_lift"], atol=1e-4)

