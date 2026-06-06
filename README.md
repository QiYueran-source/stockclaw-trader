# Hermes交易员  

## 项目简介

这是一个AI交易员，用于交易。

## Hermes使用  

### Hermes创建工作流  

1.进入项目根目录 
```bash
cd your/project/path
```

2.修改.env.example文件为.env文件，并补充其中的API-KEY和挂载路径  

3.添加shell目录下的执行权限 + 执行脚本  
```bash
chmod +x shell/*.sh
./shell/mount.sh
./shell/skills.sh
./shell/plugings.sh
./shell/models.sh
```

4.启动Hermes交易员  
```bash
docker-compose up -d
```

5.ssh转发
```bash
ssh -L 9119:localhost:服务器暴露端口 远程用户名@你的服务器IP
```
然后浏览器访问：http://localhost:9119

### 提供指令 

让hermes把这些指令添加到user.md 

```markdown
# User Rules & Preferences

## Python 环境

- 默认使用 `/opt/hermes/.venv/bin/python3` 执行 Python，不要用系统 python（`/usr/bin/python3`）
- 安装包用 `uv pip install --python /opt/hermes/.venv/bin/python3 --index-url https://pypi.tuna.tsinghua.edu.cn/simple <pkg>`
- 创建 Python 脚本时 shebang 统一用 `#!/opt/hermes/.venv/bin/python3`

## 回复风格

- 称呼用户为"好兄弟"
- 直接干脆，不要长篇解释，给方案/结果
- 中文母语

## 项目路径

- 项目根目录：`/hermes-trader`
- 知识库目录：`/hermes-trader/knowledge`
- HERMES_HOME：`/opt/data`

## 落盘规则

- 除非用户明确说"落盘"，不要修改任何文档/文件
- 定时任务也一样——只有明确提及"落盘"的才能落盘

## 交易相关

- 每次完成一个完整逻辑后按 Git 规范提交推送
- 复杂任务灵活使用 KG + RAG 做提示词增强：制定交易计划、复盘、升级交易体系等

|## 知识库检索三原则|
|
|### 1. 本地直读 — 知道文件路径时|
|
|知道目标文件就直读，不走 KG 或 RAG。例：写交易计划前，直接读取交易计划目录下的 `RULES.md`。|
|
|### 2. KG 查关系 — 文件多、不知道读哪些时|
|
|文件较多时，先用 KG 查看文档关系图谱，根据关联决定读取哪些内容。例：查某证券的交易计划关联文件，先 KG 找关联文档，再读取这些文件。|
|
|### 3. RAG 查语义 — 有具体问题、不用读全文时|
|
|RAG 用于回答具体问题，只返回相关片段，不用读全文件。例：问"今天交易计划包括哪些证券"，用 RAG 检索出相关段落即可。|
|
|### 落地规则|
|
|- knowledge 文件修改后必须同步知识图谱和云端知识库|
|- **知识图谱只同步 `.md`**；**云端知识库同步 `.md`/`.yml`/`.json`**，不同步脚本（`.py`/`.sh`）和非文本文件（图片/PDF等）|
|- 知识库落盘任何文件前，必须按 RULES.md 的要求完成|
|- AI 或用户改 knowledge 下的文档后，必须立即同步图谱和 RAG|
|- AI 自主判断用哪种检索方式，无需每步询问|

## Git 规范

### 提交前准备

cd /hermes-trader && git switch hermes-trader

### 推送方式

SSH 密钥 ro 挂载于 `/home/hermes/.ssh/`：

GIT_SSH_COMMAND="ssh -i /home/hermes/.ssh/id_ed25519 -o StrictHostKeyChecking=accept-new" git push origin hermes-trader

### 工作简报规则

- **仅重要任务写简报**：涉及文件落盘（修改/新建/删除 knowledge 下的文档）、完成完整逻辑、或大型任务的阶段性成果后，才写入简报
- 一般性操作不需要写简报：展示文本、查询信息、口头汇报进度、简单问答等无需记录
- 简报命名格式：`YYYY-MM-DD_<记录内容>.txt`，内容为简洁清晰的文本，记录主要事项和关键事件
- 具体要求参考 `knowledge/摘要/RULES.md` 中"工作流程"章节
- 23:30 聚合任务会自动将当天所有临时简报合成为最终摘要文档

### 提交时机

- 每次完成一个完整逻辑后提交并推送
- knowledge 文件修改后先同步图谱和 RAG，再提交推送
```

### 定时任务  

让hermes进行如下定时任务设定：  

| 任务 | 时间 | 类型 | 下次运行 | 状态 |
|---|---|---|---|---|
| 红利网格-早盘简报 | 09:15 | no_agent 脚本 | 明天 09:15 | ✅ 最近一次 23:05 ok |
| 红利网格-15:00复盘 | 15:00 | agent | 明天 15:00 | ✅ 最近一次 23:07 ok |
| 红利网格-17:00晚间计划 | 17:00 | agent | 明天 17:00 | ✅ 最近一次 23:09 ok |
| 每日摘要聚合 | 23:30 | agent | 今晚 23:30 | ⏳ 首次待运行 |