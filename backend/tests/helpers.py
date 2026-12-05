"""Shared test helpers for authenticating Flask test clients."""

import os
import tempfile

from app import create_app
from app.config import AppConfig


def make_test_app_and_client(**config_overrides):
    """Create a Flask app with an isolated temp DB and an authenticated test client."""
    tmp_dir = tempfile.TemporaryDirectory()
    db_path = os.path.join(tmp_dir.name, "test.db")
    defaults = {
        "llm_provider": "rules",
        "groq_api_key": "",
        "groq_model": "",
        "ollama_base_url": "http://localhost:11434",
        "ollama_model": "qwen2.5:3b",
        "frontend_origin": "http://localhost:5174",
        "db_path": db_path,
        "session_secret": "test-session-secret-key",
    }
    defaults.update(config_overrides)
    app = create_app(AppConfig(**defaults))
    client = app.test_client()
    resp = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test User",
            "email": "testuser@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert resp.status_code == 201, f"Failed to register test user: {resp.get_json()}"
    return tmp_dir, app, client
