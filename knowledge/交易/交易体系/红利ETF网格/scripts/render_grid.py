#!/opt/hermes/.venv/bin/python3
"""
红利低波网格 · 参数渲染工具

读取带 {{section.key}} 占位符的 Markdown 模板文件，
从 params/*.json 中读取参数值替换占位符，输出完整的 Markdown 到 stdout。

用法：
  # 使用最终 JSON 文件渲染
  python3 scripts/render_grid.py --template 网格参数.md --json /tmp/2026-06-05_params.json

  # 使用默认 base.json（不推荐，用于开发测试）
  python3 scripts/render_grid.py --template 网格参数.md
"""

import sys
import json
import re
from pathlib import Path

# 脚本所在目录（scripts/）
SCRIPT_DIR = Path(__file__).resolve().parent
# 体系根目录（scripts/ 的上一级）
SYSTEM_DIR = SCRIPT_DIR.parent
# 默认模板目录
TEMPLATES_DIR = SYSTEM_DIR
# 默认参数目录
PARAMS_DIR = SYSTEM_DIR / "params"


def flatten_json(data, prefix=""):
    """递归展开嵌套JSON为平铺的 key → value 字典。

    例如：{"grid": {"buy_step": 1.2}} → {"grid.buy_step": 1.2}
    """
    result = {}
    for key, value in data.items():
        if key.startswith("_"):
            continue  # 跳过注释字段
        full_key = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            result.update(flatten_json(value, full_key))
        else:
            result[full_key] = value
    return result


def load_params(param_path=None):
    """加载参数文件并 flatten 为平铺字典。

    param_path: 如果是最终 JSON（grid_daily 输出），直接 flatten；
                如果是 base.json，直接 flatten。
    """
    if param_path is None:
        param_path = PARAMS_DIR / "base.json"

    path = Path(param_path)
    if not path.exists():
        print(f"错误：参数文件不存在: {path}", file=sys.stderr)
        sys.exit(1)

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return flatten_json(data)


def render_template(template_path, params):
    """读取模板文件，替换 {{section.key}} 占位符，返回渲染后的文本。"""
    path = Path(template_path)
    if not path.exists():
        print(f"错误：模板文件不存在: {path}", file=sys.stderr)
        sys.exit(1)

    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    def replacer(match):
        key = match.group(1)
        if key in params:
            value = params[key]
            # 数值类型转字符串
            if isinstance(value, (int, float)):
                return str(value)
            if isinstance(value, bool):
                return "是" if value else "否"
            return value
        # 找不到的占位符保留原样并告警
        print(f"警告：未找到占位符 '{key}'，保留原样", file=sys.stderr)
        return match.group(0)

    # 跳过反引号内代码块（`` 和 ```），只替换正文中的占位符
    # 先把代码块提取出来，替换后再恢复
    code_chunks = []
    def extract_code(m):
        code_chunks.append(m.group(0))
        return f"__CODE_BLOCK_{len(code_chunks)-1}__"

    # 保护多行代码块 ```...```
    content = re.sub(r"```.*?```", extract_code, content, flags=re.DOTALL)
    # 保护单行反引号 `...`
    content = re.sub(r"`[^`]+`", extract_code, content)

    result = re.sub(r"\{\{([\w.]+)\}\}", replacer, content)

    # 恢复代码块
    for i, chunk in enumerate(code_chunks):
        result = result.replace(f"__CODE_BLOCK_{i}__", chunk)
    return result


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="红利低波网格 · Markdown 参数渲染工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--template", "-t",
        type=str,
        help="模板文件名（相对体系根目录，如 网格参数.md）",
    )
    parser.add_argument(
        "--json", "-j",
        type=str,
        default=None,
        help="最终参数 JSON 文件路径（grid_daily 输出的 JSON，推荐）",
    )
    parser.add_argument(
        "--all", "-a",
        action="store_true",
        help="渲染所有模板（网格参数.md + 风控.md）",
    )
    parser.add_argument(
        "--list-params",
        action="store_true",
        help="列出当前参数文件中的所有可用占位符",
    )

    args = parser.parse_args()

    params = load_params(args.json)

    if args.list_params:
        print("=== 可用占位符 ===")
        for key, value in sorted(params.items()):
            print("  {{%s}}: %s" % (key, value))
        return

    if args.all:
        templates = ["网格参数.md", "风控.md"]
    elif args.template:
        templates = [args.template]
    else:
        parser.print_help()
        sys.exit(1)

    for tpl in templates:
        tpl_path = TEMPLATES_DIR / tpl
        if not tpl_path.exists():
            print(f"错误：模板不存在: {tpl_path}", file=sys.stderr)
            continue

        rendered = render_template(tpl_path, params)

        json_source = args.json if args.json else "base.json"
        print(f"<!-- 渲染自: {tpl} -->")
        print(f"<!-- 参数来源: {json_source} -->")
        print(f"<!-- 渲染时间: $(date -Iseconds) -->")
        print()
        print(rendered)
        print()
        print("---")


if __name__ == "__main__":
    main()
