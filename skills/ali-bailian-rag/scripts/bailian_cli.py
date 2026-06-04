#!/opt/hermes/.venv/bin/python3

"""阿里云百炼知识库 CLI"""

import click

from bailian_lib.db import init_db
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


if __name__ == "__main__":
    cli()
