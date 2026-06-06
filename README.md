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

## 知识库规范

- knowledge 文件修改后必须同步知识图谱和云端知识库
- **知识图谱只同步 `.md`**；**云端知识库同步 `.md`/`.yml`/`.json`**，不同步脚本（`.py`/`.sh`）和非文本文件（图片/PDF等）
- 知识库落盘任何文件前，必须按 RULES.md 的要求完成
- AI 或用户改 knowledge 下的文档后，必须立即同步图谱和 RAG
- AI 自主判断查 KG / RAG / 两者都查，无需每步询问

## Git 规范

### 提交前准备

```bash
cd /hermes-trader && git switch hermes-trader
```

### 推送方式

SSH 密钥 ro 挂载于 `/home/hermes/.ssh/`：

```bash
GIT_SSH_COMMAND="ssh -i /home/hermes/.ssh/id_ed25519 -o StrictHostKeyChecking=accept-new" git push origin hermes-trader
```

### 提交时机

- 每次完成一个完整逻辑后提交并推送
- knowledge 文件修改后先同步图谱和 RAG，再提交推送
```