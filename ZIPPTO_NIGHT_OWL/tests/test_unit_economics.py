"""Tests for unit economics, cost-sheet math, zero-order store-nights, and reconciliations."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import DATA_OUTPUTS, DATA_PROCESSED
from src.unit_economics import build_order_margins, build_store_nights, summarize_margins


def test_zero_order_store_nights_included_in_fixed_cost():
    stores = pd.DataFrame([
        {"store_id": "S1", "city": "Bengaluru", "night_enabled": True},
        {"store_id": "S2", "city": "Bengaluru", "night_enabled": True},
        {"store_id": "S3", "city": "Bengaluru", "night_enabled": False},
    ])
    # Only S1 receives 1 order on 2026-09-28; S2 has 0 orders!
    orders = pd.DataFrame([
        {
            "order_id": "O1", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
            "city": "Bengaluru", "created_at_ist": pd.Timestamp("2026-09-28 00:15:00"),
            "order_date": pd.Timestamp("2026-09-28"), "hour": 0, "week_number": 9,
            "is_night": True, "since_launch": True, "status": "DELIVERED",
            "gmv": 500.0, "discount": 50.0, "delivery_fee": 25.0, "promo_code": "NIGHT15",
            "promised_minutes": 15, "delivered_minutes": 12.0, "on_time": True,
        },
        {
            "order_id": "O2", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
            "city": "Bengaluru", "created_at_ist": pd.Timestamp("2026-09-28 12:00:00"),
            "order_date": pd.Timestamp("2026-09-28"), "hour": 12, "week_number": 9,
            "is_night": False, "since_launch": True, "status": "DELIVERED",
            "gmv": 500.0, "discount": 0.0, "delivery_fee": 15.0, "promo_code": None,
            "promised_minutes": 10, "delivered_minutes": 9.0, "on_time": True,
        },
    ])
    refunds = pd.DataFrame({"parent_order_id": pd.Series(dtype=str), "refund_amount": pd.Series(dtype=float)})
    assignments = pd.DataFrame([{"customer_id": "C1", "experiment_group": "control"}])
    rider_costs = pd.DataFrame([
        {"hour": 0, "rider_cost_per_order": 58.0},
        {"hour": 12, "rider_cost_per_order": 34.0},
    ])
    sn = build_store_nights(orders, stores, cost_per_night=2300.0)
    assert len(sn) == 2
    assert int(sn["zero_order_night"].sum()) == 1
    assert sn["store_night_cost"].sum() == 4600.0

    margins = build_order_margins(orders, refunds, assignments, sn, rider_costs, gross_margin=0.22, packaging_cost=7.0)
    summary, _, _, _ = summarize_margins(margins, sn)

    # Check exact cost-sheet math for O1: net_rev = 0.22*(500-50) + 25 = 124.0
    # var_cm = 124 - 58 - 7 = 59.0; fixed total = 4600 (incl. zero-order S2!)
    o1 = margins.loc[margins["order_id"] == "O1"].iloc[0]
    assert np.isclose(o1["net_revenue"], 124.0)
    assert np.isclose(o1["variable_contribution"], 59.0)
    assert np.isclose(summary["since_launch_night"]["store_night_cost"], 4600.0)
    assert np.isclose(summary["since_launch_night"]["unallocated_zero_order_store_cost"], 2300.0)
    assert np.isclose(summary["since_launch_night"]["fully_loaded_contribution"], 59.0 - 4600.0)
    assert np.isclose(summary["since_launch_day"]["allocated_store_cost"], 0.0)


def test_real_dataset_financial_reconciliations():
    margins = pd.read_parquet(DATA_PROCESSED / "orders_enriched.parquet")
    refunds = pd.read_parquet(DATA_PROCESSED / "cleaned_refunds.parquet")
    sn = pd.read_csv(DATA_OUTPUTS / "store_night_costs.csv")

    assert len(sn) == 16 * 56 == 896
    assert np.isclose(sn["store_night_cost"].sum(), 896 * 2300.0)
    assert np.isclose(margins["refund_amount"].sum(), refunds["refund_amount"].sum(), atol=1e-6)
    assert np.allclose(margins["net_gmv"], margins["gmv"] - margins["refund_amount"], atol=1e-6)
    assert np.allclose(
        margins["contribution_margin"],
        margins["net_revenue"] - margins["rider_cost"] - margins["packaging_cost"] - margins["allocated_night_store_cost"],
        atol=1e-6,
    )
    assert np.allclose(margins.loc[~margins["is_night"], "allocated_night_store_cost"], 0.0)

