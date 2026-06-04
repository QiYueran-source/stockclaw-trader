#!/opt/hermes/.venv/bin/python3

"""知识图谱数据库初始化与连接管理"""

import sqlite3
from pathlib import Path

SKILL_ROOT_PATH = Path(__file__).parent.parent.parent
DATABASE_PATH = str(SKILL_ROOT_PATH / "database" / "knowledge_graph.db")


def get_db():
    """获取数据库连接"""
    db_path = Path(DATABASE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """初始化数据库表和索引"""
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            uuid TEXT PRIMARY KEY,
            path TEXT NOT NULL UNIQUE,
            updated_at TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS links (
            source_uuid TEXT NOT NULL,
            target_uuid TEXT NOT NULL,
            target_path TEXT NOT NULL,
            relations_json TEXT NOT NULL,
            PRIMARY KEY (source_uuid, target_uuid),
            FOREIGN KEY (source_uuid) REFERENCES documents(uuid) ON DELETE CASCADE
        )
    """)

    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_documents_path
        ON documents(path)
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_links_target_uuid
        ON links(target_uuid)
    """)

    conn.commit()
    conn.close()
