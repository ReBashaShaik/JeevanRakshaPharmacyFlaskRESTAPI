from datetime import datetime

from flask import jsonify
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException

from app.extensions import db


class ApiError(Exception):
    """Custom exception used by routes for predictable API error responses."""

    def __init__(self, code, message, status_code=400, errors=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.errors = errors or []


def error_response(code, message, status_code=400, errors=None):
    """Build the standard error envelope used by every failed API response."""
    payload = {
        "status": "error",
        "code": code,
        "message": message,
        "timestamp": datetime.utcnow().isoformat(timespec="seconds"),
    }
    if errors:
        payload["errors"] = errors
    return jsonify(payload), status_code


def register_error_handlers(app):
    """Register global handlers so raw exceptions never leak to API clients."""
    @app.errorhandler(ApiError)
    def handle_api_error(error):
        db.session.rollback()
        return error_response(error.code, error.message, error.status_code, error.errors)

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        db.session.rollback()
        return error_response(error.name.upper().replace(" ", "_"), error.description, error.code)

    @app.errorhandler(SQLAlchemyError)
    def handle_database_error(error):
        db.session.rollback()
        app.logger.exception(error)
        return error_response("INTERNAL_SERVER_ERROR", "A database error occurred.", 500)

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        db.session.rollback()
        app.logger.exception(error)
        return error_response("INTERNAL_SERVER_ERROR", "An unexpected server error occurred.", 500)
