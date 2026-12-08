"""Personalised saving recommendations based on the user's real data."""
from __future__ import annotations

from collections import defaultdict
from datetime import date

from .analyzer import detect_anomalies
from .predictor import _as_date, add_months, month_start

# category -> share of spending above which we suggest trimming
DISCRETIONARY_LIMITS = {"Shopping": 0.15, "Entertainment": 0.10, "Food": 0.30, "Travel": 0.15}
TRIM_FRACTION = 0.15
CURRENCY_SYMBOLS = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}


def _window_months(expenses, today: date) -> list[date]:
    """Last 3 complete months; falls back to the current month if there are none."""
    current = month_start(today)
    complete = [add_months(current, -i) for i in (3, 2, 1)]
    seen = {month_start(_as_date(r["expense_date"])) for r in expenses}
    months = [m for m in complete if m >= min(seen)] if seen else []
    return months or [current]


def recommend(expenses, income, budgets=None, savings_goal_percent=20,
              forecast_amount=None, currency="INR", today=None) -> dict:
    """expenses: dicts(id, description, amount, expense_date, category)
    income:   dicts(amount, income_date)
    budgets:  dicts(category (None = overall), amount, spent) for the current month
    """
    today = _as_date(today) if today else date.today()
    sym = CURRENCY_SYMBOLS.get(currency, currency + " ")
    money = lambda v: f"{sym}{v:,.0f}"
    budgets = budgets or []
    suggestions = []

    if not expenses:
        return {"summary": None, "suggestions": [{
            "title": "Start tracking your expenses", "category": None, "potential_saving": 0,
            "message": "Add a few expenses and income entries and the assistant will build personalised saving advice.",
            "suggestion_type": "getting_started", "priority": "low"}]}

    months = _window_months(expenses, today)
    month_set = set(months)
    n_months = len(months)
    in_window = [r for r in expenses if month_start(_as_date(r["expense_date"])) in month_set]
    inc_window = [r for r in income if month_start(_as_date(r["income_date"])) in month_set]

    avg_expense = sum(float(r["amount"]) for r in in_window) / n_months
    avg_income = sum(float(r["amount"]) for r in inc_window) / n_months
    current_saving = avg_income - avg_expense
    target_saving = avg_income * savings_goal_percent / 100
    gap = max(0.0, target_saving - current_saving)
    rate = (current_saving / avg_income * 100) if avg_income > 0 else None

    cat_monthly = defaultdict(float)
    for r in in_window:
        cat_monthly[r["category"]] += float(r["amount"]) / n_months
    total_monthly = sum(cat_monthly.values()) or 1.0

    # 1. savings target
    if avg_income <= 0:
        suggestions.append({
            "title": "Add your income", "category": None, "potential_saving": 0,
            "message": "No income recorded for the analysed period. Add income entries so a monthly saving target can be calculated.",
            "suggestion_type": "getting_started", "priority": "medium"})
    elif gap > 0:
        suggestions.append({
            "title": f"Close a {money(gap)} monthly savings gap", "category": None,
            "potential_saving": round(gap, 2),
            "message": (f"You save about {money(max(current_saving, 0))} a month ({max(rate, 0):.0f}% of income). "
                        f"Your goal of {savings_goal_percent}% needs {money(target_saving)}, so cut roughly {money(gap)} from spending."),
            "suggestion_type": "saving_target", "priority": "high"})
    else:
        suggestions.append({
            "title": "You are on track with your savings goal", "category": None, "potential_saving": 0,
            "message": f"You save about {money(current_saving)} a month ({rate:.0f}% of income), above your {savings_goal_percent}% goal. Consider moving the surplus into a savings or investment account.",
            "suggestion_type": "on_track", "priority": "low"})

    # 2. discretionary categories taking a large share
    for category, limit in DISCRETIONARY_LIMITS.items():
        share = cat_monthly.get(category, 0) / total_monthly
        if share > limit:
            saving = cat_monthly[category] * TRIM_FRACTION
            suggestions.append({
                "title": f"Trim {category} spending", "category": category,
                "potential_saving": round(saving, 2),
                "message": (f"{category} is {share * 100:.0f}% of your spending (about {money(cat_monthly[category])} a month). "
                            f"Reducing it by {int(TRIM_FRACTION * 100)}% would free up {money(saving)} each month."),
                "suggestion_type": "reduce_category",
                "priority": "high" if share > limit * 1.5 else "medium"})

    # 3. budgets already exceeded this month
    for b in budgets:
        if b["amount"] and b["spent"] > b["amount"]:
            over = b["spent"] - b["amount"]
            label = b["category"] or "overall"
            suggestions.append({
                "title": f"Over your {label} budget", "category": b["category"],
                "potential_saving": round(over, 2),
                "message": f"You have spent {money(b['spent'])} against a {label} budget of {money(b['amount'])} this month - {money(over)} over. Pause non-essential spending here for the rest of the month.",
                "suggestion_type": "budget_overrun", "priority": "high"})

    # 4. sharp month-over-month rise in a category
    last, prev = add_months(month_start(today), -1), add_months(month_start(today), -2)
    cat_by_month = defaultdict(lambda: defaultdict(float))
    for r in expenses:
        cat_by_month[r["category"]][month_start(_as_date(r["expense_date"]))] += float(r["amount"])
    floor = max(avg_expense * 0.03, 1.0)
    for category, per_month in cat_by_month.items():
        a, b = per_month.get(prev, 0.0), per_month.get(last, 0.0)
        if a > 0 and b - a > floor and (b - a) / a > 0.25:
            suggestions.append({
                "title": f"{category} spending jumped {((b - a) / a) * 100:.0f}%", "category": category,
                "potential_saving": round(b - a, 2),
                "message": f"{category} rose from {money(a)} to {money(b)} last month. Review those transactions to see what changed.",
                "suggestion_type": "spending_spike", "priority": "medium"})

    # 5. recurring small subscriptions (same description in 3+ distinct months)
    recurring = defaultdict(lambda: {"months": set(), "amounts": [], "category": None})
    for r in expenses:
        if r["category"] in ("Entertainment", "Bills"):
            key = " ".join(str(r["description"]).lower().split())
            rec = recurring[key]
            rec["months"].add(month_start(_as_date(r["expense_date"])))
            rec["amounts"].append(float(r["amount"]))
            rec["category"] = r["category"]
    for key, rec in recurring.items():
        avg_amount = sum(rec["amounts"]) / len(rec["amounts"])
        if rec["category"] == "Entertainment" and len(rec["months"]) >= 3 and avg_amount <= avg_expense * 0.1:
            suggestions.append({
                "title": f"Review recurring charge: {key.title()}", "category": rec["category"],
                "potential_saving": round(avg_amount * 12, 2),
                "message": f"'{key.title()}' appears in {len(rec['months'])} different months (about {money(avg_amount)} each). If you rarely use it, cancelling saves roughly {money(avg_amount * 12)} a year.",
                "suggestion_type": "recurring_charge", "priority": "low"})

    # 6. unusual non-essential expenses
    for a in detect_anomalies(in_window, limit=5):
        if a["category"] in ("Shopping", "Entertainment", "Food", "Travel"):
            suggestions.append({
                "title": f"Unusual {a['category']} expense", "category": a["category"],
                "potential_saving": round(max(a["amount"] - a["typical"], 0), 2),
                "message": f"'{a['description']}' ({money(a['amount'])} on {a['date']}) is well above your typical {a['category']} expense of {money(a['typical'])}. Check whether it was necessary.",
                "suggestion_type": "unusual_expense", "priority": "medium"})
            break  # one is enough; avoids flooding the list

    # 7. forecast vs income
    if forecast_amount and avg_income > 0 and forecast_amount > avg_income * 0.9:
        suggestions.append({
            "title": "Next month's forecast is high", "category": None,
            "potential_saving": round(max(forecast_amount - avg_income * (1 - savings_goal_percent / 100), 0), 2),
            "message": f"Predicted spending is {money(forecast_amount)}, close to or above your average income of {money(avg_income)}. Set tighter category budgets now.",
            "suggestion_type": "forecast_warning", "priority": "high"})

    order = {"high": 0, "medium": 1, "low": 2}
    suggestions.sort(key=lambda s: (order[s["priority"]], -s["potential_saving"]))
    summary = {
        "months_analysed": n_months,
        "average_monthly_income": round(avg_income, 2),
        "average_monthly_expense": round(avg_expense, 2),
        "current_monthly_saving": round(current_saving, 2),
        "savings_rate_percent": round(rate, 1) if rate is not None else None,
        "recommended_saving_target": round(target_saving, 2),
        "saving_gap": round(gap, 2),
        "savings_goal_percent": savings_goal_percent,
    }
    return {"summary": summary, "suggestions": suggestions}
