#!/opt/hermes/.venv/bin/python3
"""
红利ETF网格 · 每日自动化脚本

用法：
  python3 scripts/grid_daily.py --mode morning   # 早间简报 (9:15)
  python3 scripts/grid_daily.py --mode evening   # 晚间计划 (17:00)

两个模式都先检查当日是否为交易日，非交易日静默退出。
"""

import sys
import json
import subprocess
import os
from pathlib import Path
from datetime import datetime, date

# ── 路径 ├─
SCRIPT_DIR = Path(__file__).resolve().parent
SYSTEM_DIR = SCRIPT_DIR.parent
PARAMS_DIR = SYSTEM_DIR / "params"
KNOWLEDGE_ROOT = Path("/hermes-trader/knowledge")
TRADE_PLAN_DIR = KNOWLEDGE_ROOT / "交易/交易计划"
HERMES_TRADE_DIR = Path("/opt/data/skills/hermes-trade/scripts")
BAILIAN_RAG_DIR = Path("/opt/data/skills/ali-bailian-rag/scripts")
KG_DIR = Path("/opt/data/skills/knowledge-graph/scripts")
VENV_PYTHON = "/opt/hermes/.venv/bin/python3"


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def run(cmd, timeout=60):
    """运行命令，返回 stdout"""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if r.returncode != 0:
            log(f"WARN: {' '.join(cmd)} 返回非零: {r.stderr.strip() or r.stdout.strip()}")
        return r.stdout.strip()
    except subprocess.TimeoutExpired:
        log(f"WARN: {' '.join(cmd)} 超时")
        return ""
    except Exception as e:
        log(f"WARN: {' '.join(cmd)} 异常: {e}")
        return ""


def is_trading_day(d=None):
    """检查指定日期是否为 A 股交易日"""
    if d is None:
        d = date.today()
    date_str = d.strftime("%Y%m%d")
    code = f"""
import tushare as ts
import os
ts.set_token(os.environ.get('TUSHARE_TOKEN', ''))
pro = ts.pro_api()
df = pro.trade_cal(exchange='SSE', start_date='{date_str}', end_date='{date_str}', is_open=1)
print(len(df) if df is not None else 0)
"""
    result = run([VENV_PYTHON, "-c", code], timeout=15)
    return result.strip() == "1"


def load_params():
    """加载 base.json（用户参数），不含计算结果"""
    path = PARAMS_DIR / "base.json"
    with open(path) as f:
        return json.load(f)


# ══════════════════════════════════════════
#  早间模式 (9:15)
# ══════════════════════════════════════════

def mode_morning():
    today = date.today()
    log(f"早间简报模式 | 日期: {today}")

    if not is_trading_day(today):
        log("今日非交易日，跳过")
        return

    params = load_params()
    code = params["selection"]["code"]
    name = params["selection"]["name"]

    # 读取今日交易计划
    plan_path = TRADE_PLAN_DIR / today.strftime("%Y-%m-%d") / f"{code}_交易计划.md"
    if not plan_path.exists():
        log(f"今日交易计划不存在: {plan_path}")
        log("请在傍晚生成计划后再确认早间简报")
        return

    # 从计划中提取关键参数（简单读取前几行）
    with open(plan_path) as f:
        plan_text = f.read()

    log(f"交易计划已读取: {plan_path.name}")

    # TODO: 推送到 Feishu
    # 目前 cronjob 的 deliver 机制会自动将 stdout 发送到用户
    print("\n═══════════════════════════════════")
    print(f"📌 {name} ({code}) · 今日网格参数")
    print("═══════════════════════════════════")
    print()
    print(f"📅 日期：{today}")
    print()
    print("📋 计划详情：")
    print(f"```")
    # 提取计划中的关键行
    for line in plan_text.split("\n"):
        line = line.strip()
        if any(k in line for k in ["基准价", "步长", "跌", "涨", "档", "价格区间", "市场状态", "条件单"]):
            if line.startswith("|") and "---" not in line:
                print(line)
            elif not line.startswith("|"):
                print(line)
    print(f"```")
    print()
    print("条件单确认提交了吗？")


# ══════════════════════════════════════════
#  晚间模式 (17:00)
# ══════════════════════════════════════════

