"""Dual SQLite (local) and PostgreSQL/Neon (production) persistence for ScamLens.

Stores users, server-managed sessions, and user-scoped sanitised analysis history.
Never stores API keys, raw passwords/OTPs/PINs, or uploaded image binaries.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sqlite3
from typing import Any
import uuid

import psycopg2
from psycopg2.extras import RealDictCursor

DatabaseErrors = (sqlite3.Error, psycopg2.Error, OSError)

_DIGITS_MASK_RE = re.compile(r"\b\d{4,16}\b")
_EMAIL_MASK_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_MASK_RE = re.compile(r"(?:\+?\d[\d\s\-]{7,15}\d)")
_PASSWORD_PHRASE_RE = re.compile(
    r"((?:password|passcode|otp|pin|cvv)\s*(?:is|:|=)\s*)([^\s,;]+)",
    re.IGNORECASE,
)


def is_postgres_target(db_target: str) -> bool:
    """Return True when db_target is a PostgreSQL connection URI."""
    return (db_target or "").strip().lower().startswith(("postgresql://", "postgres://"))


def sanitize_text(value: str, max_len: int = 160) -> str:
    """Redact emails, phone numbers, and secret codes/passwords from stored text."""
    cleaned = " ".join((value or "").strip().split())
    cleaned = _PASSWORD_PHRASE_RE.sub(r"\1[REDACTED]", cleaned)
    cleaned = _EMAIL_MASK_RE.sub("[EMAIL_REDACTED]", cleaned)
    cleaned = _PHONE_MASK_RE.sub("[PHONE_REDACTED]", cleaned)
    cleaned = _DIGITS_MASK_RE.sub("[CODE_REDACTED]", cleaned)
    if len(cleaned) > max_len:
        return f"{cleaned[:max_len - 3]}..."
    return cleaned


def _sanitize_nested(obj: Any) -> Any:
    """Recursively sanitize strings inside dict/list findings payloads."""
    if isinstance(obj, str):
        return sanitize_text(obj, max_len=500)
    if isinstance(obj, list):
        return [_sanitize_nested(item) for item in obj]
    if isinstance(obj, dict):
        sanitized: dict[str, Any] = {}
        for key, val in obj.items():
            lower_key = str(key).lower()
            if any(
                secret_key in lower_key
                for secret_key in ("api_key", "secret", "token", "password", "image_bytes")
            ):
                continue
            sanitized[key] = _sanitize_nested(val)
        return sanitized
    return obj


@contextmanager
def _connect(db_target: str):
    """Yield (conn, is_pg) and always close the connection."""
    if is_postgres_target(db_target):
        conn = psycopg2.connect(db_target, connect_timeout=5, cursor_factory=RealDictCursor)
        try:
            yield conn, True
        finally:
            conn.close()
    else:
        conn = sqlite3.connect(db_target, timeout=5.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn, False
        finally:
            conn.close()


def _exec(conn, is_pg: bool, sql: str, params: tuple = ()):
    """Execute a parameterized SQL statement on either SQLite or PostgreSQL."""
    if is_pg:
        pg_sql = sql.replace("?", "%s")
        cur = conn.cursor()
        cur.execute(pg_sql, params)
        return cur
    return conn.execute(sql, params)


def init_db(db_target: str) -> None:
    """Create tables and safely migrate existing schemas if needed."""
    is_pg = is_postgres_target(db_target)
    if not is_pg:
        Path(db_target).parent.mkdir(parents=True, exist_ok=True)

    with _connect(db_target) as (conn, pg):
        _exec(
            conn,
            pg,
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
        )
        _exec(
            conn,
            pg,
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """,
        )
        _exec(
            conn,
            pg,
            """
            CREATE TABLE IF NOT EXISTS analyses (
                id TEXT PRIMARY KEY,
                user_id TEXT,
                analysis_type TEXT NOT NULL,
                created_at TEXT NOT NULL,
                risk_score INTEGER,
                risk_level TEXT,
                sanitized_summary TEXT NOT NULL,
                findings_json TEXT NOT NULL,
                recommendations_json TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
            """,
        )

        # Safe migration for pre-existing Phase 6 SQLite databases missing user_id.
        if not pg:
            existing_cols = {
                row["name"]
                for row in _exec(conn, False, "PRAGMA table_info(analyses)").fetchall()
            }
            if "user_id" not in existing_cols:
                _exec(
                    conn,
                    False,
                    "ALTER TABLE analyses ADD COLUMN user_id TEXT REFERENCES users(id)",
                )

        _exec(
            conn,
            pg,
            "CREATE INDEX IF NOT EXISTS idx_analyses_user_created ON analyses(user_id, created_at DESC)",
        )
        _exec(
            conn,
            pg,
            "CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id)",
        )
        conn.commit()


