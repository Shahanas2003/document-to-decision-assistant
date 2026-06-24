"""SQLite storage helpers for documents, extraction results, and audit logs."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

DATABASE_PATH = Path("document_decision.db")


def get_connection() -> sqlite3.Connection:
    """Create a database connection with row dictionaries enabled."""
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_database() -> None:
    """Create database tables if they do not already exist."""
    with get_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL,
                file_type TEXT NOT NULL,
                uploaded_at TEXT NOT NULL,
                status TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS extractions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                decisions_json TEXT,
                owners_json TEXT,
                deadlines_json TEXT,
                risks_json TEXT,
                validation_status TEXT,
                retry_attempts INTEGER DEFAULT 0,
                chunked INTEGER DEFAULT 0,
                chunks_processed INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (document_id) REFERENCES documents(id)
            );

            CREATE TABLE IF NOT EXISTS briefings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                briefing_text TEXT NOT NULL,
                is_refined INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (document_id) REFERENCES documents(id)
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                audit_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (document_id) REFERENCES documents(id)
            );
            """
        )


def now_iso() -> str:
    """Return the current timestamp in ISO format."""
    return datetime.now().isoformat(timespec="seconds")


def to_json(data: Any) -> str:
    """Serialize data safely for SQLite text storage."""
    return json.dumps(data, ensure_ascii=False)


def create_document_record(
    original_filename: str,
    stored_filename: str,
    file_type: str,
) -> int:
    """Store uploaded document metadata and return the database id."""
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO documents (
                original_filename,
                stored_filename,
                file_type,
                uploaded_at,
                status
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                original_filename,
                stored_filename,
                file_type,
                now_iso(),
                "uploaded",
            ),
        )
        return int(cursor.lastrowid)


def update_document_status(document_id: int, status: str) -> None:
    """Update the current processing/review status of a document."""
    with get_connection() as connection:
        connection.execute(
            "UPDATE documents SET status = ? WHERE id = ?",
            (status, document_id),
        )


def save_extraction_record(document_id: int, result: dict) -> None:
    """Save validated extraction JSON outputs for one document."""
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO extractions (
                document_id,
                decisions_json,
                owners_json,
                deadlines_json,
                risks_json,
                validation_status,
                retry_attempts,
                chunked,
                chunks_processed,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                document_id,
                to_json(result.get("decisions", {})),
                to_json(result.get("owners", {})),
                to_json(result.get("deadlines", {})),
                to_json(result.get("risks", {})),
                result.get("status", "success"),
                int(result.get("extraction_attempts", 1)) - 1,
                1 if result.get("chunked") else 0,
                int(result.get("chunks_processed", 0) or 0),
                now_iso(),
            ),
        )


def save_briefing_record(
    document_id: int,
    briefing_text: str,
    is_refined: bool = False,
) -> None:
    """Save the final readable briefing for one document."""
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO briefings (
                document_id,
                briefing_text,
                is_refined,
                created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                document_id,
                briefing_text,
                1 if is_refined else 0,
                now_iso(),
            ),
        )


def save_audit_record(document_id: int, audit_json: str) -> None:
    """Save the audit summary for one processing session."""
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO audit_logs (
                document_id,
                audit_json,
                created_at
            )
            VALUES (?, ?, ?)
            """,
            (document_id, audit_json, now_iso()),
        )
