"""Authentication blueprint and session protection for ScamLens (Phase 6.5)."""

from functools import wraps
import re
import sqlite3
from flask import Blueprint, current_app, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from app.database import (
    create_session,
    create_user,
    delete_session,
    get_user_by_email,
    get_valid_session_user,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _auth_error(message: str, code: str, status_code: int = 400):
    return jsonify({"error": code, "message": message, "status": "error"}), status_code


def _validate_password_strength(password: str) -> str | None:
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        return "Password must include at least one letter and one number."
    return None


def get_authenticated_user():
    """Return the current authenticated user dict or None."""
    sid = session.get("sid")
    if not sid:
        return None
    config = current_app.config["SCAMLENS_CONFIG"]
    try:
        return get_valid_session_user(config.db_path, sid)
    except (sqlite3.Error, OSError):
        return None


def login_required(fn):
    """Decorator enforcing server-managed session authentication."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_authenticated_user()
        if user is None:
            session.clear()
            return _auth_error("Authentication required.", "UNAUTHENTICATED", 401)
        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


@auth_bp.post("/register")
def register():
    """Create a new user account with hashed password and start a session."""
    config = current_app.config["SCAMLENS_CONFIG"]
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _auth_error("Request body must be a valid JSON object.", "INVALID_JSON", 400)

    full_name = payload.get("full_name", "")
    email = payload.get("email", "")
    password = payload.get("password", "")
    confirm_password = payload.get("confirm_password")

    if not isinstance(full_name, str) or len(full_name.strip()) < 2:
        return _auth_error("Full name must be at least 2 characters.", "INVALID_NAME", 400)

    if not isinstance(email, str) or not _EMAIL_RE.match(email.strip()):
        return _auth_error("Please enter a valid email address.", "INVALID_EMAIL", 400)

    if not isinstance(password, str):
        return _auth_error("Password must be a string.", "INVALID_PASSWORD", 400)

    pw_issue = _validate_password_strength(password)
    if pw_issue:
        return _auth_error(pw_issue, "WEAK_PASSWORD", 400)

    if confirm_password is not None and password != confirm_password:
        return _auth_error("Passwords do not match.", "PASSWORD_MISMATCH", 400)

    try:
        existing = get_user_by_email(config.db_path, email)
        if existing is not None:
            return _auth_error("An account with this email already exists.", "EMAIL_EXISTS", 409)

        password_hash = generate_password_hash(password)
        user = create_user(config.db_path, full_name, email, password_hash)
        sid = create_session(config.db_path, user["id"], config.session_lifetime_hours)
    except (sqlite3.Error, OSError):
        return _auth_error("Unable to complete registration.", "DATABASE_ERROR", 500)

    session.clear()
    session.permanent = True
    session["sid"] = sid
    return jsonify({"status": "ok", "user": user}), 201


@auth_bp.post("/login")
def login():
    """Authenticate an existing user and issue a server-managed session cookie."""
    config = current_app.config["SCAMLENS_CONFIG"]
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _auth_error("Request body must be a valid JSON object.", "INVALID_JSON", 400)

    email = payload.get("email", "")
    password = payload.get("password", "")

    if not isinstance(email, str) or not email.strip() or not isinstance(password, str) or not password:
        return _auth_error("Email and password are required.", "MISSING_CREDENTIALS", 400)

    try:
        user_row = get_user_by_email(config.db_path, email)
        if user_row is None or not check_password_hash(user_row["password_hash"], password):
            return _auth_error("Invalid email or password.", "INVALID_CREDENTIALS", 401)

        sid = create_session(config.db_path, user_row["id"], config.session_lifetime_hours)
    except (sqlite3.Error, OSError):
        return _auth_error("Unable to process login.", "DATABASE_ERROR", 500)

    session.clear()
    session.permanent = True
    session["sid"] = sid
    public_user = {
        "id": user_row["id"],
        "full_name": user_row["full_name"],
        "email": user_row["email"],
        "created_at": user_row["created_at"],
    }
    return jsonify({"status": "ok", "user": public_user}), 200


@auth_bp.post("/logout")
def logout():
    """Invalidate the current server-managed session and clear the cookie."""
    config = current_app.config["SCAMLENS_CONFIG"]
    sid = session.get("sid")
    if sid:
        try:
            delete_session(config.db_path, sid)
        except (sqlite3.Error, OSError):
            pass
    session.clear()
    return jsonify({"status": "ok", "logged_out": True}), 200


@auth_bp.get("/me")
def me():
    """Return the currently authenticated user, or 401 if unauthenticated."""
    user = get_authenticated_user()
    if user is None:
        session.clear()
        return _auth_error("Authentication required.", "UNAUTHENTICATED", 401)
    return jsonify({"status": "ok", "user": user}), 200
