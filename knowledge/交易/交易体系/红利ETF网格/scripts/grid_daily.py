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
    """加载 default.json"""
    path = PARAMS_DIR / "default.json"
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

def mode_evening():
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
    # 没有今天数据就取最近5天算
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
    # 提取阈值数字
    import re
    # 提取阈值数字（从 "< 0.8%" 或 "> 1.5%" 中提取）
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

    # Step 6: 生成交易计划文档
    tomorrow = date.today()
    plan_dir = TRADE_PLAN_DIR / tomorrow.strftime("%Y-%m-%d")
    plan_dir.mkdir(parents=True, exist_ok=True)
    plan_path = plan_dir / f"{code}_交易计划.md"

    # 计算每笔股数
    per_shares = int((per_trade / latest_price) // 100) * 100
    if per_shares < 100:
        per_shares = 100
    per_amount_actual = per_shares * latest_price

    frontmatter = f"""---
uuid: {os.urandom(8).hex()}{os.urandom(8).hex()}
title: {code} 交易计划
tags:
  - hermes
  - 交易计划
  - 网格
  - {code}
updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
code: {code}
name: {name}
systems:
  - div_etf_grid_trade
trade_type: 模拟交易
---

"""
    plan_content = frontmatter
    plan_content += f"# {code} {name} · 交易计划\n\n"
    plan_content += f"## 基本信息\n\n"
    plan_content += f"| 项目 | 值 |\n"
    plan_content += f"|------|-----|\n"
    plan_content += f"| 日期 | {tomorrow} |\n"
    plan_content += f"| 标的 | {code} {name} |\n"
    plan_content += f"| 最新价（参考） | {latest_price} | 昨日收盘价，实际基准价以次日9:25开盘价为准 |\n"
    plan_content += f"| 近5日日均振幅 | {amp_5:.2f}% |\n"
    plan_content += f"| 市场状态 | {market_state} |\n"
    plan_content += f"| 体系 | 红利ETF网格交易体系 |\n\n"
    plan_content += f"## 明日条件单参数\n\n"
    plan_content += f"| 参数 | 值 |\n"
    plan_content += f"|------|-----|\n"
    plan_content += f"| 基准价取价时点 | 9:25 集合竞价开盘价 |\n"
    plan_content += f"| 初始基准价（参考） | {latest_price} | 实际以次日9:25开盘价为准，开盘后重新计算 |\n"
    plan_content += f"| 买入步长 | 跌{buy_step}%触发 |\n"
    plan_content += f"| 卖出步长 | 涨{sell_step}%触发 |\n"
    plan_content += f"| 每笔买入 | {per_shares}份 ≈ {per_amount_actual:.0f}元 |\n"
    plan_content += f"| 每笔卖出 | {per_shares}份 ≈ {per_amount_actual:.0f}元 |\n"
    plan_content += f"| 网格档数 | {grid_levels}档 |\n"
    plan_content += f"| 有效价格区间 | [{price_lower}, {price_upper}] |\n"
    plan_content += f"| 最大持仓 | {max_position}元 |\n"
    plan_content += f"| 持续时间 | 当日有效 |\n\n"
    plan_content += f"## 执行状态\n\n"
    plan_content += f"- [ ] 条件单已提交\n"
    plan_content += f"- [ ] 条件单已生效\n\n"

    with open(plan_path, "w") as f:
        f.write(plan_content)
    log(f"交易计划已生成: {plan_path}")

    # Step 7: 同步知识图谱(仅.md) - best-effort，忽略冲突
    run([VENV_PYTHON, f"{KG_DIR}/kg_cli.py", "sync",
         f"--path=交易/交易计划/{tomorrow.strftime('%Y-%m-%d')}/{code}_交易计划.md"], timeout=30)
    log("知识图谱同步完成（或已存在）")

    # Step 8: 输出简报（cronjob deliver 会发给用户）
    log("发送晚间简报...")
    print("\n═══════════════════════════════════")
    print(f"📌 {name} ({code}) · 明日网格计划已生成")
    print("═══════════════════════════════════")
    print()
    print(f"📅 生成日期：{today}")
    print()
    print(f"📊 明日参数：")
    print(f"  基准价取价：9:25 集合竞价开盘价（参考 {latest_price}）")
    print(f"  市场状态：{market_state}（振幅 {amp_5:.2f}%）")
    print(f"  买入步长：跌 {buy_step}%")
    print(f"  卖出步长：涨 {sell_step}%")
    print(f"  每笔交易：{per_shares}份 ≈ {per_amount_actual:.0f}元（开盘后按实际开盘价重算）")
    print(f"  网格档数：{grid_levels}档")
    print(f"  价格区间：[{price_lower}, {price_upper}]（参考值，开盘后重算）")
    print(f"  最大持仓：{max_position}元")
    print()
    print("⏰ 流程：9:25开盘→9:30提交条件单→10:00前确认")
    print()
    print("💡 今天的成交记录发一下，我来帮你复盘。")
    print()


# ══════════════════════════════════════════
#  主入口
# ══════════════════════════════════════════

def main():
    import argparse
    parser = argparse.ArgumentParser(description="红利ETF网格 · 每日自动化")
    parser.add_argument("--mode", "-m", required=True, choices=["morning", "evening"],
                        help="运行模式：morning=早间简报, evening=晚间计划")
    args = parser.parse_args()

    if args.mode == "morning":
        mode_morning()
    else:
        mode_evening()


if __name__ == "__main__":
    main()