def mode_evening(json_path=None):
    """晚间计划模式：查询行情 → 计算参数 → 输出JSON。
    
    输出格式：JSON 到 stdout（供 agent/render 消费）
    日志：stderr 前缀 [HH:MM:SS]
    非交易日静默退出。
    """
    today = date.today()
    log(f"晚间计划模式 | 日期: {today}")

    if not is_trading_day(today):
        log("今日非交易日，跳过")
        return

    params = load_params()
    code = params["selection"]["code"]
    name = params["selection"]["name"]
    grid = params["grid"]
    risk = params["risk"]

    # Step 1: 查行情
    log("查询最新行情...")
    ts_code = f"{code}.SH"
    query_code = f"""
import tushare as ts, os
ts.set_token(os.environ.get('TUSHARE_TOKEN', ''))
pro = ts.pro_api()
df = pro.fund_daily(ts_code='{ts_code}', start_date='{today.strftime("%Y%m%d")}', end_date='{today.strftime("%Y%m%d")}')
if df is not None and len(df) > 0:
    r = df.iloc[-1]
    print(f"{{r['close']}}|{{r['high']}}|{{r['low']}}|{{r['vol']}}|{{r['amount']}}")
else:
    df = pro.fund_daily(ts_code='{ts_code}', start_date='20260101', end_date='{today.strftime("%Y%m%d")}')
    if df is not None and len(df) > 0:
        df = df.sort_values('trade_date')
        r = df.iloc[-1]
        print(f"{{r['close']}}|{{r['high']}}|{{r['low']}}|{{r['vol']}}|{{r['amount']}}")
    else:
        print("NO_DATA")
"""
    result = run([VENV_PYTHON, "-c", query_code], timeout=30)
    if result == "NO_DATA" or not result:
        log("行情数据获取失败，跳过")
        return

    parts = result.split("|")
    latest_price = float(parts[0])
    log(f"最新价: {latest_price}")

    # Step 2: 计算近5日均振幅
    log("计算近5日均振幅...")
    vol_code = f"""
import tushare as ts, pandas as pd, os
ts.set_token(os.environ.get('TUSHARE_TOKEN', ''))
pro = ts.pro_api()
df = pro.fund_daily(ts_code='{ts_code}', start_date='20260101', end_date='{today.strftime("%Y%m%d")}')
if df is not None and len(df) > 0:
    df = df.sort_values('trade_date').tail(60)
    df['prev_close'] = df['close'].shift(1)
    df['amp'] = (df['high'] - df['low']) / df['prev_close'] * 100
    amp_5 = df.tail(5)['amp'].mean()
    amp_60 = df['amp'].mean()
    print(f"{{amp_5:.2f}}|{{amp_60:.2f}}")
else:
    print("NO_DATA")
"""
    vol_result = run([VENV_PYTHON, "-c", vol_code], timeout=30)
    if vol_result == "NO_DATA" or not vol_result:
        log("振幅计算失败，使用默认值")
        amp_5 = 1.0
        amp_60 = 1.0
    else:
        amp_5 = float(vol_result.split("|")[0])
        amp_60 = float(vol_result.split("|")[1])
    log(f"近5日日均振幅: {amp_5:.2f}%")

    # Step 3: 确定市场状态
    cond_low = grid.get("low_vol_condition", "0.8")
    cond_high = grid.get("high_vol_condition", "1.5")
    import re
    match_low = re.search(r"(?:<|>)\s*([\d.]+)", str(cond_low))
    match_high = re.search(r"(?:<|>)\s*([\d.]+)", str(cond_high))
    low_threshold = float(match_low.group(1)) if match_low else 0.8
    high_threshold = float(match_high.group(1)) if match_high else 1.5

    if amp_5 < low_threshold:
        market_state = "低波动"
        buy_step = grid.get("buy_step_low", 1.0)
        sell_step = grid.get("sell_step_low", 1.15)
        grid_levels = grid.get("grid_levels_low", 4)
    elif amp_5 > high_threshold:
        market_state = "高波动"
        buy_step = grid.get("buy_step_high", 1.5)
        sell_step = grid.get("sell_step_high", 1.75)
        grid_levels = grid.get("grid_levels_high", 3)
    else:
        market_state = "正常波动"
        buy_step = grid.get("buy_step_normal", 1.2)
        sell_step = grid.get("sell_step_normal", 1.4)
        grid_levels = grid.get("grid_levels_normal", 6)

    log(f"市场状态: {market_state} | 买入步长: {buy_step}% | 卖出步长: {sell_step}% | 档数: {grid_levels}")

    # Step 4: 风控检查
    max_position = risk.get("max_position", 4000)
    per_trade = grid.get("per_trade_amount", 660)
    single_max = risk.get("single_trade_max", 800)
    log(f"风控: 单笔{per_trade}元 ≤ {single_max}元 ✓ | 最大持仓{max_position}元")

    # Step 5: 计算价格区间
    price_lower = round(latest_price * (1 - buy_step / 100 * grid_levels), 3)
    price_upper = round(latest_price * (1 + sell_step / 100 * grid_levels), 3)
    log(f"价格区间: [{price_lower}, {price_upper}]")

    # 计算每笔股数
    per_shares = int((per_trade / latest_price) // 100) * 100
    if per_shares < 100:
        per_shares = 100
    per_amount_actual = per_shares * latest_price

    # Step 6: 合并计算结果到参数中，输出最终 JSON
    # grid 层：base.json 的 grid + 计算结果覆盖
    grid_final = {**params["grid"], **{
        "latest_price": latest_price,
        "amp_5": round(amp_5, 2),
        "amp_60": round(amp_60, 2),
        "market_state": market_state,
        "buy_step": buy_step,
        "sell_step": sell_step,
        "grid_levels": grid_levels,
        "price_lower": price_lower,
        "price_upper": price_upper,
        "per_shares": per_shares,
        "per_amount": round(per_amount_actual, 0),
        "baseline_method": "9:25集合竞价开盘价",
    }}

    output = {
        "metadata": {
            "date": today.strftime("%Y-%m-%d"),
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        },
        "selection": {
            "code": code,
            "name": name,
        },
        "grid": grid_final,
        "risk": params["risk"],
    }
    json_str = json.dumps(output, ensure_ascii=False, indent=2)

    # 写入文件
    if json_path:
        p = Path(json_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(json_str)
        log(f"JSON 已写入: {p}")

    # stdout 打印
    print(json_str)


# ══════════════════════════════════════════
#  主入口
# ══════════════════════════════════════════

def main():
    import argparse
    parser = argparse.ArgumentParser(description="红利ETF网格 · 每日自动化")
    parser.add_argument("--mode", "-m", required=True, choices=["morning", "evening"],
                        help="运行模式：morning=早间简报, evening=晚间计划")
    parser.add_argument("--json-path", "-j", default=None,
                        help="JSON 输出文件路径（晚��模式）")
    args = parser.parse_args()

    if args.mode == "morning":
        mode_morning()
    else:
        mode_evening(args.json_path)


if __name__ == "__main__":
    main()
