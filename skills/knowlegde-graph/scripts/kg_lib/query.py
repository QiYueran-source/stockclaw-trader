#!/opt/hermes/.venv/bin/python3

"""知识图谱查询模块"""

import json
from collections import deque

import click

from .db import get_db
from .sync import KNOWLEDGE_ROOT


def query_by_uuid(uuid: str, depth: int = 1):
    """按 UUID 查询文档及其关系（支持指定深度）"""
    conn = get_db()
    try:
        cursor = conn.execute("SELECT * FROM documents WHERE uuid = ?", (uuid,))
        doc = cursor.fetchone()

        if not doc:
            click.echo(f"未找到 uuid={uuid} 的文档", err=True)
            return

        print_document(doc)

        if depth < 1:
            return

        if depth == 1:
            # 保持旧行为：同时展示直接入边和出边
            print_direct_links(uuid, conn)
        else:
            # 深度大于 1：用 BFS 跑多层出边
            visited = set()
            queue = deque()
            queue.append((doc["uuid"], 0))
            visited.add(doc["uuid"])
            print_graph_levels(queue, visited, depth, conn)

    finally:
        conn.close()


def query_by_path(path: str, depth: int = 1):
    """按路径查询文档及其关系（支持指定深度）"""
    conn = get_db()
    try:
        cursor = conn.execute("SELECT * FROM documents WHERE path = ?", (path,))
        doc = cursor.fetchone()

        if not doc:
            click.echo(f"未找到 path={path} 的文档", err=True)
            return

        print_document(doc)

        if depth < 1:
            return

        uuid = doc["uuid"]

        if depth == 1:
            # 保持旧行为：同时展示直接入边和出边
            print_direct_links(uuid, conn)
        else:
            # 深度大于 1：用 BFS 跑多层出边
            visited = set()
            queue = deque()
            queue.append((doc["uuid"], 0))
            visited.add(doc["uuid"])
            print_graph_levels(queue, visited, depth, conn)

    finally:
        conn.close()


def print_direct_links(uuid, conn):
    """打印直接入边和出边（旧行为）"""
    # 查直接出边
    out_cursor = conn.execute(
        "SELECT * FROM links WHERE source_uuid = ? ORDER BY target_path",
        (uuid,)
    )
    out_links = out_cursor.fetchall()

    # 查直接入边
    in_cursor = conn.execute(
        "SELECT d.uuid, d.path, l.relations_json FROM links l "
        "JOIN documents d ON l.source_uuid = d.uuid "
        "WHERE l.target_uuid = ? ORDER BY d.path",
        (uuid,)
    )
    in_links = in_cursor.fetchall()

    print_links(out_links, in_links)


def print_graph_levels(queue, visited, max_depth, conn):
    """按层级打印图（BFS）"""
    current_level = 0

    while queue:
        uuid, level = queue.popleft()

        if level > max_depth:
            continue

        if level > current_level:
            current_level = level
            click.echo("")

        # 查出边
        out_cursor = conn.execute(
            "SELECT * FROM links WHERE source_uuid = ? ORDER BY target_path",
            (uuid,)
        )
        out_links = out_cursor.fetchall()

        if out_links:
            prefix = "  " * (level + 1)
            click.echo(f"{prefix}[{level + 1}] {uuid} 的出边:")
            for link in out_links:
                relations = json.loads(link["relations_json"]) if link["relations_json"] else []
                rel_str = ", ".join(relations)
                click.echo(f"{prefix}  -> {link['target_path']} (uuid: {link['target_uuid']}) [{rel_str}]")

                # 将未访问的目标加入队列
                if link["target_uuid"] not in visited:
                    visited.add(link["target_uuid"])
                    queue.append((link["target_uuid"], level + 1))


def print_document(doc):
    """打印文档信息"""
    click.echo(f"UUID:   {doc['uuid']}")
    click.echo(f"路径:   {doc['path']}")
    click.echo(f"更新:   {doc['updated_at']}")
    click.echo("")


def print_links(out_links, in_links):
    """打印出入边关系（旧行为）"""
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
