#!/opt/hermes/.venv/bin/python3

"""阿里云百炼知识库 CLI"""

import click

from bailian_lib.db import init_db
from bailian_lib.config import SKILL_ROOT
from bailian_lib.failed_syncs import list_failures, get_pending_failures, mark_retried, mark_resolved
from bailian_lib.query import list_remote, retrieve_query, show_file, show_status
from bailian_lib.reconcile import reconcile, rebuild
from bailian_lib.sync import delete_file, sync_file


@click.group()
def cli():
    """阿里云百炼知识库管理 CLI"""
    init_db()


# --- 操纵 ---

@cli.command("sync-file")
@click.argument("path")
def cmd_sync_file(path):
    """同步单个文件到云端知识库（新增/修改）"""
    sync_file(path)


@cli.command("delete-file")
@click.argument("path")
def cmd_delete_file(path):
    """删除单个文件并同步删除云端对象"""
    delete_file(path)


@cli.command("reconcile")
@click.option("--dry-run", is_flag=True, help="只比较差异，不执行写操作")
def cmd_reconcile(dry_run):
    """对账本地 knowledge/ 与云端映射，修复不一致"""
    reconcile(dry_run=dry_run)


@cli.command("rebuild")
@click.option("--yes", "-y", is_flag=True, help="跳过确认提示")
def cmd_rebuild(yes):
    """按本地 knowledge/ 全量重建目标知识库"""
    rebuild(yes=yes)


# --- 查询 ---

@cli.command("list-remote")
@click.option(
    "--layer",
    type=click.Choice(["index", "datacenter", "both"]),
    default="both",
    help="列出哪一层",
)
def cmd_list_remote(layer):
    """列出云端知识库或数据连接层中的文件"""
    list_remote(layer=layer)


@cli.command("status")
def cmd_status():
    """查看知识库同步状态概览"""
    show_status()


@cli.command("show-file")
@click.argument("path")
def cmd_show_file(path):
    """查看本地文件对应的云端映射与状态"""
    show_file(path)


@cli.command("retrieve")
@click.argument("question")
@click.option("--top-k", default=5, show_default=True, help="返回候选数量")
@click.option("--show-source/--no-show-source", default=True, help="显示来源与本地路径")
def cmd_retrieve(question, top_k, show_source):
    """根据自然语言问题检索知识库"""
    retrieve_query(question, top_k=top_k, show_source=show_source)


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
            if action in ("sync-file", "update"):
                sync_file(path)
            elif action == "delete-file":
                delete_file(path)
            else:
                sync_file(path)
            mark_resolved(SKILL_ROOT, r["_file"])
            success += 1
        except Exception as exc:
            click.echo(f"  仍然失败: {exc}", err=True)
            still_failed += 1

    click.echo(f"\n重试完成: 成功 {success}, 仍然失败 {still_failed}")


if __name__ == "__main__":
    cli()
