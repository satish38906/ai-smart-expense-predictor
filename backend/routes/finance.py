"""Categories, expenses, income and budgets."""
from datetime import date

from flask import Blueprint, g, jsonify, request

import db
import services
from auth import require_auth
from utils import (PAYMENT_METHODS, ValidationError, body_json, clean_str, parse_amount,
                   parse_date, parse_month, to_int)

bp = Blueprint("finance", __name__)


# ===================== categories =====================
def _category_json(c):
    return {"id": c["id"], "name": c["name"], "is_default": bool(c["is_default"])}


@bp.get("/categories")
@require_auth
def list_categories():
    return jsonify([_category_json(c) for c in services.user_categories(g.user_id)])


def _category_name(data, exclude_id=None):
    errors = {}
    name = clean_str(data, "name", errors, 2, 40)
    if name:
        dup = db.one(
            "SELECT id FROM categories WHERE LOWER(name) = LOWER(%s) AND (user_id IS NULL OR user_id = %s)",
            (name, g.user_id),
        )
        if dup and dup["id"] != exclude_id:
            errors["name"] = "A category with this name already exists"
    if errors:
        raise ValidationError(errors, 409 if "already exists" in errors.get("name", "") else 400)
    return name


@bp.post("/categories")
@require_auth
def create_category():
    name = _category_name(body_json(request))
    row = db.one(
        "INSERT INTO categories (user_id, name, is_default) VALUES (%s, %s, FALSE) RETURNING id, name, is_default",
        (g.user_id, name),
    )
    return jsonify(_category_json(row)), 201


def _own_category(category_id):
    row = db.one("SELECT id, name, user_id, is_default FROM categories WHERE id = %s", (category_id,))
    if not row:
        return None, (jsonify({"error": "Category not found"}), 404)
    if row["user_id"] != g.user_id:
        return None, (jsonify({"error": "Default categories cannot be changed"}), 403)
    return row, None


@bp.put("/categories/<int:category_id>")
@require_auth
def update_category(category_id):
    row, err = _own_category(category_id)
    if err:
        return err
    name = _category_name(body_json(request), exclude_id=category_id)
    updated = db.one(
        "UPDATE categories SET name = %s WHERE id = %s AND user_id = %s RETURNING id, name, is_default",
        (name, category_id, g.user_id),
    )
    return jsonify(_category_json(updated))


@bp.delete("/categories/<int:category_id>")
@require_auth
def delete_category(category_id):
    row, err = _own_category(category_id)
    if err:
        return err
    used = db.one("SELECT COUNT(*) AS n FROM expenses WHERE category_id = %s AND user_id = %s", (category_id, g.user_id))
    if used["n"]:
        return jsonify({"error": f"Category is used by {used['n']} expense(s). Move them to another category first."}), 409
    db.execute("DELETE FROM categories WHERE id = %s AND user_id = %s", (category_id, g.user_id))
    return jsonify({"message": "Category deleted"})


# ===================== expenses =====================
EXPENSE_SELECT = (
    "SELECT e.id, e.description, e.amount, e.expense_date, e.payment_method, e.category_source, "
    "e.category_id, c.name AS category, a.name AS ai_category, e.created_at "
    "FROM expenses e JOIN categories c ON c.id = e.category_id "
    "LEFT JOIN categories a ON a.id = e.ai_category_id "
)


def _expense_by_id(expense_id):
    return db.one(EXPENSE_SELECT + "WHERE e.id = %s AND e.user_id = %s", (expense_id, g.user_id))


def _validate_expense(data, partial_category=True):
    errors = {}
    description = clean_str(data, "description", errors, 2, 255)
    amount = parse_amount(data, "amount", errors)
    when = parse_date(data.get("expense_date"), "expense_date", errors)
    method = data.get("payment_method") or "Other"
    if method not in PAYMENT_METHODS:
        errors["payment_method"] = "Choose one of: " + ", ".join(PAYMENT_METHODS)
    category = None
    if data.get("category_id") not in (None, ""):
        category = services.category_for_user(g.user_id, data["category_id"])
        if not category:
            errors["category_id"] = "Invalid category"
    if errors:
        raise ValidationError(errors)
    return description, amount, when, method, category


@bp.post("/expenses/categorize")
@require_auth
def categorize_preview():
    errors = {}
    description = clean_str(body_json(request), "description", errors, 2, 255)
    if errors:
        raise ValidationError(errors)
    return jsonify(services.ai_categorize(g.user_id, description))


