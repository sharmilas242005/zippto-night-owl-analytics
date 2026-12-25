"""Cleaning pipeline for Zippto Night Owl.

Rules, in order:
1. Classify each timestamp before any night/day label.
   A raw timestamp ending in Z is UTC (legacy_pos). Every other timestamp is
   naive IST (app). UTC is converted with a fixed +05:30 offset. IST is not
   shifted. India does not observe daylight saving.
2. Collapse duplicate order_id rows. Dual app/legacy posts are the same
   instant. Financial fields must agree or the run stops.
3. Remove test orders (is_test is true). They are excluded from analytical
   populations and written to the quality log, not dropped silently.
4. Separate REFUNDED rows. Their order_id ends with -R and links to the
   parent delivered order. Refund rows are never counted as delivered orders.
5. Standardize city spellings with an explicit map.
6. Keep CANCELLED orders in cleaned_orders with their status so operational
   metrics can filter to DELIVERED without hiding the rows.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.config import (
    CANONICAL_CITIES,
    CITY_MAP,
    DATA_OUTPUTS,
    DATA_PROCESSED,
    LAUNCH_IST,
    NIGHT_HOURS,
    WEEK_ORIGIN,
)

QUALITY_COLUMNS = [
    "Issue",
    "Raw_Row_Count",
    "Affected_Rows",
    "Cleaning_Action",
    "Remaining_Rows",
    "Validation_Status",
]


def normalize_city(value: object) -> str:
    key = str(value).strip().casefold()
    if key not in CITY_MAP:
        return f"UNMAPPED:{value}"
    return CITY_MAP[key]


def parse_timestamps(created_at: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Return naive IST timestamps and a UTC-stamp flag.

    The UTC flag is true only when the source string is explicitly stamped
    with a trailing Z. Those values are converted from UTC to IST. Strings
    without a zone are already IST and are preserved.
    """

    raw = created_at.astype(str).str.strip()
    is_utc = raw.str.endswith("Z")
    parsed_utc = pd.to_datetime(raw.where(is_utc), utc=True, errors="coerce")
    ist_from_utc = parsed_utc.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    parsed_ist = pd.to_datetime(raw.where(~is_utc), errors="coerce")
    created_ist = ist_from_utc.where(is_utc, parsed_ist)
    return created_ist, is_utc


