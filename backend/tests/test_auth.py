"""Unit and integration tests for ScamLens Phase 6.5 Authentication & User Isolation."""

from contextlib import closing
import os
import sqlite3
import tempfile
import unittest

from app import create_app
from app.config import AppConfig
from app.database import get_user_by_email, init_db


class Phase65AuthTests(unittest.TestCase):
    """Verify registration, login, logout, session security, and user history isolation."""

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "auth_test.db")
        self.session_secret = "test_only_session_secret_do_not_expose"
        self.config = AppConfig(
            llm_provider="rules",
            groq_api_key="",
            groq_model="",
            ollama_base_url="http://localhost:11434",
            ollama_model="qwen2.5:3b",
            frontend_origin="http://localhost:5174",
            db_path=self.db_path,
            session_secret=self.session_secret,
            session_cookie_secure=False,
        )
        self.app = create_app(self.config)
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def _register(self, client, name="Alice Tester", email="alice@example.com", password="Password123"):
        return client.post(
            "/api/auth/register",
            json={
                "full_name": name,
                "email": email,
                "password": password,
                "confirm_password": password,
            },
        )

    def test_1_successful_registration_and_password_hashing(self):
        resp = self._register(self.client)
        self.assertEqual(resp.status_code, 201)
        data = resp.get_json()
        self.assertEqual(data["user"]["email"], "alice@example.com")
        self.assertNotIn("password_hash", str(data))
        self.assertNotIn(self.session_secret, str(data))

        # Verify password is stored hashed in SQLite
        row = get_user_by_email(self.db_path, "alice@example.com")
        self.assertIsNotNone(row)
        self.assertNotEqual(row["password_hash"], "Password123")
        self.assertTrue(len(row["password_hash"]) > 20)

        # Verify cookie security attributes
        set_cookie = resp.headers.get("Set-Cookie", "")
        self.assertIn("HttpOnly", set_cookie)
        self.assertIn("SameSite=Lax", set_cookie)

    def test_2_duplicate_registration_returns_409(self):
        self._register(self.client, email="dup@example.com")
        client2 = self.app.test_client()
        resp = self._register(client2, email="dup@example.com")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.get_json()["error"], "EMAIL_EXISTS")

    def test_3_invalid_email_returns_400(self):
        resp = self._register(self.client, email="not-an-email")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["error"], "INVALID_EMAIL")

    def test_4_weak_password_returns_400(self):
        resp = self._register(self.client, password="short")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["error"], "WEAK_PASSWORD")

    def test_5_successful_login(self):
        self._register(self.client, email="login@example.com", password="Password123")
        fresh = self.app.test_client()
        resp = fresh.post(
            "/api/auth/login",
            json={"email": "login@example.com", "password": "Password123"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["user"]["email"], "login@example.com")

    def test_6_incorrect_password_returns_generic_401(self):
        self._register(self.client, email="wrongpw@example.com", password="Password123")
        fresh = self.app.test_client()
        resp = fresh.post(
            "/api/auth/login",
            json={"email": "wrongpw@example.com", "password": "WrongPassword99"},
        )
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.get_json()["error"], "INVALID_CREDENTIALS")
        self.assertEqual(resp.get_json()["message"], "Invalid email or password.")

    def test_7_logout_invalidates_session(self):
        self._register(self.client)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

        out = self.client.post("/api/auth/logout")
        self.assertEqual(out.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_8_session_validation_me_endpoint(self):
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        self._register(self.client)
        me = self.client.get("/api/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.get_json()["user"]["email"], "alice@example.com")

    def test_9_unauthenticated_dashboard_history_access_returns_401(self):
        self.assertEqual(self.client.get("/api/history").status_code, 401)
        self.assertEqual(self.client.get("/api/history/some-id").status_code, 401)
        self.assertEqual(self.client.delete("/api/history/some-id").status_code, 401)
        self.assertEqual(self.client.delete("/api/history").status_code, 401)

    def test_10_guest_analysis_allowed_without_persistence_and_health_public(self):
        analyze_resp = self.client.post("/api/analyze", json={"text": "Hello", "channel": "sms"})
        self.assertEqual(analyze_resp.status_code, 200)
        self.assertFalse(analyze_resp.get_json()["persistence"]["saved"])
        self.assertEqual(analyze_resp.get_json()["persistence"]["reason"], "guest_session_not_persisted")

        url_resp = self.client.post("/api/check-url", json={"url": "https://example.com"})
        self.assertEqual(url_resp.status_code, 200)
        self.assertFalse(url_resp.get_json()["persistence"]["saved"])

        phone_resp = self.client.post("/api/check-phone", json={"phone": "+919876543210", "country": "IN"})
        self.assertEqual(phone_resp.status_code, 200)
        self.assertFalse(phone_resp.get_json()["persistence"]["saved"])

        # Health remains public
        self.assertEqual(self.client.get("/api/health").status_code, 200)

    def test_11_user_specific_history_isolation(self):
        client_a = self.app.test_client()
        client_b = self.app.test_client()
        self._register(client_a, name="User A", email="a@example.com")
        self._register(client_b, name="User B", email="b@example.com")

        client_a.post("/api/check-url", json={"url": "https://example.com"})
        client_b.post("/api/check-phone", json={"phone": "+919876543210", "country": "IN"})

        hist_a = client_a.get("/api/history").get_json()
        hist_b = client_b.get("/api/history").get_json()

        self.assertEqual(hist_a["stats"]["total"], 1)
        self.assertEqual(hist_a["items"][0]["analysis_type"], "url")
        self.assertEqual(hist_b["stats"]["total"], 1)
        self.assertEqual(hist_b["items"][0]["analysis_type"], "phone")

    def test_12_prevent_retrieving_another_users_report(self):
        client_a = self.app.test_client()
        client_b = self.app.test_client()
        self._register(client_a, name="User A", email="a2@example.com")
        self._register(client_b, name="User B", email="b2@example.com")

        rec_a = client_a.post("/api/check-url", json={"url": "https://example.com"}).get_json()
        record_id = rec_a["persistence"]["analysis_id"]

        self.assertEqual(client_a.get(f"/api/history/{record_id}").status_code, 200)
        self.assertEqual(client_b.get(f"/api/history/{record_id}").status_code, 404)

    def test_13_prevent_deleting_another_users_report(self):
        client_a = self.app.test_client()
        client_b = self.app.test_client()
        self._register(client_a, name="User A", email="a3@example.com")
        self._register(client_b, name="User B", email="b3@example.com")

        rec_a = client_a.post("/api/check-url", json={"url": "https://example.com"}).get_json()
        record_id = rec_a["persistence"]["analysis_id"]

        self.assertEqual(client_b.delete(f"/api/history/{record_id}").status_code, 404)
        self.assertEqual(client_a.get(f"/api/history/{record_id}").status_code, 200)

    def test_14_database_migration_preserves_legacy_records_without_exposing_them(self):
        legacy_db = os.path.join(self.tmp_dir.name, "legacy_phase6.db")
        with closing(sqlite3.connect(legacy_db)) as conn:
            conn.execute(
                """
                CREATE TABLE analyses (
                    id TEXT PRIMARY KEY,
                    analysis_type TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    risk_score INTEGER,
                    risk_level TEXT,
                    sanitized_summary TEXT NOT NULL,
                    findings_json TEXT NOT NULL,
                    recommendations_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                INSERT INTO analyses VALUES (
                    'legacy-1', 'url', '2026-12-05T00:00:00+00:00', 10, 'Low',
                    'https://legacy.example.com', '{}', '[]'
                )
                """
            )
            conn.commit()

        init_db(legacy_db)
        with closing(sqlite3.connect(legacy_db)) as conn:
            cols = {row[1] for row in conn.execute("PRAGMA table_info(analyses)").fetchall()}
            count = conn.execute("SELECT COUNT(*) FROM analyses WHERE id='legacy-1'").fetchone()[0]
        self.assertIn("user_id", cols)
        self.assertEqual(count, 1)

        # Newly registered user must not see legacy record without user_id
        migrated_app = create_app(
            AppConfig(
                llm_provider="rules",
                groq_api_key="",
                groq_model="",
                ollama_base_url="http://localhost:11434",
                ollama_model="qwen2.5:3b",
                frontend_origin="http://localhost:5174",
                db_path=legacy_db,
                session_secret=self.session_secret,
            )
        )
        client = migrated_app.test_client()
        self._register(client, email="newuser@example.com")
        hist = client.get("/api/history").get_json()
        self.assertEqual(hist["stats"]["total"], 0)
        self.assertEqual(client.get("/api/history/legacy-1").status_code, 404)


if __name__ == "__main__":
    unittest.main()
