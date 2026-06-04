#!/opt/hermes/.venv/bin/python3

"""本地文件 ↔ 云端对象映射"""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .config import SKILL_ROOT

DB_PATH = SKILL_ROOT / "database" / "bailian_rag.db"


def get_db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_db()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS file_mappings (
                relative_path TEXT PRIMARY KEY,
                content_hash TEXT NOT NULL,
                file_id TEXT NOT NULL,
                document_id TEXT,
                index_id TEXT NOT NULL,
                cloud_name TEXT NOT NULL,
                last_sync_time TEXT NOT NULL
            )
        """)
        conn.commit()
    finally:
        conn.close()


def get_mapping(relative_path: str) -> sqlite3.Row | None:
    conn = get_db()
    try:
        return conn.execute(
            "SELECT * FROM file_mappings WHERE relative_path = ?",
            (relative_path,),
        ).fetchone()
    finally:
        conn.close()


def upsert_mapping(
    *,
    relative_path: str,
    content_hash: str,
    file_id: str,
    document_id: str | None,
    index_id: str,
    cloud_name: str,
) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    conn = get_db()
    try:
        conn.execute("""
            INSERT INTO file_mappings (
                relative_path, content_hash, file_id, document_id,
                index_id, cloud_name, last_sync_time
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(relative_path) DO UPDATE SET
                content_hash = excluded.content_hash,
                file_id = excluded.file_id,
                document_id = excluded.document_id,
                index_id = excluded.index_id,
                cloud_name = excluded.cloud_name,
                last_sync_time = excluded.last_sync_time
        """, (relative_path, content_hash, file_id, document_id, index_id, cloud_name, now))
        conn.commit()
    finally:
        conn.close()


def delete_mapping(relative_path: str) -> None:
    conn = get_db()
    try:
        conn.execute("DELETE FROM file_mappings WHERE relative_path = ?", (relative_path,))
        conn.commit()
    finally:
        conn.close()


def get_all_mappings() -> list[sqlite3.Row]:
    conn = get_db()
    try:
        return conn.execute(
            "SELECT * FROM file_mappings ORDER BY relative_path"
        ).fetchall()
    finally:
        conn.close()


def clear_all_mappings() -> None:
    conn = get_db()
    try:
        conn.execute("DELETE FROM file_mappings")
        conn.commit()
    finally:
        conn.close()
