"""Tests for ITT experiment analysis, zero-order denominators, compliance, and CIs."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src.config import DATA_OUTPUTS, DATA_PROCESSED


def test_assigned_user_denominators_and_counts():
    assignments = pd.read_parquet(DATA_PROCESSED / "cleaned_assignments.parquet")
    users = pd.read_parquet(DATA_OUTPUTS / "experiment_users.parquet")
    res = pd.read_csv(DATA_OUTPUTS / "experiment_results.csv").set_index("metric")

    assert len(users) == len(assignments) == 42000
    assert (users["post_night_orders"] == 0).any(), "Zero-order users must stay in ITT population"

    n_t = int(users["experiment_group"].eq("free_delivery").sum())
    n_c = int(users["experiment_group"].eq("control").sum())
    assert int(res.loc["night_orders_per_assigned_user", "treatment_n"]) == n_t
    assert int(res.loc["night_orders_per_assigned_user", "control_n"]) == n_c


def test_confidence_intervals_and_compliance():
    res = pd.read_csv(DATA_OUTPUTS / "experiment_results.csv")
    comp = pd.read_csv(DATA_OUTPUTS / "experiment_compliance.csv").set_index("experiment_group")
    with (DATA_OUTPUTS / "experiment_summary.json").open(encoding="utf-8") as f:
        exp = json.load(f)

    # Every CI must bracket its point estimate and p-values must be in [0, 1]
    assert (res["ci95_low"] <= res["absolute_effect"]).all()
    assert (res["absolute_effect"] <= res["ci95_high"]).all()
    assert ((res["p_value"] >= 0.0) & (res["p_value"] <= 1.0)).all()

    # Exact 100% treatment compliance on night delivery fees
    assert np.isclose(comp.loc["free_delivery", "share_zero_delivery_fee"], 1.0)
    assert np.isclose(comp.loc["control", "share_zero_delivery_fee"], 0.0)
    assert np.isclose(comp.loc["control", "mean_delivery_fee"], 25.0)
    assert exp["night_orders_percent_lift"] > 0
    assert exp["night_variable_cm_per_user_effect"] < 0


def test_regression_sensitivity_robustness_table():
    rob = pd.read_csv(DATA_OUTPUTS / "experiment_robustness.csv").set_index("outcome")
    assert "night_orders_per_assigned_user" in rob.index
    assert "night_variable_contribution_per_assigned_user" in rob.index
    assert "night_conversion" in rob.index

    # Verify adjusted 95% CIs bracket adjusted coefficients and p-values are valid
    assert (rob["adjusted_ci95_low"] <= rob["adjusted_coef"]).all()
    assert (rob["adjusted_coef"] <= rob["adjusted_ci95_high"]).all()
    assert ((rob["adjusted_p_value"] >= 0.0) & (rob["adjusted_p_value"] <= 1.0)).all()
    # Direction & significance of primary effects must remain consistent after covariate adjustment
    assert rob.loc["night_orders_per_assigned_user", "adjusted_coef"] > 0
    assert rob.loc["night_orders_per_assigned_user", "adjusted_p_value"] < 0.001
    assert rob.loc["night_variable_contribution_per_assigned_user", "adjusted_coef"] < 0
    assert rob.loc["night_variable_contribution_per_assigned_user", "adjusted_p_value"] < 0.001


def test_bootstrap_draws_and_allocated_cm_note():
    with (DATA_OUTPUTS / "experiment_summary.json").open(encoding="utf-8") as f:
        exp = json.load(f)
    assert exp["bootstrap_draws"] >= 5000
    assert exp["seed"] == 42
    assert "night_allocated_cm_descriptive_treatment" in exp
    assert "night_allocated_cm_descriptive_control" in exp
    assert "night_allocated_cm_descriptive_note" in exp



