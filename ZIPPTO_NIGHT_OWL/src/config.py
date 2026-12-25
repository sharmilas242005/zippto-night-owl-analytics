"""Project paths, business definitions, and cost parameters.

Business definitions are fixed by the challenge brief and are not inferred.
Cost parameters are loaded from the source cost files at runtime; the
constants below are the documented interpretation of those files.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
DATA_OUTPUTS = ROOT / "data" / "outputs"
SQL_DIR = ROOT / "sql"
REPORTS_DIR = ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

# Night = hours 00, 01, 02, 03 IST. 04:00 is day.
NIGHT_HOURS = (0, 1, 2, 3)
LAUNCH_IST = pd.Timestamp("2026-09-28 00:00:00")
# Dataset window starts Monday 3 August 2026. Week 1 is that week.
WEEK_ORIGIN = pd.Timestamp("2026-08-03")
IST_OFFSET = pd.Timedelta(hours=5, minutes=30)

CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

CANONICAL_CITIES = ("Bengaluru", "Mumbai", "Gurugram", "Hyderabad")


def load_cost_sheet(path: Path | None = None) -> dict:
    path = path or (DATA_RAW / "cost_sheet.json")
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def load_rider_costs(path: Path | None = None) -> pd.DataFrame:
    path = path or (DATA_RAW / "cost_rider_by_hour.csv")
    costs = pd.read_csv(path)
    costs["hour"] = costs["hour"].astype(int)
    costs["rider_cost_per_order"] = costs["rider_cost_per_order"].astype(float)
    return costs
