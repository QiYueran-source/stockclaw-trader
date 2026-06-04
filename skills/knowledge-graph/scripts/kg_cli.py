#!/opt/hermes/.venv/bin/python3

"""知识图谱 CLI 工具

提供 sync / remove / query / rebuild 命令，
用于维护和查询 knowledge 目录下的文档图谱。
"""

import click

from kg_lib.db import init_db
from kg_lib.sync import sync_document, remove_document, rebuild_graph, KNOWLEDGE_ROOT
from kg_lib.query import query_by_uuid, query_by_path


@click.group()
def cli():
    """知识图谱管理 CLI"""
    init_db()


@cli.command()
@click.option("--path", "doc_path", required=True, help="文档路径（相对于 knowledge 根目录）")
def sync(doc_path):
    """同步单个文档到知识图谱"""
    filepath = KNOWLEDGE_ROOT / doc_path
    if not filepath.exists():
        click.echo(f"错误: 文件不存在: {filepath}", err=True)
        return
    sync_document(filepath)


@cli.command()
@click.option("--path", "doc_path", help="文档路径（相对于 knowledge 根目录）")
@click.option("--uuid", "doc_uuid", help="文档 UUID")
def remove(doc_path, doc_uuid):
    """从知识图谱中删除文档"""
    filepath = None
    if doc_path:
        filepath = KNOWLEDGE_ROOT / doc_path
    remove_document(filepath=filepath, uuid=doc_uuid)


@cli.command()
@click.option("--uuid", "doc_uuid", help="按 UUID 查询")
@click.option("--path", "doc_path", help="按路径查询（相对于 knowledge 根目录）")
@click.option("--depth", type=int, default=1, help="查询深度，默认 1（仅直接邻居）")
def query(doc_uuid, doc_path, depth):
    """查询文档及其关系，支持指定查询深度"""
    if doc_uuid:
        query_by_uuid(doc_uuid, depth)
    elif doc_path:
        query_by_path(doc_path, depth)
    else:
        click.echo("错误: 需要指定 --uuid 或 --path", err=True)


@cli.command()
def rebuild():
    """全库重建知识图谱"""
    rebuild_graph()


if __name__ == "__main__":
    cli()
