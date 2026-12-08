from flask import Blueprint, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

import db
from auth import create_token, require_auth
from utils import CURRENCIES, EMAIL_RE, ValidationError, body_json, clean_str

bp = Blueprint("auth_profile", __name__)

USER_FIELDS = "id, name, email, currency, savings_goal_percent, created_at"


def _password_errors(password, errors, field="password"):
    if not isinstance(password, str) or len(password) < 8 or len(password) > 128:
        errors[field] = "Password must be 8-128 characters"
    elif not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        errors[field] = "Password must contain at least one letter and one number"


@bp.post("/auth/register")
def register():
    data = body_json(request)
    errors = {}
    name = clean_str(data, "name", errors, 2, 100)
    email = clean_str(data, "email", errors, 5, 255)
    if email:
        email = email.lower()
        if not EMAIL_RE.match(email):
            errors["email"] = "Enter a valid email address"
    _password_errors(data.get("password"), errors)
    if errors:
        raise ValidationError(errors)

    if db.one("SELECT id FROM users WHERE email = %s", (email,)):
        raise ValidationError({"email": "An account with this email already exists"}, 409)
    try:
        user = db.one(
            "INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s) RETURNING " + USER_FIELDS,
            (name, email, generate_password_hash(data["password"])),
        )
    except db.IntegrityError:
        raise ValidationError({"email": "An account with this email already exists"}, 409)
    return jsonify({"token": create_token(user["id"]), "user": user}), 201


@bp.post("/auth/login")
def login():
    data = body_json(request)
    errors = {}
    email = clean_str(data, "email", errors, 3, 255)
    if not isinstance(data.get("password"), str) or not data.get("password"):
        errors["password"] = "This field is required"
    if errors:
        raise ValidationError(errors)
    row = db.one("SELECT password_hash, " + USER_FIELDS + " FROM users WHERE email = %s", (email.lower(),))
    if not row or not check_password_hash(row.pop("password_hash"), data["password"]):
        return jsonify({"error": "Invalid email or password"}), 401
    return jsonify({"token": create_token(row["id"]), "user": row})


@bp.get("/profile")
@require_auth
def get_profile():
    return jsonify(db.one("SELECT " + USER_FIELDS + " FROM users WHERE id = %s", (g.user_id,)))


@bp.put("/profile")
@require_auth
def update_profile():
    data = body_json(request)
    errors = {}
    name = clean_str(data, "name", errors, 2, 100)
    currency = data.get("currency", g.user["currency"])
    if currency not in CURRENCIES:
        errors["currency"] = "Choose one of: " + ", ".join(CURRENCIES)
    goal = data.get("savings_goal_percent", g.user["savings_goal_percent"])
    try:
        goal = int(goal)
        if not 0 <= goal <= 90:
            raise ValueError
    except (TypeError, ValueError):
        errors["savings_goal_percent"] = "Must be a whole number between 0 and 90"
    if errors:
        raise ValidationError(errors)
    user = db.one(
        "UPDATE users SET name = %s, currency = %s, savings_goal_percent = %s WHERE id = %s RETURNING " + USER_FIELDS,
        (name, currency, goal, g.user_id),
    )
    return jsonify(user)


@bp.put("/profile/password")
@require_auth
def change_password():
    data = body_json(request)
    errors = {}
    row = db.one("SELECT password_hash FROM users WHERE id = %s", (g.user_id,))
    if not check_password_hash(row["password_hash"], str(data.get("current_password", ""))):
        errors["current_password"] = "Current password is incorrect"
    _password_errors(data.get("new_password"), errors, "new_password")
    if errors:
        raise ValidationError(errors)
    db.execute("UPDATE users SET password_hash = %s WHERE id = %s",
               (generate_password_hash(data["new_password"]), g.user_id))
    return jsonify({"message": "Password updated"})
