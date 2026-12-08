"""AI-powered endpoints: predictions, analytics, suggestions, dashboard and reports."""
import csv
import io
from collections import defaultdict
from datetime import date

from flask import Blueprint, Response, g, jsonify, request

import db
import services
from ai_model import analyze, forecast, recommend
from ai_model.predictor import add_months, month_start
from auth import require_auth
from utils import ValidationError, next_month_start, parse_date, to_int

bp = Blueprint("insights", __name__)


# ===================== predictions =====================
def _run_forecast(user_id, save):
    rows = services.expense_rows(user_id)
    result = forecast([(r["expense_date"], r["amount"]) for r in rows], date.today())
    if result.get("ready") and save:
        for f in result["forecasts"]:
            values = (f["amount"], result["model"], result["mae"], result["confidence"], user_id, f["month"])
            updated = db.execute(
                "UPDATE predictions SET predicted_amount = %s, model_name = %s, mae = %s, confidence = %s, "
                "created_at = CURRENT_TIMESTAMP WHERE user_id = %s AND target_month = %s", values)
            if not updated:
                db.execute(
                    "INSERT INTO predictions (predicted_amount, model_name, mae, confidence, user_id, target_month) "
                    "VALUES (%s, %s, %s, %s, %s, %s)", values)
    return result


def _saved_comparison(user_id):
    """Stored predictions next to what was actually spent in that month."""
    saved = db.all_(
        "SELECT target_month, predicted_amount, model_name, confidence FROM predictions "
        "WHERE user_id = %s ORDER BY target_month DESC LIMIT 12", (user_id,))
    today_month = month_start(date.today())
    out = []
    for p in reversed(saved):
        start = date.fromisoformat(p["target_month"][:10])
        actual = db.one(
            "SELECT COALESCE(SUM(amount), 0) AS s FROM expenses WHERE user_id = %s AND expense_date >= %s AND expense_date < %s",
            (user_id, start.isoformat(), next_month_start(start).isoformat()))["s"]
        out.append({"month": start.isoformat(), "predicted": float(p["predicted_amount"]),
                    "actual": float(actual), "model": p["model_name"], "in_progress": start >= today_month})
    return out


@bp.post("/predictions/generate")
@require_auth
def generate_prediction():
    result = _run_forecast(g.user_id, save=True)
    result["saved_comparison"] = _saved_comparison(g.user_id)
    return jsonify(result)


@bp.get("/predictions")
@require_auth
def get_prediction():
    result = _run_forecast(g.user_id, save=False)
    result["saved_comparison"] = _saved_comparison(g.user_id)
    return jsonify(result)


# ===================== analytics =====================
@bp.get("/analytics")
@require_auth
def get_analytics():
    months = to_int(request.args.get("months"), 6, 1, 24)
    today = date.today()
    start = add_months(month_start(today), -(months - 1))
    rows = services.expense_rows(g.user_id, start=start)
    result = analyze(rows, months=months, today=today)

    income_by_month = defaultdict(float)
    for r in services.income_rows(g.user_id, start=start):
        income_by_month[month_start(date.fromisoformat(r["income_date"][:10]))] += float(r["amount"])
    spend_by_month = {m["month"]: m["total"] for m in result.get("monthly", [])}
    result["income_vs_expense"] = [
        {"month": m.isoformat(), "income": round(income_by_month.get(m, 0.0), 2),
         "expense": spend_by_month.get(m.isoformat(), 0.0)}
        for m in services.months_back(today, months)
    ]
    return jsonify(result)


# ===================== suggestions =====================
def _build_suggestions():
    today = date.today()
    expenses = services.expense_rows(g.user_id)
    income = services.income_rows(g.user_id)
    budgets, _ = services.month_budget_status(g.user_id, month_start(today))
    fc = forecast([(r["expense_date"], r["amount"]) for r in expenses], today)
    forecast_amount = fc["next_month"]["amount"] if fc.get("ready") else None
    return recommend(expenses, income, budgets=budgets,
                     savings_goal_percent=g.user["savings_goal_percent"],
                     forecast_amount=forecast_amount, currency=g.user["currency"], today=today)


def _stored_suggestions():
    return db.all_(
        "SELECT s.id, s.title, s.message, s.potential_saving, s.suggestion_type, s.priority, "
        "c.name AS category, s.created_at FROM savings_suggestions s "
        "LEFT JOIN categories c ON c.id = s.category_id WHERE s.user_id = %s "
        "ORDER BY CASE s.priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END, s.potential_saving DESC",
        (g.user_id,))


def _generate_and_store():
    result = _build_suggestions()
    cats = {c["name"]: c["id"] for c in services.user_categories(g.user_id)}
    db.execute("DELETE FROM savings_suggestions WHERE user_id = %s", (g.user_id,))
    for s in result["suggestions"]:
        db.execute(
            "INSERT INTO savings_suggestions (user_id, category_id, title, message, potential_saving, suggestion_type, priority) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (g.user_id, cats.get(s["category"]), s["title"], s["message"], s["potential_saving"],
             s["suggestion_type"], s["priority"]))
    return {"summary": result["summary"], "suggestions": _stored_suggestions()}


