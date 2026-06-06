#!/opt/hermes/.venv/bin/python3

"""知识图谱 CLI 工具

提供 sync / remove / query / rebuild 命令，
用于维护和查询 knowledge 目录下的文档图谱。
"""

import click

from kg_lib.config import SKILL_ROOT
from kg_lib.db import init_db
from kg_lib.failed_syncs import list_failures, get_pending_failures, mark_retried, mark_resolved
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


# --- 失败记录 ---

@cli.command("list-failed")
@click.option("--all", "show_all", is_flag=True, help="显示所有记录（含已解决）")
def cmd_list_failed(show_all):
    """列出同步失败记录"""
    if show_all:
        records = list_failures(SKILL_ROOT)
    else:
        records = get_pending_failures(SKILL_ROOT)

    if not records:
        click.echo("无失败记录")
        return

    click.echo(f"共 {len(records)} 条失败记录:\n")
    for r in records:
        click.echo(f"  [{r.get('status', 'unknown')}] {r.get('path')}")
        click.echo(f"    操作: {r.get('action')}")
        click.echo(f"    时间: {r.get('failed_at')}")
        click.echo(f"    错误: {r.get('error_summary')}")
        click.echo(f"    重试: {r.get('retry_count', 0)} 次")
        click.echo(f"    文件: {r.get('_file')}")
        click.echo()


@cli.command("retry-failed")
@click.option("--path", "doc_path", help="只重试指定路径的失败记录")
def cmd_retry_failed(doc_path):
    """重试失败的同步操作"""
    records = get_pending_failures(SKILL_ROOT)

    if doc_path:
        records = [r for r in records if r.get("path") == doc_path]

    if not records:
        click.echo("无待重试的失败记录")
        return

    click.echo(f"待重试 {len(records)} 条记录:\n")
    success = 0
    still_failed = 0
    for r in records:
        path = r.get("path", "")
        action = r.get("action", "")
        click.echo(f"重试: {path} ({action})")
        mark_retried(SKILL_ROOT, r["_file"])
        try:
            if action == "remove":
                filepath = KNOWLEDGE_ROOT / path
                remove_document(filepath=filepath)
            else:
                filepath = KNOWLEDGE_ROOT / path
                sync_document(filepath)
            mark_resolved(SKILL_ROOT, r["_file"])
            success += 1
        except Exception as exc:
            click.echo(f"  仍然失败: {exc}", err=True)
            still_failed += 1

    click.echo(f"\n重试完成: 成功 {success}, 仍然失败 {still_failed}")


if __name__ == "__main__":
    cli()
