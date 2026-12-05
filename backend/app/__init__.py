"""ScamLens Flask application factory."""

import sqlite3
from flask import Flask, jsonify
from flask_cors import CORS

from app.config import AppConfig, load_config
from app.database import init_db
from app.routes import api_bp


def create_app(config: AppConfig | None = None) -> Flask:
    """Create and configure the ScamLens Flask application."""
    app = Flask(__name__)
    app_config = config if config is not None else load_config()
    app.config["SCAMLENS_CONFIG"] = app_config

    try:
        init_db(app_config.db_path)
    except (sqlite3.Error, OSError):
        pass

    CORS(app, resources={r"/api/*": {"origins": app_config.frontend_origin}})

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
