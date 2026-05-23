from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from app.engine.state import DebateState
from app.engine.coordinator import build_coordinator_graph
from app.engine.debater import build_debater_graph
from app.engine.fact_checker import build_fact_checker_graph
from app.engine.judge import build_judge_graph


def _coordinator_analyze(state: DebateState) -> DebateState:
    subgraph = build_coordinator_graph()
    result = subgraph.invoke({"coordinator_instruction": ""})
    state["coordinator_instruction"] = state.get("coordinator_instruction", "") or result.get("coordinator_instruction", "")
    state["stage"] = state.get("stage", "opening")
    state["current_round"] = state.get("current_round", 1)
    state["current_speaker"] = "pro"
    return state


def _debater_speak(state: DebateState) -> DebateState:
    subgraph = build_debater_graph()
    result = subgraph.invoke(state)
    state.update(result)
    return state


def _fact_check(state: DebateState) -> DebateState:
    subgraph = build_fact_checker_graph()
    result = subgraph.invoke(state)
    state["fact_check_output"] = result.get("fact_check_output", "")
    messages = result.get("messages", [])
    if messages:
        state["messages"] = messages
    return state


def _coordinator_quality_check(state: DebateState) -> DebateState:
    subgraph = build_coordinator_graph()
    check_state = {"messages": state.get("messages", []), "topic_title": state["topic_title"]}
    result = subgraph.invoke(check_state)
    state["coordinator_instruction"] = result.get("coordinator_instruction", "")
    return state


def _coordinator_advance(state: DebateState) -> DebateState:
    subgraph = build_coordinator_graph()
    advance_state = {"stage": state["stage"], "current_round": state.get("current_round", 1), "current_speaker": state["current_speaker"]}
    result = subgraph.invoke(advance_state)
    old_stage = state["stage"]
    state["stage"] = result.get("stage", state["stage"])
    state["current_round"] = result.get("current_round", state.get("current_round", 1))
    state["current_speaker"] = result.get("current_speaker", state["current_speaker"])
    if state["stage"] != old_stage:
        ann_state = {"stage": state["stage"]}
        ann_result = subgraph.invoke(ann_state)
        state["coordinator_instruction"] = ann_result.get("coordinator_instruction", "")
    return state


def _judge_evaluate(state: DebateState) -> DebateState:
    subgraph = build_judge_graph()
    result = subgraph.invoke(state)
    state["judge_result"] = result.get("judge_result", {})
    state["stage"] = "finished"
    state["current_speaker"] = ""
    return state


def _should_continue(state: DebateState) -> str:
    """决定下一个路由目标"""
    stage = state["stage"]
    if stage == "finished":
        return "end"
    if stage == "judging":
        return "judge"
    # opening / free_debate / closing → 辩手发言
    return "debater"


def _after_debater(state: DebateState) -> str:
    """辩手发言后的路由"""
    stage = state["stage"]
    if stage == "finished":
        return "end"
    # 发言后 → 事实核查 → 质量检查 → 推进阶段
    return "fact_check"


def build_debate_graph() -> StateGraph:
    """构建主辩论状态图"""
    workflow = StateGraph(DebateState)

    workflow.add_node("coordinator_init", _coordinator_analyze)
    workflow.add_node("debater", _debater_speak)
    workflow.add_node("fact_check", _fact_check)
    workflow.add_node("quality_check", _coordinator_quality_check)
    workflow.add_node("advance_stage", _coordinator_advance)
    workflow.add_node("judge", _judge_evaluate)

    workflow.set_entry_point("coordinator_init")

    workflow.add_edge("coordinator_init", "debater")
    workflow.add_edge("debater", "fact_check")
    workflow.add_edge("fact_check", "quality_check")
    workflow.add_edge("quality_check", "advance_stage")

    workflow.add_conditional_edges(
        "advance_stage",
        _should_continue,
        {
            "debater": "debater",
            "judge": "judge",
            "end": END,
        },
    )

    workflow.add_edge("judge", END)

    memory = MemorySaver()
    return workflow.compile(checkpointer=memory)
