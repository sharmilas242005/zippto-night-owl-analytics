"""Tests for dashboard HOUR_BANDS coverage, night/day labels, and global filter logic."""

from __future__ import annotations

import pandas as pd

from dashboard.components.filters import HOUR_BANDS, OPERATING_WINDOW_OPTIONS, apply_filters
from src.config import NIGHT_HOURS


def test_hour_bands_cover_all_24_hours_exactly_once():
    all_hours: list[int] = []
    for hours in HOUR_BANDS.values():
        all_hours.extend(hours)

    assert len(all_hours) == 24, f"Expected 24 total hour slots, got {len(all_hours)}: {all_hours}"
    assert len(set(all_hours)) == 24, f"Duplicate hours found in HOUR_BANDS: {all_hours}"
    assert sorted(all_hours) == list(range(24)), f"Missing/invalid hours: {sorted(all_hours)}"


def test_night_and_early_morning_day_bands_exact():
    assert set(HOUR_BANDS["00–04 Night"]) == set(NIGHT_HOURS) == {0, 1, 2, 3}
    # Hours 4 and 5 must be explicitly present in a Day band, never omitted
    day_hours = {h for k, hrs in HOUR_BANDS.items() if k != "00–04 Night" for h in hrs}
    assert 4 in day_hours and 5 in day_hours
    assert day_hours == set(range(4, 24))
    assert "Day (04–24 IST)" in OPERATING_WINDOW_OPTIONS
    assert "Day (06–24 IST)" not in OPERATING_WINDOW_OPTIONS


def test_apply_filters_handles_city_date_week_window_band_and_arm():
    sample = pd.DataFrame([
        {
            "order_id": "O1", "city": "Bengaluru", "order_date": pd.Timestamp("2026-10-01"),
            "week_number": 9, "hour": 1, "is_night": True, "experiment_group": "free_delivery",
        },
        {
            "order_id": "O2", "city": "Bengaluru", "order_date": pd.Timestamp("2026-10-01"),
            "week_number": 9, "hour": 5, "is_night": False, "experiment_group": "control",
        },
        {
            "order_id": "O3", "city": "Mumbai", "order_date": pd.Timestamp("2026-10-15"),
            "week_number": 11, "hour": 19, "is_night": False, "experiment_group": "free_delivery",
        },
    ])
    base_flt = {
        "cities": ["Bengaluru", "Mumbai"],
        "date_range": (pd.Timestamp("2026-09-28").date(), pd.Timestamp("2026-11-22").date()),
        "week_range": (9, 16),
        "day_night": "All",
        "bands": list(HOUR_BANDS.keys()),
        "exp_group": "All",
    }
    assert len(apply_filters(sample, base_flt)) == 3

    # Day filter must include hour 5!
    day_flt = {**base_flt, "day_night": "Day (04–24 IST)", "cities": ["Bengaluru"]}
    res = apply_filters(sample, day_flt)
    assert res["order_id"].tolist() == ["O2"]

    # Hour-band filter for 04-06 catches hour 5 specifically
    band_flt = {**base_flt, "bands": ["04–06 Early Morning (Day)"]}
    assert apply_filters(sample, band_flt)["order_id"].tolist() == ["O2"]

    # Experiment arm + city + week filter
    arm_flt = {**base_flt, "cities": ["Mumbai"], "week_range": (11, 12), "exp_group": "free_delivery"}
    assert apply_filters(sample, arm_flt)["order_id"].tolist() == ["O3"]

    # Empty city selection returns empty frame cleanly
    assert apply_filters(sample, {**base_flt, "cities": []}).empty

