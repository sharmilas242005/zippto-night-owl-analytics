"""Automated data quality, integrity, and reconciliation assertions."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import CANONICAL_CITIES, LAUNCH_IST, NIGHT_HOURS


def validate_cleaned_data(
    orders: pd.DataFrame,
    refunds: pd.DataFrame,
    customers: pd.DataFrame,
    assignments: pd.DataFrame,
    stores: pd.DataFrame,
    riders: pd.DataFrame,
) -> list[dict]:
    """Run hard assertions over cleaned tables and return structured audit rows."""
    checks: list[dict] = []

    def check(name: str, condition: bool, detail: str) -> None:
        status = "PASS" if condition else "FAIL"
        checks.append({"check": name, "status": status, "detail": detail})
        if not condition:
            raise AssertionError(f"Validation failed [{name}]: {detail}")

    check(
        "unique_order_ids",
        not orders["order_id"].duplicated().any(),
        f"{int(orders['order_id'].duplicated().sum())} duplicate order_ids in cleaned_orders",
    )
    check(
        "no_refunds_in_orders",
        not orders["status"].eq("REFUNDED").any(),
        f"{int(orders['status'].eq('REFUNDED').sum())} REFUNDED rows found in cleaned_orders",
    )
    check(
        "canonical_cities_only",
        set(orders["city"].unique()).issubset(set(CANONICAL_CITIES)),
        f"Unexpected cities: {sorted(orders['city'].unique().tolist())}",
    )
    check(
        "no_null_timestamps",
        orders["created_at_ist"].notna().all(),
        f"{int(orders['created_at_ist'].isna().sum())} null IST timestamps",
    )
    night_flag_ok = (orders["hour"].isin(NIGHT_HOURS) == orders["is_night"]).all()
    check(
        "night_flag_matches_ist_hour",
        bool(night_flag_ok),
        "is_night must equal hour in (0, 1, 2, 3) IST",
    )
    launch_flag_ok = ((orders["created_at_ist"] >= LAUNCH_IST) == orders["since_launch"]).all()
    check(
        "launch_flag_exact_boundary",
        bool(launch_flag_ok),
        f"since_launch must equal created_at_ist >= {LAUNCH_IST}",
    )
    check(
        "no_pre_launch_delivered_night_orders",
        int((orders["status"].eq("DELIVERED") & ~orders["since_launch"] & orders["is_night"]).sum()) == 0,
        "Pre-launch period should have zero night delivered orders",
    )

    delivered = orders.loc[orders["status"].eq("DELIVERED")]
    check(
        "delivered_positive_gmv",
        bool((delivered["gmv"] > 0).all()),
        "All delivered orders must have positive GMV",
    )
    check(
        "delivered_minutes_present",
        bool(delivered["delivered_minutes"].notna().all()),
        "All delivered orders must have delivered_minutes",
    )
    check(
        "unique_refund_ids",
        not refunds["order_id"].duplicated().any(),
        "Duplicate refund order_ids in cleaned_refunds",
    )
    check(
        "refund_negative_gmv_positive_amount",
        bool((refunds["gmv"] < 0).all() and (refunds["refund_amount"] > 0).all() and np.allclose(refunds["refund_amount"], -refunds["gmv"])),
        "Refund gmv must be negative and refund_amount must equal -gmv",
    )
    missing_parents = int((~refunds["parent_order_id"].isin(set(delivered["order_id"]))).sum())
    check(
        "refunds_link_to_delivered_parents",
        missing_parents == 0,
        f"{missing_parents} refunds missing delivered parent order",
    )
    check(
        "all_refunds_within_parent_gmv",
        bool((refunds["refund_amount"] <= refunds["parent_gmv"] + 1e-6).all()),
        "Refund amount must not exceed parent order GMV",
    )
    check(
        "fk_orders_customers",
        bool(orders["customer_id"].isin(set(customers["customer_id"])).all()),
        "All cleaned orders must reference valid customers",
    )
    check(
        "fk_orders_stores",
        bool(orders["store_id"].isin(set(stores["store_id"])).all()),
        "All cleaned orders must reference valid stores",
    )
    check(
        "fk_orders_riders",
        bool(orders["rider_id"].isin(set(riders["rider_id"])).all()),
        "All cleaned orders must reference valid riders",
    )
    check(
        "one_to_one_customer_assignment",
        set(customers["customer_id"]) == set(assignments["customer_id"]) and len(customers) == len(assignments),
        f"customers={len(customers)}, assignments={len(assignments)}",
    )
    enabled_stores = set(stores.loc[stores["night_enabled"], "store_id"])
    night_deliv = delivered.loc[delivered["is_night"] & delivered["since_launch"]]
    check(
        "night_orders_from_enabled_stores",
        bool(night_deliv["store_id"].isin(enabled_stores).all()),
        "All night delivered orders must originate from night-enabled stores",
    )
    return checks


def validate_unit_economics(margins: pd.DataFrame, store_nights: pd.DataFrame, refunds: pd.DataFrame) -> list[dict]:
    """Verify financial reconciliations with zero double counting."""
    checks: list[dict] = []

    def check(name: str, condition: bool, detail: str) -> None:
        status = "PASS" if condition else "FAIL"
        checks.append({"check": name, "status": status, "detail": detail})
        if not condition:
            raise AssertionError(f"Financial reconciliation failed [{name}]: {detail}")

    since_night = margins.loc[margins["since_launch"] & margins["is_night"]]
    allocated_total = float(since_night["allocated_night_store_cost"].sum())
    zero_night_total = float(store_nights.loc[store_nights["zero_order_night"], "store_night_cost"].sum())
    calendar_total = float(store_nights["store_night_cost"].sum())
    check(
        "store_night_cost_reconciliation",
        bool(np.isclose(allocated_total + zero_night_total, calendar_total, atol=1e-6)),
        f"allocated={allocated_total:.2f} + zero_order={zero_night_total:.2f} vs calendar={calendar_total:.2f}",
    )
    check(
        "refund_total_reconciliation",
        bool(np.isclose(margins["refund_amount"].sum(), refunds["refund_amount"].sum(), atol=1e-6)),
        f"margins_refunds={margins['refund_amount'].sum():.2f} vs cleaned_refunds={refunds['refund_amount'].sum():.2f}",
    )
    check(
        "net_gmv_reconciliation",
        bool(np.allclose(margins["net_gmv"], margins["gmv"] - margins["refund_amount"], atol=1e-6)),
        "net_gmv must equal gmv - refund_amount",
    )
    check(
        "contribution_identity",
        bool(
            np.allclose(
                margins["contribution_margin"],
                margins["net_revenue"] - margins["rider_cost"] - margins["packaging_cost"] - margins["allocated_night_store_cost"],
                atol=1e-6,
            )
        ),
        "contribution_margin = net_revenue - rider_cost - packaging_cost - allocated_night_store_cost",
    )
    check(
        "no_store_cost_on_day_orders",
        bool(np.allclose(margins.loc[~margins["is_night"], "allocated_night_store_cost"], 0.0)),
        "Day orders must not carry night store cost",
    )
    return checks

