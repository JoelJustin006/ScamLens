"""ScamLens Flask application factory."""

from datetime import timedelta
from flask import Flask, jsonify
from flask_cors import CORS

from app.account import account_bp
from app.auth import auth_bp
from app.config import AppConfig, load_config
from app.database import DatabaseErrors, init_db
from app.routes import api_bp


def create_app(config: AppConfig | None = None) -> Flask:
    """Create and configure the ScamLens Flask application."""
    app = Flask(__name__)
    app_config = config if config is not None else load_config()
    app.config["SCAMLENS_CONFIG"] = app_config
    app.secret_key = app_config.session_secret or "ephemeral-fallback"
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = app_config.session_cookie_samesite
    app.config["SESSION_COOKIE_SECURE"] = app_config.session_cookie_secure
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=app_config.session_lifetime_hours)

    try:
        init_db(app_config.db_target)
    except DatabaseErrors:
        pass

    CORS(
        app,
        resources={r"/api/*": {"origins": app_config.allowed_origins}},
        supports_credentials=True,
    )

    app.register_blueprint(auth_bp)
    app.register_blueprint(account_bp)
    app.register_blueprint(api_bp)

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify({"error": "NOT_FOUND", "message": "Resource not found.", "status": "error"}), 404

    @app.errorhandler(405)
    def method_not_allowed(_error):
        return jsonify({"error": "METHOD_NOT_ALLOWED", "message": "Method not allowed.", "status": "error"}), 405

    @app.errorhandler(500)
    def internal_error(_error):
        return jsonify({"error": "INTERNAL_SERVER_ERROR", "message": "An unexpected error occurred.", "status": "error"}), 500

    return app
