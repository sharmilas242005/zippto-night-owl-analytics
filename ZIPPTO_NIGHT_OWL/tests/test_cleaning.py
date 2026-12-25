"""Tests for cleaning pipeline, timezone conversion, boundaries, duplicates, and refunds."""

from __future__ import annotations

import pandas as pd
import pytest

from src.config import CANONICAL_CITIES, LAUNCH_IST, NIGHT_HOURS
from src.data_cleaning import add_time_features, clean_orders, normalize_city, parse_timestamps
from src.data_loader import load_processed


def test_city_normalization_variants():
    assert normalize_city("Bangalore") == "Bengaluru"
    assert normalize_city("BLR") == "Bengaluru"
    assert normalize_city("bengaluru ") == "Bengaluru"
    assert normalize_city("Bombay") == "Mumbai"
    assert normalize_city("mumbai") == "Mumbai"
    assert normalize_city("Gurgaon") == "Gurugram"
    assert normalize_city("gurugram") == "Gurugram"
    assert normalize_city("Hyd") == "Hyderabad"
    assert normalize_city("hyderabad ") == "Hyderabad"
    assert normalize_city("Mars").startswith("UNMAPPED:")


def test_utc_to_ist_conversion_and_naive_preservation():
    ts = pd.Series([
        "2026-09-27T18:30:00Z",  # 2026-09-28 00:00:00 IST (exact launch + midnight boundary!)
        "2026-09-27T18:29:59Z",  # 2026-09-27 23:59:59 IST (pre-launch!)
        "2026-09-27T22:30:00Z",  # 2026-09-28 04:00:00 IST (exact day boundary!)
        "2026-09-28 01:15:00",   # Naive IST -> must NOT shift
    ])
    ist, is_utc = parse_timestamps(ts)
    assert is_utc.tolist() == [True, True, True, False]
    assert ist.iloc[0] == pd.Timestamp("2026-09-28 00:00:00")
    assert ist.iloc[1] == pd.Timestamp("2026-09-27 23:59:59")
    assert ist.iloc[2] == pd.Timestamp("2026-09-28 04:00:00")
    assert ist.iloc[3] == pd.Timestamp("2026-09-28 01:15:00")


def test_midnight_and_launch_boundaries():
    df = pd.DataFrame({
        "created_at_ist": pd.to_datetime([
            "2026-09-27 23:59:59",
            "2026-09-28 00:00:00",
            "2026-09-28 03:59:59",
            "2026-09-28 04:00:00",
        ]),
        "delivered_minutes": [10.0, 12.0, 15.0, 9.0],
        "promised_minutes": [10, 15, 15, 10],
    })
    out = add_time_features(df)
    assert out["since_launch"].tolist() == [False, True, True, True]
    assert out["is_night"].tolist() == [False, True, True, False]
    assert out["on_time"].tolist() == [True, True, True, True]


def test_synthetic_dedup_test_removal_and_refund_linkage():
    raw = pd.DataFrame([
        {
            "order_id": "O1", "customer_id": "C1", "store_id": "SBEN00", "rider_id": "RBEN000",
            "city": "BLR", "created_at": "2026-09-28 00:30:00", "source_system": "app",
            "status": "DELIVERED", "gmv": 500.0, "discount": 50.0, "delivery_fee": 0.0,
            "promo_code": "NIGHT15", "promised_minutes": 15, "delivered_minutes": 12.0, "is_test": False,
        },
        # Dual UTC twin of O1 (same instant: 2026-09-27T19:00:00Z == 2026-09-28 00:30:00 IST)
        {
            "order_id": "O1", "customer_id": "C1", "store_id": "SBEN00", "rider_id": "RBEN000",
            "city": "Bengaluru", "created_at": "2026-09-27T19:00:00Z", "source_system": "legacy_pos",
            "status": "DELIVERED", "gmv": 500.0, "discount": 50.0, "delivery_fee": 0.0,
            "promo_code": "NIGHT15", "promised_minutes": 15, "delivered_minutes": 12.0, "is_test": False,
        },
        # Test order
        {
            "order_id": "O2", "customer_id": "TEST1", "store_id": "SBEN00", "rider_id": "RBEN000",
            "city": "Mumbai", "created_at": "2026-09-28 01:00:00", "source_system": "app",
            "status": "DELIVERED", "gmv": 100.0, "discount": 0.0, "delivery_fee": 15.0,
            "promo_code": None, "promised_minutes": 15, "delivered_minutes": 10.0, "is_test": True,
        },
        # Refund linked to O1 placed at 09:00 IST (day!) -> must inherit parent is_night=True!
        {
            "order_id": "O1-R", "customer_id": "C1", "store_id": "SBEN00", "rider_id": "RBEN000",
            "city": "Bangalore", "created_at": "2026-09-28 09:00:00", "source_system": "app",
            "status": "REFUNDED", "gmv": -200.0, "discount": 0.0, "delivery_fee": 0.0,
            "promo_code": None, "promised_minutes": 15, "delivered_minutes": None, "is_test": False,
        },
    ])
    orders, refunds, _, stats = clean_orders(raw)
    assert stats["duplicate_order_rows_removed"] == 1
    assert stats["test_orders_removed_after_dedup"] == 1
    assert stats["utc_stamped_raw_rows"] == 1
    assert len(orders) == 1
    assert orders.iloc[0]["city"] == "Bengaluru"
    assert len(refunds) == 1
    assert refunds.iloc[0]["parent_order_id"] == "O1"
    assert refunds.iloc[0]["refund_amount"] == 200.0
    assert bool(refunds.iloc[0]["is_night"]) is True


def test_processed_outputs_integrity():
    orders = load_processed("cleaned_orders.parquet")
    refunds = load_processed("cleaned_refunds.parquet")
    assert not orders["order_id"].duplicated().any()
    assert not orders["status"].eq("REFUNDED").any()
    assert set(orders["city"].unique()) == set(CANONICAL_CITIES)
    assert (orders["hour"].isin(NIGHT_HOURS) == orders["is_night"]).all()
    assert ((orders["created_at_ist"] >= LAUNCH_IST) == orders["since_launch"]).all()
    assert (refunds["gmv"] < 0).all()
    assert len(refunds) == 10005
    assert int(orders["status"].eq("DELIVERED").sum()) == 316981

