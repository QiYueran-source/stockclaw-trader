#!/opt/hermes/.venv/bin/python3

import click
import sqlite3
import json
import os
from pathlib import Path
from typing import Optional

SKILL_ROOT_PATH = Path(__file__).parent.parent
DATABASE_PATH = str(SKILL_ROOT_PATH / "database" / "hermes_trade.db")
ACCOUNT_TABLE_NAME = 'account'


def get_db():
    """获取数据库连接"""
    db_path = Path(DATABASE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """初始化数据库表"""
    conn = get_db()
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {ACCOUNT_TABLE_NAME} (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            fee TEXT NOT NULL,
            note TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


def validate_fee_json(fee_str: str) -> dict:
    """校验 fee JSON 格式"""
    try:
        fee = json.loads(fee_str)
    except json.JSONDecodeError as e:
        raise click.BadParameter(f"Invalid JSON format: {e}")
    
    if not isinstance(fee, dict):
        raise click.BadParameter("Fee must be a JSON object")
    
    if "version" not in fee:
        raise click.BadParameter("Fee JSON must contain 'version' field")
    
    if "rules" not in fee:
        raise click.BadParameter("Fee JSON must contain 'rules' field")
    
    return fee


@click.group()
def cli():
    """账户管理 CLI"""
    init_db()


@cli.command()
@click.option('--id', required=True, help='账户ID')
@click.option('--name', required=True, help='账户名称')
@click.option('--fee', required=True, help='费用规则，JSON格式')
@click.option('--note', default='', help='账户说明')
def create(id, name, fee, note):
    """创建账户"""
    fee_dict = validate_fee_json(fee)
    
    conn = get_db()
    try:
        conn.execute(
            f"INSERT INTO {ACCOUNT_TABLE_NAME} (id, name, fee, note) VALUES (?, ?, ?, ?)",
            (id, name, json.dumps(fee_dict, ensure_ascii=False), note)
        )
        conn.commit()
        click.echo(f"账户 '{id}' 创建成功")
    except sqlite3.IntegrityError:
        click.echo(f"错误: 账户 '{id}' 已存在", err=True)
    finally:
        conn.close()


@cli.command()
def list():
    """列出所有账户"""
    conn = get_db()
    cursor = conn.execute(f"SELECT id, name, note FROM {ACCOUNT_TABLE_NAME} ORDER BY created_at")
    rows = cursor.fetchall()
    conn.close()
    
    if not rows:
        click.echo("暂无账户")
        return
    
    for row in rows:
        click.echo(f"{row['id']}: {row['name']} - {row['note']}")


@cli.command()
@click.argument('id')
def show(id):
    """查看账户详情"""
    conn = get_db()
    cursor = conn.execute(f"SELECT * FROM {ACCOUNT_TABLE_NAME} WHERE id = ?", (id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        click.echo(f"账户 '{id}' 不存在", err=True)
        return
    
    click.echo(f"ID: {row['id']}")
    click.echo(f"名称: {row['name']}")
    click.echo(f"说明: {row['note']}")
    click.echo(f"费用规则: {row['fee']}")
    click.echo(f"创建时间: {row['created_at']}")
    click.echo(f"更新时间: {row['updated_at']}")


@cli.command()
@click.argument('id')
@click.option('--name', help='新账户名称')
@click.option('--fee', help='新费用规则，JSON格式')
@click.option('--note', help='新账户说明')
def update(id, name, fee, note):
    """更新账户信息"""
    conn = get_db()
    cursor = conn.execute(f"SELECT id FROM {ACCOUNT_TABLE_NAME} WHERE id = ?", (id,))
    if not cursor.fetchone():
        click.echo(f"账户 '{id}' 不存在", err=True)
        conn.close()
        return
    
    updates = []
    params = []
    
    if name:
        updates.append("name = ?")
        params.append(name)
    
    if fee:
        fee_dict = validate_fee_json(fee)
        updates.append("fee = ?")
        params.append(json.dumps(fee_dict, ensure_ascii=False))
    
    if note is not None:
        updates.append("note = ?")
        params.append(note)
    
    if not updates:
        click.echo("没有需要更新的字段")
        conn.close()
        return
    
    updates.append("updated_at = CURRENT_TIMESTAMP")
    params.append(id)
    
    conn.execute(
        f"UPDATE {ACCOUNT_TABLE_NAME} SET {', '.join(updates)} WHERE id = ?",
        params
    )
    conn.commit()
    conn.close()
    
    click.echo(f"账户 '{id}' 更新成功")


@cli.command()
@click.argument('id')
@click.confirmation_option(prompt='确定要删除该账户吗？')
def delete(id):
    """删除账户"""
    conn = get_db()
    cursor = conn.execute(f"SELECT id FROM {ACCOUNT_TABLE_NAME} WHERE id = ?", (id,))
    if not cursor.fetchone():
        click.echo(f"账户 '{id}' 不存在", err=True)
        conn.close()
        return
    
    conn.execute(f"DELETE FROM {ACCOUNT_TABLE_NAME} WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    
    click.echo(f"账户 '{id}' 删除成功")


if __name__ == '__main__':
    cli()