"""Contribution margin from the source cost sheet.

Cost-sheet definition, applied once:
    net_revenue = gross_margin_on_goods * (GMV - discount) + delivery_fee

contribution before fixed night cost:
    variable_contribution = net_revenue - rider_cost - packaging_cost

Night store cost is a fixed cost of every night-enabled store on every night
from launch through the last observed order date, including store-nights with
zero orders. It is not charged to day orders.

Refunds are not deducted inside this formula. They are already reported as
net GMV (GMV minus refunds) and as a refund rate. A supplementary reversal,
gross_margin_on_goods * refund_amount, is stored so the cash effect of
returns is visible without being deducted twice.

Order-level allocated_night_store_cost spreads a store-night's cost across
the orders placed at that store during that night. Zero-order store-nights
cannot sit on an order. Their cost stays on the store-night calendar and is
included when city and night contribution are divided by night orders.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src.config import DATA_OUTPUTS, DATA_PROCESSED, LAUNCH_IST, load_cost_sheet, load_rider_costs
from src.data_loader import load_raw_stores


def night_dates(orders: pd.DataFrame) -> pd.DatetimeIndex:
    since = orders.loc[orders["since_launch"], "order_date"]
    if since.empty:
        raise ValueError("No orders on or after launch")
    start = LAUNCH_IST
    end = pd.Timestamp(since.max())
    return pd.date_range(start, end, freq="D")


def build_store_nights(orders: pd.DataFrame, stores: pd.DataFrame, cost_per_night: float) -> pd.DataFrame:
    enabled = stores.loc[stores["night_enabled"], ["store_id", "city"]].copy()
    dates = night_dates(orders)
    calendar = enabled.assign(_key=1).merge(
        pd.DataFrame({"night_date": dates, "_key": 1}),
        on="_key",
    ).drop(columns="_key")
    calendar["store_night_cost"] = float(cost_per_night)

    delivered = orders.loc[orders["status"].eq("DELIVERED") & orders["is_night"] & orders["since_launch"]]
    counts = (
        delivered.groupby(["store_id", "order_date"], as_index=False)
        .size()
        .rename(columns={"order_date": "night_date", "size": "orders"})
    )
    calendar = calendar.merge(counts, on=["store_id", "night_date"], how="left")
    calendar["orders"] = calendar["orders"].fillna(0).astype(int)
    calendar["zero_order_night"] = calendar["orders"].eq(0)
    calendar["cost_per_order_on_night"] = np.where(
        calendar["orders"] > 0,
        calendar["store_night_cost"] / calendar["orders"],
        np.nan,
    )
    return calendar.sort_values(["city", "store_id", "night_date"]).reset_index(drop=True)


def _attach_refunds(delivered: pd.DataFrame, refunds: pd.DataFrame) -> pd.DataFrame:
    refunded = refunds.groupby("parent_order_id", as_index=False)["refund_amount"].sum()
    out = delivered.merge(refunded, left_on="order_id", right_on="parent_order_id", how="left")
    out["refund_amount"] = out["refund_amount"].fillna(0.0)
    out = out.drop(columns=["parent_order_id"])
    return out


def build_order_margins(
    orders: pd.DataFrame,
    refunds: pd.DataFrame,
    assignments: pd.DataFrame,
    store_nights: pd.DataFrame,
    rider_costs: pd.DataFrame,
    gross_margin: float,
    packaging_cost: float,
) -> pd.DataFrame:
    delivered = orders.loc[orders["status"].eq("DELIVERED")].copy()
    delivered = _attach_refunds(delivered, refunds)
    delivered = delivered.merge(rider_costs, on="hour", how="left")
    if delivered["rider_cost_per_order"].isna().any():
        raise ValueError("Rider cost is missing for at least one hour")

    allocation = store_nights.loc[
        store_nights["orders"] > 0,
        ["store_id", "night_date", "cost_per_order_on_night"],
    ]
    delivered = delivered.merge(
        allocation,
        left_on=["store_id", "order_date"],
        right_on=["store_id", "night_date"],
        how="left",
    )
    night_launch = delivered["is_night"] & delivered["since_launch"]
    delivered["allocated_night_store_cost"] = np.where(
        night_launch,
        delivered["cost_per_order_on_night"].fillna(0.0),
        0.0,
    )
    missing_allocation = night_launch & delivered["cost_per_order_on_night"].isna()
    if missing_allocation.any():
        raise ValueError("Night launch orders are missing a store-night allocation")

    delivered["net_merchandise_base"] = delivered["gmv"] - delivered["discount"]
    delivered["net_revenue"] = gross_margin * delivered["net_merchandise_base"] + delivered["delivery_fee"]
    delivered["packaging_cost"] = float(packaging_cost)
    delivered["rider_cost"] = delivered["rider_cost_per_order"]
    delivered["refund_margin_reversal"] = gross_margin * delivered["refund_amount"]
    delivered["variable_contribution"] = (
        delivered["net_revenue"] - delivered["rider_cost"] - delivered["packaging_cost"]
    )
    delivered["contribution_margin"] = (
        delivered["variable_contribution"] - delivered["allocated_night_store_cost"]
    )
    delivered["contribution_after_refund_reversal"] = (
        delivered["contribution_margin"] - delivered["refund_margin_reversal"]
    )
    delivered["net_gmv"] = delivered["gmv"] - delivered["refund_amount"]
    delivered = delivered.merge(assignments, on="customer_id", how="left")
    if delivered["experiment_group"].isna().any():
        raise ValueError("Delivered order is missing an experiment assignment")

    columns = [
        "order_id",
        "customer_id",
        "store_id",
        "rider_id",
        "city",
        "created_at_ist",
        "order_date",
        "hour",
        "week_number",
        "is_night",
        "since_launch",
        "status",
        "gmv",
        "discount",
        "delivery_fee",
        "refund_amount",
        "net_gmv",
        "promo_code",
        "promised_minutes",
        "delivered_minutes",
        "on_time",
        "net_revenue",
        "rider_cost",
        "packaging_cost",
        "allocated_night_store_cost",
        "variable_contribution",
        "contribution_margin",
        "refund_margin_reversal",
        "contribution_after_refund_reversal",
        "experiment_group",
    ]
    return delivered[columns].sort_values("order_id").reset_index(drop=True)


def _per_order(total: float, orders: int) -> float | None:
    if orders == 0:
        return None
    return float(total) / int(orders)


def summarize_margins(margins: pd.DataFrame, store_nights: pd.DataFrame) -> dict:
    def scope(frame: pd.DataFrame, nights: pd.DataFrame) -> dict:
        variable = float(frame["variable_contribution"].sum())
        allocated = float(frame["allocated_night_store_cost"].sum())
        fixed = float(nights["store_night_cost"].sum())
        unallocated = fixed - allocated
        fully_loaded = variable - fixed
        orders = int(len(frame))
        positive_variable = frame.loc[frame["variable_contribution"] > 0, "variable_contribution"]
        mean_positive = float(positive_variable.mean()) if len(positive_variable) else None
        mean_variable = float(frame["variable_contribution"].mean()) if orders else None
        break_even = None
        if mean_variable is not None and mean_variable > 0 and len(nights):
            break_even = float(nights["store_night_cost"].mean()) / mean_variable
        return {
            "orders": orders,
            "gmv": float(frame["gmv"].sum()),
            "discounts": float(frame["discount"].sum()),
            "delivery_fees": float(frame["delivery_fee"].sum()),
            "refunds": float(frame["refund_amount"].sum()),
            "net_gmv": float(frame["net_gmv"].sum()),
            "net_revenue": float(frame["net_revenue"].sum()),
            "rider_cost": float(frame["rider_cost"].sum()),
            "packaging_cost": float(frame["packaging_cost"].sum()),
            "allocated_store_cost": allocated,
            "store_night_cost": fixed,
            "unallocated_zero_order_store_cost": float(unallocated),
            "variable_contribution": variable,
            "fully_loaded_contribution": fully_loaded,
            "variable_contribution_per_order": mean_variable,
            "fully_loaded_contribution_per_order": _per_order(fully_loaded, orders),
            "contribution_after_refund_reversal": float(
                frame["contribution_after_refund_reversal"].sum() - unallocated
            ),
            "break_even_orders_per_store_night": break_even,
            "store_nights": int(len(nights)),
            "zero_order_store_nights": int(nights["zero_order_night"].sum()) if len(nights) else 0,
        }

    since = margins.loc[margins["since_launch"]]
    night = since.loc[since["is_night"]]
    day = since.loc[~since["is_night"]]
    night_stores = store_nights
    empty_nights = store_nights.iloc[0:0]

    by_city = []
    for city, city_orders in since.groupby("city"):
        city_night = city_orders.loc[city_orders["is_night"]]
        city_nights = night_stores.loc[night_stores["city"].eq(city)]
        row = scope(city_night, city_nights)
        row["city"] = city
        row["day_orders"] = int((~city_orders["is_night"]).sum())
        row["day_variable_contribution_per_order"] = (
            float(city_orders.loc[~city_orders["is_night"], "variable_contribution"].mean())
            if row["day_orders"]
            else None
        )
        by_city.append(row)
    city_df = pd.DataFrame(by_city).sort_values("fully_loaded_contribution_per_order")

    by_hour_rows = []
    for hour, hour_orders in since.groupby("hour"):
        by_hour_rows.append(
            {
                "hour": int(hour),
                "is_night": bool(hour in (0, 1, 2, 3)),
                "orders": int(len(hour_orders)),
                "gmv": float(hour_orders["gmv"].sum()),
                "net_revenue": float(hour_orders["net_revenue"].sum()),
                "rider_cost": float(hour_orders["rider_cost"].sum()),
                "packaging_cost": float(hour_orders["packaging_cost"].sum()),
                "variable_contribution": float(hour_orders["variable_contribution"].sum()),
                "variable_contribution_per_order": float(hour_orders["variable_contribution"].mean()),
                "aov": float(hour_orders["gmv"].mean()),
            }
        )
    hour_df = pd.DataFrame(by_hour_rows).sort_values("hour")

    # Spread the full night fixed cost, including empty store-nights, across
    # night orders in proportion to the order-level allocation already applied
    # plus an equal share of the unallocated pool.
    unallocated_pool = float(
        night_stores.loc[night_stores["zero_order_night"], "store_night_cost"].sum()
    )
    if len(night):
        extra = unallocated_pool / len(night)
    else:
        extra = 0.0
    hour_df["fully_loaded_contribution_per_order"] = np.where(
        hour_df["is_night"],
        hour_df["variable_contribution_per_order"]
        - (
            night["allocated_night_store_cost"].sum() / len(night) + extra
            if len(night)
            else np.nan
        ),
        hour_df["variable_contribution_per_order"],
    )
    # The line above applies the SAME average fixed cost to every night hour.
    # Also provide the hour's own allocated cost so peaks are visible.
    allocated_by_hour = (
        night.groupby("hour")["allocated_night_store_cost"].mean()
        if len(night)
        else pd.Series(dtype=float)
    )
    hour_df["allocated_store_cost_per_order"] = hour_df["hour"].map(allocated_by_hour).fillna(0.0)
    hour_df["hour_contribution_with_allocated_store_cost"] = (
        hour_df["variable_contribution_per_order"] - hour_df["allocated_store_cost_per_order"]
    )

    bands = [
        ("00-04 Night", range(0, 4)),
        ("04-08 Early morning", range(4, 8)),
        ("08-12 Morning", range(8, 12)),
        ("12-16 Afternoon", range(12, 16)),
        ("16-20 Evening", range(16, 20)),
        ("20-24 Late evening", range(20, 24)),
    ]
    band_rows = []
    for name, hours in bands:
        subset = since.loc[since["hour"].isin(hours)]
        if subset.empty:
            continue
        is_night_band = name.startswith("00-04")
        fixed = float(night_stores["store_night_cost"].sum()) if is_night_band else 0.0
        variable = float(subset["variable_contribution"].sum())
        band_rows.append(
            {
                "hour_band": name,
                "orders": int(len(subset)),
                "variable_contribution_per_order": float(subset["variable_contribution"].mean()),
                "fully_loaded_contribution_per_order": (variable - fixed) / len(subset),
                "fully_loaded_contribution": variable - fixed,
            }
        )

    night_summary = scope(night, night_stores)
    day_summary = scope(day, empty_nights)
    worst = None
    if len(city_df):
        worst_row = city_df.iloc[0]
        worst = {
            "city": worst_row["city"],
            "fully_loaded_contribution_per_order": worst_row["fully_loaded_contribution_per_order"],
        }

    summary = {
        "definition": (
            "net_revenue = gross_margin_on_goods * (GMV - discount) + delivery_fee; "
            "variable contribution subtracts rider and packaging; fully loaded night "
            "contribution also subtracts every enabled store-night, including nights with no orders. "
            "Refunds are excluded from this contribution definition and reported separately."
        ),
        "since_launch_night": night_summary,
        "since_launch_day": day_summary,
        "all_delivered": scope(margins, night_stores),
        "worst_night_city": worst,
        "totals_reconcile_store_cost": bool(
            np.isclose(
                night_summary["allocated_store_cost"] + night_summary["unallocated_zero_order_store_cost"],
                night_summary["store_night_cost"],
            )
        ),
    }
    return summary, city_df, hour_df, pd.DataFrame(band_rows)


def run_unit_economics(orders, refunds, assignments) -> dict:
    costs = load_cost_sheet()
    rider = load_rider_costs()
    stores = load_raw_stores()
    gross_margin = float(costs["gross_margin_on_goods"])
    packaging = float(costs["packaging_cost_per_order"])
    night_cost = float(costs["night_store_cost_per_store_per_night_inr"])
    store_nights = build_store_nights(orders, stores, night_cost)
    margins = build_order_margins(
        orders, refunds, assignments, store_nights, rider, gross_margin, packaging
    )
    summary, city_df, hour_df, band_df = summarize_margins(margins, store_nights)
    summary["cost_sheet"] = costs
    summary["night_count"] = int(store_nights["night_date"].nunique())
    summary["enabled_stores"] = int(store_nights["store_id"].nunique())
    summary["nominal_56_night_note"] = (
        "Sep 28 through Nov 22, 2026 is exactly 56 nights across 16 night-enabled stores "
        "(896 store-nights). The raw extract contains 36 REFUNDED rows timestamped in the "
        "early hours of Nov 23, which are reversals of orders placed on or before Nov 22; "
        "therefore no extra operating night is added."
    )

    DATA_OUTPUTS.mkdir(parents=True, exist_ok=True)
    margins.to_csv(DATA_OUTPUTS / "order_level_margin.csv", index=False)
    city_df.to_csv(DATA_OUTPUTS / "city_margin.csv", index=False)
    hour_df.to_csv(DATA_OUTPUTS / "hourly_margin.csv", index=False)
    band_df.to_csv(DATA_OUTPUTS / "hour_band_margin.csv", index=False)
    store_nights.to_csv(DATA_OUTPUTS / "store_night_costs.csv", index=False)
    margins.to_parquet(DATA_PROCESSED / "orders_enriched.parquet", index=False)
    with (DATA_OUTPUTS / "unit_economics_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    return summary
