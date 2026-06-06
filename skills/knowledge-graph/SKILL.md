---
name: "knowledge-graph"
description: "知识图谱技能。用于维护和查询 knowledge 目录下文档的关系图谱，支持按文件同步、删除和全库重建。当 AI 新建、修改或删除知识文档后，必须调用此技能同步图谱。"
---

# 知识图谱技能

本技能用于将 `knowledge` 目录下文档的 frontmatter 元数据整理为本地 SQLite 图结构，供后续关系检索和查询使用。

## 核心规则

**AI 每次新建、修改或删除 `knowledge` 目录下的文档后，必须立即调用 `sync` 或 `remove` 同步知识图谱。**

这是硬性要求，原因如下：

- 知识图谱只索引 frontmatter，不扫描正文
- 图谱不依赖全库扫描来保持一致
- 如果 AI 改了文档但没同步图谱，图谱就会和文档脱节
- 后续查询和关系检索都会基于过期数据

具体要求：

| 操作 | 必须调用 | 说明 |
|------|----------|------|
| 新建知识文档 | `sync --path` | 文档创建后立即同步 |
| 修改文档 frontmatter | `sync --path` | 包括修改 title、tags、links 等任何元数据 |
| 删除知识文档 | `remove --path` 或 `remove --uuid` | 文档删除后立即从图谱移除 |
| 图谱与文档不一致 | `rebuild` | 仅作为修复工具，不是日常入口 |

## 技能作用

1. **记录文档节点**：保存知识库文档的 uuid、路径和更新时间
2. **记录文档关系**：保存文档之间显式声明的链接关系
3. **按文件同步**：文档修改后，只同步对应文件的元数据到图谱
4. **查询图谱**：按文档 uuid、路径检索文档及其出入边关系

## 目录结构

```
knowlegde-graph/
├── SKILL.md                     # 技能说明文档
├── scripts/                     # CLI 工具脚本
│   ├── kg_cli.py                # 知识图谱管理命令行工具
│   └── kg_lib/                  # 内部模块
│       ├── __init__.py
│       ├── db.py                # 数据库初始化与连接管理
│       ├── sync.py              # sync / remove / rebuild 逻辑
│       └── query.py             # 查询逻辑（支持 depth 参数）
├── references/                  # 参考文档
│   ├── 建库设计.md              # 建库设计详细说明
│   └── 查询设计.md              # 查询设计详细说明
└── database/                    # 数据库存储目录
    └── knowledge_graph.db       # SQLite 数据库文件
```

## 数据库设计

本技能使用 SQLite 数据库存储图谱数据，数据库文件位于 `database/knowledge_graph.db`。

### 表结构概览

| 表名 | 说明 | 状态 |
|------|------|------|
| `documents` | 文档节点表 | 已实现 |
| `links` | 文档关系表 | 已实现 |

### 表详细定义

详细的表字段定义、索引和设计原则请参考 `references/建库设计.md`。

### 表关系说明

```
documents (文档节点)
    └── 1:N → links (出边关系，通过 source_uuid 关联)

links (文档关系)
    └── N:1 → documents (源文档，通过 source_uuid 关联)
    └── N:1 → documents (目标文档，通过 target_uuid 关联，允许断链)
```

- 一篇文档可以有多条出边
- `links` 的联合主键为 `(source_uuid, target_uuid)`
- 同一目标的多个关系类型保存在 `relations_json` 中
- 不维护反向边表，通过 `target_uuid` 反查入边

## CLI 使用说明

### sync - 同步单个文档

读取文档 frontmatter，更新 `documents` 和 `links`。

```bash
./kg_cli.py sync --path <相对于 knowledge 根目录的路径>
```

示例：

```bash
# 同步根目录文档
./kg_cli.py sync --path RULES.md

# 同步子目录文档
./kg_cli.py sync --path 交易/交易体系/网格交易.md
```

`sync` 会做以下操作：

1. 读取文档 frontmatter（使用 PyYAML 解析）
2. 提取 `uuid`、`updated`、`links`
3. upsert `documents` 记录
4. 删除该文档旧的出边
5. 按当前 frontmatter 中的 `links` 重建出边

