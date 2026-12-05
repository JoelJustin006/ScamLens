"""Lightweight SQLite persistence for ScamLens analysis history (Phase 6).

Stores only sanitised summaries, findings, and recommendations.
Never stores API keys, raw passwords/OTPs/PINs, or uploaded image binaries.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
from typing import Any
import uuid

_DIGITS_MASK_RE = re.compile(r"\b\d{4,16}\b")
_EMAIL_MASK_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_MASK_RE = re.compile(r"(?:\+?\d[\d\s\-]{7,15}\d)")
_PASSWORD_PHRASE_RE = re.compile(
    r"((?:password|passcode|otp|pin|cvv)\s*(?:is|:|=)\s*)([^\s,;]+)",
    re.IGNORECASE,
)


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
            if any(secret_key in lower_key for secret_key in ("api_key", "secret", "token", "password", "image_bytes")):
                continue
            sanitized[key] = _sanitize_nested(val)
        return sanitized
    return obj


@contextmanager
def _connect(db_path: str):
    conn = sqlite3.connect(db_path, timeout=5.0)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db(db_path: str) -> None:
    """Create the SQLite database file and analyses table if they do not exist."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS analyses (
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
            "CREATE INDEX IF NOT EXISTS idx_analyses_created_at ON analyses(created_at DESC)"
        )
        conn.commit()


def save_analysis_record(
    db_path: str,
    analysis_type: str,
    risk_score: int | None,
    risk_level: str | None,
    summary_source: str,
    findings: dict[str, Any],
    recommendations: list[str],
) -> str:
    """Persist a sanitized analysis record and return its generated ID."""
    record_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    sanitized_summary = sanitize_text(summary_source, max_len=160)
    sanitized_findings = _sanitize_nested(findings)
    sanitized_recs = [sanitize_text(r, max_len=300) for r in (recommendations or [])]

    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO analyses (
                id,
                analysis_type,
                created_at,
                risk_score,
                risk_level,
                sanitized_summary,
                findings_json,
                recommendations_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record_id,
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


def _row_to_dict(row: sqlite3.Row, include_findings: bool = False) -> dict[str, Any]:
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


def get_history_summary(db_path: str, limit: int = 50) -> dict[str, Any]:
    """Return recent analysis history items and aggregate statistics from SQLite."""
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, analysis_type, created_at, risk_score, risk_level,
                   sanitized_summary, findings_json, recommendations_json
            FROM analyses
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

        total_row = conn.execute("SELECT COUNT(*) AS cnt FROM analyses").fetchone()
        total = int(total_row["cnt"]) if total_row else 0

        risk_rows = conn.execute(
            "SELECT COALESCE(risk_level, 'Unscored') AS lvl, COUNT(*) AS cnt FROM analyses GROUP BY lvl"
        ).fetchall()
        type_rows = conn.execute(
            "SELECT analysis_type, COUNT(*) AS cnt FROM analyses GROUP BY analysis_type"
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


def get_analysis_by_id(db_path: str, record_id: str) -> dict[str, Any] | None:
    """Retrieve a single analysis record including full sanitized findings."""
    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, analysis_type, created_at, risk_score, risk_level,
                   sanitized_summary, findings_json, recommendations_json
            FROM analyses
            WHERE id = ?
            """,
            (record_id,),
        ).fetchone()
    if row is None:
        return None
    return _row_to_dict(row, include_findings=True)


def delete_analysis_by_id(db_path: str, record_id: str) -> bool:
    """Delete a single analysis record. Returns True if a row was deleted."""
    with _connect(db_path) as conn:
        cursor = conn.execute("DELETE FROM analyses WHERE id = ?", (record_id,))
        conn.commit()
        return cursor.rowcount > 0


def clear_all_history(db_path: str) -> int:
    """Delete all analysis records and return the number of deleted rows."""
    with _connect(db_path) as conn:
        cursor = conn.execute("DELETE FROM analyses")
        conn.commit()
        return int(cursor.rowcount)
