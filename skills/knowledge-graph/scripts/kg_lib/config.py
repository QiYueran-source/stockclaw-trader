#!/opt/hermes/.venv/bin/python3

"""路径配置"""

import os
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent.parent
_DEFAULT_KNOWLEDGE_ROOT = Path("/hermes-trader/knowledge")
# 宿主机开发：技能位于 <repo>/skills/knowledge-graph/scripts/kg_lib/
_DEV_FALLBACK = Path(__file__).resolve().parent.parent.parent.parent.parent / "knowledge"


def resolve_knowledge_root() -> Path:
    if env := os.environ.get("KNOWLEDGE_ROOT", "").strip():
        return Path(env)
    if _DEFAULT_KNOWLEDGE_ROOT.is_dir():
        return _DEFAULT_KNOWLEDGE_ROOT
    return _DEV_FALLBACK


KNOWLEDGE_ROOT = resolve_knowledge_root()
