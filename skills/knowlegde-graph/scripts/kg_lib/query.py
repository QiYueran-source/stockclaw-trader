#!/opt/hermes/.venv/bin/python3

"""知识图谱查询模块"""

import json

import click

from .db import get_db
from .sync import KNOWLEDGE_ROOT


def query_by_uuid(uuid: str):
    """按 UUID 查询文档及其关系"""
    conn = get_db()
    try:
        # 查文档
        cursor = conn.execute("SELECT * FROM documents WHERE uuid = ?", (uuid,))
        doc = cursor.fetchone()

        if not doc:
            click.echo(f"未找到 uuid={uuid} 的文档", err=True)
            return

        print_document(doc)

        # 查出边
        out_cursor = conn.execute(
            "SELECT * FROM links WHERE source_uuid = ? ORDER BY target_path",
            (uuid,)
        )
        out_links = out_cursor.fetchall()

        # 查入边
        in_cursor = conn.execute(
            "SELECT d.uuid, d.path, l.relations_json FROM links l "
            "JOIN documents d ON l.source_uuid = d.uuid "
            "WHERE l.target_uuid = ? ORDER BY d.path",
            (uuid,)
        )
        in_links = in_cursor.fetchall()

        print_links(out_links, in_links)
    finally:
        conn.close()


def query_by_path(path: str):
    """按路径查询文档及其关系"""
    conn = get_db()
    try:
        cursor = conn.execute("SELECT * FROM documents WHERE path = ?", (path,))
        doc = cursor.fetchone()

        if not doc:
            click.echo(f"未找到 path={path} 的文档", err=True)
            return

        print_document(doc)
        uuid = doc["uuid"]

        out_cursor = conn.execute(
            "SELECT * FROM links WHERE source_uuid = ? ORDER BY target_path",
            (uuid,)
        )
        out_links = out_cursor.fetchall()

        in_cursor = conn.execute(
            "SELECT d.uuid, d.path, l.relations_json FROM links l "
            "JOIN documents d ON l.source_uuid = d.uuid "
            "WHERE l.target_uuid = ? ORDER BY d.path",
            (uuid,)
        )
        in_links = in_cursor.fetchall()

        print_links(out_links, in_links)
    finally:
        conn.close()


def print_document(doc):
    """打印文档信息"""
    click.echo(f"UUID:   {doc['uuid']}")
    click.echo(f"路径:   {doc['path']}")
    click.echo(f"更新:   {doc['updated_at']}")
    click.echo("")


def print_links(out_links, in_links):
    """打印出入边关系"""
    if out_links:
        click.echo(f"出边 ({len(out_links)}):")
        for link in out_links:
            relations = json.loads(link["relations_json"]) if link["relations_json"] else []
            rel_str = ", ".join(relations)
            click.echo(f"  -> {link['target_path']} (uuid: {link['target_uuid']}) [{rel_str}]")
    else:
        click.echo("出边: 无")

    click.echo("")

    if in_links:
        click.echo(f"入边 ({len(in_links)}):")
        for row in in_links:
            relations = json.loads(row["relations_json"]) if row["relations_json"] else []
            rel_str = ", ".join(relations)
            click.echo(f"  <- {row['path']} (uuid: {row['uuid']}) [{rel_str}]")
    else:
        click.echo("入边: 无")
