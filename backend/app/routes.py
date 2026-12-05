"""API routes for the ScamLens backend."""

from datetime import datetime, timezone
from flask import Blueprint, current_app, g, jsonify, request

from app.auth import get_authenticated_user, login_required
from app.database import (
    DatabaseErrors,
    check_db_health,
    clear_all_history,
    delete_analysis_by_id,
    get_analysis_by_id,
    get_history_summary,
    save_analysis_record,
)
from app.providers import get_provider_status
from detection.approach import analyze_approach
from detection.hooks import detect_hooks
from detection.llm_explainer import generate_llm_explanation
from detection.phone_checker import check_phone_number
from detection.qr_scanner import scan_qr_image
from detection.scorer import calculate_risk
from detection.url_checker import analyze_url

api_bp = Blueprint("api", __name__, url_prefix="/api")


def _error_response(message: str, code: str, status_code: int = 400):
    """Return a consistent JSON error payload."""
    return jsonify({"error": code, "message": message, "status": "error"}), status_code


def _try_save_analysis(
    db_target: str,
    user: dict | None,
    analysis_type: str,
    risk_score: int | None,
    risk_level: str | None,
    summary_source: str,
    findings: dict,
    recommendations: list[str],
) -> dict:
    """Persist analysis summary for registered users; skip persistence for guests."""
    if user is None:
        return {"saved": False, "reason": "guest_session_not_persisted"}
    try:
        record_id = save_analysis_record(
            db_target=db_target,
            user_id=user["id"],
            analysis_type=analysis_type,
            risk_score=risk_score,
            risk_level=risk_level,
            summary_source=summary_source,
            findings=findings,
            recommendations=recommendations,
        )
        return {"saved": True, "analysis_id": record_id}
    except DatabaseErrors:
        return {"saved": False, "error": "History persistence unavailable."}


def _full_analysis_response(
    approach_result: dict,
    hooks_result: list[dict],
    scoring: dict,
    llm_result: dict,
) -> dict:
    """Return the complete Approach + Hook + Risk Scoring + optional LLM response."""
    combined_evidence: list[str] = []
    for phrase in approach_result.get("evidence", []):
        if phrase not in combined_evidence:
            combined_evidence.append(phrase)
    for hook in hooks_result:
        for phrase in hook.get("evidence", []):
            if phrase not in combined_evidence:
                combined_evidence.append(phrase)

    detection_methods = ["deterministic_rules"]
    if llm_result.get("used"):
        detection_methods.append(f"llm_{llm_result['provider']}")

    notes = [
        "Approach detection completed.",
        "Hook detection completed.",
        "Deterministic heuristic risk scoring completed.",
    ]
    if llm_result.get("used"):
        notes.append(f"Natural-language summary generated via {llm_result['provider']}.")
    elif llm_result.get("fallback_reason"):
        notes.append(llm_result["fallback_reason"])

    limitations = [
        "Deterministic rules only: ScamLens does not verify sender identity or external threat-intel reputation."
    ]
    lang_limit = (approach_result.get("language_info") or {}).get("limitation")
    if lang_limit:
        limitations.append(lang_limit)

    return {
        "status": "completed",
        "input_type": "message",
        "analysis_type": "message",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "approach": approach_result,
        "hooks": hooks_result,
        "risk_score": scoring["risk_score"],
        "risk_level": scoring["risk_level"],
        "verification_status": scoring["verification_status"],
        "detection_methods": detection_methods,
        "score_breakdown": scoring["score_breakdown"],
        "evidence": combined_evidence,
        "recommendations": scoring["recommendations"],
        "explanation": scoring["explanation"],
        "llm_explanation": llm_result,
        "limitations": limitations,
        "disclaimer": scoring["disclaimer"],
        "notes": notes,
    }


