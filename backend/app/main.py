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
            body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #f4f2ef; color: #2c2c2c; min-height: 100vh; }
            .header { background: #fff; padding: 16px 40px; border-bottom: 2px solid #e94560; display: flex; justify-content: space-between; align-items: center; box-shadow: 0 1px 4px rgba(0,0,0,0.06); }
            .header h1 { font-size: 1.8em; color: #2c2c2c; }
            .header h1 span { color: #e94560; }
            .header .subtitle { color: #999; font-size: 0.9em; }
            .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
            .hall-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
            .hall-header h2 { font-size: 1.6em; color: #2c2c2c; }
            .btn { padding: 8px 20px; border-radius: 8px; cursor: pointer; font-size: 0.95em; font-weight: 600; border: none; transition: all 0.2s; }
            .btn-back { background: #fff; color: #555; border: 2px solid #ddd; }
            .btn-back:hover { border-color: #e94560; color: #e94560; }
            .btn-start { background: linear-gradient(135deg, #e94560, #c0392b); color: #fff; padding: 12px 36px; font-size: 1.1em; }
            .btn-start:hover { transform: translateY(-2px); box-shadow: 0 4px 20px rgba(233,69,96,0.3); }
            .btn-generate { background: linear-gradient(135deg, #00b894, #00a381); color: #fff; font-size: 1.2em; padding: 6px 16px; border-radius: 50%; width: 44px; height: 44px; display: flex; align-items: center; justify-content: center; }
            .btn-generate:hover { transform: scale(1.1); }
            .btn-generate:disabled { opacity: 0.5; cursor: not-allowed; }
            .topic-card { display: flex; justify-content: space-between; align-items: center; background: #fff; border-radius: 12px; padding: 20px 24px; margin: 12px 0; border: 1px solid #e8e5e0; cursor: pointer; transition: all 0.2s; box-shadow: 0 1px 3px rgba(0,0,0,0.04); }
            .topic-card:hover { border-color: #e94560; box-shadow: 0 4px 16px rgba(233,69,96,0.1); }
            .topic-card .card-body { flex: 1; }
            .topic-card h3 { font-size: 1.15em; margin-bottom: 6px; color: #2c2c2c; }
            .topic-card .meta { font-size: 0.85em; color: #aaa; margin-top: 4px; }
            .topic-card .btn-del { background: none; border: none; color: #ccc; font-size: 1.3em; cursor: pointer; padding: 8px 12px; border-radius: 8px; transition: all 0.2s; flex-shrink: 0; }
            .topic-card .btn-del:hover { color: #e94560; background: #fef0f0; }
            .status-badge { display: inline-block; padding: 2px 10px; border-radius: 12px; font-size: 0.8em; font-weight: 600; }
            .status-debating { background: #ffe0e5; color: #d63031; }
            .status-pending { background: #fff3d6; color: #b8860b; }
            .status-finished { background: #d4f5e9; color: #00895a; }
            .arena { display: flex; gap: 4px; min-height: 70vh; }
            .side { flex: 1; padding: 24px; overflow-y: auto; }
            .side-pro { background: #f0f4fa; border-radius: 8px 0 0 8px; }
            .side-con { background: #faf0f0; border-radius: 0 8px 8px 0; }
            .side h2 { font-size: 1.4em; margin-bottom: 16px; padding-bottom: 12px; border-bottom: 2px solid; }
            .side-pro h2 { color: #3b7ddd; border-color: #3b7ddd; }
            .side-con h2 { color: #e94560; border-color: #e94560; }
            .message { background: #fff; border-radius: 8px; padding: 12px 16px; margin: 8px 0; line-height: 1.6; white-space: pre-wrap; font-size: 0.95em; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
            .divider { width: 6px; background: linear-gradient(180deg, #3b7ddd, #e94560); border-radius: 3px; }
            .stage-indicator { text-align: center; padding: 10px; background: #fff; border-radius: 8px; margin: 8px 0; font-weight: bold; color: #b8860b; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
            .vote-bar { display: flex; gap: 12px; justify-content: center; margin: 16px 0; }
            .vote-btn { padding: 10px 28px; border: 2px solid #ddd; border-radius: 8px; background: #fff; color: #555; cursor: pointer; font-size: 1em; transition: all 0.2s; }
            .vote-btn:hover { border-color: #e94560; }
            .vote-btn.active-pro { background: #e8f0fe; border-color: #3b7ddd; color: #3b7ddd; }
            .vote-btn.active-con { background: #fde8ec; border-color: #e94560; color: #e94560; }
            .judge-scores { background: #fff; border-radius: 12px; padding: 24px; margin: 20px 0; box-shadow: 0 2px 8px rgba(0,0,0,0.06); }
            .judge-scores h3 { color: #b8860b; margin-bottom: 16px; }
            .judge-scores h4 { margin-bottom: 8px; }
            .score-row { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #eee; }
            .topic-detail { background: #fff; border-radius: 12px; padding: 24px; margin: 16px 0; border: 1px solid #e8e5e0; box-shadow: 0 2px 8px rgba(0,0,0,0.05); }
            .topic-detail h3 { font-size: 1.5em; margin-bottom: 12px; color: #b8860b; }
            .topic-detail p { margin: 8px 0; line-height: 1.6; }
            .topic-detail .label { color: #aaa; font-size: 0.85em; }
            .empty-state { text-align: center; padding: 60px 20px; color: #bbb; }
            .empty-state p { font-size: 1.2em; margin: 12px 0; }
            .loading-spinner { display: inline-block; width: 20px; height: 20px; border: 2px solid #f0e5c0; border-top: 2px solid #b8860b; border-radius: 50%; animation: spin 0.8s linear infinite; margin-right: 8px; }
            @keyframes spin { to { transform: rotate(360deg); } }
        </style>
    </head>
    <body>
        <div class="header">
            <div>
                <h1>Debate <span>Arena</span></h1>
                <span class="subtitle">AI辩论直播间 - 多智能体对抗辩论平台</span>
            </div>
            <button class="btn btn-back" id="headerBackBtn" style="display:none" onclick="returnToHall()">返回大厅</button>
        </div>
        <div class="container" id="app"></div>
        <script>
            const API = '/api/topics';
            let currentPage = 'hall';
            let currentDebateId = null;
            let ws = null;
            let debateStarted = false;
            let userToken = 'user_' + Math.random().toString(36).slice(2, 10);

            function showHeaderBack(show) {
                document.getElementById('headerBackBtn').style.display = show ? 'inline-block' : 'none';
            }

            async function loadHall() {
                showHeaderBack(false);
                currentPage = 'hall';
                if (ws) { ws.close(); ws = null; }
                debateStarted = false;
                currentDebateId = null;
                const resp = await fetch(API);
                const data = await resp.json();
                const items = data.items || [];
                document.getElementById('app').innerHTML = `
                    <div class="hall-header">
                        <h2>辩论大厅</h2>
                        <button class="btn btn-generate" onclick="generateTopic()" title="AI生成新议题">+</button>
                    </div>
                    ${items.length === 0 ? `
                        <div class="empty-state">
                            <p>还没有辩论议题</p>
                            <button class="btn btn-generate" style="border-radius:12px;width:auto;height:auto;padding:12px 24px;font-size:1em;margin-top:16px" onclick="generateTopic()">AI 生成新议题</button>
                        </div>
                    ` : items.map(t => `
                        <div class="topic-card">
                            <div class="card-body" onclick="enterTopic('${t.id}')">
                                <h3>${escapeHtml(t.title)}</h3>
                                <span class="status-badge status-${t.status}">${t.status === 'debating' ? '进行中' : t.status === 'pending' ? '即将开始' : '已结束'}</span>
                                <div class="meta">来源: ${t.source || 'AI生成'} | ${t.created_at ? new Date(t.created_at).toLocaleString('zh-CN') : ''}</div>
                            </div>
                            <button class="btn-del" onclick="deleteTopic(event, '${t.id}')" title="删除议题">🗑</button>
                        </div>
                    `).join('')}
                `;
            }

            function escapeHtml(str) {
                const div = document.createElement('div');
                div.textContent = str;
                return div.innerHTML;
            }

            async function enterTopic(id) {
                showHeaderBack(true);
                const resp = await fetch(API + '/' + id);
                const t = await resp.json();
                if (t.error) { alert('议题不存在'); loadHall(); return; }

                currentDebateId = id;
                debateStarted = false;
                currentPage = 'arena';
                document.getElementById('app').innerHTML = `
                    <div class="topic-detail">
                        <h3>${escapeHtml(t.title)}</h3>
                        <p><span class="label">正方立场：</span><span style="color:#4a9eff">${escapeHtml(t.pro_position)}</span></p>
                        <p><span class="label">反方立场：</span><span style="color:#e94560">${escapeHtml(t.con_position)}</span></p>
                        <p style="margin-top:12px;color:#888;font-size:0.9em">${escapeHtml(t.background)}</p>
                    </div>
                    <div class="stage-indicator" id="stageLabel">点击下方按钮开始辩论</div>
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
                    <div style="text-align:center;margin:20px 0">
                        <button class="btn btn-start" id="startBtn" onclick="startDebate()">开始辩论</button>
                    </div>
                `;
            }

            function startDebate() {
                if (debateStarted) return;
                debateStarted = true;

                const id = currentDebateId;
                const title = document.querySelector('.topic-detail h3').textContent;
                const proPos = document.querySelector('.topic-detail p span[style*="color:#4a9eff"]') ?
                    document.querySelector('.topic-detail p:nth-child(2)').textContent.replace('正方立场：', '').trim() : '';
                const conPos = document.querySelector('.topic-detail p:nth-child(3)').textContent.replace('反方立场：', '').trim();
                const bg = document.querySelector('.topic-detail p:nth-child(4)').textContent.trim();

                document.getElementById('startBtn').style.display = 'none';
                document.getElementById('stageLabel').innerHTML = '<span class="loading-spinner"></span>辩论准备中...';

                if (ws) { ws.close(); }
                ws = new WebSocket(`ws://${location.host}/ws/debate/${id}`);
                ws.onopen = () => {
                    ws.send(JSON.stringify({
                        action: 'start_debate',
                        topic_id: id,
                        topic_title: title,
                        topic_background: bg,
                        pro_position: proPos,
                        con_position: conPos
                    }));
                };
                ws.onmessage = (e) => {
                    const msg = JSON.parse(e.data);
                    if (msg.type === 'debate_event') {
                        updateArena(msg);
                    } else if (msg.type === 'debate_end') {
                        document.getElementById('stageLabel').textContent = '辩论结束 - 裁判评分已出炉';
                    } else if (msg.type === 'error') {
                        document.getElementById('stageLabel').textContent = '出错了: ' + msg.message;
                        debateStarted = false;
                        document.getElementById('startBtn').style.display = 'inline-block';
                    }
                };
                ws.onerror = () => {
                    document.getElementById('stageLabel').textContent = 'WebSocket 连接错误，请刷新重试';
                    debateStarted = false;
                    document.getElementById('startBtn').style.display = 'inline-block';
                };
            }

            function returnToHall() {
                loadHall();
            }

            async function generateTopic() {
                const btn = event.target;
                btn.disabled = true;
                btn.textContent = '...';
                try {
                    const resp = await fetch('/api/topics/generate', { method: 'POST' });
                    const data = await resp.json();
                    if (data.items && data.items.length > 0) {
                        loadHall();
                    } else {
                        alert('生成失败，请稍后再试');
                    }
                } catch(e) {
                    alert('生成失败: ' + e.message);
                }
                btn.disabled = false;
                btn.textContent = '+';
            }

            async function deleteTopic(ev, id) {
                ev.stopPropagation();
                if (!confirm('确定要删除这个议题吗？')) return;
                await fetch('/api/topics/' + id, { method: 'DELETE' });
                loadHall();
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
                    if (sideEl) sideEl.scrollTop = sideEl.scrollHeight;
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
