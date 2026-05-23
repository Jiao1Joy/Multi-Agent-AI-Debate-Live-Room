from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, AIMessage
from app.engine.state import DebateState
from app.llm.client import llm_client
from app.llm.prompts import FACT_CHECKER_SYSTEM
from app.services.search_service import search_web


def extract_claims(state: DebateState) -> DebateState:
    """从最新辩手发言中提取可验证的事实声明"""
    llm = llm_client.get_llm(temperature=0.3)
    messages = state.get("messages", [])
    if not messages:
        return state

    last_content = ""
    for msg in reversed(messages):
        if isinstance(msg, AIMessage) and msg.content:
            last_content = msg.content
            break

    if not last_content:
        return state

    prompt = f"""从以下辩论发言中，提取所有"可验证的事实声明"（数据、统计、事件时间、因果关系等）。
只提取事实声明，不提取观点和价值判断。每行一个声明，最多5条。如果没有可验证的事实声明，回复"无"。

发言内容：
{last_content}"""

    response = llm.invoke([HumanMessage(content=prompt)])
    state["coordinator_instruction"] = response.content
    return state


def verify_claims(state: DebateState) -> DebateState:
    """联网搜索验证每条声明"""
    claims_text = state.get("coordinator_instruction", "")
    if not claims_text or claims_text.strip() == "无":
        state["coordinator_instruction"] = ""
        return state

    claims = [c.strip() for c in claims_text.split("\n") if c.strip()]
    results = []

    for claim in claims[:5]:
        search_results = search_web(claim)
        results.append({
            "claim": claim,
            "search_results": search_results,
        })

    state["coordinator_instruction"] = _format_verification(results)
    return state


def generate_verdict(state: DebateState) -> DebateState:
    """基于搜索结果生成最终核查结论"""
    verification_data = state.get("coordinator_instruction", "")
    if not verification_data:
        return state

    llm = llm_client.get_llm(temperature=0.3)
    prompt = f"""{FACT_CHECKER_SYSTEM}

以下是对辩手发言中各项声明的搜索结果，请逐一验证并标注可信度：

{verification_data}

请输出结构化的核查结果，每条格式：
[声明] → [✅/⚠️/❌] → [简要理由] → [来源链接]"""

    response = llm.invoke([HumanMessage(content=prompt)])
    state["fact_check_output"] = response.content
    state["messages"].append(AIMessage(content=f"[FactCheck] {response.content}"))
    return state


def _format_verification(results: list[dict]) -> str:
    lines = []
    for r in results:
        lines.append(f"声明: {r['claim']}")
        for sr in r["search_results"][:3]:
            lines.append(f"  来源: {sr['title']} - {sr['url']}")
            lines.append(f"  摘要: {sr['snippet']}")
        lines.append("")
    return "\n".join(lines)


def build_fact_checker_graph() -> StateGraph:
    graph = StateGraph(DebateState)

    graph.add_node("extract_claims", extract_claims)
    graph.add_node("verify_claims", verify_claims)
    graph.add_node("generate_verdict", generate_verdict)

    graph.set_entry_point("extract_claims")
    graph.add_edge("extract_claims", "verify_claims")
    graph.add_edge("verify_claims", "generate_verdict")
    graph.add_edge("generate_verdict", END)

    return graph.compile()