@bp.get("/suggestions")
@require_auth
def get_suggestions():
    stored = _stored_suggestions()
    if not stored:
        return jsonify(_generate_and_store())
    return jsonify({"summary": _build_suggestions()["summary"], "suggestions": stored})


@bp.post("/suggestions/generate")
@require_auth
def regenerate_suggestions():
    return jsonify(_generate_and_store())


# ===================== dashboard =====================
@bp.get("/dashboard")
@require_auth
def dashboard():
    today = date.today()
    cur = month_start(today)
    nxt = next_month_start(cur)
    uid = g.user_id

    totals = db.one(
        "SELECT (SELECT COALESCE(SUM(amount), 0) FROM income WHERE user_id = %s) AS income, "
        "(SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE user_id = %s) AS expenses",
        (uid, uid))
    month_totals = db.one(
        "SELECT (SELECT COALESCE(SUM(amount), 0) FROM income WHERE user_id = %s AND income_date >= %s AND income_date < %s) AS income, "
        "(SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE user_id = %s AND expense_date >= %s AND expense_date < %s) AS expenses",
        (uid, cur.isoformat(), nxt.isoformat(), uid, cur.isoformat(), nxt.isoformat()))

    budgets, spent = services.month_budget_status(uid, cur)
    overall = next((b for b in budgets if b["category_id"] is None), None)
    if overall:
        budget = {"amount": overall["amount"], "spent": overall["spent"], "percent": overall["percent"], "type": "overall"}
    elif budgets:
        total_budget = sum(b["amount"] for b in budgets)
        cat_spent = sum(b["spent"] for b in budgets)
        budget = {"amount": total_budget, "spent": round(cat_spent, 2),
                  "percent": round(cat_spent / total_budget * 100, 1), "type": "categories"}
    else:
        budget = None

    # last 6 months of expenses -> pie + bar
    months = services.months_back(today, 6)
    rows = services.expense_rows(uid, start=months[0])
    by_cat, by_month = defaultdict(float), defaultdict(float)
    for r in rows:
        by_cat[r["category"]] += float(r["amount"])
        by_month[month_start(date.fromisoformat(r["expense_date"][:10]))] += float(r["amount"])

    all_rows = services.expense_rows(uid)
    fc = forecast([(r["expense_date"], r["amount"]) for r in all_rows], today)

    recent = db.all_(
        "SELECT * FROM ("
        " SELECT 'expense' AS type, e.id, e.description AS title, c.name AS category, e.amount, e.expense_date AS txn_date "
        " FROM expenses e JOIN categories c ON c.id = e.category_id WHERE e.user_id = %s "
        " UNION ALL "
        " SELECT 'income' AS type, i.id, i.source AS title, CAST(NULL AS VARCHAR(50)) AS category, i.amount, i.income_date AS txn_date "
        " FROM income i WHERE i.user_id = %s"
        ") t ORDER BY txn_date DESC, id DESC LIMIT 8", (uid, uid))

    stored = _stored_suggestions()
    return jsonify({
        "currency": g.user["currency"],
        "totals": {"income": totals["income"], "expenses": totals["expenses"],
                   "balance": round(totals["income"] - totals["expenses"], 2)},
        "this_month": {"month": cur.isoformat(), "income": month_totals["income"], "expenses": month_totals["expenses"]},
        "budget": budget,
        "distribution": sorted(
            [{"category": c, "total": round(t, 2)} for c, t in by_cat.items()], key=lambda x: -x["total"]),
        "monthly": [{"month": m.isoformat(), "total": round(by_month.get(m, 0.0), 2)} for m in months],
        "prediction": fc if fc.get("ready") else None,
        "recent": recent,
        "suggestions": stored[:4],
    })


# ===================== reports (CSV export) =====================
@bp.get("/reports/export")
@require_auth
def export_report():
    kind = request.args.get("type", "expenses")
    if kind not in ("expenses", "income"):
        raise ValidationError({"type": "Must be 'expenses' or 'income'"})
    errors = {}
    start = parse_date(request.args.get("from"), "from", errors, required=False, allow_future=True)
    end = parse_date(request.args.get("to"), "to", errors, required=False, allow_future=True)
    if errors:
        raise ValidationError(errors)

    out = io.StringIO()
    writer = csv.writer(out)
    params = [g.user_id]
    if kind == "expenses":
        sql = ("SELECT e.expense_date, e.description, c.name AS category, e.amount, e.payment_method "
               "FROM expenses e JOIN categories c ON c.id = e.category_id WHERE e.user_id = %s")
        col = "e.expense_date"
        writer.writerow(["Date", "Description", "Category", "Amount", "Payment method"])
        order = " ORDER BY e.expense_date"
    else:
        sql = "SELECT income_date, source, amount, notes FROM income WHERE user_id = %s"
        col = "income_date"
        writer.writerow(["Date", "Source", "Amount", "Notes"])
        order = " ORDER BY income_date"
    if start:
        sql += f" AND {col} >= %s"; params.append(start.isoformat())
    if end:
        sql += f" AND {col} <= %s"; params.append(end.isoformat())
    for row in db.all_(sql + order, params):
        values = list(row.values())
        values[0] = str(values[0])[:10]
        # neutralise spreadsheet formula injection in free-text cells
        writer.writerow([("'" + v) if isinstance(v, str) and v[:1] in "=+-@" else v for v in values])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={kind}_report.csv"})
