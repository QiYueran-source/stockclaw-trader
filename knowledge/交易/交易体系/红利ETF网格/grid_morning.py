#!/opt/hermes/.venv/bin/python3
"""
红利ETF网格 · 早间简报脚本 (09:15)

纯脚本模式：交易日检查 + 读取今日交易计划 + 格式化输出关键参数
cronjob 配置: no_agent=true, deliver=origin
"""

import sys
import os
import subprocess
from pathlib import Path
from datetime import datetime, date

VENV_PYTHON = "/opt/hermes/.venv/bin/python3"
KNOWLEDGE_ROOT = Path("/hermes-trader/knowledge")
TRADE_PLAN_DIR = KNOWLEDGE_ROOT / "交易/交易计划"


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def run(cmd, timeout=60):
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
    if d is None:
        d = date.today()
    date_str = d.strftime("%Y%m%d")
    code = f"""
import tushare as ts, os
ts.set_token(os.environ.get('TUSHARE_TOKEN', ''))
pro = ts.pro_api()
df = pro.trade_cal(exchange='SSE', start_date='{date_str}', end_date='{date_str}', is_open=1)
print(len(df) if df is not None else 0)
"""
    result = run([VENV_PYTHON, "-c", code], timeout=15)
    return result.strip() == "1"


def main():
    today = date.today()
    log(f"早间简报模式 | 日期: {today}")

    if not is_trading_day(today):
        log("今日非交易日，跳过")
        return

    # 查找今日交易计划文件
    plan_date_dir = TRADE_PLAN_DIR / today.strftime("%Y-%m-%d")
    if not plan_date_dir.exists():
        log(f"今日交易计划目录不存在: {plan_date_dir}")
        log("请在昨晚生成计划后再确认早间简报")
        print("⚠️ 今日交易计划尚未生成，请先执行 17:00 晚间计划。")
        return

    # 查找计划文件
    plan_files = list(plan_date_dir.glob("*_交易计划.md"))
    if not plan_files:
        log("今日无交易计划文件")
        return

    # 读取最近的计划文件
    plan_file = plan_files[-1]
    log(f"读取交易计划: {plan_file.name}")

    with open(plan_file, encoding="utf-8") as f:
        plan_text = f.read()

    # 解析关键信息
    info = {
        "标的": "",
        "基准价": "",
        "市场状态": "",
        "买入步长": "",
        "卖出步长": "",
        "网格档数": "",
        "价格区间": "",
        "流程": "",
    }

    for line in plan_text.split("\n"):
        line_stripped = line.strip()
        # 表格行或键值行
        for key in info:
            if key in line_stripped and ("|" in line_stripped or ":" in line_stripped or "跌" in line_stripped or "涨" in line_stripped):
                # 提取值（表格行用 | 分隔）
                if "|" in line_stripped:
                    parts = [p.strip() for p in line_stripped.split("|") if p.strip()]
                    if len(parts) >= 2:
                        # 找 key 在哪个位置，取下一个值
                        for i, p in enumerate(parts):
                            if key in p:
                                if i + 1 < len(parts):
                                    info[key] = parts[i + 1]
                                elif i + 2 < len(parts):
                                    info[key] = parts[i + 2]
                elif ":" in line_stripped:
                    parts = line_stripped.split(":", 1)
                    if len(parts) == 2:
                        info[key] = parts[1].strip()

    # 输出简报
    print(f"\n📌 今日网格参数 ({today})")
    print("=" * 40)
    print(f"📌 标的：{info['标的']}")
    print(f"📌 基准价取价：9:25 集合竞价开盘价（参考 {info['基准价']}）")
    print(f"📌 市场状态：{info['市场状态']}")
    print(f"📌 买入步长：跌 {info['买入步长']} 触发")
    print(f"📌 卖出步长：涨 {info['卖出步长']} 触发")
    print(f"📌 网格档数：{info['网格档数']}")
    print(f"📌 价格区间：{info['价格区间']}（参考值）")
    print(f"📌 流程：{info['流程'] if info['流程'] else '9:25开盘 → 9:30提交 → 10:00前确认'}")
    print("=" * 40)
    print("\n条件单确认提交了吗？")


if __name__ == "__main__":
    main()