### remove - 删除文档

从知识图谱中删除文档节点及其出边。

```bash
# 按路径删除
./kg_cli.py remove --path <相对于 knowledge 根目录的路径>

# 按 UUID 删除
./kg_cli.py remove --uuid <文档 UUID>
```

### query - 查询文档及关系

查询文档基本信息及其出入边关系，支持指定查询深度。

```bash
# 按路径查询（默认 depth=1）
./kg_cli.py query --path <相对于 knowledge 根目录的路径>

# 按 UUID 查询（默认 depth=1）
./kg_cli.py query --uuid <文档 UUID>

# 指定深度查询
./kg_cli.py query --path A.md --depth 2
./kg_cli.py query --uuid 1234567890abcdef --depth 3
```

#### depth 参数说明

| depth | 行为 |
|-------|------|
| `1`（默认） | 同时展示直接入边和出边 |
| `>1` | 使用 BFS 查询多层出边，用 visited set 防回环 |

#### 输出示例

**depth=1 输出：**

```
UUID:   1234567890abcdef1234567890abcdef
路径:   RULES.md
更新:   2026-06-03 10:00:00

出边 (2):
  -> 交易/交易体系/网格交易.md (uuid: aabbccdd...) [引用, 示例]
  -> 交易/交易计划/688001_交易计划.md (uuid: eeff0011...) [引用]

入边 (1):
  <- 交易/笔记/复盘笔记.md (uuid: 11223344...) [基于]
```

**depth=2 输出：**

```
UUID:   1
路径:   A.md
更新:   2026-06-04 00:00:00

  [1] 1 的出边:
    -> B.md (uuid: 2) [引用]
    -> C.md (uuid: 3) [引用]

    [2] 2 的出边:
      -> A.md (uuid: 1) [引用]
      -> D.md (uuid: 4) [引用]
```

详细的查询设计请参考 `references/查询设计.md`。

### rebuild - 全库重建

扫描 `knowledge` 目录下所有 `.md` 文件，清空数据库后重新同步。

```bash
./kg_cli.py rebuild
```

**此命令仅作为修复工具**，当图谱与文档不一致时使用，不应作为日常同步入口。

### 失败记录与重试

```bash
# 查看失败记录
./kg_cli.py list-failed

# 排除错误后重试失败项
./kg_cli.py retry-failed
./kg_cli.py retry-failed --path 交易/交易体系/网格交易.md
```

当 `sync` / `remove` 在实际执行过程中失败时，技能会自动把失败信息写入技能目录下的 `runtime/failed-syncs/`。修复方式是先排除根因，再执行重试命令；如果某个文件后续同步成功，对应的 pending 失败记录会自动清理。

## 注意事项

1. **图谱只认 frontmatter**：正文中的 `[[...]]` 仅用于阅读，不直接参与索引
2. **links 必须保留**：即使没有任何关联文档，也必须显式写 `links: []`
3. **path 必须使用相对路径**：`target_path` 必须是以 `knowledge` 为根目录的相对 `.md` 完整路径
4. **relations_json 必须是 JSON 数组**：例如 `["引用", "示例"]`
5. **删除文档要显式同步**：删除文件后不能再依赖 `sync --path`，应调用 `remove`
6. **依赖 PyYAML**：frontmatter 解析依赖 `yaml` 库
7. **同步失败会记录临时日志**：执行失败后会写入 `runtime/failed-syncs/`，应先排除错误再重试

## 后续扩展

1. **query 增强**：支持 `--json` 输出、按关系类型过滤、按标签/关键词查询
2. **断链检查**：识别 `target_uuid` 或 `target_path` 指向失效文档的关系
3. **lint/check**：检查正文中的 `[[...]]` 是否都已在 frontmatter 的 `links` 中显式声明
4. **tags 入库**：支持按标签检索文档
5. **title 入库**：便于标题检索和结果展示
6. **路径修复**：发现并修复 target_path 与实际路径不一致的关系
