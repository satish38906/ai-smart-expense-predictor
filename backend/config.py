"""Configuration read from environment variables (never hardcode secrets)."""
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().with_name(".env"))


class Config:
    DATABASE_URL = os.environ.get("DATABASE_URL", "")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "")
    JWT_EXPIRES_HOURS = int(os.environ.get("JWT_EXPIRES_HOURS", "24"))
    # comma separated list of allowed frontend origins, e.g. https://my-app.vercel.app
    CORS_ORIGINS = [o.strip().rstrip("/") for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

    @classmethod
    def validate(cls):
        missing = [k for k in ("DATABASE_URL", "JWT_SECRET_KEY") if not getattr(cls, k)]
        if missing:
            raise RuntimeError("Missing required environment variables: " + ", ".join(missing))
        if len(cls.JWT_SECRET_KEY) < 16:
            raise RuntimeError("JWT_SECRET_KEY must be at least 16 characters long")
        if cls.DATABASE_URL.startswith("sqlite:///"):
            return

        try:
            parsed = urlsplit(cls.DATABASE_URL)
            parsed.port  # Validate the port without including the URL in errors.
        except ValueError as exc:
            raise RuntimeError("DATABASE_URL must be a valid PostgreSQL connection URL") from exc

        if parsed.scheme not in ("postgres", "postgresql") or not all(
            (parsed.hostname, parsed.username, parsed.password, parsed.path.strip("/"))
        ):
            raise RuntimeError(
                "DATABASE_URL must include a PostgreSQL host, username, password, and database name"
            )
        if parsed.hostname.endswith(".neon.tech") and parse_qs(parsed.query).get("sslmode") != ["require"]:
            raise RuntimeError("Neon DATABASE_URL must include sslmode=require")
