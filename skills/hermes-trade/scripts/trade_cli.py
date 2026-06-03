#!/opt/hermes/.venv/bin/python3

import click
import sqlite3
import json
from pathlib import Path

SKILL_ROOT_PATH = Path(__file__).parent.parent
DATABASE_PATH = str(SKILL_ROOT_PATH / "database" / "hermes_trade.db")
TRADE_TABLE_NAME = "trade"
ACCOUNT_TABLE_NAME = "account"


def get_db():
    """获取数据库连接"""
    db_path = Path(DATABASE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """初始化交易表和索引"""
    conn = get_db()
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {TRADE_TABLE_NAME} (
            id INTEGER PRIMARY KEY,
            account_id TEXT NOT NULL,
            code TEXT NOT NULL,
            name TEXT NOT NULL,
            side TEXT NOT NULL,
            quantity REAL NOT NULL,
            price REAL NOT NULL,
            occurred_at TEXT NOT NULL,
            note TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (account_id) REFERENCES {ACCOUNT_TABLE_NAME}(id)
        )
    """)
    conn.execute(f"""
        CREATE INDEX IF NOT EXISTS idx_trade_account_id
        ON {TRADE_TABLE_NAME}(account_id)
    """)
    conn.execute(f"""
        CREATE INDEX IF NOT EXISTS idx_trade_code
        ON {TRADE_TABLE_NAME}(code)
    """)
    conn.execute(f"""
        CREATE INDEX IF NOT EXISTS idx_trade_occurred_at
        ON {TRADE_TABLE_NAME}(occurred_at)
    """)
    conn.execute(f"""
        CREATE INDEX IF NOT EXISTS idx_trade_account_code_time
        ON {TRADE_TABLE_NAME}(account_id, code, occurred_at)
    """)
    conn.commit()
    conn.close()


def get_account_fee(conn, account_id):
    """获取账户费率规则"""
    cursor = conn.execute(
        f"SELECT fee FROM {ACCOUNT_TABLE_NAME} WHERE id = ?",
        (account_id,)
    )
    row = cursor.fetchone()
    if not row:
        return None
    return json.loads(row["fee"])


def calc_fee(fee_rules, instrument_type, side, quantity, price):
    """根据费率规则计算交易费用

    Args:
        fee_rules: 账户费率规则 dict
        instrument_type: stock 或 etf
        side: buy 或 sell
        quantity: 成交数量
        price: 成交价格

    Returns:
        交易费用（浮点数）
    """
    amount = quantity * price
    rules = fee_rules.get("rules", {})
    type_rules = rules.get(instrument_type, {})

    commission_rate = type_rules.get("commission_rate", 0)
    min_commission = type_rules.get("min_commission", 0)
    stamp_duty_rate = type_rules.get("stamp_duty_rate", 0)
    transfer_fee_rate = type_rules.get("transfer_fee_rate", 0)

    # 佣金
    commission = max(amount * commission_rate, min_commission)
    # 印花税（仅卖出）
    stamp_duty = amount * stamp_duty_rate if side == "sell" else 0
    # 过户费
    transfer_fee = amount * transfer_fee_rate

    return round(commission + stamp_duty + transfer_fee, 2)


def calc_pnl(trades, fee_rules, instrument_type, current_price=None):
    """FIFO 方式计算盈亏

    Args:
        trades: 按 occurred_at 排序的交易记录列表
        fee_rules: 账户费率规则
        instrument_type: stock 或 etf
        current_price: 当前价格，用于计算未闭合盈亏

    Returns:
        dict 包含已闭合盈亏、未闭合仓位信息、总盈亏等
    """
    buy_queue = []  # [(remaining_qty, price, fee), ...]
    closed_pnl = 0.0
    closed_details = []

    for trade in trades:
        side = trade["side"]
        qty = trade["quantity"]
        price = trade["price"]
        fee = calc_fee(fee_rules, instrument_type, side, qty, price)

        if side == "buy":
            buy_queue.append([qty, price, fee])
        elif side == "sell":
            sell_fee = fee
            sell_amount = qty * price
            remaining_sell = qty
            matched_details = []

            while remaining_sell > 0 and buy_queue:
                buy_qty, buy_price, buy_fee = buy_queue[0]
                matched_qty = min(remaining_sell, buy_qty)

                buy_cost = matched_qty * buy_price
                # 按比例分摊买入费用
                buy_fee_share = buy_fee * (matched_qty / buy_qty)

                sell_fee_share = sell_fee * (matched_qty / qty)
                sell_rev = matched_qty * price

                pair_pnl = sell_rev - buy_cost - buy_fee_share - sell_fee_share
                closed_pnl += pair_pnl

                matched_details.append({
                    "buy_price": buy_price,
                    "sell_price": price,
                    "quantity": matched_qty,
                    "pnl": round(pair_pnl, 2)
                })

                buy_queue[0][0] -= matched_qty
                buy_queue[0][2] -= buy_fee_share
                remaining_sell -= matched_qty

                if buy_queue[0][0] < 1e-10:
                    buy_queue.pop(0)

            if matched_details:
                closed_details.append(matched_details)

    # 未闭合仓位
    unclosed_qty = sum(item[0] for item in buy_queue)
    unclosed_cost = sum(item[0] * item[1] for item in buy_queue)
    unclosed_buy_fee = sum(item[2] for item in buy_queue)

    result = {
        "total_buy_qty": sum(t["quantity"] for t in trades if t["side"] == "buy"),
        "total_sell_qty": sum(t["quantity"] for t in trades if t["side"] == "sell"),
        "remaining_qty": round(unclosed_qty, 2),
        "closed_pnl": round(closed_pnl, 2),
    }

    if unclosed_qty > 1e-10 and current_price is not None:
        sell_fee = calc_fee(fee_rules, instrument_type, "sell", unclosed_qty, current_price)
        unclosed_pnl = unclosed_qty * current_price - unclosed_cost - unclosed_buy_fee - sell_fee
        result["unclosed_pnl"] = round(unclosed_pnl, 2)
        result["total_pnl"] = round(closed_pnl + unclosed_pnl, 2)
    elif unclosed_qty > 1e-10:
        result["unclosed_pnl"] = None
        result["total_pnl"] = None
    else:
        result["unclosed_pnl"] = 0.0
        result["total_pnl"] = round(closed_pnl, 2)

    result["closed_details"] = closed_details
    result["unclosed_position"] = {
        "quantity": round(unclosed_qty, 2),
        "avg_cost": round(unclosed_cost / unclosed_qty, 4) if unclosed_qty > 1e-10 else 0,
    }

    return result


def detect_instrument_type(code):
    """根据证券代码判断类型：stock 或 etf"""
    if code.startswith("51") or code.startswith("15") or code.startswith("16"):
        return "etf"
    return "stock"


@click.group()
def cli():
    """交易管理 CLI"""
    init_db()


@cli.command()
@click.option("--account-id", required=True, help="账户ID")
@click.option("--code", required=True, help="证券代码")
@click.option("--name", required=True, help="证券名称")
@click.option("--side", required=True, type=click.Choice(["buy", "sell"]), help="交易方向")
@click.option("--quantity", required=True, type=float, help="成交数量")
@click.option("--price", required=True, type=float, help="成交价格")
@click.option("--occurred-at", required=True, help="交易时间 (YYYY-MM-DD HH:MM:SS)")
@click.option("--note", default="", help="交易备注")
def create(account_id, code, name, side, quantity, price, occurred_at, note):
    """创建交易记录"""
    conn = get_db()
    # 校验账户存在
    cursor = conn.execute(
        f"SELECT id FROM {ACCOUNT_TABLE_NAME} WHERE id = ?",
        (account_id,)
    )
    if not cursor.fetchone():
        click.echo(f"错误: 账户 '{account_id}' 不存在", err=True)
        conn.close()
        return

    try:
        cursor = conn.execute(
            f"""
            INSERT INTO {TRADE_TABLE_NAME} (account_id, code, name, side, quantity, price, occurred_at, note)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (account_id, code, name, side, quantity, price, occurred_at, note)
        )
        conn.commit()
        click.echo(f"交易记录 #{cursor.lastrowid} 创建成功")
    except Exception as e:
        click.echo(f"错误: {e}", err=True)
    finally:
        conn.close()


