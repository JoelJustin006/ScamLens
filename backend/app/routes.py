"""API routes for the ScamLens backend."""

from datetime import datetime, timezone
from flask import Blueprint, current_app, jsonify, request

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

    notes = [
        "Approach detection completed.",
        "Hook detection completed.",
        "Deterministic heuristic risk scoring completed.",
    ]
    if llm_result.get("used"):
        notes.append(f"Natural-language summary generated via {llm_result['provider']}.")
    elif llm_result.get("fallback_reason"):
        notes.append(llm_result["fallback_reason"])

    return {
        "status": "completed",
        "input_type": "message",
        "approach": approach_result,
        "hooks": hooks_result,
        "risk_score": scoring["risk_score"],
        "risk_level": scoring["risk_level"],
        "score_breakdown": scoring["score_breakdown"],
        "evidence": combined_evidence,
        "recommendations": scoring["recommendations"],
        "explanation": scoring["explanation"],
        "llm_explanation": llm_result,
        "disclaimer": scoring["disclaimer"],
        "notes": notes,
    }


@api_bp.get("/health")
def health_check():
    """Return API, detection engine, and LLM provider status without secrets."""
    config = current_app.config["SCAMLENS_CONFIG"]
    provider_status = get_provider_status(config)
    ollama = provider_status["ollama"]

    return (
        jsonify(
            {
                "status": "ok",
                "service": "ScamLens API",
                "detection_engine": {
                    "status": "ready",
                    "mode": "phase_5_multi_input",
                    "approach": "ready",
                    "hooks": "ready",
                    "risk_scoring": "ready",
                    "url_checker": "ready",
                    "qr_scanner": "ready",
                    "phone_checker": "ready",
                },
                "llm_provider": provider_status["llm_provider"],
                "llm_provider_supported": provider_status["llm_provider_supported"],
                "fallback_provider": provider_status["fallback_provider"],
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
        return _error_response(
            "Request body must be a valid JSON object.",
            "INVALID_JSON",
            400,
        )

    if "text" not in payload or payload["text"] is None:
        return _error_response(
            "The 'text' field is required.",
            "MISSING_TEXT",
            400,
        )

    text = payload["text"]
    if not isinstance(text, str):
        return _error_response(
            "The 'text' field must be a string.",
            "INVALID_TEXT_TYPE",
            400,
        )

    if not text.strip():
        return _error_response(
            "The 'text' field must not be empty.",
            "EMPTY_TEXT",
            400,
        )

    if len(text) > config.max_text_length:
        return _error_response(
            f"Input text exceeds maximum length of {config.max_text_length} characters.",
            "TEXT_TOO_LONG",
            400,
        )

    channel = payload.get("channel", "auto")
    if not isinstance(channel, str) or channel not in config.supported_channels:
        allowed = ", ".join(config.supported_channels)
        return _error_response(
            f"Unsupported channel. Supported values: {allowed}.",
            "UNSUPPORTED_CHANNEL",
            400,
        )

    approach_result = analyze_approach(text=text, channel=channel)
    hooks_result = detect_hooks(text=text)
    scoring = calculate_risk(approach=approach_result, hooks=hooks_result)
    llm_result = generate_llm_explanation(
        text=text,
        approach=approach_result,
        hooks=hooks_result,
        scoring=scoring,
        config=config,
    )
    return jsonify(_full_analysis_response(approach_result, hooks_result, scoring, llm_result)), 200


@api_bp.post("/check-url")
def check_url_endpoint():
    """Analyse a URL locally without fetching or opening it."""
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

    return jsonify({"status": "completed", "input_type": "url", **result}), 200


@api_bp.post("/scan-image")
def scan_image_endpoint():
    """Scan an uploaded JPG/PNG/WEBP image in memory for QR codes."""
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

    return jsonify({"status": "completed", "input_type": "qr", **result}), 200


@api_bp.post("/check-phone")
def check_phone_endpoint():
    """Validate phone number format and metadata locally."""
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

    return jsonify({"status": "completed", "input_type": "phone", **result}), 200
