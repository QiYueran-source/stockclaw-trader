#!/opt/hermes/.venv/bin/python3

"""单文件同步与删除"""

from __future__ import annotations

import hashlib
from pathlib import Path

import click

from . import api
from .config import KNOWLEDGE_ROOT, SKILL_ROOT, index_id, workspace_id
from .db import delete_mapping, get_mapping, upsert_mapping
from .failed_syncs import record_failure, clear_failure

SYNC_EXTENSIONS = {".md", ".txt", ".pdf", ".docx", ".doc", ".html"}


def scan_local_files() -> dict[str, str]:
    """扫描 knowledge/ 下可同步文件，返回 {相对路径: content_hash}。"""
    if not KNOWLEDGE_ROOT.exists():
        return {}
    files: dict[str, str] = {}
    for path in KNOWLEDGE_ROOT.rglob("*"):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(KNOWLEDGE_ROOT).parts
        if any(part.startswith(".") for part in rel_parts):
            continue
        if path.suffix.lower() not in SYNC_EXTENSIONS:
            continue
        rel = str(path.relative_to(KNOWLEDGE_ROOT)).replace("\\", "/")
        files[rel] = api.calculate_md5(path)
    return files


def make_cloud_name(relative_path: str) -> str:
    """将 knowledge 相对路径编码为云端唯一文件名。"""
    path = Path(relative_path)
    suffix = path.suffix or ".md"
    stem = str(path.with_suffix("")).replace("\\", "/").replace("/", "__")
    name = f"{stem}{suffix}"
    if len(name) <= 128:
        return name
    short_hash = hashlib.md5(relative_path.encode("utf-8")).hexdigest()[:8]
    keep = 128 - len(suffix) - len(short_hash) - 2
    return f"{stem[:keep]}__{short_hash}{suffix}"


def resolve_relative_path(doc_path: str) -> tuple[Path, str]:
    rel = doc_path.replace("\\", "/").lstrip("/")
    filepath = KNOWLEDGE_ROOT / rel
    if not filepath.is_file():
        raise click.ClickException(f"文件不存在: {filepath}")
    return filepath, rel


def sync_file(doc_path: str) -> None:
    if not api.check_environment_variables():
        raise click.ClickException("环境变量校验未通过")

    filepath, rel = resolve_relative_path(doc_path)
    content_hash = api.calculate_md5(filepath)
    existing = get_mapping(rel)
    ws_id = workspace_id()
    idx_id = index_id()
    cloud_name = make_cloud_name(rel)
    action = "update" if existing else "sync-file"

    if existing and existing["content_hash"] == content_hash:
        click.echo(f"跳过: {rel} 内容未变化")
        return

    client = api.create_client()

    try:
        if existing:
            click.echo(f"更新: {rel}（先删除云端旧版本）")
            api.delete_index_document(client, ws_id, idx_id, existing["file_id"])
            api.delete_file(client, ws_id, existing["file_id"])
        else:
            click.echo(f"新增: {rel}")

        file_id = api.upload_and_import_to_index(
            client, filepath, cloud_name, ws_id, idx_id,
        )

        upsert_mapping(
            relative_path=rel,
            content_hash=content_hash,
            file_id=file_id,
            document_id=file_id,
            index_id=idx_id,
            cloud_name=cloud_name,
        )
        clear_failure(SKILL_ROOT, rel)
        click.echo(f"同步成功: {rel}")
        click.echo(f"  file_id: {file_id}")
    except Exception as exc:
        record_failure(
            SKILL_ROOT, action, rel, exc,
            context={"workspace_id": ws_id, "index_id": idx_id, "cloud_name": cloud_name},
        )
        raise


def delete_file(doc_path: str) -> None:
    if not api.check_environment_variables():
        raise click.ClickException("环境变量校验未通过")

    rel = doc_path.replace("\\", "/").lstrip("/")
    existing = get_mapping(rel)
    if not existing:
        click.echo(f"跳过: {rel} 本地无映射记录")
        return

    ws_id = workspace_id()
    idx_id = index_id()
    client = api.create_client()

    try:
        click.echo(f"删除索引层: {rel} (file_id={existing['file_id']})")
        api.delete_index_document(client, ws_id, idx_id, existing["file_id"])

        click.echo(f"删除数据连接层: {rel} (file_id={existing['file_id']})")
        api.delete_file(client, ws_id, existing["file_id"])

        delete_mapping(rel)
        clear_failure(SKILL_ROOT, rel)
        click.echo(f"删除成功: {rel}")
    except Exception as exc:
        record_failure(
            SKILL_ROOT, "delete-file", rel, exc,
            context={"workspace_id": ws_id, "index_id": idx_id, "file_id": existing["file_id"]},
        )
        raise
