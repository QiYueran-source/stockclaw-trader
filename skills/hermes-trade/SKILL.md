---
name: "hermes-trade"
description: "Hermes交易管理技能。用于管理账户信息、交易记录、自选股和收益统计。当用户需要创建/修改账户、记录交易、查询持仓收益、管理自选股列表时调用此技能。"
---

# Hermes 交易管理技能

本技能用于管理股票交易相关的账户、交易记录、自选股和收益统计，为交易分析和复盘提供数据支持。

## 技能作用

本技能的核心作用包括：

1. **账户管理**：维护账户基础信息和费用规则配置
2. **交易管理**：记录交易流水，支持买入、卖出等交易动作
3. **自选股管理**：维护自选股池、全局状态和交易体系关注关系
4. **收益统计**：按证券统计持仓数量、成本、已实现收益、未实现收益
5. **费用计算**：根据账户费率规则计算交易费用

## 目录结构

```
hermes-trade/
├── SKILL.md                 # 技能说明文档
├── scripts/                 # CLI 工具脚本
│   ├── account_cli.py       # 账户管理命令行工具
│   ├── trade_cli.py         # 交易管理命令行工具
│   └── watchlist_cli.py     # 自选股管理命令行工具
├── references/              # 参考文档
│   ├── 账户管理.md          # 账户管理详细说明
│   ├── 交易管理.md          # 交易管理详细说明
│   └── 自选股管理.md        # 自选股管理详细说明
└── database/                # 数据库存储目录
    └── hermes_trade.db      # SQLite 数据库文件
```

### 目录功能说明

#### scripts/

存放 CLI 工具脚本，用于执行具体的管理操作。

- `account_cli.py`：账户管理命令行工具
  - 创建账户：`./account_cli.py create --id <ID> --name <名称> --fee <费用规则> --note <说明>`
  - 列出账户：`./account_cli.py list`
  - 查看详情：`./account_cli.py show <ID>`
  - 更新账户：`./account_cli.py update <ID> [--name] [--fee] [--note]`
  - 删除账户：`./account_cli.py delete <ID>`

- `trade_cli.py`：交易管理命令行工具
  - 创建交易：`./trade_cli.py create --account-id <ID> --code <代码> --name <名称> --side <buy|sell> --quantity <数量> --price <价格> --occurred-at <时间> [--note <备注>]`
  - 列出交易：`./trade_cli.py list [--account-id] [--code]`
  - 查看详情：`./trade_cli.py show <交易ID>`
  - 更新交易：`./trade_cli.py update <交易ID> [--quantity] [--price] [--occurred-at] [--note]`
  - 删除交易：`./trade_cli.py delete <交易ID>`
  - 盈亏追踪：`./trade_cli.py pnl --account-id <ID> --code <代码> [--price <当前价>] [--detail]`

#### references/

存放详细的功能说明文档，包括表结构定义、CLI 使用说明、字段含义等。

- `账户管理.md`：账户表结构、费用规则格式、账户 CLI 使用说明
- `交易管理.md`：交易记录表结构、交易 CLI 使用说明
- `自选股管理.md`：自选股表结构、自选股 CLI 使用说明

#### database/

存放 SQLite 数据库文件，所有账户、交易、自选股数据存储在此目录下。

- `hermes_trade.db`：主数据库文件，包含所有表

## 数据库设计

本技能使用 SQLite 数据库存储数据，数据库文件位于技能目录下的 `database/hermes_trade.db`。

### 表结构概览

| 表名 | 说明 | 状态 |
|------|------|------|
| `account` | 账户信息表 | 已实现 |
| `trade` | 交易记录表 | 已实现 |
| `watchlist` | 自选股表 | 已实现 |

### 表关系说明

```
account (账户)
    └── 1:N → trade (交易记录)

trade (交易记录)
    └── N:1 → account (账户)

watchlist (自选股)
    └── 当前为全局自选池，不直接关联 account
```

- 一个账户可以有多条交易记录
- 交易记录通过 `account_id` 关联账户
- 自选股当前以全局视角维护，使用 `code` 作为唯一键
- 自选股记录包含 `status`、`systems` 和 `reason`，用于表达全局状态和交易体系关注关系

### 表详细定义

详细的表字段定义请参考 `references/` 目录下对应的文档：

- 账户表：参考 `references/账户管理.md`
- 交易记录表：参考 `references/交易管理.md`
- 自选股表：参考 `references/自选股管理.md`

## 使用场景

### 账户管理场景

- 创建新账户并配置费率规则
- 查看所有账户列表
- 查看单个账户详情和费用规则
- 更新账户名称、费用规则或说明
- 删除不再使用的账户

### 交易管理场景

- 记录买入交易
- 记录卖出交易
- 查询交易历史
- 按证券筛选交易记录

### 收益统计场景

- 统计某个证券的持仓数量和成本
- 计算已实现收益和未实现收益
- 查看收益率
- 按账户分组统计收益

### 自选股管理场景

- 添加证券到全局自选池
- 按状态查看 `watching`、`candidate`、`trading` 证券
- 查看某个证券当前被哪些交易体系关注
- 更新证券名称、状态、交易体系或总体原因
- 删除不再跟踪的证券

## 注意事项

1. **数据库路径**：数据库文件存储在技能目录下，容器环境中路径为 `/opt/data/skills/hermes-trade/database/hermes_trade.db`
2. **费率规则**：账户费用规则为 JSON 格式，必须包含 `version` 和 `rules` 字段
3. **账户 ID**：账户 ID 创建后不可修改，如需变更请删除后重建
4. **CLI 执行**：CLI 脚本需要在容器环境中执行，使用 shebang 指定解释器路径

## 后续扩展

本技能后续可扩展的功能包括：

1. **数据导入**：支持从券商交割单导入交易记录
2. **数据导出**：导出交易记录和收益统计报告
3. **持仓快照**：保存阶段性持仓快照，但不作为唯一真相源