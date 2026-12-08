"""Data-access helpers shared by routes. Every query is scoped by user_id."""
from datetime import date

import db
from ai_model import ExpenseCategorizer
from ai_model.predictor import add_months, month_start
from utils import next_month_start


# ---------- categories ----------
def user_categories(user_id):
    return db.all_(
        "SELECT id, name, is_default, user_id FROM categories "
        "WHERE user_id IS NULL OR user_id = %s ORDER BY is_default DESC, name",
        (user_id,),
    )


def category_for_user(user_id, category_id):
    """Return the category if it is a default one or owned by the user."""
    try:
        category_id = int(category_id)
    except (TypeError, ValueError):
        return None
    return db.one(
        "SELECT id, name, user_id FROM categories WHERE id = %s AND (user_id IS NULL OR user_id = %s)",
        (category_id, user_id),
    )


# ---------- AI categorisation ----------
def ai_categorize(user_id, description):
    """Classify a description using the global corpus + this user's confirmed labels."""
    categories = user_categories(user_id)
    by_name = {c["name"].lower(): c for c in categories}
    samples = db.all_(
        "SELECT e.description AS description, c.name AS name FROM expenses e "
        "JOIN categories c ON c.id = e.category_id "
        "WHERE e.user_id = %s AND e.category_source <> 'ai' ORDER BY e.id DESC LIMIT 500",
        (user_id,),
    )
    model = ExpenseCategorizer([(s["description"], s["name"]) for s in samples])
    result = model.predict(description, allowed=[c["name"] for c in categories])
    chosen = by_name.get(result["category"].lower()) or by_name.get("other") or categories[0]
    return {
        "category_id": chosen["id"],
        "category": chosen["name"],
        "confidence": result["confidence"],
        "alternatives": [a for a in result["alternatives"] if a["category"].lower() in by_name],
    }


# ---------- expense / income rows ----------
def expense_rows(user_id, start=None, end=None):
    """All expenses for analysis (end exclusive)."""
    sql = (
        "SELECT e.id, e.description, e.amount, e.expense_date, c.name AS category "
        "FROM expenses e JOIN categories c ON c.id = e.category_id WHERE e.user_id = %s"
    )
    params = [user_id]
    if start:
        sql += " AND e.expense_date >= %s"
        params.append(start.isoformat())
    if end:
        sql += " AND e.expense_date < %s"
        params.append(end.isoformat())
    return db.all_(sql + " ORDER BY e.expense_date", params)


def income_rows(user_id, start=None, end=None):
    sql = "SELECT id, source, amount, income_date FROM income WHERE user_id = %s"
    params = [user_id]
    if start:
        sql += " AND income_date >= %s"
        params.append(start.isoformat())
    if end:
        sql += " AND income_date < %s"
        params.append(end.isoformat())
    return db.all_(sql + " ORDER BY income_date", params)


def month_budget_status(user_id, month: date):
    """Budgets for one month with the amount already spent."""
    nxt = next_month_start(month)
    budgets = db.all_(
        "SELECT b.id, b.category_id, c.name AS category, b.amount FROM budgets b "
        "LEFT JOIN categories c ON c.id = b.category_id WHERE b.user_id = %s AND b.month = %s",
        (user_id, month.isoformat()),
    )
    spent_rows = db.all_(
        "SELECT category_id, COALESCE(SUM(amount), 0) AS spent FROM expenses "
        "WHERE user_id = %s AND expense_date >= %s AND expense_date < %s GROUP BY category_id",
        (user_id, month.isoformat(), nxt.isoformat()),
    )
    spent_by_cat = {r["category_id"]: float(r["spent"]) for r in spent_rows}
    total_spent = sum(spent_by_cat.values())
    out = []
    for b in budgets:
        spent = total_spent if b["category_id"] is None else spent_by_cat.get(b["category_id"], 0.0)
        out.append({
            "id": b["id"], "category_id": b["category_id"], "category": b["category"],
            "amount": float(b["amount"]), "spent": round(spent, 2),
            "percent": round(spent / float(b["amount"]) * 100, 1),
        })
    return out, round(total_spent, 2)


def months_back(today: date, n: int):
    return [add_months(month_start(today), -i) for i in range(n - 1, -1, -1)]
