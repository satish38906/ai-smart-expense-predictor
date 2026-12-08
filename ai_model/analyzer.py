"""Spending pattern analysis: category breakdown, monthly habits, anomalies."""
from __future__ import annotations

from collections import defaultdict
from datetime import date

import numpy as np

from .predictor import _as_date, add_months, month_start

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MIN_GROUP_FOR_ANOMALY = 5
MODIFIED_Z_THRESHOLD = 3.5


def window_rows(rows, months: int, today: date):
    """Keep rows from the last `months` calendar months (including current)."""
    start = add_months(month_start(today), -(months - 1))
    return [r for r in rows if _as_date(r["expense_date"]) >= start]


def detect_anomalies(rows, limit: int = 10):
    """Flag unusually large expenses.

    Per category (>= 5 rows) a robust modified z-score on median/MAD is used.
    Categories with too little data fall back to a global IQR fence.
    """
    by_cat = defaultdict(list)
    for r in rows:
        by_cat[r["category"]].append(r)
    all_amounts = np.array([float(r["amount"]) for r in rows]) if rows else np.array([])

    global_fence = None
    if len(all_amounts) >= 8:
        q1, q3 = np.percentile(all_amounts, [25, 75])
        global_fence = q3 + 1.5 * (q3 - q1)

    found = []
    for category, items in by_cat.items():
        amounts = np.array([float(i["amount"]) for i in items])
        if len(items) >= MIN_GROUP_FOR_ANOMALY:
            median = float(np.median(amounts))
            mad = float(np.median(np.abs(amounts - median)))
            for item, amount in zip(items, amounts):
                if mad > 0:
                    score = 0.6745 * (amount - median) / mad
                    flagged = score > MODIFIED_Z_THRESHOLD
                else:
                    flagged = amount > median * 3 and amount > median
                if flagged:
                    found.append((item, median, f"Much higher than your usual {category} expense"))
        elif global_fence is not None:
            for item, amount in zip(items, amounts):
                if amount > global_fence:
                    found.append((item, float(np.median(all_amounts)), "Far above your typical expense"))

    found.sort(key=lambda t: float(t[0]["amount"]), reverse=True)
    return [
        {
            "id": item.get("id"),
            "description": item["description"],
            "amount": round(float(item["amount"]), 2),
            "date": str(item["expense_date"])[:10],
            "category": item["category"],
            "typical": round(typical, 2),
            "reason": reason,
        }
        for item, typical, reason in found[:limit]
    ]


def analyze(rows, months: int = 6, today=None) -> dict:
    """rows: dicts with id, description, amount, expense_date, category."""
    today = _as_date(today) if today else date.today()
    rows = window_rows(rows, months, today)
    if not rows:
        return {"ready": False, "message": "No expenses in this period yet."}

    total = sum(float(r["amount"]) for r in rows)

    # category breakdown
    cat_total, cat_count = defaultdict(float), defaultdict(int)
    for r in rows:
        cat_total[r["category"]] += float(r["amount"])
        cat_count[r["category"]] += 1
    categories = sorted(
        (
            {
                "category": c,
                "total": round(t, 2),
                "share": round(t / total * 100, 1),
                "count": cat_count[c],
            }
            for c, t in cat_total.items()
        ),
        key=lambda x: x["total"],
        reverse=True,
    )

    # monthly totals (zero-filled over the window)
    first = add_months(month_start(today), -(months - 1))
    monthly_map = defaultdict(float)
    for r in rows:
        monthly_map[month_start(_as_date(r["expense_date"]))] += float(r["amount"])
    monthly = [
        {"month": add_months(first, i).isoformat(), "total": round(monthly_map.get(add_months(first, i), 0.0), 2)}
        for i in range(months)
    ]

    # month-over-month change using the last two complete months with data
    complete = [m for m in monthly if m["month"] < month_start(today).isoformat()]
    mom = None
    if len(complete) >= 2 and complete[-2]["total"] > 0:
        mom = round((complete[-1]["total"] - complete[-2]["total"]) / complete[-2]["total"] * 100, 1)

    # habits
    weekday_total = defaultdict(float)
    weekend_total = 0.0
    daily = defaultdict(float)
    for r in rows:
        d = _as_date(r["expense_date"])
        amount = float(r["amount"])
        weekday_total[d.weekday()] += amount
        daily[d] += amount
        if d.weekday() >= 5:
            weekend_total += amount
    busiest = max(weekday_total, key=weekday_total.get)
    span_days = max((today - min(daily)).days + 1, 1)
    biggest = max(rows, key=lambda r: float(r["amount"]))

    return {
        "ready": True,
        "months": months,
        "total": round(total, 2),
        "categories": categories,
        "top_category": categories[0],
        "monthly": monthly,
        "average_monthly": round(float(np.mean([m["total"] for m in monthly if m["total"] > 0])), 2),
        "mom_change_percent": mom,
        "habits": {
            "average_daily": round(total / span_days, 2),
            "average_transaction": round(total / len(rows), 2),
            "weekend_share": round(weekend_total / total * 100, 1),
            "busiest_weekday": WEEKDAYS[busiest],
            "biggest_expense": {
                "description": biggest["description"],
                "amount": round(float(biggest["amount"]), 2),
                "date": str(biggest["expense_date"])[:10],
            },
        },
        "anomalies": detect_anomalies(rows),
    }