def check_db_health(db_target: str) -> dict[str, Any]:
    """Verify live database connectivity without exposing credentials or paths."""
    backend = "postgresql" if is_postgres_target(db_target) else "sqlite"
    try:
        with _connect(db_target) as (conn, pg):
            _exec(conn, pg, "SELECT 1").fetchone()
        return {"backend": backend, "connected": True}
    except DatabaseErrors:
        return {"backend": backend, "connected": False}


# ---------------------------------------------------------------------------
# User & Server-Managed Session Operations
# ---------------------------------------------------------------------------

def create_user(db_target: str, full_name: str, email: str, password_hash: str) -> dict[str, Any]:
    """Insert a new user and return public user fields (never password_hash)."""
    user_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    normalized_email = email.strip().lower()

    with _connect(db_target) as (conn, pg):
        _exec(
            conn,
            pg,
            """
            INSERT INTO users (id, full_name, email, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, full_name.strip(), normalized_email, password_hash, created_at),
        )
        conn.commit()

    return {
        "id": user_id,
        "full_name": full_name.strip(),
        "email": normalized_email,
        "created_at": created_at,
    }


def get_user_by_email(db_target: str, email: str) -> dict[str, Any] | None:
    """Fetch user row by normalized email (internal auth use only)."""
    normalized_email = email.strip().lower()
    with _connect(db_target) as (conn, pg):
        row = _exec(
            conn,
            pg,
            "SELECT id, full_name, email, password_hash, created_at FROM users WHERE email = ?",
            (normalized_email,),
        ).fetchone()
    return dict(row) if row is not None else None


def create_session(db_target: str, user_id: str, lifetime_hours: int = 24) -> str:
    """Create a server-managed session record and return its session ID."""
    session_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    expires_at = (now + timedelta(hours=lifetime_hours)).isoformat()

    with _connect(db_target) as (conn, pg):
        _exec(
            conn,
            pg,
            """
            INSERT INTO sessions (id, user_id, expires_at, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, user_id, expires_at, now.isoformat()),
        )
        conn.commit()
    return session_id


