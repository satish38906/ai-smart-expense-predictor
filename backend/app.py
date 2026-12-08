"""Flask application factory for the AI Smart Expense Predictor API."""
import logging
import os
import sys

# make the sibling ai_model package importable (works locally and on Render)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, jsonify, request  # noqa: E402

from config import Config  # noqa: E402
import db  # noqa: E402
from routes import auth_profile, finance, insights  # noqa: E402
from utils import ValidationError, error_response  # noqa: E402

logging.basicConfig(level=logging.INFO)


def create_app():
    Config.validate()
    app = Flask(__name__)
    app.config["JSON_SORT_KEYS"] = False
    app.json.sort_keys = False

    for module in (auth_profile, finance, insights):
        app.register_blueprint(module.bp, url_prefix="/api")

    @app.get("/api/health")
    def health():
        db.check_schema()
        return jsonify({"status": "ok"})

    # ---- CORS (restricted to the origins listed in CORS_ORIGINS) ----
    @app.after_request
    def add_cors(response):
        origin = request.headers.get("Origin", "").rstrip("/")
        if origin and ("*" in Config.CORS_ORIGINS or origin in Config.CORS_ORIGINS):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
            response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
            response.headers["Access-Control-Expose-Headers"] = "Content-Disposition"
        return response

    # ---- error handling ----
    @app.errorhandler(ValidationError)
    def on_validation(exc):
        message = "Please correct the highlighted fields" if exc.status == 400 else next(iter(exc.errors.values()))
        return error_response(message, exc.status, exc.errors)

    @app.errorhandler(db.DatabaseUnavailable)
    def on_database_unavailable(exc):
        cause = exc.__cause__
        cause_name = type(cause).__name__ if cause else type(exc).__name__
        app.logger.error("Database connection unavailable (%s)", cause_name)
        return error_response(
            "The database is temporarily unavailable. Check the backend database connection configuration.",
            503,
        )

    @app.errorhandler(db.DatabaseSchemaUnavailable)
    def on_database_schema_unavailable(exc):
        app.logger.error("Database schema is missing tables: %s", ", ".join(exc.missing_tables))
        return error_response(
            "The database schema is incomplete. Run backend/init_db.py to create the missing tables.",
            503,
        )

    @app.errorhandler(404)
    def on_404(_):
        return error_response("Resource not found", 404)

    @app.errorhandler(405)
    def on_405(_):
        return error_response("Method not allowed", 405)

    @app.errorhandler(Exception)
    def on_error(exc):
        app.logger.error("Unhandled server error (%s)", type(exc).__name__)
        return error_response("Something went wrong on the server", 500)

    return app


# gunicorn entry point:  gunicorn app:app
app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
