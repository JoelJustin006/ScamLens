"""Account Settings & Account Management blueprint for ScamLens."""

from datetime import datetime, timezone
import re
from flask import Blueprint, current_app, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from app.auth import login_required
from app.database import (
    DatabaseErrors,
    clear_all_history,
    delete_user_account,
    export_user_history,
    get_account_stats,
    get_user_by_email,
    get_user_by_id,
    get_user_with_hash_by_id,
    revoke_all_sessions,
    update_user_password,
    update_user_profile,
)

account_bp = Blueprint("account", __name__, url_prefix="/api/account")

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _account_error(message: str, code: str, status_code: int = 400):
    return jsonify({"error": code, "message": message, "status": "error"}), status_code


def _validate_password_strength(password: str) -> str | None:
    if len(password) < 8:
        return "New password must be at least 8 characters long."
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        return "New password must include at least one letter and one number."
    return None


@account_bp.get("/profile")
@login_required
def get_profile():
    """Return the authenticated user's profile details and safe account stats."""
    config = current_app.config["SCAMLENS_CONFIG"]
    try:
        user = get_user_by_id(config.db_target, g.current_user["id"])
        stats = get_account_stats(config.db_target, g.current_user["id"])
    except DatabaseErrors:
        return _account_error("Unable to load profile.", "DATABASE_ERROR", 500)

    if user is None:
        return _account_error("Account not found.", "NOT_FOUND", 404)

    return jsonify({"status": "ok", "user": user, "stats": stats}), 200


@account_bp.patch("/profile")
@login_required
def update_profile():
    """Update the authenticated user's full name (email changes require verification)."""
    config = current_app.config["SCAMLENS_CONFIG"]
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _account_error("Request body must be a valid JSON object.", "INVALID_JSON", 400)

    full_name = payload.get("full_name", "")
    if not isinstance(full_name, str) or len(full_name.strip()) < 2 or len(full_name.strip()) > 100:
        return _account_error(
            "Full name must be between 2 and 100 characters.",
            "INVALID_NAME",
            400,
        )

    if "email" in payload and payload["email"] is not None:
        requested_email = payload["email"]
        if not isinstance(requested_email, str) or not _EMAIL_RE.match(requested_email.strip()):
            return _account_error("Please enter a valid email address.", "INVALID_EMAIL", 400)

        normalized_req = requested_email.strip().lower()
        if normalized_req != g.current_user["email"].lower():
            try:
                existing = get_user_by_email(config.db_target, normalized_req)
            except DatabaseErrors:
                return _account_error("Unable to validate email.", "DATABASE_ERROR", 500)

            if existing is not None:
                return _account_error(
                    "An account with this email already exists.",
                    "EMAIL_EXISTS",
                    409,
                )
            return _account_error(
                "Email address changes require email verification, which is not yet supported.",
                "EMAIL_VERIFICATION_REQUIRED",
                400,
            )

    try:
        updated = update_user_profile(config.db_target, g.current_user["id"], full_name)
    except DatabaseErrors:
        return _account_error("Unable to update profile.", "DATABASE_ERROR", 500)

    if updated is None:
        return _account_error("Account not found.", "NOT_FOUND", 404)

    return jsonify({"status": "ok", "user": updated}), 200


