"""Load raw challenge files without modifying them."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config import DATA_PROCESSED, DATA_RAW, load_cost_sheet, load_rider_costs


def _read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path)


def load_raw_orders(raw_dir: Path | None = None) -> pd.DataFrame:
    return _read_csv((raw_dir or DATA_RAW) / "orders.csv")


def load_raw_customers(raw_dir: Path | None = None) -> pd.DataFrame:
    return _read_csv((raw_dir or DATA_RAW) / "customers.csv")


def load_raw_stores(raw_dir: Path | None = None) -> pd.DataFrame:
    stores = _read_csv((raw_dir or DATA_RAW) / "stores.csv")
    stores["night_enabled"] = stores["night_enabled"].astype(str).str.strip().str.lower().isin(
        ["true", "1", "yes"]
    )
    return stores


def load_raw_riders(raw_dir: Path | None = None) -> pd.DataFrame:
    return _read_csv((raw_dir or DATA_RAW) / "riders.csv")


def load_raw_assignments(raw_dir: Path | None = None) -> pd.DataFrame:
    return _read_csv((raw_dir or DATA_RAW) / "experiment_assignment.csv")


def load_processed(name: str) -> pd.DataFrame:
    path = DATA_PROCESSED / name
    if path.suffix == ".parquet":
        return pd.read_parquet(path)
    return pd.read_csv(path)


def load_outputs_csv(name: str) -> pd.DataFrame:
    from src.config import DATA_OUTPUTS

    return pd.read_csv(DATA_OUTPUTS / name)