@bp.get("/expenses")
@require_auth
def list_expenses():
    errors = {}
    start = parse_date(request.args.get("from"), "from", errors, required=False, allow_future=True)
    end = parse_date(request.args.get("to"), "to", errors, required=False, allow_future=True)
    if errors:
        raise ValidationError(errors)
    where, params = ["e.user_id = %s"], [g.user_id]
    if start:
        where.append("e.expense_date >= %s"); params.append(start.isoformat())
    if end:
        where.append("e.expense_date <= %s"); params.append(end.isoformat())
    if request.args.get("category_id"):
        where.append("e.category_id = %s"); params.append(to_int(request.args["category_id"], 0, 0))
    q = (request.args.get("q") or "").strip()
    if q:
        where.append("LOWER(e.description) LIKE %s"); params.append(f"%{q.lower()}%")
    clause = " WHERE " + " AND ".join(where)
    page = to_int(request.args.get("page"), 1)
    per_page = to_int(request.args.get("per_page"), 20, 1, 100)

    totals = db.one("SELECT COUNT(*) AS n, COALESCE(SUM(e.amount), 0) AS total FROM expenses e" + clause, params)
    items = db.all_(
        EXPENSE_SELECT + clause + " ORDER BY e.expense_date DESC, e.id DESC LIMIT %s OFFSET %s",
        params + [per_page, (page - 1) * per_page],
    )
    return jsonify({"items": items, "total": totals["n"], "total_amount": totals["total"],
                    "page": page, "per_page": per_page})


@bp.post("/expenses")
@require_auth
def add_expense():
    description, amount, when, method, category = _validate_expense(body_json(request))
    ai_category_id, source = None, "manual"
    if category is None:  # auto-categorise with the ML model
        guess = services.ai_categorize(g.user_id, description)
        category = {"id": guess["category_id"]}
        ai_category_id, source = guess["category_id"], "ai"
    row = db.one(
        "INSERT INTO expenses (user_id, category_id, description, amount, expense_date, payment_method, "
        "ai_category_id, category_source) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (g.user_id, category["id"], description, amount, when.isoformat(), method, ai_category_id, source),
    )
    return jsonify(_expense_by_id(row["id"])), 201


@bp.put("/expenses/<int:expense_id>")
@require_auth
def update_expense(expense_id):
    current = db.one("SELECT id, category_id, category_source FROM expenses WHERE id = %s AND user_id = %s",
                     (expense_id, g.user_id))
    if not current:
        return jsonify({"error": "Expense not found"}), 404
    description, amount, when, method, category = _validate_expense(body_json(request))
    category_id, source = current["category_id"], current["category_source"]
    if category is not None:
        category_id = category["id"]
        if category_id != current["category_id"]:
            # a human changed the category -> keep the AI guess for audit, mark as corrected
            source = "corrected" if current["category_source"] in ("ai", "corrected") else "manual"
    db.execute(
        "UPDATE expenses SET category_id = %s, description = %s, amount = %s, expense_date = %s, "
        "payment_method = %s, category_source = %s WHERE id = %s AND user_id = %s",
        (category_id, description, amount, when.isoformat(), method, source, expense_id, g.user_id),
    )
    return jsonify(_expense_by_id(expense_id))


@bp.delete("/expenses/<int:expense_id>")
@require_auth
def delete_expense(expense_id):
    if not db.execute("DELETE FROM expenses WHERE id = %s AND user_id = %s", (expense_id, g.user_id)):
        return jsonify({"error": "Expense not found"}), 404
    return jsonify({"message": "Expense deleted"})


# ===================== income =====================
INCOME_FIELDS = "id, source, amount, income_date, notes, created_at"


def _validate_income(data):
    errors = {}
    source = clean_str(data, "source", errors, 2, 100)
    amount = parse_amount(data, "amount", errors)
    when = parse_date(data.get("income_date"), "income_date", errors)
    notes = clean_str(data, "notes", errors, 0, 255, required=False)
    if errors:
        raise ValidationError(errors)
    return source, amount, when, notes


