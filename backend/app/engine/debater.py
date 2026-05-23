from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from app.engine.state import DebateState
from app.llm.client import llm_client
from app.llm.prompts import DEBATER_SYSTEM


def build_argument(state: DebateState) -> DebateState:
    """辩手根据当前阶段和立场生成辩论内容"""
    role = state["current_speaker"]
    stage = state["stage"]
    topic = state["topic_title"]
    position = state["pro_position"] if role == "pro" else state["con_position"]
    instruction = state.get("coordinator_instruction", "")

    llm = llm_client.get_llm(temperature=0.8)
    system_prompt = DEBATER_SYSTEM.format(
        position=position,
        stage=stage,
        topic_title=topic,
    )

    # 构建对话上下文
    context_messages = [SystemMessage(content=system_prompt)]
    for msg in state.get("messages", [])[-10:]:
        context_messages.append(msg)

    if instruction:
        context_messages.append(HumanMessage(content=f"[主持人指令] {instruction}"))

    # 根据阶段追加特定指令
    stage_prompts = {
        "opening": f"现在开始立论。请系统性地陈述你的核心论点（3-5个），每个论点配2-3句论据支撑。输出800-1200字。\n议题：{topic}\n你的立场：{position}",
        "free_debate": f"请针对对方上一轮发言进行反驳和回击。精准指出对方的核心漏洞，逐一反驳。输出300-500字。",
        "closing": f"现在是结辩。总结全场核心分歧，强调你方最强论点，对对方最弱环节最后一击。最后一句要有感染力。输出500-800字。",
    }

    stage_instruction = stage_prompts.get(stage, stage_prompts["opening"])
    context_messages.append(HumanMessage(content=stage_instruction))

    response = llm.invoke(context_messages)
    content = response.content

    state["messages"].append(AIMessage(content=content))

    # 缓存输出
    if stage == "opening":
        if role == "pro":
            state["pro_opening"] = content
        else:
            state["con_opening"] = content
    elif stage == "closing":
        if role == "pro":
            state["pro_closing"] = content
        else:
            state["con_closing"] = content
    elif stage == "free_debate":
        rounds = state.get("free_debate_rounds", [])
        if rounds:
            rounds[-1][role] = content
        else:
            rounds.append({role: content})
            state["free_debate_rounds"] = rounds

    # 记录到round_records
    record = {
        "stage": stage,
        "round_number": state.get("current_round", 1),
        "agent_role": role,
        "content": content,
    }
    round_records = state.get("round_records", [])
    round_records.append(record)
    state["round_records"] = round_records

    return state


def build_debater_graph() -> StateGraph:
    graph = StateGraph(DebateState)
    graph.add_node("build_argument", build_argument)
    graph.set_entry_point("build_argument")
    graph.add_edge("build_argument", END)
    return graph.compile()
