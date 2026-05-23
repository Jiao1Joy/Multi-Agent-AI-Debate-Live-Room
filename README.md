# Debate Arena — AI 辩论直播间

多智能体对抗辩论平台，5 个 AI Agent 通过 LangGraph 协作完成完整辩论赛，观众可实时观看并投票。

## 架构

```
协调员 (Coordinator) → 正方辩手 (Pro) / 反方辩手 (Con) → 事实核查员 (FactChecker) → 裁判 (Judge)
```

- **协调员** — 控制辩论阶段（立论 → 自由辩论 → 结辩 → 评分），质量把关
- **辩手** — 根据立场生成论点、反驳对方，每阶段输出风格自适应
- **事实核查员** — 验证辩手的事实声明，标注可信度（✅/⚠️/❌）
- **裁判** — 四维评分（逻辑/证据/反驳/表达），裁决胜负

## 技术栈

| 层 | 技术 |
|---|---|
| 框架 | FastAPI + WebSocket |
| Agent 编排 | LangGraph (StateGraph + MemorySaver) |
| LLM | DeepSeek (OpenAI 兼容接口) |
| 数据库 | MySQL + SQLAlchemy Async |
| 向量存储 | ChromaDB + Ollama Embedding |
| 前端 | 内嵌 HTML/JS（分屏辩论 UI） |

## 快速启动

```bash
cd backend
pip install -r requirements.txt

# 创建 MySQL 数据库
mysql -u root -p -e "CREATE DATABASE debate_arena"

# 复制配置，填入你的 API Key
cp .env.example .env

# 启动
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

打开 http://localhost:8000 即可使用。

## 功能

- 从微博/知乎热搜自动抓取话题，LLM 筛选生成辩论议题
- 分屏实时辩论直播（正方蓝 / 反方红）
- 观众投票（支持/中立/反对）
- 裁判四维评分 + 胜负裁决
- 议题 CRUD（生成 + 删除）