@bp.get("/income")
@require_auth
def list_income():
    errors = {}
    start = parse_date(request.args.get("from"), "from", errors, required=False, allow_future=True)
    end = parse_date(request.args.get("to"), "to", errors, required=False, allow_future=True)
    if errors:
        raise ValidationError(errors)
    where, params = ["user_id = %s"], [g.user_id]
    if start:
        where.append("income_date >= %s"); params.append(start.isoformat())
    if end:
        where.append("income_date <= %s"); params.append(end.isoformat())
    clause = " WHERE " + " AND ".join(where)
    page = to_int(request.args.get("page"), 1)
    per_page = to_int(request.args.get("per_page"), 20, 1, 100)
    totals = db.one("SELECT COUNT(*) AS n, COALESCE(SUM(amount), 0) AS total FROM income" + clause, params)
    items = db.all_(
        "SELECT " + INCOME_FIELDS + " FROM income" + clause + " ORDER BY income_date DESC, id DESC LIMIT %s OFFSET %s",
        params + [per_page, (page - 1) * per_page],
    )
    return jsonify({"items": items, "total": totals["n"], "total_amount": totals["total"],
                    "page": page, "per_page": per_page})


@bp.post("/income")
@require_auth
def add_income():
    source, amount, when, notes = _validate_income(body_json(request))
    row = db.one(
        "INSERT INTO income (user_id, source, amount, income_date, notes) VALUES (%s, %s, %s, %s, %s) RETURNING " + INCOME_FIELDS,
        (g.user_id, source, amount, when.isoformat(), notes),
    )
    return jsonify(row), 201


@bp.put("/income/<int:income_id>")
@require_auth
def update_income(income_id):
    source, amount, when, notes = _validate_income(body_json(request))
    row = db.one(
        "UPDATE income SET source = %s, amount = %s, income_date = %s, notes = %s "
        "WHERE id = %s AND user_id = %s RETURNING " + INCOME_FIELDS,
        (source, amount, when.isoformat(), notes, income_id, g.user_id),
    )
    if not row:
        return jsonify({"error": "Income entry not found"}), 404
    return jsonify(row)


@bp.delete("/income/<int:income_id>")
@require_auth
def delete_income(income_id):
    if not db.execute("DELETE FROM income WHERE id = %s AND user_id = %s", (income_id, g.user_id)):
        return jsonify({"error": "Income entry not found"}), 404
    return jsonify({"message": "Income entry deleted"})


# ===================== budgets =====================
@bp.get("/budgets")
@require_auth
def get_budgets():
    errors = {}
    month = parse_month(request.args.get("month"), errors)
    if errors:
        raise ValidationError(errors)
    budgets, total_spent = services.month_budget_status(g.user_id, month)
    return jsonify({
        "month": month.isoformat(),
        "total_spent": total_spent,
        "overall": next((b for b in budgets if b["category_id"] is None), None),
        "categories": [b for b in budgets if b["category_id"] is not None],
    })


@bp.put("/budgets")
@require_auth
def set_budget():
    """Create or update the budget for (month, category). category_id null = overall."""
    data = body_json(request)
    errors = {}
    month = parse_month(data.get("month"), errors)
    amount = parse_amount(data, "amount", errors)
    category_id = None
    if data.get("category_id") not in (None, ""):
        category = services.category_for_user(g.user_id, data["category_id"])
        if not category:
            errors["category_id"] = "Invalid category"
        else:
            category_id = category["id"]
    if errors:
        raise ValidationError(errors)

    existing = db.one(
        "SELECT id FROM budgets WHERE user_id = %s AND month = %s AND "
        + ("category_id IS NULL" if category_id is None else "category_id = %s"),
        (g.user_id, month.isoformat()) + (() if category_id is None else (category_id,)),
    )
    if existing:
        db.execute("UPDATE budgets SET amount = %s WHERE id = %s AND user_id = %s", (amount, existing["id"], g.user_id))
        budget_id = existing["id"]
    else:
        budget_id = db.one(
            "INSERT INTO budgets (user_id, category_id, month, amount) VALUES (%s, %s, %s, %s) RETURNING id",
            (g.user_id, category_id, month.isoformat(), amount),
        )["id"]
    statuses, _ = services.month_budget_status(g.user_id, month)
    return jsonify(next(b for b in statuses if b["id"] == budget_id))


@bp.delete("/budgets/<int:budget_id>")
@require_auth
def delete_budget(budget_id):
    if not db.execute("DELETE FROM budgets WHERE id = %s AND user_id = %s", (budget_id, g.user_id)):
        return jsonify({"error": "Budget not found"}), 404
    return jsonify({"message": "Budget deleted"})
