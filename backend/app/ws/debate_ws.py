import asyncio
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.engine.debate_graph import build_debate_graph
from app.engine.state import DebateState

router = APIRouter()

# 活跃连接管理
active_connections: dict[str, list[WebSocket]] = {}


async def run_debate_and_stream(debate_id: str, initial_state: dict):
    """运行 LangGraph 辩论图，逐节点 event 推送到 WebSocket"""
    graph = build_debate_graph()
    config = {"configurable": {"thread_id": debate_id}}

    state = {
        "topic_id": initial_state.get("topic_id", ""),
        "topic_title": initial_state.get("topic_title", ""),
        "topic_background": initial_state.get("topic_background", ""),
        "pro_position": initial_state.get("pro_position", ""),
        "con_position": initial_state.get("con_position", ""),
        "stage": "opening",
        "current_round": 1,
        "current_speaker": "pro",
        "messages": [],
        "pro_opening": "",
        "con_opening": "",
        "free_debate_rounds": [],
        "pro_closing": "",
        "con_closing": "",
        "judge_result": {},
        "coordinator_instruction": "",
        "debate_id": debate_id,
        "round_records": [],
        "error": "",
    }

    try:
        for event in graph.stream(state, config):
            event_type = list(event.keys())[0] if event else "unknown"
            event_data = event.get(event_type, {})

            message = {
                "type": "debate_event",
                "node": event_type,
                "stage": event_data.get("stage", ""),
                "speaker": event_data.get("current_speaker", ""),
                "content": "",
                "coordinator_instruction": event_data.get("coordinator_instruction", ""),
                "judge_result": event_data.get("judge_result") if event_type == "judge" else None,
            }

            # 从 messages 中提取最新内容
            msgs = event_data.get("messages", [])
            if msgs:
                last_msg = msgs[-1]
                if hasattr(last_msg, "content"):
                    message["content"] = last_msg.content

            await _broadcast(debate_id, message)
            await asyncio.sleep(0.1)

        await _broadcast(debate_id, {"type": "debate_end", "debate_id": debate_id})

    except Exception as e:
        await _broadcast(debate_id, {"type": "error", "message": str(e)})


async def _broadcast(debate_id: str, message: dict):
    """广播消息给所有订阅该辩论的 WebSocket 连接"""
    connections = active_connections.get(debate_id, [])
    disconnected = []
    for ws in connections:
        try:
            await ws.send_json(message)
        except Exception:
            disconnected.append(ws)
    for ws in disconnected:
        connections.remove(ws)


@router.websocket("/ws/debate/{debate_id}")
async def debate_websocket(websocket: WebSocket, debate_id: str):
    await websocket.accept()

    if debate_id not in active_connections:
        active_connections[debate_id] = []
    active_connections[debate_id].append(websocket)

    try:
        while True:
            data = await websocket.receive_json()
            action = data.get("action", "")

            if action == "start_debate":
                initial_state = {
                    "topic_id": data.get("topic_id", ""),
                    "topic_title": data.get("topic_title", ""),
                    "topic_background": data.get("topic_background", ""),
                    "pro_position": data.get("pro_position", ""),
                    "con_position": data.get("con_position", ""),
                }
                asyncio.create_task(run_debate_and_stream(debate_id, initial_state))
                await websocket.send_json({"type": "debate_started", "debate_id": debate_id})

    except WebSocketDisconnect:
        active_connections[debate_id].remove(websocket)
        if not active_connections[debate_id]:
            del active_connections[debate_id]
