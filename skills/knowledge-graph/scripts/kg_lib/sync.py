#!/opt/hermes/.venv/bin/python3

"""知识图谱同步模块：sync / remove / rebuild"""

import json
import re
from pathlib import Path

import click
import yaml

from .config import KNOWLEDGE_ROOT, SKILL_ROOT
from .db import get_db
from .failed_syncs import record_failure, clear_failure


def parse_frontmatter(content: str) -> dict:
    """从 Markdown 内容中解析 YAML frontmatter

    返回解析后的 dict，如果无 frontmatter 或解析失败则返回空 dict
    """
    match = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
    if not match:
        return {}

    yaml_text = match.group(1)
    try:
        data = yaml.safe_load(yaml_text)
    except yaml.YAMLError:
        return {}

    if not isinstance(data, dict):
        return {}

    return data


def read_document_frontmatter(filepath: Path) -> dict | None:
    """读取文档的 frontmatter，返回解析后的 dict

    Args:
        filepath: 相对于项目根目录的绝对路径

    Returns:
        解析后的 frontmatter dict，文件不存在、无 frontmatter 或 uuid 缺失返回 None
    """
    if not filepath.exists():
        return None

    content = filepath.read_text(encoding="utf-8")
    fm = parse_frontmatter(content)

    if not fm.get("uuid"):
        return None

    return fm


def sync_document(filepath: Path):
    """同步单个文档到知识图谱

    读取文档 frontmatter，upsert documents 记录，
    重建该文档的所有出边关系。

    Args:
        filepath: 文档的绝对路径
    """
    fm = read_document_frontmatter(filepath)
    if fm is None:
        click.echo(f"错误: 文件无有效 frontmatter 或 uuid 缺失: {filepath}", err=True)
        return

    uuid = fm["uuid"]
    # 计算相对于 knowledge 根目录的路径
    try:
        rel_path = filepath.relative_to(KNOWLEDGE_ROOT)
    except ValueError:
        click.echo(f"错误: 文件不在 knowledge 目录下: {filepath}", err=True)
        return

    path_str = str(rel_path)
    updated_at = fm.get("updated", "")
    links = fm.get("links") or []

    conn = get_db()
    try:
        # upsert documents
        conn.execute("""
            INSERT INTO documents (uuid, path, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(uuid) DO UPDATE SET
                path = excluded.path,
                updated_at = excluded.updated_at
        """, (uuid, path_str, updated_at))

        # 删除该文档旧的出边
        conn.execute("DELETE FROM links WHERE source_uuid = ?", (uuid,))

        # 重建出边
        for link in links:
            target_uuid = link.get("uuid", "")
            target_path = link.get("path", "")
            relations = link.get("relations") or []

            if not target_uuid:
                continue

            relations_json = json.dumps(relations, ensure_ascii=False)
            conn.execute("""
                INSERT INTO links (source_uuid, target_uuid, target_path, relations_json)
                VALUES (?, ?, ?, ?)
            """, (uuid, target_uuid, target_path, relations_json))

        conn.commit()
        clear_failure(SKILL_ROOT, path_str)
        click.echo(f"同步成功: {path_str} (uuid: {uuid})")
    except Exception as exc:
        record_failure(SKILL_ROOT, "sync", path_str, exc, context={"uuid": uuid})
        raise
    finally:
        conn.close()


def remove_document(filepath: Path = None, uuid: str = None):
    """从知识图谱中删除文档及其出边

    Args:
        filepath: 文档绝对路径（和 uuid 二选一）
        uuid: 文档 UUID（和 filepath 二选一）
    """
    conn = get_db()
    try:
        if uuid:
            cursor = conn.execute("SELECT uuid, path FROM documents WHERE uuid = ?", (uuid,))
        elif filepath:
            try:
                rel_path = str(filepath.relative_to(KNOWLEDGE_ROOT))
            except ValueError:
                click.echo(f"错误: 文件不在 knowledge 目录下: {filepath}", err=True)
                return
            cursor = conn.execute("SELECT uuid, path FROM documents WHERE path = ?", (rel_path,))
        else:
            click.echo("错误: 需要指定 --path 或 --uuid", err=True)
            return

        row = cursor.fetchone()
        if not row:
            click.echo("错误: 文档不存在于知识图谱中", err=True)
            return

        doc_uuid = row["uuid"]
        doc_path = row["path"]

        # ON DELETE CASCADE 会自动删除 links 中 source_uuid 的记录
        conn.execute("DELETE FROM documents WHERE uuid = ?", (doc_uuid,))
        conn.commit()
        clear_failure(SKILL_ROOT, doc_path)
        click.echo(f"删除成功: {doc_path} (uuid: {doc_uuid})")
    except Exception as exc:
        record_failure(SKILL_ROOT, "remove", doc_path or str(uuid), exc, context={"uuid": doc_uuid or uuid})
        raise
    finally:
        conn.close()


def rebuild_graph():
    """全库重建知识图谱

    扫描 knowledge 目录下所有 .md 文件，清空数据库后重新同步
    """
    if not KNOWLEDGE_ROOT.exists():
        click.echo(f"错误: knowledge 目录不存在: {KNOWLEDGE_ROOT}", err=True)
        return

    md_files = list(KNOWLEDGE_ROOT.rglob("*.md"))
    click.echo(f"扫描到 {len(md_files)} 个 Markdown 文件")

    # 清空数据库
    conn = get_db()
    try:
        conn.execute("DELETE FROM links")
        conn.execute("DELETE FROM documents")
        conn.commit()
    finally:
        conn.close()

    synced = 0
    skipped = 0
    for md_file in sorted(md_files):
        fm = read_document_frontmatter(md_file)
        if fm is None:
            skipped += 1
            continue

        filepath = md_file
        uuid = fm["uuid"]
        try:
            rel_path = str(filepath.relative_to(KNOWLEDGE_ROOT))
        except ValueError:
            skipped += 1
            continue

        updated_at = fm.get("updated", "")
        links = fm.get("links") or []

        conn = get_db()
        try:
            conn.execute("""
                INSERT INTO documents (uuid, path, updated_at)
                VALUES (?, ?, ?)
            """, (uuid, rel_path, updated_at))

            for link in links:
                target_uuid = link.get("uuid", "")
                target_path = link.get("path", "")
                relations = link.get("relations") or []

                if not target_uuid:
                    continue

                relations_json = json.dumps(relations, ensure_ascii=False)
                conn.execute("""
                    INSERT INTO links (source_uuid, target_uuid, target_path, relations_json)
                    VALUES (?, ?, ?, ?)
                """, (uuid, target_uuid, target_path, relations_json))

            conn.commit()
            synced += 1
        except Exception as e:
            click.echo(f"  跳过 {rel_path}: {e}", err=True)
            skipped += 1
        finally:
            conn.close()

    click.echo(f"重建完成: 同步 {synced} 个文档, 跳过 {skipped} 个")
