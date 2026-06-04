#!/opt/hermes/.venv/bin/python3

"""配置与路径"""

import os
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent.parent
_DEFAULT_KNOWLEDGE_ROOT = Path("/hermes-trader/knowledge")
# 宿主机开发：技能位于 <repo>/skills/ali-bailian-rag/scripts/bailian_lib/
_DEV_FALLBACK = Path(__file__).resolve().parent.parent.parent.parent.parent / "knowledge"


def resolve_knowledge_root() -> Path:
    if env := os.environ.get("KNOWLEDGE_ROOT", "").strip():
        return Path(env)
    if _DEFAULT_KNOWLEDGE_ROOT.is_dir():
        return _DEFAULT_KNOWLEDGE_ROOT
    return _DEV_FALLBACK


KNOWLEDGE_ROOT = resolve_knowledge_root()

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
