"""JWT helpers and the @require_auth decorator."""
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import g, request

import db
from config import Config
from utils import error_response


def create_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(hours=Config.JWT_EXPIRES_HOURS)}
    return jwt.encode(payload, Config.JWT_SECRET_KEY, algorithm="HS256")


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return error_response("Authentication required", 401)
        try:
            payload = jwt.decode(header[7:], Config.JWT_SECRET_KEY, algorithms=["HS256"])
            user_id = int(payload["sub"])
        except jwt.ExpiredSignatureError:
            return error_response("Session expired, please log in again", 401)
        except (jwt.InvalidTokenError, KeyError, ValueError):
            return error_response("Invalid authentication token", 401)
        user = db.one("SELECT id, currency, savings_goal_percent FROM users WHERE id = %s", (user_id,))
        if not user:
            return error_response("Account no longer exists", 401)
        g.user_id = user_id
        g.user = user
        return fn(*args, **kwargs)

    return wrapper
