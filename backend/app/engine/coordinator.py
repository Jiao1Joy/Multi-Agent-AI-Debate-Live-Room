from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, SystemMessage
from app.engine.state import DebateState
from app.llm.client import llm_client
from app.llm.prompts import COORDINATOR_SYSTEM


def analyze_topic(state: DebateState) -> DebateState:
    """分析议题，确定立场边界，准备开始辩论"""
    llm = llm_client.get_llm(temperature=0.5)
    topic = state["topic_title"]
    background = state.get("topic_background", "")
    pro_pos = state["pro_position"]
    con_pos = state["con_position"]

    prompt = f"""议题：{topic}
背景：{background}
正方立场：{pro_pos}
反方立场：{con_pos}

请以主持人的身份，做以下工作：
1. 简要总结本场辩论的核心分歧
2. 宣布辩论规则（立论→自由辩论→结辩 三个阶段）
3. 宣布"现在进入立论阶段，请正方首先立论"

输出格式：直接以主持人口吻发言。"""

    response = llm.invoke([
        SystemMessage(content=COORDINATOR_SYSTEM),
        HumanMessage(content=prompt),
    ])

    state["coordinator_instruction"] = response.content
    state["stage"] = "opening"
    state["current_round"] = 1
    state["current_speaker"] = "pro"
    return state


def advance_stage(state: DebateState) -> DebateState:
    """判断当前是否应该切换阶段或继续"""
    stage = state["stage"]
    current_round = state.get("current_round", 1)

    if stage == "opening":
        if state["current_speaker"] == "pro":
            state["current_speaker"] = "con"
            return state
        else:
            # 双方立论完成，进入自由辩论
            state["stage"] = "free_debate"
            state["current_round"] = 1
            state["current_speaker"] = "pro"
            return state

    elif stage == "free_debate":
        if state["current_speaker"] == "pro":
            state["current_speaker"] = "con"
            return state
        else:
            if current_round >= 3:
                # 自由辩论结束，进入结辩
                state["stage"] = "closing"
                state["current_speaker"] = "con"  # 反方先结辩
                return state
            else:
                state["current_round"] = current_round + 1
                state["current_speaker"] = "pro"
                return state

    elif stage == "closing":
        if state["current_speaker"] == "con":
            state["current_speaker"] = "pro"
            return state
        else:
            # 结辩结束，进入裁判
            state["stage"] = "judging"
            state["current_speaker"] = "judge"
            return state

    return state


def check_debate_quality(state: DebateState) -> DebateState:
    """检查辩论质量，检测跑题或重复"""
    if state["stage"] in ("judging", "finished"):
        return state

    llm = llm_client.get_llm(temperature=0.3)
    messages = state.get("messages", [])

    recent_content = ""
    for msg in reversed(messages[-4:]):
        if hasattr(msg, "content") and msg.content:
            recent_content += msg.content[:500] + "\n---\n"

    prompt = f"""检查以下最近的辩论发言是否存在问题：
1. 是否跑题（偏离核心议题"{state['topic_title']}"）？
2. 是否与之前的论点重复？
3. 是否有明显的逻辑谬误？

如果没问题，回复"OK"。如果有问题，简短指出并给出引导指令。

最近发言：
{recent_content}"""

    response = llm.invoke([
        SystemMessage(content=COORDINATOR_SYSTEM),
        HumanMessage(content=prompt),
    ])

    result = response.content.strip()
    if result == "OK":
        state["coordinator_instruction"] = ""
    else:
        state["coordinator_instruction"] = result

    return state


def announce_transition(state: DebateState) -> DebateState:
    """阶段切换时生成主持人过渡语"""
    llm = llm_client.get_llm(temperature=0.5)
    stage = state["stage"]

    transition_prompts = {
        "free_debate": "现在进入自由辩论阶段。双方轮流发言，共3轮。请正方首先发起攻击。",
        "closing": "自由辩论结束。现在进入结辩阶段，由反方首先进行结辩。",
        "judging": "辩论结束！感谢双方精彩的表现。现在请裁判进行评分，同时请观众投出你们的最终立场。",
    }

    instruction = transition_prompts.get(stage, "")

    if instruction:
        prompt = f"""当前阶段切换为：{stage}
基本过渡语：{instruction}

请以主持人口吻，补充一些本阶段的指引和期待，让过渡更自然。100字以内。"""
        response = llm.invoke([
            SystemMessage(content=COORDINATOR_SYSTEM),
            HumanMessage(content=prompt),
        ])
        state["coordinator_instruction"] = response.content
    else:
        state["coordinator_instruction"] = instruction

    return state


def build_coordinator_graph() -> StateGraph:
    graph = StateGraph(DebateState)

    graph.add_node("analyze_topic", analyze_topic)
    graph.add_node("check_quality", check_debate_quality)
    graph.add_node("announce_transition", announce_transition)
    graph.add_node("advance_stage", advance_stage)

    graph.set_entry_point("analyze_topic")
    graph.add_edge("analyze_topic", END)

    # quality check 和 transition 作为独立节点供主图调用
    graph.add_edge("check_quality", END)
    graph.add_edge("announce_transition", END)
    graph.add_edge("advance_stage", END)

    return graph.compile()