@api_bp.get("/health")
def health_check():
    """Return API, detection engine, and LLM provider status without secrets."""
    config = current_app.config["SCAMLENS_CONFIG"]
    provider_status = get_provider_status(config)
    ollama = provider_status["ollama"]
    configured_provider = provider_status["llm_provider"]
    groq_ready = provider_status["groq_configured"] and bool(config.groq_model)

    if configured_provider == "ollama":
        if ollama["available"]:
            active_provider = "ollama"
            active_model = ollama["model"]
            fallback_active = False
        elif groq_ready:
            active_provider = "groq"
            active_model = config.groq_model
            fallback_active = True
        else:
            active_provider = "rules"
            active_model = None
            fallback_active = True
    elif configured_provider == "groq":
        if groq_ready:
            active_provider = "groq"
            active_model = config.groq_model
            fallback_active = False
        else:
            active_provider = "rules"
            active_model = None
            fallback_active = True
    else:
        active_provider = "rules"
        active_model = None
        fallback_active = not provider_status["llm_provider_supported"]

    db_health = check_db_health(config.db_target)

    return (
        jsonify(
            {
                "status": "ok" if db_health["connected"] else "degraded",
                "service": "ScamLens API",
                "detection_engine": {
                    "status": "ready",
                    "mode": "phase_6_sqlite_unified",
                    "approach": "ready",
                    "hooks": "ready",
                    "risk_scoring": "ready",
                    "url_checker": "ready",
                    "qr_scanner": "ready",
                    "phone_checker": "ready",
                },
                "persistence": db_health,
                "llm_provider": configured_provider,
                "active_provider": active_provider,
                "active_model": active_model,
                "llm_provider_supported": provider_status["llm_provider_supported"],
                "fallback_provider": provider_status["fallback_provider"],
                "llm_fallback_active": fallback_active,
                "groq_configured": provider_status["groq_configured"],
                "ollama_available": ollama["available"],
                "ollama_model": ollama["model"],
                "ollama_model_installed": ollama["model_installed"],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ),
        200,
    )


@api_bp.post("/analyze")
def analyze_message():
    """Validate a message analysis request and run Approach + Hook + Risk Scoring."""
    config = current_app.config["SCAMLENS_CONFIG"]

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response("Request body must be a valid JSON object.", "INVALID_JSON", 400)

    if "text" not in payload or payload["text"] is None:
        return _error_response("The 'text' field is required.", "MISSING_TEXT", 400)

    text = payload["text"]
    if not isinstance(text, str):
        return _error_response("The 'text' field must be a string.", "INVALID_TEXT_TYPE", 400)

    if not text.strip():
        return _error_response("The 'text' field must not be empty.", "EMPTY_TEXT", 400)

    if len(text) > config.max_text_length:
        return _error_response(
            f"Input text exceeds maximum length of {config.max_text_length} characters.",
            "TEXT_TOO_LONG",
            400,
        )

    channel = payload.get("channel", "auto")
    if not isinstance(channel, str) or channel not in config.supported_channels:
        allowed = ", ".join(config.supported_channels)
        return _error_response(f"Unsupported channel. Supported values: {allowed}.", "UNSUPPORTED_CHANNEL", 400)

    approach_result = analyze_approach(text=text, channel=channel)
    hooks_result = detect_hooks(text=text)
    scoring = calculate_risk(approach=approach_result, hooks=hooks_result)
    evaluated_hooks = scoring.get("evaluated_hooks", hooks_result)
    llm_result = generate_llm_explanation(
        text=text,
        approach=approach_result,
        hooks=evaluated_hooks,
        scoring=scoring,
        config=config,
    )
    response_payload = _full_analysis_response(approach_result, evaluated_hooks, scoring, llm_result)
    persistence = _try_save_analysis(
        db_target=config.db_target,
        user=get_authenticated_user(),
        analysis_type="message",
        risk_score=response_payload["risk_score"],
        risk_level=response_payload["risk_level"],
        summary_source=text,
        findings=response_payload,
        recommendations=response_payload["recommendations"],
    )
    response_payload["persistence"] = persistence
    response_payload["analysis_id"] = persistence.get("analysis_id")
    return jsonify(response_payload), 200


@api_bp.post("/check-url")
def check_url_endpoint():
    """Analyse a URL locally without fetching or opening it."""
    config = current_app.config["SCAMLENS_CONFIG"]
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response("Request body must be a valid JSON object.", "INVALID_JSON", 400)

    if "url" not in payload or payload["url"] is None:
        return _error_response("The 'url' field is required.", "MISSING_URL", 400)

    url_value = payload["url"]
    if not isinstance(url_value, str):
        return _error_response("The 'url' field must be a string.", "INVALID_URL_TYPE", 400)

    try:
        result = analyze_url(url_value)
    except ValueError as exc:
        return _error_response(str(exc), "INVALID_URL", 400)

    response_payload = {
        "status": "completed",
        "input_type": "url",
        "analysis_type": "url",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **result,
    }
    persistence = _try_save_analysis(
        db_target=config.db_target,
        user=get_authenticated_user(),
        analysis_type="url",
        risk_score=response_payload["risk_score"],
        risk_level=response_payload["risk_level"],
        summary_source=response_payload["normalized_url"],
        findings=response_payload,
        recommendations=response_payload["recommendations"],
    )
    response_payload["persistence"] = persistence
    response_payload["analysis_id"] = persistence.get("analysis_id")
    return jsonify(response_payload), 200


@api_bp.post("/scan-image")
def scan_image_endpoint():
    """Scan an uploaded JPG/PNG/WEBP image in memory for QR codes."""
    config = current_app.config["SCAMLENS_CONFIG"]
    uploaded = request.files.get("image") or request.files.get("file")
    if uploaded is None:
        return _error_response("An image file ('image') is required.", "MISSING_IMAGE", 400)

    raw_bytes = uploaded.read()
    try:
        result = scan_qr_image(raw_bytes, filename=uploaded.filename or "")
    except ValueError as exc:
        msg = str(exc)
        code = "INVALID_IMAGE"
        if "5 MB" in msg:
            code = "IMAGE_TOO_LARGE"
        elif "Unsupported" in msg:
            code = "UNSUPPORTED_IMAGE"
        elif "Corrupted" in msg:
            code = "CORRUPTED_IMAGE"
        return _error_response(msg, code, 400)

    response_payload = {
        "status": "completed",
        "input_type": "qr",
        "analysis_type": "qr",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **result,
    }
    summary_source = (
        f"QR ({result.get('content_type') or 'none'}): {result.get('decoded_content') or 'No QR detected'}"
    )
    persistence = _try_save_analysis(
        db_target=config.db_target,
        user=get_authenticated_user(),
        analysis_type="qr",
        risk_score=response_payload.get("risk_score"),
        risk_level=response_payload.get("risk_level"),
        summary_source=summary_source,
        findings=response_payload,
        recommendations=response_payload.get("recommendations", []),
    )
    response_payload["persistence"] = persistence
    response_payload["analysis_id"] = persistence.get("analysis_id")
    return jsonify(response_payload), 200


@api_bp.post("/check-phone")
def check_phone_endpoint():
    """Validate phone number format and metadata locally."""
    config = current_app.config["SCAMLENS_CONFIG"]
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response("Request body must be a valid JSON object.", "INVALID_JSON", 400)

    if "phone" not in payload or payload["phone"] is None:
        return _error_response("The 'phone' field is required.", "MISSING_PHONE", 400)

    phone_value = payload["phone"]
    if not isinstance(phone_value, str):
        return _error_response("The 'phone' field must be a string.", "INVALID_PHONE_TYPE", 400)

    country = payload.get("country", "IN")
    if not isinstance(country, str):
        return _error_response("The 'country' field must be a string.", "INVALID_COUNTRY", 400)

    try:
        result = check_phone_number(phone_value, country=country)
    except ValueError as exc:
        return _error_response(str(exc), "INVALID_PHONE", 400)

    response_payload = {
        "status": "completed",
        "input_type": "phone",
        "analysis_type": "phone",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **result,
    }
    persistence = _try_save_analysis(
        db_target=config.db_target,
        user=get_authenticated_user(),
        analysis_type="phone",
        risk_score=response_payload["risk_score"],
        risk_level=response_payload["risk_level"],
        summary_source=f"{response_payload['normalized_number']} ({response_payload['country']})",
        findings=response_payload,
        recommendations=response_payload["recommendations"],
    )
    response_payload["persistence"] = persistence
    response_payload["analysis_id"] = persistence.get("analysis_id")
    return jsonify(response_payload), 200


@api_bp.get("/history")
@login_required
def list_history():
    """Return recent analysis history items and aggregate SQLite statistics."""
    config = current_app.config["SCAMLENS_CONFIG"]
    try:
        data = get_history_summary(config.db_target, user_id=g.current_user["id"])
    except DatabaseErrors:
        return _error_response("Unable to read analysis history.", "DATABASE_ERROR", 500)

    return jsonify({"status": "ok", **data}), 200


@api_bp.get("/history/<record_id>")
@login_required
def get_history_item(record_id: str):
    """Return a single analysis record by ID."""
    config = current_app.config["SCAMLENS_CONFIG"]
    try:
        item = get_analysis_by_id(config.db_target, record_id, user_id=g.current_user["id"])
    except DatabaseErrors:
        return _error_response("Unable to read analysis record.", "DATABASE_ERROR", 500)

    if item is None:
        return _error_response("Analysis record not found.", "NOT_FOUND", 404)

    return jsonify({"status": "ok", "item": item}), 200


@api_bp.delete("/history/<record_id>")
@login_required
def delete_history_item(record_id: str):
    """Delete a single analysis record by ID."""
    config = current_app.config["SCAMLENS_CONFIG"]
    try:
        deleted = delete_analysis_by_id(config.db_target, record_id, user_id=g.current_user["id"])
    except DatabaseErrors:
        return _error_response("Unable to delete analysis record.", "DATABASE_ERROR", 500)

    if not deleted:
        return _error_response("Analysis record not found.", "NOT_FOUND", 404)

    return jsonify({"status": "ok", "deleted": True, "id": record_id}), 200


@api_bp.delete("/history")
@login_required
def clear_history_endpoint():
    """Delete all analysis history records."""
    config = current_app.config["SCAMLENS_CONFIG"]
    try:
        count = clear_all_history(config.db_target, user_id=g.current_user["id"])
    except DatabaseErrors:
        return _error_response("Unable to clear analysis history.", "DATABASE_ERROR", 500)

    return jsonify({"status": "ok", "deleted_count": count}), 200
