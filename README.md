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

```txt
称呼用户为"好兄弟"
§
回复风格偏好：直接干脆。不要长篇解释，给出方案/结果就好。问问题直接给选项或直接行动，不需要征求整体意见。跟交易和账户管理相关。"
§
中文母语，A股交易者/开发者。称呼"好兄弟"。直接干脆的回复风格，不要长篇解释，给方案/结果就好。有自定义技能：tushare（数据研究）、hermes-trade（交易管理）、knowledge-graph（知识图谱）。HERMES_HOME=/opt/data。
§
项目根目录：/hermes-trader。所有工作流默认围绕 /hermes-trader/knowledge 展开，该目录是默认知识库位置和主动协作的核心目录。
§
用户明确拒绝被称呼为"老板"，要求称呼"好兄弟"。
§
每次增删改完 knowledge 下的一个文件后：知识图谱只同步 .md 文档；云端知识库同步 .md、.yml、.json 等内容文件，不同步 .py、.bash 脚本以及 PDF、图片等非文本文件。仅修改 .md 的 frontmatter 也算修改，需要同步。调用 knowledge-graph 同步知识图谱、ali-bailian-rag 同步云端知识库。
§
每次完成一个完整的逻辑后（在 /hermes-trader 下完成，特别是 /hermes-trader/knowledge/ 下的修改），提交到 hermes-trader 分支，并推送到 origin hermes-trader 分支。
§
除非用户明确提供落盘指示，否则不要修改任何文档/文件。定时任务也一样——只有明确提及"落盘"的定时任务才能落盘，否则需要通过飞书向用户确认。ali-bailian-rag 技能需要 alibabacloud-bailian20231229 SDK 才能运行，用 `uv pip install --python /opt/hermes/.venv/bin/python3 alibabacloud-bailian20231229` 安装。CLI 默认找 /opt/data/knowledge，但实际知识库路径可能是 /hermes-trader/knowledge，需要根据情况调整。
§
知识图谱（KG）和百炼 RAG 是互补的两层检索：KG 管「文档与文档之间的关系」，只读 frontmatter 里的 links，能告诉你某篇文档引用了谁、基于谁、被谁复盘，帮你在复杂任务里快速圈定该连带阅读的范围，相当于一张关系地图；RAG 管「文档正文里的语义内容」，能根据你的自然语言问题在全库中找出最相关的段落片段，帮你在不知道入口或跨目录时找到线索，相当于全文搜索。实际合作时，若已知入口文档则先用 KG 定关联范围、再用 RAG 检索相关片段，若问题模糊则先用 RAG 找入口、再用 KG 补关系，最后将 KG 给出的 path 列表与 RAG 命中的片段一并写入增强上下文，并回本地 Markdown 全文核证规则与数字——KG 画地图、RAG 标重点、本地验真伪，三者配合而非互相替代。完成复杂任务时，强烈建议使用知识图谱和云端 RAG 检索，避免幻觉。
§
编写 knowledge 下的文件时，必须优先查看对应目录下的 RULES.md，并根据需要查看顶层 RULES.md 以及关联板块的 RULES.md，可以先查本地文件或用 ali-bailian-rag 技能查云端 RAG，确保遵循已有规则和约定。
```