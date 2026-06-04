#!/opt/hermes/.venv/bin/python3

"""知识库查询：管理性查询与 RAG 检索"""

from __future__ import annotations

import json
from pathlib import Path

import click

from . import api
from .config import KNOWLEDGE_ROOT, index_id, workspace_id
from .db import get_all_mappings, get_mapping
from .sync import make_cloud_name, scan_local_files


def _require_env() -> None:
    if not api.check_environment_variables():
        raise click.ClickException("环境变量校验未通过")


def _build_mapping_indexes() -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    """返回 (cloud_name→path, file_id→path, cloud_stem→path)。"""
    by_cloud: dict[str, str] = {}
    by_file_id: dict[str, str] = {}
    by_stem: dict[str, str] = {}
    for row in get_all_mappings():
        rel = row["relative_path"]
        by_cloud[row["cloud_name"]] = rel
        by_file_id[row["file_id"]] = rel
        stem = Path(row["cloud_name"]).stem
        by_stem.setdefault(stem, rel)
    return by_cloud, by_file_id, by_stem


def _resolve_local_path(metadata: dict, indexes) -> str | None:
    by_cloud, by_file_id, by_stem = indexes
    file_id = metadata.get("file_id") or metadata.get("FileId")
    if file_id and file_id in by_file_id:
        return by_file_id[file_id]

    doc_name = metadata.get("doc_name") or metadata.get("title") or ""
    if doc_name in by_cloud:
        return by_cloud[doc_name]
    stem = Path(doc_name).stem if doc_name else ""
    if stem in by_stem:
        return by_stem[stem]
    return None


def _parse_metadata(raw) -> dict:
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}
    return {}


def list_remote(layer: str = "both") -> None:
    _require_env()
    client = api.create_client()
    ws_id = workspace_id()
    idx_id = index_id()

    if layer in ("index", "both"):
        click.echo(f"=== 知识库索引层 (index_id={idx_id}) ===")
        docs = api.list_all_index_documents(client, ws_id, idx_id)
        if not docs:
            click.echo("(空)")
        for doc in docs:
            name = getattr(doc, "name", "") or ""
            doc_id = getattr(doc, "id", "") or ""
            status = getattr(doc, "status", "") or ""
            click.echo(f"  [{status}] {name}  id={doc_id}")
        click.echo(f"共 {len(docs)} 条\n")

    if layer in ("datacenter", "both"):
        click.echo("=== 数据连接层 ===")
        files = api.list_all_datacenter_files(client, ws_id)
        if not files:
            click.echo("(空)")
        for f in files:
            file_id = getattr(f, "file_id", "") or ""
            file_name = getattr(f, "file_name", "") or ""
            status = getattr(f, "status", "") or ""
            click.echo(f"  [{status}] {file_name}  file_id={file_id}")
        click.echo(f"共 {len(files)} 条")


def show_status() -> None:
    _require_env()
    mappings = get_all_mappings()
    local_files = scan_local_files()
    idx_id = index_id()

    latest_sync = max((m["last_sync_time"] for m in mappings), default="(无)")

    click.echo(f"知识库 ID: {idx_id}")
    click.echo(f"业务空间 ID: {workspace_id()}")
    click.echo(f"本地可同步文件: {len(local_files)}")
    click.echo(f"本地映射记录: {len(mappings)}")
    click.echo(f"最近同步时间: {latest_sync}")

    if mappings:
        out_of_sync = 0
        for row in mappings:
            rel = row["relative_path"]
            local_hash = local_files.get(rel)
            if local_hash is None:
                out_of_sync += 1
            elif local_hash != row["content_hash"]:
                out_of_sync += 1
        click.echo(f"映射与本地不一致: {out_of_sync} 条")
    click.echo("最近失败记录: (未记录)")


def show_file(doc_path: str) -> None:
    _require_env()
    rel = doc_path.replace("\\", "/").lstrip("/")
    mapping = get_mapping(rel)
    local_path = KNOWLEDGE_ROOT / rel

    click.echo(f"相对路径: {rel}")
    click.echo(f"云端文件名: {make_cloud_name(rel)}")

    if not mapping:
        click.echo("映射状态: 未同步")
    else:
        click.echo("映射状态: 已同步")
        click.echo(f"  file_id: {mapping['file_id']}")
        click.echo(f"  document_id: {mapping['document_id'] or '(未记录)'}")
        click.echo(f"  index_id: {mapping['index_id']}")
        click.echo(f"  content_hash: {mapping['content_hash']}")
        click.echo(f"  last_sync_time: {mapping['last_sync_time']}")

    if not local_path.is_file():
        click.echo("本地文件: 不存在")
        return

    local_hash = api.calculate_md5(local_path)
    click.echo(f"本地文件: 存在 (hash={local_hash})")
    if mapping and local_hash != mapping["content_hash"]:
        click.echo("内容状态: 本地已变更，需 sync-file")
    elif mapping:
        click.echo("内容状态: 与映射一致")

    if not mapping:
        return

    client = api.create_client()
    ws_id = workspace_id()
    try:
        resp = api.describe_file(client, ws_id, mapping["file_id"])
        if resp.body and resp.body.data:
            click.echo(f"云端解析状态: {resp.body.data.status}")
    except Exception as exc:
        click.echo(f"云端解析状态: 查询失败 ({exc})")


def retrieve_query(question: str, top_k: int = 5, show_source: bool = True) -> None:
    _require_env()
    client = api.create_client()
    ws_id = workspace_id()
    idx_id = index_id()
    indexes = _build_mapping_indexes()

    response = api.retrieve_index(client, ws_id, idx_id, question, top_k=top_k)
    api._raise_if_api_failed(response, "检索知识库")

    nodes = response.body.data.nodes or []
    if not nodes:
        click.echo("未命中任何片段")
        return

    click.echo(f"命中 {len(nodes)} 条 (top_k={top_k}):\n")
    for i, node in enumerate(nodes, 1):
        score = getattr(node, "score", None)
        text = getattr(node, "text", "") or ""
        metadata = _parse_metadata(getattr(node, "metadata", None))

        click.echo(f"--- [{i}] score={score} ---")
        if show_source:
            doc_name = metadata.get("doc_name") or metadata.get("title") or "(未知)"
            local_path = _resolve_local_path(metadata, indexes)
            click.echo(f"文档: {doc_name}")
            if local_path:
                click.echo(f"本地路径: {local_path}")
            else:
                click.echo("本地路径: (未匹配到映射)")
        snippet = text.strip()
        if len(snippet) > 500:
            snippet = snippet[:500] + "..."
        click.echo(snippet)
        click.echo()
