#!/opt/hermes/.venv/bin/python3

import click
import sqlite3
import json
from pathlib import Path

SKILL_ROOT_PATH = Path(__file__).parent.parent
DATABASE_PATH = str(SKILL_ROOT_PATH / "database" / "hermes_trade.db")
WATCHLIST_TABLE_NAME = "watchlist"
VALID_STATUS = {"watching", "candidate", "trading"}


def get_db():
    """获取数据库连接"""
    db_path = Path(DATABASE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """初始化自选股表"""
    conn = get_db()
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {WATCHLIST_TABLE_NAME} (
            code TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            status TEXT NOT NULL,
            systems TEXT NOT NULL,
            reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


def validate_status(status: str) -> str:
    """校验状态字段"""
    if status not in VALID_STATUS:
        raise click.BadParameter(
            f"状态必须是以下之一: {', '.join(sorted(VALID_STATUS))}"
        )
    return status


def validate_systems_json(systems_str: str) -> list:
    """校验 systems JSON 格式"""
    try:
        systems = json.loads(systems_str)
    except json.JSONDecodeError as e:
        raise click.BadParameter(f"Invalid JSON format: {e}")

    if not isinstance(systems, list):
        raise click.BadParameter("systems 必须是 JSON 数组")

    for item in systems:
        if not isinstance(item, dict):
            raise click.BadParameter("systems 数组中的每一项都必须是 JSON 对象")

        if "id" not in item:
            raise click.BadParameter("每个体系对象必须包含 'id' 字段")

        if "name" not in item:
            raise click.BadParameter("每个体系对象必须包含 'name' 字段")

        if "reason" not in item:
            raise click.BadParameter("每个体系对象必须包含 'reason' 字段")

    return systems


@click.group()
def cli():
    """自选股管理 CLI"""
    init_db()


@cli.command()
@click.option("--code", required=True, help="证券代码")
@click.option("--name", required=True, help="证券名称")
@click.option("--status", required=True, help="状态：watching/candidate/trading")
@click.option("--systems", required=True, help="交易体系，JSON 数组格式")
@click.option("--reason", default="", help="入选原因或补充说明")
def create(code, name, status, systems, reason):
    """创建自选股记录"""
    validate_status(status)
    systems_list = validate_systems_json(systems)

    conn = get_db()
    try:
        conn.execute(
            f"""
            INSERT INTO {WATCHLIST_TABLE_NAME} (code, name, status, systems, reason)
            VALUES (?, ?, ?, ?, ?)
            """,
            (code, name, status, json.dumps(systems_list, ensure_ascii=False), reason)
        )
        conn.commit()
        click.echo(f"自选股 '{code}' 创建成功")
    except sqlite3.IntegrityError:
        click.echo(f"错误: 自选股 '{code}' 已存在", err=True)
    finally:
        conn.close()


@cli.command(name="list")
@click.option("--status", help="按状态筛选：watching/candidate/trading")
def list_watchlist(status):
    """列出所有自选股"""
    conn = get_db()

    if status:
        validate_status(status)
        cursor = conn.execute(
            f"""
            SELECT code, name, status, reason
            FROM {WATCHLIST_TABLE_NAME}
            WHERE status = ?
            ORDER BY updated_at DESC
            """,
            (status,)
        )
    else:
        cursor = conn.execute(
            f"""
            SELECT code, name, status, reason
            FROM {WATCHLIST_TABLE_NAME}
            ORDER BY updated_at DESC
            """
        )

    rows = cursor.fetchall()
    conn.close()

    if not rows:
        click.echo("暂无自选股")
        return

    for row in rows:
        reason = row["reason"] or ""
        click.echo(f"{row['code']}: {row['name']} - {row['status']} - {reason}")


@cli.command()
@click.argument("code")
def show(code):
    """查看自选股详情"""
    conn = get_db()
    cursor = conn.execute(
        f"SELECT * FROM {WATCHLIST_TABLE_NAME} WHERE code = ?",
        (code,)
    )
    row = cursor.fetchone()
    conn.close()

    if not row:
        click.echo(f"自选股 '{code}' 不存在", err=True)
        return

    click.echo(f"代码: {row['code']}")
    click.echo(f"名称: {row['name']}")
    click.echo(f"状态: {row['status']}")
    click.echo(f"交易体系: {row['systems']}")
    click.echo(f"原因: {row['reason']}")
    click.echo(f"创建时间: {row['created_at']}")
    click.echo(f"更新时间: {row['updated_at']}")


@cli.command()
@click.argument("code")
@click.option("--name", help="新证券名称")
@click.option("--status", help="新状态：watching/candidate/trading")
@click.option("--systems", help="新交易体系，JSON 数组格式")
@click.option("--reason", help="新的原因或补充说明")
def update(code, name, status, systems, reason):
    """更新自选股信息"""
    conn = get_db()
    cursor = conn.execute(
        f"SELECT code FROM {WATCHLIST_TABLE_NAME} WHERE code = ?",
        (code,)
    )
    if not cursor.fetchone():
        click.echo(f"自选股 '{code}' 不存在", err=True)
        conn.close()
        return

    updates = []
    params = []

    if name:
        updates.append("name = ?")
        params.append(name)

    if status:
        validate_status(status)
        updates.append("status = ?")
        params.append(status)

    if systems:
        systems_list = validate_systems_json(systems)
        updates.append("systems = ?")
        params.append(json.dumps(systems_list, ensure_ascii=False))

    if reason is not None:
        updates.append("reason = ?")
        params.append(reason)

    if not updates:
        click.echo("没有需要更新的字段")
        conn.close()
        return

    updates.append("updated_at = CURRENT_TIMESTAMP")
    params.append(code)

    conn.execute(
        f"UPDATE {WATCHLIST_TABLE_NAME} SET {', '.join(updates)} WHERE code = ?",
        params
    )
    conn.commit()
    conn.close()

    click.echo(f"自选股 '{code}' 更新成功")


@cli.command()
@click.argument("code")
@click.confirmation_option(prompt="确定要删除该自选股吗？")
def delete(code):
    """删除自选股"""
    conn = get_db()
    cursor = conn.execute(
        f"SELECT code FROM {WATCHLIST_TABLE_NAME} WHERE code = ?",
        (code,)
    )
    if not cursor.fetchone():
        click.echo(f"自选股 '{code}' 不存在", err=True)
        conn.close()
        return

    conn.execute(
        f"DELETE FROM {WATCHLIST_TABLE_NAME} WHERE code = ?",
        (code,)
    )
    conn.commit()
    conn.close()

    click.echo(f"自选股 '{code}' 删除成功")


if __name__ == "__main__":
    cli()
