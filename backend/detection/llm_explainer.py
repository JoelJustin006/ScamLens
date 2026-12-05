"""Optional LLM Explanation Integration for ScamLens (Phase 5).

Supports 'rules' (no LLM), 'groq', and 'ollama'.
The deterministic engine remains the sole source of evidence, indicators,
risk_score, and risk_level. LLMs only provide natural-language summaries
and recommendations, with strict PII/secret masking and graceful fallback.
"""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from app.config import AppConfig

_DIGITS_MASK_RE = re.compile(r"\b\d{4,16}\b")
_EMAIL_MASK_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_MASK_RE = re.compile(r"(?:\+?\d[\d\s\-]{7,15}\d)")


def mask_sensitive_text(text: str) -> str:
    """Mask phone numbers, emails, and long numeric codes before LLM prompting."""
    masked = _EMAIL_MASK_RE.sub("[EMAIL_REDACTED]", text)
    masked = _PHONE_MASK_RE.sub("[PHONE_REDACTED]", masked)
    masked = _DIGITS_MASK_RE.sub("[CODE_REDACTED]", masked)
    return masked[:1200]


def _build_prompt(
    masked_text: str,
    approach: dict[str, Any],
    hooks: list[dict[str, Any]],
    scoring: dict[str, Any],
) -> str:
    """Build a concise, grounded prompt constrained to deterministic findings."""
    hook_names = [h.get("name", "") for h in hooks]
    summary_payload = {
        "risk_score": scoring.get("risk_score"),
        "risk_level": scoring.get("risk_level"),
        "channel": approach.get("channel"),
        "claimed_identity": approach.get("claimed_identity"),
        "scam_categories": approach.get("scam_categories", []),
        "requested_actions": approach.get("requested_actions", []),
        "hooks": hook_names,
    }
    return (
        "You are a cybersecurity assistant for ScamLens. Summarize the deterministic findings below "
        "in 2-3 clear sentences explaining why the detected evidence matters and give 2 short protective tips. "
        "Do NOT invent evidence, URLs, or phone reputation. Do NOT claim to verify sender identity or change the risk score.\n\n"
        f"Findings: {json.dumps(summary_payload)}\n"
        f"Masked excerpt: {masked_text}\n\n"
        "Respond in plain text (max 90 words)."
    )


def _call_groq(prompt: str, config: AppConfig, timeout: float = 6.0) -> str:
    """Call Groq Chat Completions API with strict timeout."""
    url = "https://api.groq.com/openai/v1/chat/completions"
    body = json.dumps(
        {
            "model": config.groq_model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "max_tokens": 180,
        }
    ).encode("utf-8")

    req = Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {config.groq_api_key}",
            "Content-Type": "application/json",
        },
    )

    with urlopen(req, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))

    choices = payload.get("choices", [])
    if not choices:
        raise ValueError("Empty choices from Groq.")
    content = choices[0].get("message", {}).get("content", "").strip()
    if not content:
        raise ValueError("Empty content from Groq.")
    return content


def _call_ollama(prompt: str, config: AppConfig, timeout: float = 8.0) -> str:
    """Call local Ollama /api/generate endpoint with strict timeout."""
    url = f"{config.ollama_base_url}/api/generate"
    body = json.dumps(
        {
            "model": config.ollama_model,
            "prompt": prompt,
            "stream": False,
            "options": {"num_predict": 180, "temperature": 0.2},
        }
    ).encode("utf-8")

    req = Request(
        url,
        data=body,
        method="POST",
        headers={"Content-Type": "application/json"},
    )

    with urlopen(req, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))

    content = (payload.get("response") or "").strip()
    if not content:
        raise ValueError("Empty response from Ollama.")
    return content


def generate_llm_explanation(
    text: str,
    approach: dict[str, Any],
    hooks: list[dict[str, Any]],
    scoring: dict[str, Any],
    config: AppConfig,
) -> dict[str, Any]:
    """Attempt optional LLM explanation based on configured provider with rules fallback."""
    provider = config.effective_llm_provider
    if provider == "rules":
        return {"used": False, "provider": "rules", "summary": None, "fallback_reason": None}

    masked_text = mask_sensitive_text(text)
    prompt = _build_prompt(masked_text, approach, hooks, scoring)

    if provider == "groq":
        if not config.groq_configured or not config.groq_model:
            return {
                "used": False,
                "provider": "rules",
                "summary": None,
                "fallback_reason": "Groq API key or model not configured; used rule-based summary.",
            }
        try:
            summary = _call_groq(prompt, config)
            return {"used": True, "provider": "groq", "summary": summary, "fallback_reason": None}
        except (URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
            return {
                "used": False,
                "provider": "rules",
                "summary": None,
                "fallback_reason": "Groq unavailable or timed out; used rule-based summary.",
            }

    if provider == "ollama":
        try:
            summary = _call_ollama(prompt, config)
            return {"used": True, "provider": "ollama", "summary": summary, "fallback_reason": None}
        except (URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
            return {
                "used": False,
                "provider": "rules",
                "summary": None,
                "fallback_reason": "Ollama unavailable or timed out; used rule-based summary.",
            }

    return {"used": False, "provider": "rules", "summary": None, "fallback_reason": None}
