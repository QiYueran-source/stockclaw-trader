#!/opt/hermes/.venv/bin/python3

"""同步失败记录模块

提供失败记录的写入、查询、清理功能。
每条失败记录为一个 JSON 文件，存放在 runtime/failed-syncs/ 目录下。
"""

from __future__ import annotations

import json
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _failed_syncs_dir(skill_root: Path) -> Path:
    """返回失败记录目录，自动创建。"""
    d = skill_root / "runtime" / "failed-syncs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _make_filename(action: str, path: str) -> str:
    """生成唯一文件名：时间戳__操作__路径hash。"""
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path_hash = hex(hash(path) & 0xFFFFFFFF)[2:]
    safe_action = action.replace("/", "_")
    return f"{ts}__{safe_action}__{path_hash}.json"


def record_failure(
    skill_root: Path,
    action: str,
    path: str,
    error: Exception | str,
    context: dict[str, Any] | None = None,
) -> Path:
    """记录一条同步失败。

    Args:
        skill_root: 技能根目录
        action: 操作类型，如 sync-file / delete-file / update
        path: 文件相对路径
        error: 异常对象或错误信息字符串
        context: 可选的上下文信息

    Returns:
        写入的 JSON 文件路径
    """
    d = _failed_syncs_dir(skill_root)
    if isinstance(error, Exception):
        error_summary = f"{type(error).__name__}: {error}"
        error_message = traceback.format_exc()
    else:
        error_summary = str(error)
        error_message = str(error)

    record = {
        "action": action,
        "path": path,
        "failed_at": datetime.now(timezone.utc).isoformat(),
        "error_summary": error_summary,
        "error_message": error_message,
        "context": context or {},
        "retry_count": 0,
        "status": "pending",
    }

    filename = _make_filename(action, path)
    filepath = d / filename
    filepath.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return filepath


def clear_failure(skill_root: Path, path: str) -> bool:
    """清理指定路径的 pending 失败记录（同步成功后调用）。

    Args:
        skill_root: 技能根目录
        path: 文件相对路径

    Returns:
        是否清理了记录
    """
    d = _failed_syncs_dir(skill_root)
    cleared = False
    for f in d.glob("*.json"):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            if data.get("path") == path and data.get("status") == "pending":
                f.unlink()
                cleared = True
        except (json.JSONDecodeError, OSError):
            continue
    return cleared


def list_failures(skill_root: Path) -> list[dict]:
    """列出所有失败记录。

    Returns:
        按失败时间排序的记录列表，每条记录附带 _file 字段
    """
    d = _failed_syncs_dir(skill_root)
    records = []
    for f in sorted(d.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            data["_file"] = f.name
            records.append(data)
        except (json.JSONDecodeError, OSError):
            continue
    return records


def get_pending_failures(skill_root: Path) -> list[dict]:
    """列出所有 pending 状态的失败记录。"""
    return [r for r in list_failures(skill_root) if r.get("status") == "pending"]


def mark_retried(skill_root: Path, filename: str) -> None:
    """将失败记录的 retry_count +1。"""
    d = _failed_syncs_dir(skill_root)
    f = d / filename
    if not f.exists():
        return
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        data["retry_count"] = data.get("retry_count", 0) + 1
        data["last_retry_at"] = datetime.now(timezone.utc).isoformat()
        f.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except (json.JSONDecodeError, OSError):
        pass


def mark_resolved(skill_root: Path, filename: str) -> None:
    """将失败记录标记为 resolved。"""
    d = _failed_syncs_dir(skill_root)
    f = d / filename
    if not f.exists():
        return
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        data["status"] = "resolved"
        data["resolved_at"] = datetime.now(timezone.utc).isoformat()
        f.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except (json.JSONDecodeError, OSError):
        pass
