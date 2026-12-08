import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from ai_model import ExpenseCategorizer, analyze, forecast, recommend  # noqa: E402
from ai_model.predictor import add_months, monthly_series  # noqa: E402

TODAY = date(2026, 11, 10)


def _expenses(monthly_totals, category="Food", start=date(2026, 1, 1)):
    rows = []
    for i, total in enumerate(monthly_totals):
        m = add_months(start, i)
        rows.append({"id": len(rows) + 1, "description": f"spend {i}", "amount": total,
                     "expense_date": m.replace(day=5).isoformat(), "category": category})
    return rows


# ---------- categoriser ----------
def test_categorizer_known_merchants():
    c = ExpenseCategorizer()
    cases = {
        "Swiggy dinner order": "Food",
        "Uber ride to airport": "Travel",
        "Amazon shoes": "Shopping",
        "Electricity bill October": "Bills",
        "Apollo pharmacy medicines": "Healthcare",
        "Netflix subscription": "Entertainment",
    }
    for text, expected in cases.items():
        assert c.predict(text)["category"] == expected, text


def test_categorizer_learns_user_samples():
    base = ExpenseCategorizer().predict("ramesh stores")["category"]
    target = "Healthcare" if base != "Healthcare" else "Travel"
    c = ExpenseCategorizer(user_samples=[("ramesh stores", target)] * 3)
    assert c.predict("ramesh stores")["category"] == target


def test_categorizer_respects_allowed_and_empty():
    c = ExpenseCategorizer()
    assert c.predict("")["category"] == "Other"
    res = c.predict("swiggy", allowed=["Travel", "Other"])
    assert res["category"] in ("Travel", "Other")


# ---------- predictor ----------
def test_forecast_no_data():
    assert forecast([], TODAY)["ready"] is False


def test_forecast_run_rate_when_only_current_month():
    res = forecast([(date(2026, 11, 5), 1000)], TODAY)
    assert res["model"] == "run_rate"
    assert res["next_month"]["amount"] == 3000.0  # 1000 / 10 days * 30


def test_forecast_linear_data_uses_history():
    rows = [(r["expense_date"], r["amount"]) for r in _expenses([1000 + 100 * i for i in range(10)])]
    res = forecast(rows, TODAY)
    assert res["ready"] and res["history_months"] == 10
    assert res["model"] in ("moving_average", "linear_trend", "random_forest")
    assert 1000 < res["next_month"]["amount"] < 3000
    assert res["next_month"]["month"] == "2026-12-01"
    assert len(res["backtest"]) == 7  # months 3..9
    assert res["confidence"] in ("low", "medium", "high")


def test_forecast_trend_picks_trend_model():
    rows = [(r["expense_date"], r["amount"]) for r in _expenses([1000 + 200 * i for i in range(10)])]
    res = forecast(rows, TODAY)
    assert res["model"] == "linear_trend"
    assert abs(res["next_month"]["amount"] - 3200) < 400


def test_forecast_gap_months_are_zero_filled():
    rows = [(date(2026, 1, 3), 500), (date(2026, 4, 3), 500)]
    months, values = monthly_series(rows, TODAY)
    assert values == [500, 0, 0, 500]


def test_forecast_stale_data_extends_to_next_month():
    rows = [(r["expense_date"], r["amount"]) for r in _expenses([900, 1000, 1100, 1000])]  # Jan-Apr
    res = forecast(rows, TODAY)
    assert res["forecasts"][-1]["month"] == "2026-12-01"
    assert len(res["forecasts"]) == 8  # May..Dec


# ---------- analyzer ----------
def test_analyzer_breakdown_and_anomaly():
    rows = []
    for i in range(10):
        rows.append({"id": i, "description": "lunch", "amount": 200 + i,
                     "expense_date": date(2026, 10, 1 + i).isoformat(), "category": "Food"})
    rows.append({"id": 99, "description": "banquet", "amount": 5000,
                 "expense_date": "2026-10-20", "category": "Food"})
    rows.append({"id": 100, "description": "bus", "amount": 100,
                 "expense_date": "2026-10-21", "category": "Travel"})
    res = analyze(rows, months=3, today=TODAY)
    assert res["ready"]
    assert res["top_category"]["category"] == "Food"
    assert any(a["id"] == 99 for a in res["anomalies"])
    assert abs(sum(c["share"] for c in res["categories"]) - 100) < 0.5
    assert len(res["monthly"]) == 3


def test_analyzer_empty():
    assert analyze([], 6, TODAY)["ready"] is False


# ---------- recommender ----------
def test_recommender_savings_gap_and_trim():
    expenses, income = [], []
    for m in (8, 9, 10):
        d = date(2026, m, 5).isoformat()
        income.append({"amount": 50000, "income_date": d})
        for cat, amt in (("Shopping", 15000), ("Food", 12000), ("Bills", 15000), ("Travel", 3000)):
            expenses.append({"id": len(expenses), "description": f"{cat} item", "amount": amt,
                             "expense_date": d, "category": cat})
    res = recommend(expenses, income, savings_goal_percent=20, today=TODAY)
    s = res["summary"]
    assert s["average_monthly_income"] == 50000
    assert s["current_monthly_saving"] == 5000
    assert s["recommended_saving_target"] == 10000
    assert s["saving_gap"] == 5000
    types = {x["suggestion_type"] for x in res["suggestions"]}
    assert "saving_target" in types and "reduce_category" in types


def test_recommender_budget_overrun_and_empty():
    exp = _expenses([1000, 1000, 1000])
    out = recommend(exp, [{"amount": 5000, "income_date": "2026-09-01"}],
                    budgets=[{"category": "Food", "amount": 500, "spent": 900}], today=TODAY)
    assert any(s["suggestion_type"] == "budget_overrun" for s in out["suggestions"])
    assert recommend([], [], today=TODAY)["suggestions"][0]["suggestion_type"] == "getting_started"
