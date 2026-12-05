"""Unit tests for ScamLens Phase 2 API endpoints and provider checks."""

import json
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import URLError

from app import create_app
from app.config import AppConfig
from tests.helpers import make_test_app_and_client


def _make_config(**overrides) -> AppConfig:
    defaults = {
        "llm_provider": "rules",
        "groq_api_key": "",
        "groq_model": "",
        "ollama_base_url": "http://localhost:11434",
        "ollama_model": "qwen2.5:3b",
        "frontend_origin": "http://localhost:5174",
    }
    defaults.update(overrides)
    return AppConfig(**defaults)


class ScamLensPhase2ApiTests(unittest.TestCase):
    """Verify /api/health, /api/analyze validation, and provider status behavior."""

    @patch("app.routes.get_provider_status")
    def test_1_health_endpoint_returns_expected_fields(self, mock_status):
        mock_status.return_value = {
            "llm_provider": "rules",
            "llm_provider_supported": True,
            "fallback_provider": "rules",
            "groq_configured": False,
            "ollama": {
                "available": True,
                "model": "qwen2.5:3b",
                "model_installed": True,
            },
        }
        app = create_app(_make_config())
        client = app.test_client()

        resp = client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()

        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["service"], "ScamLens API")
        self.assertEqual(data["detection_engine"]["status"], "ready")
        self.assertEqual(data["llm_provider"], "rules")
        self.assertTrue(data["llm_provider_supported"])
        self.assertIs(data["groq_configured"], False)
        self.assertIs(data["ollama_available"], True)
        self.assertEqual(data["ollama_model"], "qwen2.5:3b")
        self.assertIs(data["ollama_model_installed"], True)
        self.assertIn("timestamp", data)

    def test_2_valid_analysis_request_returns_partial_analysis_contract(self):
        tmp_dir, _app, client = make_test_app_and_client()
        self.addCleanup(tmp_dir.cleanup)

        resp = client.post(
            "/api/analyze",
            json={"text": "Urgent: verify your bank account now.", "channel": "sms"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()

        expected_keys = {
            "status",
            "risk_score",
            "risk_level",
            "approach",
            "hooks",
            "score_breakdown",
            "evidence",
            "recommendations",
            "explanation",
            "disclaimer",
            "notes",
        }
        self.assertTrue(expected_keys.issubset(data.keys()))
        self.assertEqual(data["status"], "completed")
        self.assertIsInstance(data["risk_score"], int)
        self.assertIn(data["risk_level"], {"Low", "Moderate", "High", "Critical"})
        self.assertIsInstance(data["approach"], dict)
        self.assertEqual(data["approach"]["channel"], "SMS")
        self.assertIsInstance(data["hooks"], list)
        self.assertIsInstance(data["score_breakdown"], dict)
        self.assertIsInstance(data["evidence"], list)
        self.assertIsInstance(data["recommendations"], list)
        self.assertIsInstance(data["explanation"], str)
        self.assertIsInstance(data["disclaimer"], str)
        self.assertIsInstance(data["notes"], list)

    def test_3_empty_text_returns_400(self):
        tmp_dir, _app, client = make_test_app_and_client()
        self.addCleanup(tmp_dir.cleanup)

        resp = client.post("/api/analyze", json={"text": "   ", "channel": "auto"})
        self.assertEqual(resp.status_code, 400)
        data = resp.get_json()
        self.assertEqual(data["error"], "EMPTY_TEXT")

    def test_4_missing_text_returns_400(self):
        tmp_dir, _app, client = make_test_app_and_client()
        self.addCleanup(tmp_dir.cleanup)

        resp = client.post("/api/analyze", json={"channel": "auto"})
        self.assertEqual(resp.status_code, 400)
        data = resp.get_json()
        self.assertEqual(data["error"], "MISSING_TEXT")

    def test_5_malformed_json_returns_400(self):
        tmp_dir, _app, client = make_test_app_and_client()
        self.addCleanup(tmp_dir.cleanup)

        resp = client.post(
            "/api/analyze",
            data="{not-valid-json",
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 400)
        data = resp.get_json()
        self.assertEqual(data["error"], "INVALID_JSON")

    def test_6_unsupported_channel_returns_400(self):
        tmp_dir, _app, client = make_test_app_and_client()
        self.addCleanup(tmp_dir.cleanup)

        resp = client.post(
            "/api/analyze",
            json={"text": "Suspicious message", "channel": "carrier_pigeon"},
        )
        self.assertEqual(resp.status_code, 400)
        data = resp.get_json()
        self.assertEqual(data["error"], "UNSUPPORTED_CHANNEL")

    def test_7_oversized_input_returns_400(self):
        tmp_dir, _app, client = make_test_app_and_client()
        self.addCleanup(tmp_dir.cleanup)

        resp = client.post(
            "/api/analyze",
            json={"text": "a" * 10001, "channel": "auto"},
        )
        self.assertEqual(resp.status_code, 400)
        data = resp.get_json()
        self.assertEqual(data["error"], "TEXT_TOO_LONG")

    @patch("app.providers.urlopen")
    def test_8_missing_groq_api_key_reports_false_without_crashing(self, mock_urlopen):
        mock_urlopen.side_effect = URLError("offline")
        app = create_app(_make_config(llm_provider="groq", groq_api_key=""))
        client = app.test_client()

        resp = client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIs(data["groq_configured"], False)
        self.assertEqual(data["llm_provider"], "groq")

    @patch("app.providers.urlopen")
    def test_9_ollama_unavailable_reports_false_without_crashing(self, mock_urlopen):
        mock_urlopen.side_effect = URLError("Connection refused")
        app = create_app(_make_config(llm_provider="ollama"))
        client = app.test_client()

        resp = client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIs(data["ollama_available"], False)
        self.assertIs(data["ollama_model_installed"], False)
        self.assertEqual(data["ollama_model"], "qwen2.5:3b")

    @patch("app.providers.urlopen")
    def test_10_unsupported_llm_provider_reports_status_and_fallback(self, mock_urlopen):
        mock_urlopen.side_effect = URLError("offline")
        app = create_app(_make_config(llm_provider="unknown_provider"))
        client = app.test_client()

        resp = client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["llm_provider"], "unknown_provider")
        self.assertIs(data["llm_provider_supported"], False)
        self.assertEqual(data["fallback_provider"], "rules")

    @patch("app.providers.urlopen")
    def test_groq_secret_never_exposed_and_ollama_model_detected(self, mock_urlopen):
        fake_response = MagicMock()
        fake_response.status = 200
        fake_response.read.return_value = json.dumps(
            {"models": [{"name": "qwen2.5:3b"}, {"name": "llama3.2:3b"}]}
        ).encode("utf-8")
        fake_response.__enter__.return_value = fake_response
        mock_urlopen.return_value = fake_response

        secret_key = "gsk_test_secret_value_should_never_appear"
        app = create_app(_make_config(llm_provider="groq", groq_api_key=secret_key))
        client = app.test_client()

        resp = client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        raw_body = resp.get_data(as_text=True)
        self.assertNotIn(secret_key, raw_body)

        data = resp.get_json()
        self.assertIs(data["groq_configured"], True)
        self.assertIs(data["ollama_available"], True)
        self.assertIs(data["ollama_model_installed"], True)


if __name__ == "__main__":
    unittest.main()
