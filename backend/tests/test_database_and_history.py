"""Unit and integration tests for ScamLens Phase 6 SQLite persistence & history API."""

from contextlib import closing
import io
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import qrcode

from app import create_app
from app.config import AppConfig
from app.database import init_db


def _make_qr_bytes(payload: str) -> bytes:
    qr = qrcode.QRCode(border=4, box_size=6)
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class Phase6DatabaseHistoryTests(unittest.TestCase):
    """Verify SQLite persistence, sanitisation, failure handling, and history APIs."""

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_history.db")
        self.config = AppConfig(
            llm_provider="rules",
            groq_api_key="",
            groq_model="",
            ollama_base_url="http://localhost:11434",
            ollama_model="qwen2.5:3b",
            frontend_origin="http://localhost:5174",
            db_path=self.db_path,
        )
        self.app = create_app(self.config)
        self.client = self.app.test_client()
        self.client.post(
            "/api/auth/register",
            json={
                "full_name": "History Tester",
                "email": "history@example.com",
                "password": "Password123",
                "confirm_password": "Password123",
            },
        )

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_1_database_initialisation(self):
        nested_db = os.path.join(self.tmp_dir.name, "sub", "auto.db")
        init_db(nested_db)
        self.assertTrue(os.path.exists(nested_db))
        with closing(sqlite3.connect(nested_db)) as conn:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
        self.assertIn("analyses", tables)

    def test_2_saving_message_analysis(self):
        resp = self.client.post(
            "/api/analyze",
            json={"text": "HDFC Bank KYC expired, share OTP immediately.", "channel": "sms"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["persistence"]["saved"])
        self.assertTrue(data["persistence"]["analysis_id"])

    def test_3_saving_url_analysis(self):
        resp = self.client.post(
            "/api/check-url",
            json={"url": "https://paypa1-secure.xyz/login"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["persistence"]["saved"])

    def test_4_saving_qr_analysis_preserves_type_without_image_binary(self):
        qr_bytes = _make_qr_bytes("https://bit.ly/qr-test")
        resp = self.client.post(
            "/api/scan-image",
            data={"image": (io.BytesIO(qr_bytes), "test_qr.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["persistence"]["saved"])
        record_id = data["persistence"]["analysis_id"]

        detail = self.client.get(f"/api/history/{record_id}").get_json()["item"]
        self.assertEqual(detail["analysis_type"], "qr")
        self.assertEqual(detail["findings"]["content_type"], "url")
        self.assertNotIn("image_bytes", str(detail))

    def test_5_saving_phone_analysis(self):
        resp = self.client.post(
            "/api/check-phone",
            json={"phone": "+919876543210", "country": "IN"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.get_json()["persistence"]["saved"])

    def test_6_retrieving_history(self):
        self.client.post("/api/check-url", json={"url": "https://example.com"})
        self.client.post("/api/check-phone", json={"phone": "+919876543210", "country": "IN"})

        resp = self.client.get("/api/history")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["stats"]["total"], 2)
        self.assertEqual(len(data["items"]), 2)

    def test_7_retrieving_individual_record_and_404(self):
        post_resp = self.client.post("/api/check-url", json={"url": "https://example.com"})
        record_id = post_resp.get_json()["persistence"]["analysis_id"]

        resp = self.client.get(f"/api/history/{record_id}")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["item"]["id"], record_id)

        missing = self.client.get("/api/history/non-existent-id")
        self.assertEqual(missing.status_code, 404)

    def test_8_deleting_one_record(self):
        post_resp = self.client.post("/api/check-url", json={"url": "https://example.com"})
        record_id = post_resp.get_json()["persistence"]["analysis_id"]

        del_resp = self.client.delete(f"/api/history/{record_id}")
        self.assertEqual(del_resp.status_code, 200)
        self.assertTrue(del_resp.get_json()["deleted"])

        get_resp = self.client.get(f"/api/history/{record_id}")
        self.assertEqual(get_resp.status_code, 404)

    def test_9_clearing_history(self):
        self.client.post("/api/check-url", json={"url": "https://example.com"})
        self.client.post("/api/check-phone", json={"phone": "+919876543210", "country": "IN"})

        clr_resp = self.client.delete("/api/history")
        self.assertEqual(clr_resp.status_code, 200)
        self.assertEqual(clr_resp.get_json()["deleted_count"], 2)

        hist = self.client.get("/api/history").get_json()
        self.assertEqual(hist["stats"]["total"], 0)
        self.assertEqual(hist["items"], [])

    def test_10_sensitive_data_sanitisation(self):
        resp = self.client.post(
            "/api/analyze",
            json={
                "text": "My password is MySecretPass123, OTP is 849201, email victim@example.com, phone +919876543210.",
                "channel": "sms",
            },
        )
        record_id = resp.get_json()["persistence"]["analysis_id"]
        item = self.client.get(f"/api/history/{record_id}").get_json()["item"]
        serialized = str(item)
        self.assertNotIn("MySecretPass123", serialized)
        self.assertNotIn("849201", serialized)
        self.assertNotIn("victim@example.com", serialized)
        self.assertNotIn("9876543210", serialized)

    @patch("app.routes.save_analysis_record")
    def test_11_database_write_failure_does_not_crash_pipeline(self, mock_save):
        mock_save.side_effect = sqlite3.OperationalError("disk I/O error")
        resp = self.client.post(
            "/api/analyze",
            json={"text": "Urgent: verify your bank account now.", "channel": "sms"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "completed")
        self.assertFalse(data["persistence"]["saved"])
        self.assertIn("unavailable", data["persistence"]["error"].lower())

    def test_12_dashboard_api_integration_stats_and_provider_status(self):
        self.client.post("/api/analyze", json={"text": "Urgent: HDFC Bank KYC expired, share OTP!", "channel": "sms"})
        self.client.post("/api/check-url", json={"url": "https://paypa1-secure.xyz/login"})

        hist = self.client.get("/api/history").get_json()
        self.assertEqual(hist["stats"]["total"], 2)
        self.assertEqual(hist["stats"]["by_type"]["message"], 1)
        self.assertEqual(hist["stats"]["by_type"]["url"], 1)
        self.assertEqual(hist["stats"]["by_type"]["qr"], 0)
        self.assertEqual(hist["stats"]["by_type"]["phone"], 0)

        health = self.client.get("/api/health").get_json()
        self.assertEqual(health["persistence"]["backend"], "sqlite")
        self.assertIn("llm_fallback_active", health)
        self.assertIn("groq_configured", health)


if __name__ == "__main__":
    unittest.main()
