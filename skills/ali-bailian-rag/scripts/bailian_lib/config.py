#!/opt/hermes/.venv/bin/python3

"""配置与路径"""

import os
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent.parent
KNOWLEDGE_ROOT = SKILL_ROOT.parent.parent / "knowledge"

CATEGORY_ID = os.environ.get("BAILIAN_CATEGORY_ID", "default")
PARSER = "DASHSCOPE_DOCMIND"
SOURCE_TYPE = "DATA_CENTER_FILE"
POLL_INTERVAL_SEC = 5
MAX_CLOUD_NAME_LEN = 128


def require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"未设置环境变量 {name}")
    return value


def workspace_id() -> str:
    return require_env("WORKSPACE_ID")


def index_id() -> str:
    return require_env("BAILIAN_INDEX_ID")
