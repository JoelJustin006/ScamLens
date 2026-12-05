"""LLM provider availability checks for Phase 2 (no inference executed)."""

import json
from urllib.error import URLError
from urllib.request import Request, urlopen

from app.config import AppConfig


def check_groq_availability(config: AppConfig) -> dict:
    """Check whether Groq credentials are configured without making network calls."""
    return {
        "configured": config.groq_configured,
        "model_configured": bool(config.groq_model),
    }


def _is_model_installed(installed_names: list[str], target_model: str) -> bool:
    """Match configured Ollama model name against installed model tags."""
    if not target_model:
        return False
    if target_model in installed_names:
        return True
    if ":" not in target_model:
        return any(name.split(":")[0] == target_model for name in installed_names)
    return False


def check_ollama_availability(config: AppConfig, timeout: float = 1.5) -> dict:
    """Check Ollama service reachability and whether the configured model is installed."""
    url = f"{config.ollama_base_url}/api/tags"
    req = Request(url, method="GET")

    try:
        with urlopen(req, timeout=timeout) as response:
            if response.status != 200:
                return {
                    "available": False,
                    "model": config.ollama_model,
                    "model_installed": False,
                }
            payload = json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
        return {
            "available": False,
            "model": config.ollama_model,
            "model_installed": False,
        }

    models = payload.get("models", []) if isinstance(payload, dict) else []
    installed_names = [
        item.get("name", "")
        for item in models
        if isinstance(item, dict) and isinstance(item.get("name"), str)
    ]

    return {
        "available": True,
        "model": config.ollama_model,
        "model_installed": _is_model_installed(installed_names, config.ollama_model),
    }


def get_provider_status(config: AppConfig) -> dict:
    """Aggregate provider configuration and availability without exposing secrets."""
    groq_status = check_groq_availability(config)
    ollama_status = check_ollama_availability(config)

    return {
        "llm_provider": config.llm_provider,
        "llm_provider_supported": config.is_supported_llm_provider,
        "fallback_provider": "rules",
        "groq_configured": groq_status["configured"],
        "ollama": ollama_status,
    }
