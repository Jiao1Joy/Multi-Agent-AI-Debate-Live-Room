from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from app.engine.state import DebateState
from app.llm.client import llm_client
from app.llm.prompts import JUDGE_SYSTEM
import json
import re


def evaluate_debate(state: DebateState) -> DebateState:
    """裁判综合评估整场辩论"""
    llm = llm_client.get_llm(temperature=0.3)

    # 汇总辩论记录
    debate_summary = f"""议题：{state['topic_title']}
正方立场：{state['pro_position']}
反方立场：{state['con_position']}

=== 正方立论 ===
{state.get('pro_opening', '')}

=== 反方立论 ===
{state.get('con_opening', '')}

=== 自由辩论 ===
"""
    for i, rd in enumerate(state.get("free_debate_rounds", [])):
        debate_summary += f"第{i+1}轮:\n正方: {rd.get('pro', '')}\n反方: {rd.get('con', '')}\n"

    debate_summary += f"""
=== 反方结辩 ===
{state.get('con_closing', '')}

=== 正方结辩 ===
{state.get('pro_closing', '')}"""

    prompt = f"""{JUDGE_SYSTEM}

以下是整场辩论的完整记录。请按照你的评分标准进行评判，输出结构化的评分结果。

{debate_summary}

请输出以下JSON格式（不要输出其他内容）：
{{
    "pro_scores": {{
        "logic": <1-10>,
        "evidence": <1-10>,
        "rebuttal": <1-10>,
        "clarity": <1-10>
    }},
    "con_scores": {{
        "logic": <1-10>,
        "evidence": <1-10>,
        "rebuttal": <1-10>,
        "clarity": <1-10>
    }},
    "winner": "<pro或con或tie>",
    "reason": "<100字以内的综合裁决理由>",
    "pro_best_point": "<正方最佳论点>",
    "pro_weakness": "<正方最大漏洞>",
    "con_best_point": "<反方最佳论点>",
    "con_weakness": "<反方最大漏洞>"
}}"""

    response = llm.invoke([
        SystemMessage(content=JUDGE_SYSTEM),
        HumanMessage(content=prompt),
    ])

    content = response.content.strip()
    json_match = re.search(r"\{.*\}", content, re.DOTALL)
    if json_match:
        try:
            judge_result = json.loads(json_match.group(0))
        except json.JSONDecodeError:
            judge_result = {"error": "评分解析失败", "raw": content}
    else:
        judge_result = {"error": "评分解析失败", "raw": content}

    state["judge_result"] = judge_result
    state["messages"].append(AIMessage(content=f"[裁判评分] {json.dumps(judge_result, ensure_ascii=False, indent=2)}"))
    state["stage"] = "finished"
    state["current_speaker"] = ""

    return state


def build_judge_graph() -> StateGraph:
    graph = StateGraph(DebateState)
    graph.add_node("evaluate", evaluate_debate)
    graph.set_entry_point("evaluate")
    graph.add_edge("evaluate", END)
    return graph.compile()
