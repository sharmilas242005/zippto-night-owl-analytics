"""Tests for chronological forecasting outputs, holdout evaluation, and intervals."""

from __future__ import annotations

import json

import pandas as pd

from src.config import DATA_OUTPUTS


def test_forecast_models_and_intervals():
    fc = pd.read_csv(DATA_OUTPUTS / "forecast.csv")
    ev = pd.read_csv(DATA_OUTPUTS / "forecast_evaluation.csv")
    with (DATA_OUTPUTS / "forecast_summary.json").open(encoding="utf-8") as f:
        summary = json.load(f)

    # At least 3 models evaluated chronologically
    models = set(ev["model"].unique())
    assert {"seasonal_naive", "holt_winters", "ridge_regression"}.issubset(models)
    assert (ev["holdout_days"] == 14).all()
    assert (ev["mae"] >= 0).all()
    assert (ev["rmse"] >= ev["mae"]).all()
    assert (ev["wape"] >= 0).all()

    # 28-day forecast horizon for total + 4 cities
    selected = fc.loc[fc["is_selected_model"]]
    assert set(selected["scope"].unique()) == {"All cities", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    assert (selected.groupby("scope").size() == 28).all()
    assert (selected["predicted_orders"] >= 0).all()
    assert (selected["lower_95"] <= selected["predicted_orders"]).all()
    assert (selected["predicted_orders"] <= selected["upper_95"]).all()
    assert summary["horizon_days"] == 28
    assert summary["history_days"] == 56

