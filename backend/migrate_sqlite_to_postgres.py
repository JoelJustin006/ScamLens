"""Safely migrate existing ScamLens SQLite data to Neon PostgreSQL.

This script reads users and analyses from the local SQLite database
(SCAMLENS_DB_PATH or backend/scamlens.db) and inserts them into the target
PostgreSQL database (DATABASE_URL) using ON CONFLICT (id) DO NOTHING.

Existing SQLite data is NEVER modified or deleted.
"""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

from dotenv import load_dotenv

from app.config import load_config
from app.database import init_db, is_postgres_target


def migrate_sqlite_to_postgres(sqlite_path: str, database_url: str) -> dict[str, int]:
    """Copy users and analyses from SQLite into PostgreSQL idempotently."""
    import psycopg2
    from psycopg2.extras import RealDictCursor

    sqlite_file = Path(sqlite_path)
    if not sqlite_file.exists():
        raise FileNotFoundError(f"SQLite database not found at: {sqlite_file}")

    if not is_postgres_target(database_url):
        raise ValueError("Target database must be a PostgreSQL connection URL (postgresql://...)")

    # Ensure target tables exist in PostgreSQL before copying rows.
    init_db(database_url)

    src_conn = sqlite3.connect(str(sqlite_file))
    src_conn.row_factory = sqlite3.Row

    dst_conn = psycopg2.connect(database_url, cursor_factory=RealDictCursor)

    users_copied = 0
    analyses_copied = 0

    try:
        src_cur = src_conn.cursor()
        users = src_cur.execute(
            "SELECT id, full_name, email, password_hash, created_at FROM users"
        ).fetchall()
        analyses = src_cur.execute(
            """
            SELECT id, user_id, analysis_type, risk_score, risk_level,
                   summary_source, findings_json, recommendations_json, created_at
            FROM analyses
            """
        ).fetchall()

        with dst_conn:
            with dst_conn.cursor() as dst_cur:
                for row in users:
                    dst_cur.execute(
                        """
                        INSERT INTO users (id, full_name, email, password_hash, created_at)
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (id) DO NOTHING
                        """,
                        (
                            row["id"],
                            row["full_name"],
                            row["email"],
                            row["password_hash"],
                            row["created_at"],
                        ),
                    )
                    users_copied += dst_cur.rowcount

                for row in analyses:
                    dst_cur.execute(
                        """
                        INSERT INTO analyses (
                            id, user_id, analysis_type, risk_score, risk_level,
                            summary_source, findings_json, recommendations_json, created_at
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (id) DO NOTHING
                        """,
                        (
                            row["id"],
                            row["user_id"],
                            row["analysis_type"],
                            row["risk_score"],
                            row["risk_level"],
                            row["summary_source"],
                            row["findings_json"],
                            row["recommendations_json"],
                            row["created_at"],
                        ),
                    )
                    analyses_copied += dst_cur.rowcount
    finally:
        src_conn.close()
        dst_conn.close()

    return {
        "users_found": len(users),
        "users_inserted": users_copied,
        "analyses_found": len(analyses),
        "analyses_inserted": analyses_copied,
    }


def main() -> int:
    load_dotenv()
    config = load_config()
    sqlite_path = os.getenv("SOURCE_SQLITE_PATH", config.db_path)
    database_url = os.getenv("DATABASE_URL", config.database_url).strip()

    if database_url.startswith("postgres://"):
        database_url = "postgresql://" + database_url[len("postgres://") :]

    if not database_url:
        print("Error: DATABASE_URL is not set. Set DATABASE_URL to your Neon PostgreSQL URI.", file=sys.stderr)
        return 1

    try:
        stats = migrate_sqlite_to_postgres(sqlite_path, database_url)
    except Exception as exc:
        print(f"Migration failed: {exc}", file=sys.stderr)
        return 1

    print(
        "Migration complete (SQLite source left intact): "
        f"users={stats['users_inserted']}/{stats['users_found']} inserted, "
        f"analyses={stats['analyses_inserted']}/{stats['analyses_found']} inserted."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