def get_valid_session_user(db_target: str, session_id: str) -> dict[str, Any] | None:
    """Return public user info if session_id exists and is not expired."""
    if not session_id:
        return None

    with _connect(db_target) as (conn, pg):
        row = _exec(
            conn,
            pg,
            """
            SELECT s.id AS session_id, s.expires_at,
                   u.id AS user_id, u.full_name, u.email, u.created_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.id = ?
            """,
            (session_id,),
        ).fetchone()

        if row is None:
            return None

        expires_at = datetime.fromisoformat(row["expires_at"])
        if expires_at <= datetime.now(timezone.utc):
            _exec(conn, pg, "DELETE FROM sessions WHERE id = ?", (session_id,))
            conn.commit()
            return None

    return {
        "id": row["user_id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "created_at": row["created_at"],
    }


def delete_session(db_target: str, session_id: str) -> None:
    """Invalidate a server-managed session on logout."""
    if not session_id:
        return
    with _connect(db_target) as (conn, pg):
        _exec(conn, pg, "DELETE FROM sessions WHERE id = ?", (session_id,))
        conn.commit()


# ---------------------------------------------------------------------------
# User-Scoped Analysis History Operations
# ---------------------------------------------------------------------------

def save_analysis_record(
    db_target: str,
    user_id: str,
    analysis_type: str,
    risk_score: int | None,
    risk_level: str | None,
    summary_source: str,
    findings: dict[str, Any],
    recommendations: list[str],
) -> str:
    """Persist a sanitized analysis record owned by user_id and return its ID."""
    record_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    sanitized_summary = sanitize_text(summary_source, max_len=160)
    sanitized_findings = _sanitize_nested(findings)
    sanitized_recs = [sanitize_text(r, max_len=300) for r in (recommendations or [])]

    with _connect(db_target) as (conn, pg):
        _exec(
            conn,
            pg,
            """
            INSERT INTO analyses (
                id,
                user_id,
                analysis_type,
                created_at,
                risk_score,
                risk_level,
                sanitized_summary,
                findings_json,
                recommendations_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record_id,
                user_id,
                analysis_type,
                created_at,
                risk_score,
                risk_level,
                sanitized_summary,
                json.dumps(sanitized_findings),
                json.dumps(sanitized_recs),
            ),
        )
        conn.commit()
    return record_id


def _row_to_dict(row: Any, include_findings: bool = False) -> dict[str, Any]:
    item = {
        "id": row["id"],
        "analysis_type": row["analysis_type"],
        "created_at": row["created_at"],
        "risk_score": row["risk_score"],
        "risk_level": row["risk_level"],
        "sanitized_summary": row["sanitized_summary"],
        "recommendations": json.loads(row["recommendations_json"] or "[]"),
    }
    if include_findings:
        item["findings"] = json.loads(row["findings_json"] or "{}")
    return item


def get_history_summary(db_target: str, user_id: str, limit: int = 50) -> dict[str, Any]:
    """Return recent analysis history items and statistics scoped strictly to user_id."""
    with _connect(db_target) as (conn, pg):
        rows = _exec(
            conn,
            pg,
            """
            SELECT id, analysis_type, created_at, risk_score, risk_level,
                   sanitized_summary, findings_json, recommendations_json
            FROM analyses
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()

        total_row = _exec(
            conn,
            pg,
            "SELECT COUNT(*) AS cnt FROM analyses WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        total = int(total_row["cnt"]) if total_row else 0

        risk_rows = _exec(
            conn,
            pg,
            """
            SELECT COALESCE(risk_level, 'Unscored') AS lvl, COUNT(*) AS cnt
            FROM analyses
            WHERE user_id = ?
            GROUP BY lvl
            """,
            (user_id,),
        ).fetchall()
        type_rows = _exec(
            conn,
            pg,
            """
            SELECT analysis_type, COUNT(*) AS cnt
            FROM analyses
            WHERE user_id = ?
            GROUP BY analysis_type
            """,
            (user_id,),
        ).fetchall()

    by_risk_level = {"Critical": 0, "High": 0, "Moderate": 0, "Low": 0, "Unscored": 0}
    for r in risk_rows:
        lvl = r["lvl"]
        by_risk_level[lvl] = int(r["cnt"])

    by_type = {"message": 0, "url": 0, "qr": 0, "phone": 0}
    for r in type_rows:
        t = r["analysis_type"]
        by_type[t] = int(r["cnt"])

    return {
        "items": [_row_to_dict(row, include_findings=False) for row in rows],
        "stats": {
            "total": total,
            "by_risk_level": by_risk_level,
            "by_type": by_type,
        },
    }


def get_analysis_by_id(db_target: str, record_id: str, user_id: str) -> dict[str, Any] | None:
    """Retrieve a single analysis record only if owned by user_id."""
    with _connect(db_target) as (conn, pg):
        row = _exec(
            conn,
            pg,
            """
            SELECT id, analysis_type, created_at, risk_score, risk_level,
                   sanitized_summary, findings_json, recommendations_json
            FROM analyses
            WHERE id = ? AND user_id = ?
            """,
            (record_id, user_id),
        ).fetchone()
    if row is None:
        return None
    return _row_to_dict(row, include_findings=True)


def delete_analysis_by_id(db_target: str, record_id: str, user_id: str) -> bool:
    """Delete a single analysis record only if owned by user_id."""
    with _connect(db_target) as (conn, pg):
        cursor = _exec(
            conn,
            pg,
            "DELETE FROM analyses WHERE id = ? AND user_id = ?",
            (record_id, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0


def clear_all_history(db_target: str, user_id: str) -> int:
    """Delete all analysis records owned by user_id."""
    with _connect(db_target) as (conn, pg):
        cursor = _exec(conn, pg, "DELETE FROM analyses WHERE user_id = ?", (user_id,))
        conn.commit()
        return int(cursor.rowcount)


# ---------------------------------------------------------------------------
# Account Management Operations
# ---------------------------------------------------------------------------

def get_user_by_id(db_target: str, user_id: str) -> dict[str, Any] | None:
    """Return public user fields by ID (never password_hash)."""
    with _connect(db_target) as (conn, pg):
        row = _exec(
            conn,
            pg,
            "SELECT id, full_name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row is not None else None


def get_user_with_hash_by_id(db_target: str, user_id: str) -> dict[str, Any] | None:
    """Return user row including password_hash for internal verification."""
    with _connect(db_target) as (conn, pg):
        row = _exec(
            conn,
            pg,
            "SELECT id, full_name, email, password_hash, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row is not None else None


def update_user_profile(db_target: str, user_id: str, full_name: str) -> dict[str, Any] | None:
    """Update full_name for user_id and return updated public user fields."""
    cleaned_name = full_name.strip()
    with _connect(db_target) as (conn, pg):
        cursor = _exec(
            conn,
            pg,
            "UPDATE users SET full_name = ? WHERE id = ?",
            (cleaned_name, user_id),
        )
        conn.commit()
        if cursor.rowcount == 0:
            return None
    return get_user_by_id(db_target, user_id)


def update_user_password(db_target: str, user_id: str, new_password_hash: str) -> bool:
    """Update password_hash for user_id."""
    with _connect(db_target) as (conn, pg):
        cursor = _exec(
            conn,
            pg,
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (new_password_hash, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0


def revoke_all_sessions(db_target: str, user_id: str) -> int:
    """Revoke all active sessions belonging to user_id."""
    with _connect(db_target) as (conn, pg):
        cursor = _exec(conn, pg, "DELETE FROM sessions WHERE user_id = ?", (user_id,))
        conn.commit()
        return int(cursor.rowcount)


def export_user_history(db_target: str, user_id: str) -> list[dict[str, Any]]:
    """Return all sanitized analysis records belonging to user_id."""
    with _connect(db_target) as (conn, pg):
        rows = _exec(
            conn,
            pg,
            """
            SELECT id, analysis_type, created_at, risk_score, risk_level,
                   sanitized_summary, findings_json, recommendations_json
            FROM analyses
            WHERE user_id = ?
            ORDER BY created_at DESC
            """,
            (user_id,),
        ).fetchall()
    return [_row_to_dict(row, include_findings=True) for row in rows]


def delete_user_account(db_target: str, user_id: str) -> bool:
    """Delete a user, their sessions, and their analyses inside one transaction."""
    with _connect(db_target) as (conn, pg):
        try:
            if not pg:
                conn.execute("BEGIN")
            _exec(conn, pg, "DELETE FROM analyses WHERE user_id = ?", (user_id,))
            _exec(conn, pg, "DELETE FROM sessions WHERE user_id = ?", (user_id,))
            cursor = _exec(conn, pg, "DELETE FROM users WHERE id = ?", (user_id,))
            if cursor.rowcount == 0:
                conn.rollback()
                return False
            conn.commit()
            return True
        except DatabaseErrors:
            conn.rollback()
            raise


def get_account_stats(db_target: str, user_id: str) -> dict[str, int]:
    """Return active session count and personal analysis count without exposing IDs."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with _connect(db_target) as (conn, pg):
        sess_row = _exec(
            conn,
            pg,
            "SELECT COUNT(*) AS cnt FROM sessions WHERE user_id = ? AND expires_at > ?",
            (user_id, now_iso),
        ).fetchone()
        hist_row = _exec(
            conn,
            pg,
            "SELECT COUNT(*) AS cnt FROM analyses WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    return {
        "active_sessions": int(sess_row["cnt"]) if sess_row else 0,
        "analysis_count": int(hist_row["cnt"]) if hist_row else 0,
    }
