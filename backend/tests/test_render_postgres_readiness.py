"""Unit tests for Render deployment readiness and dual SQLite/PostgreSQL support."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from app import create_app
from app.config import load_config
from app.database import _exec, check_db_health, is_postgres_target


class TestRenderPostgresReadiness(unittest.TestCase):
    def test_config_normalizes_postgres_url_and_defaults_origins(self) -> None:
        with patch.dict(
            os.environ,
            {
                "DATABASE_URL": "postgres://user:pass@ep-cool-123.us-east-2.aws.neon.tech/neondb?sslmode=require",
                "SESSION_COOKIE_SAMESITE": "None",
                "SESSION_COOKIE_SECURE": "true",
            },
            clear=False,
        ):
            cfg = load_config()
            self.assertTrue(cfg.database_url.startswith("postgresql://"))
            self.assertEqual(cfg.db_target, cfg.database_url)
            self.assertTrue(is_postgres_target(cfg.db_target))
            self.assertEqual(cfg.session_cookie_samesite, "None")
            self.assertTrue(cfg.session_cookie_secure)
            self.assertIn("https://scamlens001.vercel.app", cfg.allowed_origins)

    def test_check_db_health_sqlite_connected(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = str(Path(tmpdir) / "test.db")
            with patch.dict(os.environ, {"SCAMLENS_DB_PATH": db_path, "DATABASE_URL": ""}, clear=False):
                app = create_app()
            result = check_db_health(db_path)
            self.assertEqual(result["backend"], "sqlite")
            self.assertTrue(result["connected"])

            client = app.test_client()
            resp = client.get("/api/health")
            self.assertEqual(resp.status_code, 200)
            payload = resp.get_json()
            self.assertEqual(payload["status"], "ok")
            self.assertEqual(payload["persistence"]["backend"], "sqlite")
            self.assertTrue(payload["persistence"]["connected"])

    def test_check_db_health_postgres_failure_is_graceful(self) -> None:
        pg_url = "postgresql://user:pass@localhost:5432/scamlens"
        with patch("app.database.psycopg2.connect", side_effect=OSError("connection refused")):
            result = check_db_health(pg_url)
        self.assertEqual(result["backend"], "postgresql")
        self.assertFalse(result["connected"])

    def test_health_endpoint_reports_degraded_when_db_unreachable(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = str(Path(tmpdir) / "test.db")
            with patch.dict(os.environ, {"SCAMLENS_DB_PATH": db_path, "DATABASE_URL": ""}, clear=False):
                app = create_app()
            client = app.test_client()
            with patch(
                "app.routes.check_db_health",
                return_value={"backend": "postgresql", "connected": False},
            ):
                resp = client.get("/api/health")
            payload = resp.get_json()
            self.assertEqual(payload["status"], "degraded")
            self.assertEqual(payload["persistence"]["backend"], "postgresql")
            self.assertFalse(payload["persistence"]["connected"])

    def test_exec_translates_sqlite_placeholders_to_postgres(self) -> None:
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor

        _exec(
            mock_conn,
            True,
            "SELECT id FROM users WHERE email = ? AND id = ?",
            ("a@b.com", "u1"),
        )
        mock_cursor.execute.assert_called_once_with(
            "SELECT id FROM users WHERE email = %s AND id = %s",
            ("a@b.com", "u1"),
        )

    def test_cors_allows_vercel_origin_with_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = str(Path(tmpdir) / "test.db")
            with patch.dict(os.environ, {"SCAMLENS_DB_PATH": db_path, "DATABASE_URL": ""}, clear=False):
                app = create_app()
            client = app.test_client()
            resp = client.get(
                "/api/health",
                headers={"Origin": "https://scamlens001.vercel.app"},
            )
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(
                resp.headers.get("Access-Control-Allow-Origin"),
                "https://scamlens001.vercel.app",
            )
            self.assertEqual(
                resp.headers.get("Access-Control-Allow-Credentials"),
                "true",
            )


if __name__ == "__main__":
    unittest.main()
