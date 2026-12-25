"""Descriptive comparison of night customers and daytime purchasing.

Night customers are people with at least one delivered night order on or after
launch. Differences versus other customers are associations. They are not the
causal effect of using the night service. Pre-launch order counts are included
so tenure and earlier habit are visible beside the post-launch comparison.
"""

from __future__ import annotations

import json

import pandas as pd
import statsmodels.api as sm

from src.config import DATA_OUTPUTS


def build_cross_day(users: pd.DataFrame) -> pd.DataFrame:
    frame = users.copy()
    frame["segment"] = np_segment(frame)
    frame["ordered_since_launch"] = frame["post_orders"] > 0
    frame["new_since_launch"] = (frame["pre_orders"] == 0) & (frame["post_orders"] > 0)
    frame["returning"] = (frame["pre_orders"] > 0) & (frame["post_orders"] > 0)
    frame["night_and_day"] = (frame["post_night_orders"] > 0) & (frame["post_day_orders"] > 0)
    return frame


def np_segment(frame: pd.DataFrame) -> pd.Series:
    night = frame["post_night_orders"] > 0
    day = frame["post_day_orders"] > 0
    segment = pd.Series("No order since launch", index=frame.index)
    segment.loc[day & ~night] = "Day only"
    segment.loc[night & ~day] = "Night only"
    segment.loc[night & day] = "Night and day"
    return segment


def _mean(frame: pd.DataFrame, column: str) -> float | None:
    if frame.empty:
        return None
    return float(frame[column].mean())


def summarize(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    night_users = frame.loc[frame["post_night_orders"] > 0]
    others = frame.loc[frame["post_night_orders"] == 0]
    rows = []
    for label, subset in [
        ("Night customers", night_users),
        ("Customers with no night order", others),
        ("Day only", frame.loc[frame["segment"].eq("Day only")]),
        ("Night only", frame.loc[frame["segment"].eq("Night only")]),
        ("Night and day", frame.loc[frame["segment"].eq("Night and day")]),
        ("No order since launch", frame.loc[frame["segment"].eq("No order since launch")]),
    ]:
        rows.append(
            {
                "segment": label,
                "customers": int(len(subset)),
                "share_of_assigned_customers": len(subset) / len(frame) if len(frame) else None,
                "day_orders_per_customer": _mean(subset, "post_day_orders"),
                "night_orders_per_customer": _mean(subset, "post_night_orders"),
                "day_gmv_per_customer": _mean(subset, "post_day_gmv"),
                "total_orders_per_customer": _mean(subset, "post_orders"),
                "pre_launch_orders_per_customer": _mean(subset, "pre_orders"),
                "repeat_purchase_rate": float((subset["post_orders"] >= 2).mean()) if len(subset) else None,
                "new_since_launch_share": float(subset["new_since_launch"].mean()) if len(subset) else None,
                "returning_share": float(subset["returning"].mean()) if len(subset) else None,
            }
        )
    table = pd.DataFrame(rows)

    # Associational adjustment: day orders since launch on a night-user flag and pre-launch orders.
    design = pd.DataFrame(
        {
            "night_user": (frame["post_night_orders"] > 0).astype(float),
            "pre_launch_orders": frame["pre_orders"].astype(float),
        }
    )
    design = sm.add_constant(design)
    model = sm.OLS(frame["post_day_orders"].astype(float), design).fit()
    conf = model.conf_int().loc["night_user"]
    association = {
        "outcome": "day orders per assigned customer since launch",
        "night_user_coefficient": float(model.params["night_user"]),
        "ci95_low": float(conf[0]),
        "ci95_high": float(conf[1]),
        "p_value": float(model.pvalues["night_user"]),
        "pre_launch_orders_coefficient": float(model.params["pre_launch_orders"]),
        "r_squared": float(model.rsquared),
        "reading": (
            "The coefficient is the difference in day orders associated with being a night customer, "
            "holding pre-launch order count fixed. It is not an estimate of the causal effect of night delivery."
        ),
    }
    summary = {
        "assigned_customers": int(len(frame)),
        "night_customers": int(len(night_users)),
        "customers_with_both_night_and_day": int(frame["night_and_day"].sum()),
        "night_repeat_rate": float((night_users["post_night_orders"] >= 2).mean()) if len(night_users) else None,
        "day_orders_per_night_customer": _mean(night_users, "post_day_orders"),
        "day_orders_per_non_night_customer": _mean(others, "post_day_orders"),
        "day_gmv_per_night_customer": _mean(night_users, "post_day_gmv"),
        "association_model": association,
    }
    return table, summary


def run_customer_analysis(users: pd.DataFrame) -> dict:
    frame = build_cross_day(users)
    table, summary = summarize(frame)
    DATA_OUTPUTS.mkdir(parents=True, exist_ok=True)
    table.to_csv(DATA_OUTPUTS / "cross_day_behaviour.csv", index=False)
    with (DATA_OUTPUTS / "customer_behaviour_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    return summary