@account_bp.post("/change-password")
@login_required
def change_password():
    """Verify current password and update to a new hashed password."""
    config = current_app.config["SCAMLENS_CONFIG"]
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _account_error("Request body must be a valid JSON object.", "INVALID_JSON", 400)

    current_pw = payload.get("current_password", "")
    new_pw = payload.get("new_password", "")
    confirm_pw = payload.get("confirm_password", "")

    if not isinstance(current_pw, str) or not current_pw:
        return _account_error("Current password is required.", "MISSING_CURRENT_PASSWORD", 400)
    if not isinstance(new_pw, str):
        return _account_error("New password must be a string.", "INVALID_PASSWORD", 400)

    pw_issue = _validate_password_strength(new_pw)
    if pw_issue:
        return _account_error(pw_issue, "WEAK_PASSWORD", 400)

    if new_pw != confirm_pw:
        return _account_error("New passwords do not match.", "PASSWORD_MISMATCH", 400)

    if current_pw == new_pw:
        return _account_error(
            "New password must be different from your current password.",
            "PASSWORD_UNCHANGED",
            400,
        )

    try:
        user_row = get_user_with_hash_by_id(config.db_target, g.current_user["id"])
        if user_row is None or not check_password_hash(user_row["password_hash"], current_pw):
            return _account_error("Current password is incorrect.", "INVALID_CURRENT_PASSWORD", 401)

        new_hash = generate_password_hash(new_pw)
        update_user_password(config.db_target, g.current_user["id"], new_hash)
    except DatabaseErrors:
        return _account_error("Unable to update password.", "DATABASE_ERROR", 500)

    return jsonify({"status": "ok", "message": "Password updated successfully."}), 200


@account_bp.post("/logout-all")
@login_required
def logout_all_devices():
    """Revoke all active sessions for the authenticated user and clear current session."""
    config = current_app.config["SCAMLENS_CONFIG"]
    try:
        revoked = revoke_all_sessions(config.db_target, g.current_user["id"])
    except DatabaseErrors:
        return _account_error("Unable to revoke sessions.", "DATABASE_ERROR", 500)

    session.clear()
    return jsonify({"status": "ok", "revoked_count": revoked}), 200


@account_bp.get("/export-history")
@login_required
def export_personal_history():
    """Export all sanitized analysis history records for the authenticated user."""
    config = current_app.config["SCAMLENS_CONFIG"]
    try:
        records = export_user_history(config.db_target, g.current_user["id"])
    except DatabaseErrors:
        return _account_error("Unable to export history.", "DATABASE_ERROR", 500)

    return (
        jsonify(
            {
                "status": "ok",
                "exported_at": datetime.now(timezone.utc).isoformat(),
                "count": len(records),
                "records": records,
            }
        ),
        200,
    )


@account_bp.delete("/history")
@login_required
def clear_personal_history():
    """Clear all analysis history records belonging to the authenticated user."""
    config = current_app.config["SCAMLENS_CONFIG"]
    try:
        deleted_count = clear_all_history(config.db_target, g.current_user["id"])
    except DatabaseErrors:
        return _account_error("Unable to clear history.", "DATABASE_ERROR", 500)

    return jsonify({"status": "ok", "deleted_count": deleted_count}), 200


@account_bp.delete("")
@login_required
def delete_account():
    """Permanently delete the authenticated user's account, sessions, and history."""
    config = current_app.config["SCAMLENS_CONFIG"]
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _account_error("Request body must be a valid JSON object.", "INVALID_JSON", 400)

    current_pw = payload.get("current_password", "")
    confirmation = payload.get("confirmation", "")

    if confirmation != "DELETE":
        return _account_error("You must type DELETE to confirm account deletion.", "CONFIRMATION_REQUIRED", 400)

    if not isinstance(current_pw, str) or not current_pw:
        return _account_error("Current password is required to delete your account.", "MISSING_CURRENT_PASSWORD", 400)

    try:
        user_row = get_user_with_hash_by_id(config.db_target, g.current_user["id"])
        if user_row is None or not check_password_hash(user_row["password_hash"], current_pw):
            return _account_error("Current password is incorrect.", "INVALID_CURRENT_PASSWORD", 401)

        deleted = delete_user_account(config.db_target, g.current_user["id"])
        if not deleted:
            return _account_error("Account not found.", "NOT_FOUND", 404)
    except DatabaseErrors:
        return _account_error("Unable to delete account. Transaction rolled back.", "DATABASE_ERROR", 500)

    session.clear()
    return jsonify({"status": "ok", "deleted": True}), 200