def add_time_features(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    out["hour"] = out["created_at_ist"].dt.hour.astype(int)
    out["order_date"] = out["created_at_ist"].dt.floor("D")
    out["is_night"] = out["hour"].isin(NIGHT_HOURS)
    out["since_launch"] = out["created_at_ist"] >= LAUNCH_IST
    out["week_number"] = (
        (out["order_date"] - WEEK_ORIGIN).dt.days // 7 + 1
    ).astype(int)
    out["on_time"] = out["delivered_minutes"].notna() & (
        out["delivered_minutes"] <= out["promised_minutes"]
    )
    return out


def _quality_row(
    issue: str,
    raw_rows: int,
    affected: int,
    action: str,
    remaining: int,
    status: str = "PASS",
) -> dict:
    return {
        "Issue": issue,
        "Raw_Row_Count": int(raw_rows),
        "Affected_Rows": int(affected),
        "Cleaning_Action": action,
        "Remaining_Rows": int(remaining),
        "Validation_Status": status,
    }


def _assert_duplicate_fields_agree(frame: pd.DataFrame, keys: list[str]) -> None:
    duplicated = frame["order_id"].duplicated(keep=False)
    if not duplicated.any():
        return
    grouped = frame.loc[duplicated].groupby("order_id", sort=False)
    conflicts = []
    for key in keys:
        nunique = grouped[key].nunique(dropna=False)
        bad = nunique[nunique > 1]
        if len(bad):
            conflicts.append(f"{key} ({len(bad)} order_ids)")
    if conflicts:
        raise ValueError(
            "Duplicate order_id rows disagree on business fields: "
            + ", ".join(conflicts)
        )


def deduplicate_orders(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Keep one row per order_id.

    Preference is the IST app row when a UTC legacy twin exists, because the
    two rows represent one event. Exact copies are indifferent.
    """

    _assert_duplicate_fields_agree(
        frame,
        ["customer_id", "store_id", "rider_id", "status", "gmv", "discount", "delivery_fee", "is_test"],
    )
    ordered = frame.sort_values(
        ["order_id", "timestamp_was_utc"],
        kind="mergesort",
    )
    extra = int(ordered["order_id"].duplicated(keep="first").sum())
    kept = ordered.drop_duplicates("order_id", keep="first").reset_index(drop=True)
    return kept, extra


def clean_orders(raw_orders: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    raw_rows = len(raw_orders)
    work = raw_orders.copy()
    work["raw_row_number"] = range(len(work))
    work["raw_city"] = work["city"].astype(str)
    work["city"] = work["raw_city"].map(normalize_city)
    work["created_at_raw"] = work["created_at"].astype(str)
    work["created_at_ist"], work["timestamp_was_utc"] = parse_timestamps(work["created_at"])
    work["is_test"] = work["is_test"].astype(str).str.strip().str.lower().isin(["true", "1", "yes"])
    for column in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
        work[column] = pd.to_numeric(work[column], errors="coerce")

    unparsed = int(work["created_at_ist"].isna().sum())
    unmapped = int(work["city"].astype(str).str.startswith("UNMAPPED:").sum())
    utc_rows = int(work["timestamp_was_utc"].sum())
    city_fixed = int((work["city"] != work["raw_city"].str.strip()).sum())
    exact_duplicate_rows = int(raw_orders.duplicated().sum())

    if unparsed:
        raise ValueError(f"{unparsed} timestamps could not be parsed")
    if unmapped:
        raise ValueError(f"{unmapped} city values are outside the normalization map")

    # Audit breakdown of duplicates by status and test flag
    dup_mask = work["order_id"].duplicated(keep="first")
    dup_removed_df = work.loc[dup_mask]
    dup_by_status = dup_removed_df["status"].value_counts().to_dict()
    dup_test_removed = int(dup_removed_df["is_test"].sum())
    dup_id_pairs = work.loc[work["order_id"].duplicated(keep=False)].copy()
    utc_counts_per_id = dup_id_pairs.groupby("order_id")["timestamp_was_utc"].sum()
    dual_utc_ist_pairs = int((utc_counts_per_id == 1).sum())
    dual_ist_ist_pairs = int((utc_counts_per_id == 0).sum())
    dual_utc_utc_pairs = int((utc_counts_per_id == 2).sum())

    deduped, duplicate_rows_removed = deduplicate_orders(work)

    # Audit UTC-vs-IST night/day misclassification impact on post-launch delivered orders
    raw_utc_deliv = deduped.loc[
        (~deduped["is_test"]) & deduped["status"].eq("DELIVERED") & deduped["timestamp_was_utc"]
    ].copy()
    raw_utc_deliv["ist_ts"] = raw_utc_deliv["created_at_ist"]
    raw_utc_deliv["raw_utc_ts"] = pd.to_datetime(raw_utc_deliv["created_at_raw"], utc=True).dt.tz_localize(None)
    post_utc = raw_utc_deliv.loc[raw_utc_deliv["ist_ts"] >= LAUNCH_IST]
    utc_misclassified_night_day = int(
        ((post_utc["ist_ts"].dt.hour.isin(NIGHT_HOURS)) != (post_utc["raw_utc_ts"].dt.hour.isin(NIGHT_HOURS))).sum()
    )
    test_mask = deduped["is_test"]
    test_rows_removed = int(test_mask.sum())
    analytical = deduped.loc[~test_mask].copy()

    refund_mask = analytical["status"].eq("REFUNDED")
    refunds = analytical.loc[refund_mask].copy()
    orders = analytical.loc[~refund_mask].copy()

    refunds["parent_order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
    refunds["refund_amount"] = (-refunds["gmv"]).astype(float)
    parent_ids = set(orders.loc[orders["status"].eq("DELIVERED"), "order_id"])
    missing_parents = int((~refunds["parent_order_id"].isin(parent_ids)).sum())
    if missing_parents:
        raise ValueError(f"{missing_parents} refunds do not link to a delivered parent order")
    if refunds["parent_order_id"].duplicated().any():
        raise ValueError("Multiple refund rows remain for one parent order after deduplication")

    # Night, launch and week flags on a refund follow the parent order, which
    # is the purchase being reversed. The refund row's own clock is retained.
    orders = add_time_features(orders)
    refunds = refunds.drop(columns=[c for c in ["hour", "order_date", "is_night", "since_launch", "week_number"] if c in refunds.columns])
    parent_attrs = orders.loc[
        orders["status"].eq("DELIVERED"),
        ["order_id", "created_at_ist", "city", "customer_id", "store_id", "hour", "order_date", "is_night", "since_launch", "week_number", "gmv", "discount", "delivery_fee"],
    ].rename(
        columns={
            "order_id": "parent_order_id",
            "created_at_ist": "parent_created_at_ist",
            "city": "parent_city",
            "customer_id": "parent_customer_id",
            "store_id": "parent_store_id",
            "gmv": "parent_gmv",
            "discount": "parent_discount",
            "delivery_fee": "parent_delivery_fee",
        }
    )
    refunds = refunds.merge(parent_attrs, on="parent_order_id", how="left", validate="many_to_one")
    refunds["is_night"] = refunds["is_night"].astype(bool)
    refunds["since_launch"] = refunds["since_launch"].astype(bool)

    delivered = int(orders["status"].eq("DELIVERED").sum())
    cancelled = int(orders["status"].eq("CANCELLED").sum())
    invalid_delivered = orders.loc[orders["status"].eq("DELIVERED")]
    bad_minutes = int(invalid_delivered["delivered_minutes"].isna().sum())
    bad_gmv = int((invalid_delivered["gmv"] <= 0).sum())
    if bad_minutes or bad_gmv:
        raise ValueError(f"Delivered orders with missing minutes ({bad_minutes}) or non-positive GMV ({bad_gmv})")

    unknown_status = int((~orders["status"].isin(["DELIVERED", "CANCELLED"])).sum())
    if unknown_status:
        raise ValueError(f"{unknown_status} orders have an unexpected status")

    quality = pd.DataFrame(
        [
            _quality_row(
                "Raw order extract",
                raw_rows,
                raw_rows,
                "Loaded orders.csv unchanged. No rows removed.",
                raw_rows,
            ),
            _quality_row(
                "Duplicate order rows",
                raw_rows,
                duplicate_rows_removed,
                "Removed extra rows that repeat an order_id. Dual UTC/IST posts and exact copies collapse to one row. Refunds keep a distinct -R id and are not treated as duplicates of the parent.",
                raw_rows - duplicate_rows_removed,
            ),
            _quality_row(
                "Exact full-row copies inside the duplicate set",
                raw_rows,
                exact_duplicate_rows,
                "Counted for audit. These rows are included in the duplicate-order removal above, not removed a second time.",
                raw_rows - duplicate_rows_removed,
            ),
            _quality_row(
                "Test orders",
                raw_rows,
                test_rows_removed,
                "Removed remaining is_test orders after deduplication. Test customers are absent from customers.csv.",
                raw_rows - duplicate_rows_removed - test_rows_removed,
            ),
            _quality_row(
                "Refund records separated",
                raw_rows,
                int(len(refunds)),
                "Moved REFUNDED rows to cleaned_refunds. Linked to the parent by stripping the -R suffix. Not counted as delivered orders.",
                int(len(orders)),
            ),
            _quality_row(
                "Cancelled orders retained",
                raw_rows,
                cancelled,
                "Kept in cleaned_orders with status CANCELLED. Excluded from delivered-order metrics.",
                int(len(orders)),
            ),
            _quality_row(
                "City spelling variants",
                raw_rows,
                city_fixed,
                "Mapped Bangalore/BLR/bengaluru, Bombay/mumbai, Gurgaon/gurugram and Hyd/hyderabad onto Bengaluru, Mumbai, Gurugram and Hyderabad.",
                int(len(orders)),
            ),
            _quality_row(
                "UTC-stamped timestamps",
                raw_rows,
                utc_rows,
                "Counted raw rows whose timestamp ends in Z and converted those values from UTC to IST. Naive app timestamps were left on the IST clock.",
                int(len(orders)),
            ),
            _quality_row(
                "Delivered orders in analytical population",
                raw_rows,
                delivered,
                "Operational order metrics use this delivered population.",
                delivered,
            ),
        ],
        columns=QUALITY_COLUMNS,
    )

    order_columns = [
        "order_id",
        "customer_id",
        "store_id",
        "rider_id",
        "city",
        "raw_city",
        "created_at_ist",
        "created_at_raw",
        "timestamp_was_utc",
        "source_system",
        "status",
        "gmv",
        "discount",
        "delivery_fee",
        "promo_code",
        "promised_minutes",
        "delivered_minutes",
        "on_time",
        "hour",
        "order_date",
        "is_night",
        "since_launch",
        "week_number",
    ]
    refund_columns = [
        "order_id",
        "parent_order_id",
        "customer_id",
        "store_id",
        "city",
        "parent_city",
        "parent_customer_id",
        "parent_store_id",
        "created_at_ist",
        "parent_created_at_ist",
        "timestamp_was_utc",
        "source_system",
        "gmv",
        "refund_amount",
        "parent_gmv",
        "parent_discount",
        "parent_delivery_fee",
        "hour",
        "order_date",
        "is_night",
        "since_launch",
        "week_number",
    ]
    orders = orders[order_columns].sort_values("order_id").reset_index(drop=True)
    refunds = refunds[refund_columns].sort_values("order_id").reset_index(drop=True)

    stats = {
        "raw_order_rows": raw_rows,
        "duplicate_order_rows_removed": duplicate_rows_removed,
        "duplicate_rows_by_status": {k: int(v) for k, v in dup_by_status.items()},
        "duplicate_test_rows_removed": dup_test_removed,
        "duplicate_pairs_dual_utc_ist": dual_utc_ist_pairs,
        "duplicate_pairs_both_ist": dual_ist_ist_pairs,
        "duplicate_pairs_both_utc": dual_utc_utc_pairs,
        "utc_misclassified_post_launch_delivered": utc_misclassified_night_day,
        "exact_full_row_duplicate_rows": exact_duplicate_rows,
        "utc_stamped_raw_rows": utc_rows,
        "city_spelling_rows_changed": city_fixed,
        "test_orders_removed_after_dedup": test_rows_removed,
        "test_rows_in_raw": int(work["is_test"].sum()),
        "refund_rows_kept": int(len(refunds)),
        "delivered_orders": delivered,
        "cancelled_orders": cancelled,
        "cleaned_order_rows": int(len(orders)),
        "cities": sorted(orders["city"].unique().tolist()),
        "canonical_cities_expected": list(CANONICAL_CITIES),
        "min_created_at_ist": str(orders["created_at_ist"].min()),
        "max_created_at_ist": str(orders["created_at_ist"].max()),
        "launch_boundary_ist": str(LAUNCH_IST),
        "night_hours": list(NIGHT_HOURS),
        "timezone_rule": (
            "Trailing Z means UTC and is converted to Asia/Kolkata (fixed UTC+05:30, no daylight saving). "
            "Timestamps without a zone are already IST and are not shifted."
        ),
    }
    return orders, refunds, quality, stats


def clean_customers(raw_customers: pd.DataFrame) -> pd.DataFrame:
    customers = raw_customers.copy()
    customers["raw_city"] = customers["city"].astype(str)
    customers["city"] = customers["raw_city"].map(normalize_city)
    if customers["city"].astype(str).str.startswith("UNMAPPED:").any():
        raise ValueError("Unmapped customer city")
    customers["signup_date"] = pd.to_datetime(customers["signup_date"])
    if customers["customer_id"].duplicated().any():
        raise ValueError("Duplicate customer_id in customers.csv")
    return customers[["customer_id", "city", "raw_city", "signup_date"]].sort_values("customer_id").reset_index(drop=True)


def clean_assignments(raw_assignments: pd.DataFrame) -> pd.DataFrame:
    assignments = raw_assignments.copy()
    assignments["assigned_at"] = pd.to_datetime(assignments["assigned_at"])
    allowed = {"free_delivery", "control"}
    if not set(assignments["experiment_group"]).issubset(allowed):
        raise ValueError("Unexpected experiment group")
    if assignments["customer_id"].duplicated().any():
        raise ValueError("Duplicate experiment assignment")
    return assignments.sort_values("customer_id").reset_index(drop=True)


def save_processed(
    orders: pd.DataFrame,
    refunds: pd.DataFrame,
    customers: pd.DataFrame,
    assignments: pd.DataFrame,
    quality: pd.DataFrame,
    stats: dict,
) -> None:
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    DATA_OUTPUTS.mkdir(parents=True, exist_ok=True)
    orders.to_parquet(DATA_PROCESSED / "cleaned_orders.parquet", index=False)
    refunds.to_parquet(DATA_PROCESSED / "cleaned_refunds.parquet", index=False)
    customers.to_parquet(DATA_PROCESSED / "cleaned_customers.parquet", index=False)
    assignments.to_parquet(DATA_PROCESSED / "cleaned_assignments.parquet", index=False)
    quality.to_csv(DATA_OUTPUTS / "data_quality_report.csv", index=False)
    with (DATA_OUTPUTS / "data_quality_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(stats, handle, indent=2)


def run_cleaning(raw_orders, raw_customers, raw_assignments) -> dict:
    orders, refunds, quality, stats = clean_orders(raw_orders)
    customers = clean_customers(raw_customers)
    assignments = clean_assignments(raw_assignments)
    missing_customers = ~orders["customer_id"].isin(customers["customer_id"])
    if missing_customers.any():
        raise ValueError(f"{int(missing_customers.sum())} analytical orders have no customer")
    missing_assignment = ~customers["customer_id"].isin(assignments["customer_id"])
    if missing_assignment.any():
        raise ValueError("Some customers have no experiment assignment")
    save_processed(orders, refunds, customers, assignments, quality, stats)
    return stats