@cli.command(name="list")
@click.option("--account-id", help="按账户筛选")
@click.option("--code", help="按证券代码筛选")
def list_trades(account_id, code):
    """列出交易记录"""
    conn = get_db()

    query = f"SELECT id, account_id, code, name, side, quantity, price, occurred_at FROM {TRADE_TABLE_NAME}"
    conditions = []
    params = []

    if account_id:
        conditions.append("account_id = ?")
        params.append(account_id)
    if code:
        conditions.append("code = ?")
        params.append(code)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY occurred_at"

    cursor = conn.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        click.echo("暂无交易记录")
        return

    for row in rows:
        side_label = "买入" if row["side"] == "buy" else "卖出"
        click.echo(
            f"#{row['id']} [{row['occurred_at']}] {row['account_id']} "
            f"{side_label} {row['code']} {row['name']} "
            f"{row['quantity']}@{row['price']}"
        )


@cli.command()
@click.argument("id", type=int)
def show(id):
    """查看交易详情"""
    conn = get_db()
    cursor = conn.execute(
        f"SELECT * FROM {TRADE_TABLE_NAME} WHERE id = ?",
        (id,)
    )
    row = cursor.fetchone()
    conn.close()

    if not row:
        click.echo(f"交易记录 #{id} 不存在", err=True)
        return

    side_label = "买入" if row["side"] == "buy" else "卖出"
    click.echo(f"ID: {row['id']}")
    click.echo(f"账户: {row['account_id']}")
    click.echo(f"代码: {row['code']}")
    click.echo(f"名称: {row['name']}")
    click.echo(f"方向: {side_label}")
    click.echo(f"数量: {row['quantity']}")
    click.echo(f"价格: {row['price']}")
    click.echo(f"金额: {round(row['quantity'] * row['price'], 2)}")
    click.echo(f"时间: {row['occurred_at']}")
    click.echo(f"备注: {row['note']}")
    click.echo(f"更新时间: {row['updated_at']}")


