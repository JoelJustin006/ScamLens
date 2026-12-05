"""Unit and integration tests for ScamLens Phase 5 (URL, QR, Phone, LLM)."""

import io
import json
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import URLError

from PIL import Image
import qrcode

from app.config import AppConfig
from detection.llm_explainer import generate_llm_explanation, mask_sensitive_text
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


def _make_qr_bytes(payload: str, fmt: str = "PNG") -> bytes:
    qr = qrcode.QRCode(border=4, box_size=8)
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


class UrlCheckerTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir, _app, self.client = make_test_app_and_client()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_valid_ordinary_https_url(self):
        resp = self.client.post("/api/check-url", json={"url": "https://example.com/about"})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["input_type"], "url")
        self.assertEqual(data["risk_score"], 0)
        self.assertEqual(data["risk_level"], "Low")

    def test_http_url_is_not_labeled_malicious_solely_for_http(self):
        resp = self.client.post("/api/check-url", json={"url": "http://example.com"})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["risk_score"], 5)
        self.assertEqual(data["risk_level"], "Low")
        self.assertTrue(any("HTTP" in item for item in data["limitations"]))

    def test_ip_based_url(self):
        resp = self.client.post("/api/check-url", json={"url": "http://192.168.1.50:8080/login"})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        names = {i["name"] for i in data["indicators"]}
        self.assertIn("IP-address-based URL", names)
        self.assertIn("Unusual network port", names)
        self.assertGreaterEqual(data["risk_score"], 40)

    def test_url_shortener(self):
        resp = self.client.post("/api/check-url", json={"url": "https://bit.ly/kyc-update"})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        names = {i["name"] for i in data["indicators"]}
        self.assertIn("URL shortener", names)

    def test_lookalike_domain(self):
        resp = self.client.post("/api/check-url", json={"url": "https://paypa1-secure.xyz/login"})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        names = {i["name"] for i in data["indicators"]}
        self.assertIn("Lookalike or misspelled brand domain", names)
        self.assertGreaterEqual(data["risk_score"], 25)

    def test_malformed_url_returns_400(self):
        resp = self.client.post("/api/check-url", json={"url": "not a valid url"})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["error"], "INVALID_URL")

    def test_missing_url_returns_400(self):
        resp = self.client.post("/api/check-url", json={})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["error"], "MISSING_URL")


class QrScannerTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir, _app, self.client = make_test_app_and_client()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_valid_qr_containing_url(self):
        qr_bytes = _make_qr_bytes("https://bit.ly/hdfc-kyc-check")
        resp = self.client.post(
            "/api/scan-image",
            data={"image": (io.BytesIO(qr_bytes), "qr.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["qr_detected"])
        self.assertEqual(data["content_type"], "url")
        self.assertIsNotNone(data["url_analysis"])
        self.assertIsNotNone(data["risk_score"])

    def test_valid_qr_containing_plain_text(self):
        qr_bytes = _make_qr_bytes("Welcome to ScamLens Hackathon")
        resp = self.client.post(
            "/api/scan-image",
            data={"image": (io.BytesIO(qr_bytes), "text_qr.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["qr_detected"])
        self.assertEqual(data["content_type"], "plain_text")
        self.assertEqual(data["decoded_content"], "Welcome to ScamLens Hackathon")

    def test_image_without_qr(self):
        buf = io.BytesIO()
        Image.new("RGB", (200, 200), color=(255, 255, 255)).save(buf, format="PNG")
        resp = self.client.post(
            "/api/scan-image",
            data={"image": (io.BytesIO(buf.getvalue()), "blank.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertFalse(data["qr_detected"])
        self.assertEqual(data["scan_status"], "no_qr_detected")

    def test_unsupported_file_type_returns_400(self):
        resp = self.client.post(
            "/api/scan-image",
            data={"image": (io.BytesIO(b"not an image"), "notes.txt")},
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["error"], "UNSUPPORTED_IMAGE")

    def test_oversized_image_returns_400(self):
        oversized = b"0" * (5 * 1024 * 1024 + 1)
        resp = self.client.post(
            "/api/scan-image",
            data={"image": (io.BytesIO(oversized), "big.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["error"], "IMAGE_TOO_LARGE")

    def test_corrupted_image_returns_400(self):
        resp = self.client.post(
            "/api/scan-image",
            data={"image": (io.BytesIO(b"\x89PNG\r\n\x1a\ncorrupted"), "bad.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["error"], "CORRUPTED_IMAGE")


class PhoneCheckerTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir, _app, self.client = make_test_app_and_client()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_valid_indian_number(self):
        resp = self.client.post("/api/check-phone", json={"phone": "+919876543210", "country": "IN"})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["format_validation"]["is_valid"])
        self.assertEqual(data["detected_region"], "IN")
        self.assertEqual(data["risk_level"], "Low")

    def test_invalid_number(self):
        resp = self.client.post("/api/check-phone", json={"phone": "abc-not-a-phone", "country": "IN"})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertFalse(data["format_validation"]["is_valid"])
        self.assertGreater(data["risk_score"], 0)

    def test_incorrect_length(self):
        resp = self.client.post("/api/check-phone", json={"phone": "+9198765", "country": "IN"})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertFalse(data["format_validation"]["is_possible"])
        names = {i["name"] for i in data["indicators"]}
        self.assertIn("Malformed number length", names)

    def test_international_number_mismatch_with_selected_country(self):
        resp = self.client.post("/api/check-phone", json={"phone": "+14155552671", "country": "IN"})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["detected_region"], "US")
        names = {i["name"] for i in data["indicators"]}
        self.assertIn("Unexpected country code", names)

    def test_empty_number_returns_400(self):
        resp = self.client.post("/api/check-phone", json={"phone": "   ", "country": "IN"})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["error"], "INVALID_PHONE")

    def test_repeated_digit_pattern(self):
        resp = self.client.post("/api/check-phone", json={"phone": "+919999999999", "country": "IN"})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        names = {i["name"] for i in data["indicators"]}
        self.assertIn("Repeated digit pattern", names)


class LlmExplainerTests(unittest.TestCase):
    def setUp(self):
        self.approach = {"channel": "SMS", "claimed_identity": "Bank", "scam_categories": ["KYC/banking fraud"], "requested_actions": ["OTP"]}
        self.hooks = [{"name": "Urgency and deadlines"}]
        self.scoring = {"risk_score": 55, "risk_level": "High"}

    def test_rules_only_mode(self):
        res = generate_llm_explanation("Share OTP 123456", self.approach, self.hooks, self.scoring, _make_config(llm_provider="rules"))
        self.assertFalse(res["used"])
        self.assertEqual(res["provider"], "rules")

    def test_missing_groq_key_falls_back(self):
        res = generate_llm_explanation("Share OTP", self.approach, self.hooks, self.scoring, _make_config(llm_provider="groq", groq_api_key=""))
        self.assertFalse(res["used"])
        self.assertEqual(res["provider"], "rules")
        self.assertIn("not configured", res["fallback_reason"])

    @patch("detection.llm_explainer.urlopen")
    def test_groq_timeout_falls_back(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError("timed out")
        cfg = _make_config(llm_provider="groq", groq_api_key="gsk_test", groq_model="llama-3.1-8b-instant")
        res = generate_llm_explanation("Share OTP", self.approach, self.hooks, self.scoring, cfg)
        self.assertFalse(res["used"])
        self.assertEqual(res["provider"], "rules")

    @patch("detection.llm_explainer.urlopen")
    def test_ollama_unavailable_falls_back(self, mock_urlopen):
        mock_urlopen.side_effect = URLError("Connection refused")
        res = generate_llm_explanation("Share OTP", self.approach, self.hooks, self.scoring, _make_config(llm_provider="ollama"))
        self.assertFalse(res["used"])
        self.assertEqual(res["provider"], "rules")

    @patch("detection.llm_explainer.urlopen")
    def test_ollama_timeout_falls_back(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError("timed out")
        res = generate_llm_explanation("Share OTP", self.approach, self.hooks, self.scoring, _make_config(llm_provider="ollama"))
        self.assertFalse(res["used"])
        self.assertEqual(res["provider"], "rules")

    @patch("detection.llm_explainer.urlopen")
    def test_successful_ollama_response_and_pii_masking(self, mock_urlopen):
        fake_resp = MagicMock()
        fake_resp.read.return_value = json.dumps({"response": "This message pressures you for an OTP. Verify with your bank directly."}).encode("utf-8")
        fake_resp.__enter__.return_value = fake_resp
        mock_urlopen.return_value = fake_resp

        masked = mask_sensitive_text("Call +919876543210 or email user@example.com with OTP 123456")
        self.assertNotIn("9876543210", masked)
        self.assertNotIn("user@example.com", masked)
        self.assertNotIn("123456", masked)

        res = generate_llm_explanation("Share OTP 123456", self.approach, self.hooks, self.scoring, _make_config(llm_provider="ollama"))
        self.assertTrue(res["used"])
        self.assertEqual(res["provider"], "ollama")
        self.assertIn("Verify with your bank", res["summary"])


if __name__ == "__main__":
    unittest.main()
