"""Monthly expense forecasting.

Three candidate models are compared with a walk-forward backtest on the user's
own history, and the one with the lowest mean absolute error is used:

* moving_average  - mean of the last 3 months (needs >= 1 month)
* linear_trend    - Linear Regression on the month index
* random_forest   - Random Forest on [lag1, lag2, month index] (needs >= 6 months)

With less than one complete month the forecast is a run-rate projection of the
current month so far.
"""
from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, datetime

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression

MODEL_ORDER = ["moving_average", "linear_trend", "random_forest"]
MIN_BACKTEST_START = 3  # months of history before the first backtest prediction
MAX_STEPS = 12


def _as_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()


def month_start(d: date) -> date:
    return date(d.year, d.month, 1)


def add_months(d: date, n: int) -> date:
    idx = d.year * 12 + (d.month - 1) + n
    return date(idx // 12, idx % 12 + 1, 1)


def months_between(a: date, b: date) -> int:
    return (b.year - a.year) * 12 + (b.month - a.month)


def monthly_series(dated_amounts, today: date):
    """Return (months, totals) for complete months, gaps filled with 0.

    The series runs from the first month with data to the last *complete*
    month with data (the current month is excluded because it is partial).
    """
    pairs = [(_as_date(w), float(a)) for w, a in dated_amounts]
    if not pairs:
        return [], []
    df = pd.DataFrame(pairs, columns=["day", "amount"])
    df["month"] = pd.to_datetime(df["day"]).dt.to_period("M")
    totals = df.groupby("month")["amount"].sum()
    totals = totals[totals.index < pd.Period(today, freq="M")]  # drop the partial current month
    if totals.empty:
        return [], []
    full_range = pd.period_range(totals.index.min(), totals.index.max(), freq="M")
    totals = totals.reindex(full_range, fill_value=0.0)  # months with no spending count as 0
    months = [date(p.year, p.month, 1) for p in totals.index]
    return months, [round(float(v), 2) for v in totals.values]


def _predict_next(name: str, values: list[float]) -> float:
    n = len(values)
    arr = np.array(values, dtype=float)
    if name == "linear_trend" and n >= 2:
        model = LinearRegression().fit(np.arange(n).reshape(-1, 1), arr)
        pred = float(model.predict([[n]])[0])
    elif name == "random_forest" and n >= 5:
        rows = [[arr[i - 1], arr[i - 2], i] for i in range(2, n)]
        target = [arr[i] for i in range(2, n)]
        model = RandomForestRegressor(n_estimators=200, random_state=42)
        model.fit(rows, target)
        pred = float(model.predict([[arr[n - 1], arr[n - 2], n]])[0])
    else:  # moving average (also the fallback)
        pred = float(arr[-3:].mean())
    return max(0.0, min(pred, 2.0 * float(arr.max()))) if n else 0.0


def _backtest(name: str, values: list[float]):
    """Walk-forward predictions: predict month i using only months < i."""
    return [
        (i, values[i], _predict_next(name, values[:i]))
        for i in range(MIN_BACKTEST_START, len(values))
    ]


def _mae(rows) -> float | None:
    if not rows:
        return None
    return float(np.mean([abs(actual - pred) for _, actual, pred in rows]))


def _confidence(rows, mae) -> str:
    if mae is None or not rows:
        return "low"
    mean_actual = float(np.mean([a for _, a, _ in rows])) or 1.0
    ratio = mae / mean_actual
    return "high" if ratio < 0.15 else "medium" if ratio < 0.30 else "low"


def forecast(dated_amounts, today=None) -> dict:
    """Forecast spending from `dated_amounts`, an iterable of (date, amount)."""
    today = _as_date(today) if today else date.today()
    dated_amounts = list(dated_amounts)
    months, values = monthly_series(dated_amounts, today)
    next_month = add_months(month_start(today), 1)

    # --- not enough complete history: run-rate projection of this month ---
    if not values:
        spent = sum(float(a) for d, a in dated_amounts if month_start(_as_date(d)) == month_start(today))
        if spent <= 0:
            return {"ready": False, "message": "Add some expenses to start forecasting."}
        days_in_month = calendar.monthrange(today.year, today.month)[1]
        projection = round(spent / max(today.day, 1) * days_in_month, 2)
        return {
            "ready": True,
            "model": "run_rate",
            "confidence": "low",
            "mae": None,
            "history_months": 0,
            "history": [],
            "backtest": [],
            "forecasts": [
                {"month": month_start(today).isoformat(), "amount": projection},
                {"month": next_month.isoformat(), "amount": projection},
            ],
            "next_month": {"month": next_month.isoformat(), "amount": projection},
            "message": "Less than one complete month of data; projection is based on this month's pace.",
        }

    # --- model selection by walk-forward backtest ---
    n = len(values)
    candidates = ["moving_average"]
    if n >= 4:
        candidates.append("linear_trend")
    if n >= 6:
        candidates.append("random_forest")

    best_name, best_rows, best_mae = candidates[0], _backtest(candidates[0], values), None
    best_mae = _mae(best_rows)
    for name in candidates[1:]:
        rows = _backtest(name, values)
        mae = _mae(rows)
        if mae is not None and (best_mae is None or mae < best_mae - 1e-9):
            best_name, best_rows, best_mae = name, rows, mae

    # --- recursive multi-step forecast up to next calendar month ---
    steps = min(max(months_between(months[-1], next_month), 1), MAX_STEPS)
    extended = list(values)
    forecasts = []
    for step in range(1, steps + 1):
        pred = round(_predict_next(best_name, extended), 2)
        extended.append(pred)
        forecasts.append({"month": add_months(months[-1], step).isoformat(), "amount": pred})

    return {
        "ready": True,
        "model": best_name,
        "confidence": _confidence(best_rows, best_mae),
        "mae": round(best_mae, 2) if best_mae is not None else None,
        "history_months": n,
        "history": [{"month": m.isoformat(), "amount": v} for m, v in zip(months, values)],
        "backtest": [
            {"month": months[i].isoformat(), "actual": round(a, 2), "predicted": round(p, 2)}
            for i, a, p in best_rows
        ],
        "forecasts": forecasts,
        "next_month": forecasts[-1],
        "message": None,
    }