@cli.command()
@click.argument("id", type=int)
@click.option("--quantity", type=float, help="新成交数量")
@click.option("--price", type=float, help="新成交价格")
@click.option("--occurred-at", help="新交易时间")
@click.option("--note", help="新备注")
def update(id, quantity, price, occurred_at, note):
    """更新交易记录"""
    conn = get_db()
    cursor = conn.execute(
        f"SELECT id FROM {TRADE_TABLE_NAME} WHERE id = ?",
        (id,)
    )
    if not cursor.fetchone():
        click.echo(f"交易记录 #{id} 不存在", err=True)
        conn.close()
        return

    updates = []
    params = []

    if quantity is not None:
        updates.append("quantity = ?")
        params.append(quantity)
    if price is not None:
        updates.append("price = ?")
        params.append(price)
    if occurred_at is not None:
        updates.append("occurred_at = ?")
        params.append(occurred_at)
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
        f"UPDATE {TRADE_TABLE_NAME} SET {', '.join(updates)} WHERE id = ?",
        params
    )
    conn.commit()
    conn.close()

    click.echo(f"交易记录 #{id} 更新成功")


@cli.command()
@click.argument("id", type=int)
@click.confirmation_option(prompt="确定要删除该交易记录吗？")
def delete(id):
    """删除交易记录"""
    conn = get_db()
    cursor = conn.execute(
        f"SELECT id FROM {TRADE_TABLE_NAME} WHERE id = ?",
        (id,)
    )
    if not cursor.fetchone():
        click.echo(f"交易记录 #{id} 不存在", err=True)
        conn.close()
        return

    conn.execute(f"DELETE FROM {TRADE_TABLE_NAME} WHERE id = ?", (id,))
    conn.commit()
    conn.close()

    click.echo(f"交易记录 #{id} 删除成功")


@cli.command()
@click.option("--account-id", required=True, help="账户ID")
@click.option("--code", required=True, help="证券代码")
@click.option("--price", type=float, help="当前价格（用于计算未闭合盈亏）")
@click.option("--detail", is_flag=True, help="显示详细配对信息")
def pnl(account_id, code, price, detail):
    """计算某账户下某证券的盈亏"""
    conn = get_db()

    # 校验账户存在
    fee_rules = get_account_fee(conn, account_id)
    if fee_rules is None:
        click.echo(f"错误: 账户 '{account_id}' 不存在", err=True)
        conn.close()
        return

    # 查询交易记录
    cursor = conn.execute(
        f"""
        SELECT side, quantity, price, occurred_at
        FROM {TRADE_TABLE_NAME}
        WHERE account_id = ? AND code = ?
        ORDER BY occurred_at
        """,
        (account_id, code)
    )
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        click.echo(f"账户 '{account_id}' 下无 '{code}' 的交易记录")
        return

    trades = [dict(r) for r in rows]
    instrument_type = detect_instrument_type(code)
    result = calc_pnl(trades, fee_rules, instrument_type, current_price=price)

    # 输出摘要
    click.echo(f"账户: {account_id}")
    click.echo(f"证券: {code}")
    click.echo(f"总买入: {result['total_buy_qty']}")
    click.echo(f"总卖出: {result['total_sell_qty']}")
    click.echo(f"剩余数量: {result['remaining_qty']}")
    click.echo(f"已闭合盈亏: {result['closed_pnl']}")

    if result["unclosed_pnl"] is not None:
        click.echo(f"未闭合盈亏: {result['unclosed_pnl']}")
        click.echo(f"总盈亏: {result['total_pnl']}")
    elif result["remaining_qty"] > 0:
        click.echo("未闭合盈亏: 需提供 --price 才能计算")

    if detail:
        click.echo("\n--- 配对明细 ---")
        for i, group in enumerate(result["closed_details"], 1):
            click.echo(f"\n第 {i} 段:")
            for pair in group:
                click.echo(
                    f"  买入@{pair['buy_price']} → 卖出@{pair['sell_price']} "
                    f"× {pair['quantity']} 盈亏: {pair['pnl']}"
                )

        if result["remaining_qty"] > 0:
            pos = result["unclosed_position"]
            click.echo(f"\n未闭合仓位: {pos['quantity']} @ {pos['avg_cost']}")


if __name__ == "__main__":
    cli()
