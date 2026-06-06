---
name: "ali-bailian-rag"
description: "阿里云百炼知识库技能。将 knowledge/ 目录同步到阿里云百炼 RAG 知识库，支持单文件同步、删除和后续对账。当 AI 新建、修改或删除知识文档后，必须调用此技能同步云端知识库。"
---

# 阿里云百炼知识库技能

本技能将 Hermes 本地 `knowledge/` 目录同步到阿里云百炼知识库。本地文件是唯一真相源，云端是可检索副本。

## 核心规则

**AI 每次新建、修改或删除 `knowledge` 目录下的文档后，必须立即调用 `sync-file` 或 `delete-file` 同步云端知识库。**

| 操作 | 必须调用 | 说明 |
|------|----------|------|
| 新建知识文档 | `sync-file <path>` | 上传并导入知识库 |
| 修改知识文档 | `sync-file <path>` | 按替换语义：删旧上传新 |
| 删除知识文档 | `delete-file <path>` | 双删索引层与数据连接层 |
| 本地与云端不一致 | `reconcile` / `reconcile --dry-run` | 补偿对账 |
| 严重不一致 | `rebuild` | 全量重建（需确认） |

## 两层结构

1. **数据连接层**：原始文件存储与解析（`file_id`）
2. **知识库索引层**：可检索文档（`document_id`）

写操作必须同时考虑两层，详见 `references/操纵知识库.md`。

## 环境变量

| 变量 | 说明 |
|------|------|
| `ALIBABA_CLOUD_ACCESS_KEY_ID` | 阿里云 AccessKey ID |
| `ALIBABA_CLOUD_ACCESS_KEY_SECRET` | 阿里云 AccessKey Secret |
| `WORKSPACE_ID` | 百炼业务空间 ID |
| `BAILIAN_INDEX_ID` | 目标知识库 ID |
| `BAILIAN_CATEGORY_ID` | 可选，数据类目 ID，默认 `default` |

## 目录结构

```
ali-bailian-rag/
├── SKILL.md
├── scripts/
│   ├── bailian_cli.py
│   └── bailian_lib/
│       ├── api.py
│       ├── sync.py
│       ├── reconcile.py
│       └── query.py
├── references/
│   ├── 操纵知识库.md
│   └── 查询知识库.md
└── database/
    └── bailian_rag.db
```

## CLI 使用

```bash
# 同步单个文件（新增或修改）
./bailian_cli.py sync-file RULES.md
./bailian_cli.py sync-file 交易/交易体系/网格交易.md

# 删除单个文件（同步删除云端）
./bailian_cli.py delete-file RULES.md

# 对账（只看不写）
./bailian_cli.py reconcile --dry-run

# 对账并修复
./bailian_cli.py reconcile

# 全量重建
./bailian_cli.py rebuild --yes

# 查询：列出云端文件
./bailian_cli.py list-remote
./bailian_cli.py list-remote --layer index

# 查询：状态与单文件映射
./bailian_cli.py status
./bailian_cli.py show-file RULES.md

# 查询：知识检索
./bailian_cli.py retrieve "网格交易的核心规则是什么" --top-k 3
```

### sync-file 流程

1. 计算本地文件 MD5，与映射比对；未变化则跳过
2. 若已有映射（修改场景）：先删索引层文档，再删数据连接层文件
3. 申请租约 → 上传 → 导入数据连接层 → 等待解析
4. 提交知识库导入任务 → 等待完成
5. 写入本地映射（`relative_path`、`content_hash`、`file_id`、`document_id`、`index_id`）

### delete-file 流程

1. 查本地映射
2. 删除知识库索引层文档
3. 删除数据连接层文件
4. 清理本地映射

## 失败记录与重试

当 `sync-file` / `delete-file` 在实际执行过程中失败时，技能会自动将失败信息写入技能目录下的 `runtime/failed-syncs/`，记录文件路径、操作类型、错误摘要、详细报错和重试次数。

处理原则：

1. 先排除根因，例如环境变量缺失、云端接口报错、文件解析失败或索引任务失败
2. 排除错误后，再执行 `./bailian_cli.py retry-failed`
3. 如只想重试单个文件，可执行 `./bailian_cli.py retry-failed --path <path>`
4. 某个文件后续同步成功后，对应的 pending 失败记录会自动清理

注意：本地文件不存在、命令参数错误、环境变量未设置这类前置校验问题，不属于“同步过程中的失败记录”范围，通常会直接报错并终止

## 映射规则

本地相对路径（如 `交易/RULES.md`）是逻辑主键，云端文件名会将 `/` 编码为 `__` 以避免同名冲突。映射表保存在 `database/bailian_rag.db`。

## 参考文档

- `references/操纵知识库.md` — 写操作语义
- `references/查询知识库.md` — 读操作语义
