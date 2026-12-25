"""Four-week night-order forecast from the post-launch history.

The series is short: night delivery has run for about eight weeks. Models are
compared on a chronological holdout of the last 14 days. They are then refit
on the full history to produce the next 28 days. Random row splits are not used.

Prediction intervals are residual bands from the holdout. They describe how
far that model missed the last two weeks. They are not a guarantee of the next month.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from src.config import DATA_OUTPUTS

HOLDOUT_DAYS = 14
HORIZON = 28
SEASON = 7


def night_daily(margins: pd.DataFrame) -> pd.DataFrame:
    night = margins.loc[margins["since_launch"] & margins["is_night"]]
    counts = (
        night.groupby(["order_date", "city"], as_index=False)
        .size()
        .rename(columns={"size": "orders"})
    )
    dates = pd.date_range(night["order_date"].min(), night["order_date"].max(), freq="D")
    cities = sorted(night["city"].unique())
    grid = pd.MultiIndex.from_product([dates, cities], names=["order_date", "city"]).to_frame(index=False)
    daily = grid.merge(counts, on=["order_date", "city"], how="left")
    daily["orders"] = daily["orders"].fillna(0).astype(int)
    return daily


def _metrics(actual: np.ndarray, predicted: np.ndarray) -> dict:
    error = predicted - actual
    mae = float(np.mean(np.abs(error)))
    rmse = float(np.sqrt(np.mean(error**2)))
    denom = float(np.sum(np.abs(actual)))
    wape = float(np.sum(np.abs(error)) / denom) if denom else None
    return {"mae": mae, "rmse": rmse, "wape": wape}


def _seasonal_naive(history: np.ndarray, horizon: int) -> np.ndarray:
    if len(history) < SEASON:
        raise ValueError("Seasonal naive needs at least one week of history")
    cycle = history[-SEASON:]
    return np.resize(cycle, horizon)


def _holt_winters(history: np.ndarray, horizon: int) -> np.ndarray:
    model = ExponentialSmoothing(
        history,
        trend="add",
        seasonal="add",
        seasonal_periods=SEASON,
        initialization_method="estimated",
    )
    fitted = model.fit(optimized=True, use_brute=False)
    return np.asarray(fitted.forecast(horizon), dtype=float)


def _design(dates: pd.DatetimeIndex, y: np.ndarray, index: int) -> np.ndarray:
    date = dates[index]
    lag1 = y[index - 1] if index >= 1 else y[0]
    lag7 = y[index - SEASON] if index >= SEASON else y[max(0, index - 1)]
    return np.array(
        [
            index,
            date.dayofweek,
            np.sin(2 * np.pi * date.dayofweek / 7),
            np.cos(2 * np.pi * date.dayofweek / 7),
            lag1,
            lag7,
        ],
        dtype=float,
    )


def _ridge_forecast(history: np.ndarray, dates: pd.DatetimeIndex, horizon: int) -> np.ndarray:
    rows = []
    targets = []
    for index in range(SEASON, len(history)):
        rows.append(_design(dates, history, index))
        targets.append(history[index])
    model = Ridge(alpha=1.0)
    model.fit(np.vstack(rows), np.asarray(targets))
    extended_y = list(history.astype(float))
    extended_dates = list(dates)
    predictions = []
    for step in range(horizon):
        next_date = extended_dates[-1] + pd.Timedelta(days=1)
        extended_dates.append(next_date)
        series = np.asarray(extended_y, dtype=float)
        date_index = pd.DatetimeIndex(extended_dates)
        features = _design(date_index, series, len(series))
        pred = max(float(model.predict(features.reshape(1, -1))[0]), 0.0)
        extended_y.append(pred)
        predictions.append(pred)
    return np.asarray(predictions)


def _evaluate_series(dates: pd.DatetimeIndex, values: np.ndarray) -> tuple[pd.DataFrame, dict]:
    if len(values) <= HOLDOUT_DAYS + SEASON * 2:
        raise ValueError("Night history is too short for the holdout")
    split = len(values) - HOLDOUT_DAYS
    train = values[:split]
    actual = values[split:]
    train_dates = dates[:split]
    forecasts = {
        "seasonal_naive": _seasonal_naive(train, HOLDOUT_DAYS),
        "holt_winters": _holt_winters(train, HOLDOUT_DAYS),
        "ridge_regression": _ridge_forecast(train, train_dates, HOLDOUT_DAYS),
    }
    rows = []
    for name, predicted in forecasts.items():
        scores = _metrics(actual.astype(float), predicted.astype(float))
        scores["model"] = name
        scores["holdout_days"] = HOLDOUT_DAYS
        rows.append(scores)
    return pd.DataFrame(rows), forecasts


def _future(dates: pd.DatetimeIndex, values: np.ndarray, model: str) -> tuple[np.ndarray, np.ndarray]:
    if model == "seasonal_naive":
        point = _seasonal_naive(values, HORIZON)
    elif model == "holt_winters":
        point = _holt_winters(values, HORIZON)
    else:
        point = _ridge_forecast(values, dates, HORIZON)
    return point


def run_forecast(margins: pd.DataFrame) -> dict:
    daily = night_daily(margins)
    total = daily.groupby("order_date", as_index=False)["orders"].sum()
    evaluation_rows = []
    forecast_rows = []
    hour_rows = []

    series_map = {"All cities": total}
    for city, city_frame in daily.groupby("city"):
        series_map[city] = city_frame[["order_date", "orders"]].reset_index(drop=True)

    best_by_scope = {}
    for scope, frame in series_map.items():
        dates = pd.DatetimeIndex(frame["order_date"])
        values = frame["orders"].to_numpy(dtype=float)
        scores, _ = _evaluate_series(dates, values)
        scores.insert(0, "scope", scope)
        evaluation_rows.append(scores)
        best = scores.sort_values(["wape", "rmse"]).iloc[0]["model"]
        best_by_scope[scope] = best
        # Holdout residuals from the selected model, using the same multi-step origin.
        split = len(values) - HOLDOUT_DAYS
        train = values[:split]
        if best == "seasonal_naive":
            backcast = _seasonal_naive(train, HOLDOUT_DAYS)
        elif best == "holt_winters":
            backcast = _holt_winters(train, HOLDOUT_DAYS)
        else:
            backcast = _ridge_forecast(train, dates[:split], HOLDOUT_DAYS)
        residual_std = float(np.std(values[split:] - backcast, ddof=1))
        for model in ["seasonal_naive", "holt_winters", "ridge_regression"]:
            point = np.maximum(_future(dates, values, model), 0)
            future_dates = pd.date_range(dates[-1] + pd.Timedelta(days=1), periods=HORIZON, freq="D")
            width = 1.96 * residual_std if model == best else np.nan
            for step, (day, value) in enumerate(zip(future_dates, point), start=1):
                forecast_rows.append(
                    {
                        "scope": scope,
                        "model": model,
                        "is_selected_model": model == best,
                        "date": day.date().isoformat(),
                        "horizon_day": step,
                        "forecast_week": (step - 1) // 7 + 1,
                        "predicted_orders": float(value),
                        "lower_95": float(max(value - width, 0)) if pd.notna(width) else None,
                        "upper_95": float(value + width) if pd.notna(width) else None,
                    }
                )

    # Hour mix is the historical share of night orders. It scales the selected total forecast.
    night = margins.loc[margins["since_launch"] & margins["is_night"]]
    mix = night.groupby("hour").size()
    mix = (mix / mix.sum()).to_dict()
    selected_total = [
        row for row in forecast_rows if row["scope"] == "All cities" and row["is_selected_model"]
    ]
    for row in selected_total:
        for hour, share in mix.items():
            hour_rows.append(
                {
                    "date": row["date"],
                    "hour": int(hour),
                    "predicted_orders": row["predicted_orders"] * float(share),
                    "historical_hour_share": float(share),
                    "method": "daily forecast times the observed night-hour mix",
                }
            )

    evaluation = pd.concat(evaluation_rows, ignore_index=True)
    forecast = pd.DataFrame(forecast_rows)
    hourly = pd.DataFrame(hour_rows)
    total_eval = evaluation.loc[evaluation["scope"].eq("All cities")].sort_values("wape")
    selected = best_by_scope["All cities"]
    selected_forecast = forecast.loc[
        forecast["scope"].eq("All cities") & forecast["model"].eq(selected)
    ]
    summary = {
        "history_start": str(total["order_date"].min().date()),
        "history_end": str(total["order_date"].max().date()),
        "history_days": int(len(total)),
        "holdout_days": HOLDOUT_DAYS,
        "horizon_days": HORIZON,
        "selected_model_total": selected,
        "evaluation_total": total_eval.to_dict(orient="records"),
        "forecast_orders_next_28_days": float(selected_forecast["predicted_orders"].sum()),
        "forecast_orders_by_week": selected_forecast.groupby("forecast_week")["predicted_orders"].sum().round(1).to_dict(),
        "limitations": (
            "Only about eight post-launch weeks are available. The holdout is two of those weeks, "
            "so the model ranking is unstable. Intervals use the holdout residual scale and do not "
            "include a change in promotion, fee policy or store hours. The hourly view reapplies "
            "the historical mix within 00:00-04:00; it is not a separately validated hourly model."
        ),
    }
    # JSON keys from groupby may be numpy ints.
    summary["forecast_orders_by_week"] = {str(k): float(v) for k, v in summary["forecast_orders_by_week"].items()}
    DATA_OUTPUTS.mkdir(parents=True, exist_ok=True)
    forecast.to_csv(DATA_OUTPUTS / "forecast.csv", index=False)
    evaluation.to_csv(DATA_OUTPUTS / "forecast_evaluation.csv", index=False)
    hourly.to_csv(DATA_OUTPUTS / "forecast_hourly.csv", index=False)
    with (DATA_OUTPUTS / "forecast_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    return summary
