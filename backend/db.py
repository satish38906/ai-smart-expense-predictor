"""Thin database layer.

Production uses PostgreSQL through psycopg2 (DATABASE_URL=postgresql://...).
A SQLite URL (sqlite:///path) is supported ONLY so the automated tests can run
without a PostgreSQL server; all SQL in this project is written to be portable.
"""
import datetime as _dt
import decimal
import logging
import socket
import sqlite3
import threading

from config import Config

logger = logging.getLogger(__name__)
_pool = None
_pool_lock = threading.Lock()


class IntegrityError(Exception):
    """Raised for unique / foreign-key / check constraint violations."""


class DatabaseUnavailable(Exception):
    """Raised when the configured PostgreSQL server cannot be reached."""


class DatabaseSchemaUnavailable(Exception):
    """Raised when required application tables are missing."""

    def __init__(self, missing_tables):
        self.missing_tables = tuple(sorted(missing_tables))
        super().__init__("Required application tables are missing")


REQUIRED_TABLES = frozenset({
    "users",
    "categories",
    "income",
    "expenses",
    "budgets",
    "predictions",
    "savings_suggestions",
})


def _is_sqlite() -> bool:
    return Config.DATABASE_URL.startswith("sqlite")


def _norm(value):
    if isinstance(value, decimal.Decimal):
        return float(value)
    if isinstance(value, (_dt.datetime, _dt.date)):
        return value.isoformat()
    return value


def _normalise_rows(rows):
    return [{k: _norm(v) for k, v in dict(r).items()} for r in rows]


def _connect():
    if _is_sqlite():
        path = Config.DATABASE_URL.replace("sqlite:///", "", 1)
        conn = sqlite3.connect(path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    import psycopg2
    from psycopg2.extras import RealDictCursor
    from psycopg2.pool import PoolError, ThreadedConnectionPool

    try:
        global _pool
        if _pool is None:
            with _pool_lock:
                if _pool is None:
                    _pool = ThreadedConnectionPool(
                        1,
                        10,
                        Config.DATABASE_URL,
                        cursor_factory=RealDictCursor,
                        connect_timeout=10,
                    )
        return _pool.getconn()
    except (psycopg2.Error, PoolError) as exc:
        logger.error("PostgreSQL connection failed (%s)", _failure_category(exc))
        raise DatabaseUnavailable("PostgreSQL connection failed") from exc


def _failure_category(exc):
    message = str(exc).lower()
    if isinstance(exc, socket.gaierror) or any(
        phrase in message
        for phrase in ("could not translate host name", "name or service not known", "getaddrinfo failed")
    ):
        return "hostname_resolution"
    if "password authentication failed" in message or "authentication failed" in message:
        return "authentication"
    if "ssl" in message or "tls" in message:
        return "ssl_tls"
    if "timeout" in message or "timed out" in message:
        return "timeout"
    if "connection refused" in message:
        return "connection_refused"
    return "postgresql"


def _release(conn, discard=False):
    if _is_sqlite():
        conn.close()
        return

    from psycopg2.pool import PoolError

    pool = _pool
    if pool is None:
        conn.close()
        return
    try:
        pool.putconn(conn, close=discard or bool(conn.closed))
    except PoolError as exc:
        logger.error("Could not return PostgreSQL connection to pool (%s)", type(exc).__name__)
        conn.close()


def run(sql, params=(), fetch=None):
    """Execute one statement.

    fetch: None -> returns rowcount, 'one' -> dict | None, 'all' -> list[dict].
    Statements that use RETURNING should pass fetch='one' or 'all'.
    """
    sqlite = _is_sqlite()
    if sqlite:
        sql = sql.replace("%s", "?")
    conn = _connect()
    discard = False
    try:
        cur = conn.cursor()
        try:
            cur.execute(sql, tuple(params))
            if fetch == "one":
                row = cur.fetchone()
                result = _normalise_rows([row])[0] if row else None
            elif fetch == "all":
                result = _normalise_rows(cur.fetchall())
            else:
                result = cur.rowcount
            conn.commit()
            return result
        finally:
            cur.close()
    except Exception as exc:
        try:
            conn.rollback()
        except Exception as rollback_exc:
            discard = True
            logger.error("Database rollback failed (%s)", type(rollback_exc).__name__)
        if not sqlite:
            import psycopg2

            if isinstance(exc, (psycopg2.OperationalError, psycopg2.InterfaceError)):
                discard = True
                logger.error("PostgreSQL operation failed (%s)", _failure_category(exc))
                raise DatabaseUnavailable("PostgreSQL operation failed") from exc
            if isinstance(exc, psycopg2.IntegrityError):
                raise IntegrityError(str(exc)) from exc
        if isinstance(exc, sqlite3.IntegrityError):
            raise IntegrityError(str(exc)) from exc
        raise
    finally:
        _release(conn, discard=discard)


def one(sql, params=()):
    return run(sql, params, fetch="one")


def all_(sql, params=()):
    return run(sql, params, fetch="all")


def execute(sql, params=()):
    return run(sql, params)


def run_script(script: str):
    """Run a multi statement SQL script (used by init_db.py)."""
    conn = _connect()
    sqlite = _is_sqlite()
    discard = False
    try:
        if sqlite:
            conn.executescript(script)
        else:
            with conn.cursor() as cur:
                cur.execute(script)
        conn.commit()
    except Exception as exc:
        try:
            conn.rollback()
        except Exception as rollback_exc:
            discard = True
            logger.error("Database rollback failed (%s)", type(rollback_exc).__name__)
        if not sqlite:
            import psycopg2

            if isinstance(exc, (psycopg2.OperationalError, psycopg2.InterfaceError)):
                discard = True
                logger.error("PostgreSQL script failed (%s)", _failure_category(exc))
                raise DatabaseUnavailable("PostgreSQL script failed") from exc
        raise
    finally:
        _release(conn, discard=discard)


def check_schema():
    """Raise when any required application table is absent; never create tables."""
    placeholders = ", ".join("%s" for _ in REQUIRED_TABLES)
    if _is_sqlite():
        sql = (
            "SELECT name AS table_name FROM sqlite_master "
            f"WHERE type = 'table' AND name IN ({placeholders})"
        )
    else:
        sql = (
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = current_schema() AND table_type = 'BASE TABLE' "
            f"AND table_name IN ({placeholders})"
        )
    existing = {row["table_name"] for row in all_(sql, sorted(REQUIRED_TABLES))}
    missing = REQUIRED_TABLES - existing
    if missing:
        raise DatabaseSchemaUnavailable(missing)
