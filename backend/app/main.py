from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from app.api.topics import router as topics_router
from app.api.debates import router as debates_router
from app.api.votes import router as votes_router
from app.ws.debate_ws import router as ws_router
from app.db.database import init_db
from app.services.hot_topics import generate_debate_topics
from app.config import settings
import asyncio


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    asyncio.create_task(run_hot_topic_cron())
    yield


async def run_hot_topic_cron():
    while True:
        try:
            topics = await generate_debate_topics()
            if topics:
                print(f"[Cron] Generated {len(topics)} debate topics")
        except Exception as e:
            print(f"[Cron] Error: {e}")
        await asyncio.sleep(settings.hot_topics_interval_minutes * 60)


app = FastAPI(title="Debate Arena", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(topics_router)
app.include_router(debates_router)
app.include_router(votes_router)
app.include_router(ws_router)


@app.get("/")
async def root():
    return HTMLResponse("""
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Debate Arena - AI辩论直播间</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0f0f1a; color: #e0e0e0; min-height: 100vh; }
            .header { background: linear-gradient(135deg, #1a1a2e, #16213e); padding: 20px 40px; border-bottom: 2px solid #e94560; }
            .header h1 { font-size: 2em; }
            .header h1 span { color: #e94560; }
            .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
            .topic-card { background: #1a1a2e; border-radius: 12px; padding: 20px; margin: 16px 0; border: 1px solid #2a2a4a; cursor: pointer; transition: all 0.2s; }
            .topic-card:hover { border-color: #e94560; transform: translateY(-2px); }
            .topic-card h3 { font-size: 1.3em; margin-bottom: 8px; }
            .topic-card .meta { font-size: 0.85em; color: #888; margin-top: 8px; }
            .status-badge { display: inline-block; padding: 2px 10px; border-radius: 12px; font-size: 0.8em; }
            .status-debating { background: #e9456033; color: #e94560; }
            .status-pending { background: #f0a50033; color: #f0a500; }
            .status-finished { background: #00b89433; color: #00b894; }
            .arena { display: flex; gap: 4px; min-height: 80vh; }
            .side { flex: 1; padding: 24px; overflow-y: auto; }
            .side-pro { background: #0d1b2a; }
            .side-con { background: #1b0d0d; }
            .side h2 { font-size: 1.4em; margin-bottom: 16px; padding-bottom: 12px; border-bottom: 2px solid; }
            .side-pro h2 { color: #4a9eff; border-color: #4a9eff; }
            .side-con h2 { color: #e94560; border-color: #e94560; }
            .message { background: #1a1a2e; border-radius: 8px; padding: 12px 16px; margin: 8px 0; line-height: 1.6; white-space: pre-wrap; }
            .fact-check { font-size: 0.85em; padding: 8px 12px; margin: 4px 0; border-radius: 6px; }
            .fact-reliable { background: #00b89422; border-left: 3px solid #00b894; }
            .fact-uncertain { background: #f0a50022; border-left: 3px solid #f0a500; }
            .fact-false { background: #e9456022; border-left: 3px solid #e94560; }
            .divider { width: 6px; background: linear-gradient(180deg, #4a9eff, #e94560); }
            .stage-indicator { text-align: center; padding: 10px; background: #1a1a2e; border-radius: 8px; margin: 8px 0; font-weight: bold; color: #f0a500; }
            .vote-bar { display: flex; gap: 12px; justify-content: center; margin: 16px 0; }
            .vote-btn { padding: 10px 28px; border: 2px solid #2a2a4a; border-radius: 8px; background: none; color: #e0e0e0; cursor: pointer; font-size: 1em; transition: all 0.2s; }
            .vote-btn:hover { border-color: #e94560; }
            .vote-btn.active-pro { background: #4a9eff33; border-color: #4a9eff; }
            .vote-btn.active-con { background: #e9456033; border-color: #e94560; }
            .judge-scores { background: #1a1a2e; border-radius: 12px; padding: 24px; margin: 20px 0; }
            .judge-scores h3 { color: #f0a500; margin-bottom: 16px; }
            .score-row { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #2a2a4a; }
        </style>
    </head>
    <body>
        <div class="header"><h1>Debate <span>Arena</span></h1><p style="color:#888">AI辩论直播间 — 多智能体对抗辩论平台</p></div>
        <div class="container" id="app"></div>
        <script>
            const API = '/api/topics';
            let currentPage = 'hall';
            let currentDebateId = null;
            let ws = null;
            let userToken = 'user_' + Math.random().toString(36).slice(2, 10);

            async function loadHall() {
                currentPage = 'hall';
                const resp = await fetch(API);
                const data = await resp.json();
                const items = data.items || [];
                document.getElementById('app').innerHTML = `
                    <h2 style="margin-bottom:20px">辩论大厅</h2>
                    ${items.map(t => `
                        <div class="topic-card" onclick="startDebate('${t.id}', '${t.title.replace(/'/g, "\\'")}', '${(t.background||'').replace(/'/g, "\\'")}', '${(t.pro_position||'').replace(/'/g, "\\'")}', '${(t.con_position||'').replace(/'/g, "\\'")}')">
                            <h3>${t.title}</h3>
                            <span class="status-badge status-${t.status}">${t.status === 'debating' ? '进行中' : t.status === 'pending' ? '即将开始' : '已结束'}</span>
                            <div class="meta">来源: ${t.source || 'AI生成'} | ${t.created_at ? new Date(t.created_at).toLocaleString('zh-CN') : ''}</div>
                        </div>
                    `).join('') || '<p>暂无辩论议题，等待热点抓取...</p>'}
                `;
            }

            function startDebate(id, title, background, proPos, conPos) {
                currentDebateId = id || ('debate_' + Date.now());
                const debateId = currentDebateId;
                currentPage = 'arena';
                document.getElementById('app').innerHTML = `
                    <div class="stage-indicator" id="stageLabel">准备开始...</div>
                    <div class="arena">
                        <div class="side side-pro"><h2>正方</h2><div id="proMessages"></div></div>
                        <div class="divider"></div>
                        <div class="side side-con"><h2>反方</h2><div id="conMessages"></div></div>
                    </div>
                    <div class="vote-bar">
                        <button class="vote-btn" onclick="submitVote('pro')">支持正方</button>
                        <button class="vote-btn" onclick="submitVote('neutral')">中立</button>
                        <button class="vote-btn" onclick="submitVote('con')">支持反方</button>
                    </div>
                    <div id="judgeArea"></div>
                    <button style="margin:16px;padding:8px 16px;background:#1a1a2e;border:1px solid #2a2a4a;color:#e0e0e0;border-radius:8px;cursor:pointer" onclick="loadHall()">返回大厅</button>
                `;

                if (ws) { ws.close(); }
                ws = new WebSocket(`ws://${location.host}/ws/debate/${debateId}`);
                ws.onopen = () => {
                    ws.send(JSON.stringify({
                        action: 'start_debate',
                        topic_id: id,
                        topic_title: title,
                        topic_background: background,
                        pro_position: proPos,
                        con_position: conPos
                    }));
                };
                ws.onmessage = (e) => {
                    const msg = JSON.parse(e.data);
                    if (msg.type === 'debate_event') {
                        updateArena(msg);
                    } else if (msg.type === 'debate_end') {
                        document.getElementById('stageLabel').textContent = '辩论结束';
                    }
                };
                ws.onerror = () => { document.getElementById('stageLabel').textContent = '连接错误'; };
            }

            function updateArena(msg) {
                const stageNames = {opening:'立论阶段', free_debate:'自由辩论', closing:'结辩阶段', judging:'裁判评分'};
                if (stageNames[msg.stage]) {
                    document.getElementById('stageLabel').textContent = stageNames[msg.stage];
                }
                if (msg.coordinator_instruction && msg.coordinator_instruction.length < 200) {
                    document.getElementById('stageLabel').textContent = msg.coordinator_instruction;
                }
                const side = msg.speaker === 'pro' ? 'pro' : msg.speaker === 'con' ? 'con' : null;
                if (side && msg.content) {
                    const container = document.getElementById(side + 'Messages');
                    const div = document.createElement('div');
                    div.className = 'message';
                    div.textContent = msg.content;
                    container.appendChild(div);
                    const sideEl = document.querySelector('.side-' + side);
                    sideEl.scrollTop = sideEl.scrollHeight;
                }
                if (msg.judge_result) {
                    const jr = msg.judge_result;
                    const scores = jr.pro_scores ? `
                        <div class="judge-scores">
                            <h3>裁判评分</h3>
                            <h4 style="color:#4a9eff">正方</h4>
                            <div class="score-row"><span>逻辑严密性</span><span>${jr.pro_scores.logic}/10</span></div>
                            <div class="score-row"><span>证据质量</span><span>${jr.pro_scores.evidence}/10</span></div>
                            <div class="score-row"><span>反驳有效性</span><span>${jr.pro_scores.rebuttal}/10</span></div>
                            <div class="score-row"><span>表达清晰度</span><span>${jr.pro_scores.clarity}/10</span></div>
                            <h4 style="color:#e94560;margin-top:16px">反方</h4>
                            <div class="score-row"><span>逻辑严密性</span><span>${jr.con_scores.logic}/10</span></div>
                            <div class="score-row"><span>证据质量</span><span>${jr.con_scores.evidence}/10</span></div>
                            <div class="score-row"><span>反驳有效性</span><span>${jr.con_scores.rebuttal}/10</span></div>
                            <div class="score-row"><span>表达清晰度</span><span>${jr.con_scores.clarity}/10</span></div>
                            <p style="margin-top:16px;color:#f0a500"><strong>胜方: ${jr.winner === 'pro' ? '正方' : jr.winner === 'con' ? '反方' : '平局'}</strong></p>
                            <p>${jr.reason || ''}</p>
                        </div>
                    ` : '<p>评分解析失败</p>';
                    document.getElementById('judgeArea').innerHTML = scores;
                }
            }

            async function submitVote(choice) {
                if (!currentDebateId) return;
                await fetch(`/api/topics/${currentDebateId}/vote`, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({user_token: userToken, pre_vote: choice})
                });
                [...document.querySelectorAll('.vote-btn')].forEach(b => {
                    b.className = 'vote-btn';
                    if ((b.textContent.includes('正方') && choice==='pro') || (b.textContent.includes('反方') && choice==='con') || (b.textContent.includes('中立') && choice==='neutral')) {
                        b.className = 'vote-btn ' + (choice==='pro'?'active-pro':choice==='con'?'active-con':'');
                    }
                });
            }

            loadHall();
        </script>
    </body>
    </html>
    """)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)
