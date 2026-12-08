"""Validation helpers shared by all routes."""
import re
from datetime import date, datetime, timedelta

from flask import jsonify

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PAYMENT_METHODS = ["Cash", "UPI", "Credit Card", "Debit Card", "Net Banking", "Wallet", "Other"]
CURRENCIES = ["INR", "USD", "EUR", "GBP"]
MAX_AMOUNT = 100_000_000


class ValidationError(Exception):
    def __init__(self, errors, status=400):
        super().__init__("Validation failed")
        self.errors = errors
        self.status = status


def error_response(message, status=400, details=None):
    body = {"error": message}
    if details:
        body["details"] = details
    return jsonify(body), status


def body_json(request):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError({"body": "Request body must be a JSON object"})
    return data


def clean_str(data, field, errors, min_len=1, max_len=255, required=True):
    value = data.get(field)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            errors[field] = "This field is required"
        return None
    if not isinstance(value, str):
        errors[field] = "Must be text"
        return None
    value = value.strip()
    if len(value) < min_len or len(value) > max_len:
        errors[field] = f"Must be between {min_len} and {max_len} characters"
        return None
    return value


def parse_amount(data, field, errors, required=True):
    value = data.get(field)
    if value in (None, ""):
        if required:
            errors[field] = "This field is required"
        return None
    if isinstance(value, bool):
        errors[field] = "Must be a number"
        return None
    try:
        amount = round(float(value), 2)
    except (TypeError, ValueError):
        errors[field] = "Must be a number"
        return None
    if amount != amount or amount <= 0 or amount > MAX_AMOUNT:
        errors[field] = f"Must be greater than 0 and at most {MAX_AMOUNT:,}"
        return None
    return amount


def parse_date(value, field, errors, required=True, allow_future=False):
    if value in (None, ""):
        if required:
            errors[field] = "This field is required"
        return None
    try:
        parsed = datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        errors[field] = "Use the format YYYY-MM-DD"
        return None
    if parsed.year < 2000:
        errors[field] = "Date is too far in the past"
        return None
    if not allow_future and parsed > date.today() + timedelta(days=1):
        errors[field] = "Date cannot be in the future"
        return None
    return parsed


def parse_month(value, errors, field="month"):
    """Accepts YYYY-MM or YYYY-MM-DD, returns the first day of that month."""
    if value in (None, ""):
        d = date.today()
        return date(d.year, d.month, 1)
    try:
        parsed = datetime.strptime(str(value)[:7], "%Y-%m").date()
    except ValueError:
        errors[field] = "Use the format YYYY-MM"
        return None
    return date(parsed.year, parsed.month, 1)


def next_month_start(d: date) -> date:
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def to_int(value, default, minimum=1, maximum=None):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    number = max(number, minimum)
    return min(number, maximum) if maximum else number
