#!/opt/hermes/.venv/bin/python3

"""全库对账与重建"""

from __future__ import annotations

from dataclasses import dataclass, field

import click

from . import api
from .config import KNOWLEDGE_ROOT
from .db import get_all_mappings
from .sync import delete_file, scan_local_files, sync_file


@dataclass
class ReconcilePlan:
    to_sync: list[str] = field(default_factory=list)
    to_update: list[str] = field(default_factory=list)
    to_delete: list[str] = field(default_factory=list)
    in_sync: list[str] = field(default_factory=list)


def compute_plan() -> ReconcilePlan:
    local_files = scan_local_files()
    mappings = {row["relative_path"]: row for row in get_all_mappings()}
    plan = ReconcilePlan()

    for rel, content_hash in sorted(local_files.items()):
        mapping = mappings.get(rel)
        if mapping is None:
            plan.to_sync.append(rel)
        elif mapping["content_hash"] != content_hash:
            plan.to_update.append(rel)
        else:
            plan.in_sync.append(rel)

    for rel in sorted(mappings):
        if rel not in local_files:
            plan.to_delete.append(rel)

    return plan


def print_plan(plan: ReconcilePlan) -> None:
    click.echo("=== 对账报告 ===")
    click.echo(f"已同步: {len(plan.in_sync)}")
    click.echo(f"待同步: {len(plan.to_sync)}")
    for rel in plan.to_sync:
        click.echo(f"  + {rel}")
    click.echo(f"待更新: {len(plan.to_update)}")
    for rel in plan.to_update:
        click.echo(f"  ~ {rel}")
    click.echo(f"待删除云端: {len(plan.to_delete)}")
    for rel in plan.to_delete:
        click.echo(f"  - {rel}")


def reconcile(dry_run: bool = False) -> None:
    if not api.check_environment_variables():
        raise click.ClickException("环境变量校验未通过")

    if not KNOWLEDGE_ROOT.exists():
        raise click.ClickException(f"knowledge 目录不存在: {KNOWLEDGE_ROOT}")

    plan = compute_plan()
    print_plan(plan)

    if dry_run:
        click.echo("\n(dry-run 模式，未执行写操作)")
        return

    total = len(plan.to_delete) + len(plan.to_sync) + len(plan.to_update)
    if total == 0:
        click.echo("\n无需修复")
        return

    click.echo(f"\n开始修复，共 {total} 项...")
    for rel in plan.to_delete:
        delete_file(rel)
    for rel in plan.to_sync + plan.to_update:
        sync_file(rel)
    click.echo("对账修复完成")


def rebuild(*, yes: bool = False) -> None:
    if not api.check_environment_variables():
        raise click.ClickException("环境变量校验未通过")

    if not KNOWLEDGE_ROOT.exists():
        raise click.ClickException(f"knowledge 目录不存在: {KNOWLEDGE_ROOT}")

    mappings = get_all_mappings()
    local_files = scan_local_files()
    click.echo(f"映射记录: {len(mappings)} 条")
    click.echo(f"本地文件: {len(local_files)} 个")

    if not yes:
        click.confirm(
            "将删除所有映射对应的云端对象，清空映射后按本地全量重新同步，是否继续?",
            abort=True,
        )

    click.echo("\n步骤 1/2: 清理云端与映射...")
    for row in mappings:
        delete_file(row["relative_path"])

    click.echo("\n步骤 2/2: 全量同步本地文件...")
    synced = 0
    failed = 0
    for rel in sorted(local_files):
        try:
            sync_file(rel)
            synced += 1
        except click.ClickException as exc:
            click.echo(f"  失败 {rel}: {exc}", err=True)
            failed += 1

    click.echo(f"\n重建完成: 成功 {synced}, 失败 {failed}")
