"""Phase 7 tests: Guest access vs Registered-user persistence and history permissions."""

from contextlib import closing
import io
import os
import sqlite3
import tempfile
import unittest

import qrcode

from app import create_app
from app.config import AppConfig


def _make_qr_bytes(payload: str) -> bytes:
    qr = qrcode.QRCode(border=4, box_size=6)
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class Phase7GuestAndRegisteredTests(unittest.TestCase):
    """Verify guest checking permissions, non-persistence, and registered isolation."""

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "phase7.db")
        self.config = AppConfig(
            llm_provider="rules",
            groq_api_key="",
            groq_model="",
            ollama_base_url="http://localhost:11434",
            ollama_model="qwen2.5:3b",
            frontend_origin="http://localhost:5174",
            db_path=self.db_path,
            session_secret="phase7-test-secret",
        )
        self.app = create_app(self.config)
        self.guest = self.app.test_client()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def _register(self, client, name, email):
        return client.post(
            "/api/auth/register",
            json={
                "full_name": name,
                "email": email,
                "password": "Password123",
                "confirm_password": "Password123",
            },
        )

    def test_guest_can_use_all_four_tools_without_persistence(self):
        # 1. Message
        msg = self.guest.post(
            "/api/analyze",
            json={"text": "HDFC Bank KYC expired! Share OTP immediately.", "channel": "sms"},
        )
        self.assertEqual(msg.status_code, 200)
        msg_data = msg.get_json()
        self.assertGreaterEqual(msg_data["risk_score"], 50)
        self.assertEqual(msg_data["persistence"], {"saved": False, "reason": "guest_session_not_persisted"})

        # 2. URL
        url = self.guest.post("/api/check-url", json={"url": "https://paypa1-secure.xyz/login"})
        self.assertEqual(url.status_code, 200)
        self.assertEqual(url.get_json()["persistence"], {"saved": False, "reason": "guest_session_not_persisted"})

        # 3. QR
        qr_bytes = _make_qr_bytes("https://bit.ly/guest-qr")
        qr_resp = self.guest.post(
            "/api/scan-image",
            data={"image": (io.BytesIO(qr_bytes), "guest.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(qr_resp.status_code, 200)
        qr_data = qr_resp.get_json()
        self.assertTrue(qr_data["qr_detected"])
        self.assertEqual(qr_data["persistence"], {"saved": False, "reason": "guest_session_not_persisted"})

        # 4. Phone
        phone = self.guest.post("/api/check-phone", json={"phone": "+919876543210", "country": "IN"})
        self.assertEqual(phone.status_code, 200)
        self.assertEqual(phone.get_json()["persistence"], {"saved": False, "reason": "guest_session_not_persisted"})

        # Verify zero rows persisted in SQLite
        with closing(sqlite3.connect(self.db_path)) as conn:
            count = conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
        self.assertEqual(count, 0)

    def test_guest_cannot_access_or_delete_history(self):
        self.assertEqual(self.guest.get("/api/history").status_code, 401)
        self.assertEqual(self.guest.get("/api/history/abc").status_code, 401)
        self.assertEqual(self.guest.delete("/api/history/abc").status_code, 401)
        self.assertEqual(self.guest.delete("/api/history").status_code, 401)

    def test_registered_user_all_four_tools_saved_and_isolated(self):
        user_a = self.app.test_client()
        user_b = self.app.test_client()
        self._register(user_a, "Alice", "alice7@example.com")
        self._register(user_b, "Bob", "bob7@example.com")

        r1 = user_a.post("/api/analyze", json={"text": "Urgent: verify bank OTP", "channel": "sms"}).get_json()
        r2 = user_a.post("/api/check-url", json={"url": "https://example.com"}).get_json()
        r3 = user_a.post(
            "/api/scan-image",
            data={"image": (io.BytesIO(_make_qr_bytes("https://example.com")), "a.png")},
            content_type="multipart/form-data",
        ).get_json()
        r4 = user_a.post("/api/check-phone", json={"phone": "+919876543210", "country": "IN"}).get_json()

        for r in (r1, r2, r3, r4):
            self.assertTrue(r["persistence"]["saved"])
            self.assertTrue(r["persistence"]["analysis_id"])

        hist_a = user_a.get("/api/history").get_json()
        hist_b = user_b.get("/api/history").get_json()
        self.assertEqual(hist_a["stats"]["total"], 4)
        self.assertEqual(hist_b["stats"]["total"], 0)

        # User B cannot delete User A's record
        rec_id = r1["persistence"]["analysis_id"]
        self.assertEqual(user_b.delete(f"/api/history/{rec_id}").status_code, 404)
        self.assertEqual(user_a.get(f"/api/history/{rec_id}").status_code, 200)


if __name__ == "__main__":
    unittest.main()
