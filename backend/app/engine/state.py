from typing import TypedDict, Annotated, Sequence
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage


class AgentOutput(TypedDict, total=False):
    agent_role: str
    content: str


class FactCheckResult(TypedDict, total=False):
    claim: str
    verdict: str  # "reliable", "uncertain", "false"
    source_url: str
    detail: str


class RoundRecord(TypedDict, total=False):
    stage: str
    round_number: int
    agent_role: str
    content: str
    fact_check_results: list[FactCheckResult]


class DebateState(TypedDict):
    """辩论主状态，所有Agent子图共享"""

    # 议题信息
    topic_id: str
    topic_title: str
    topic_background: str
    pro_position: str
    con_position: str

    # 辩论阶段控制
    stage: str  # "opening" | "free_debate" | "closing" | "judging" | "finished"
    current_round: int
    current_speaker: str  # "pro" | "con" | "fact_checker" | "judge"

    # 消息历史（给辩手看的对话上下文）
    messages: Annotated[Sequence[BaseMessage], add_messages]

    # 各阶段输出缓存
    pro_opening: str
    con_opening: str
    free_debate_rounds: list[dict]  # [{"round": 1, "pro": "...", "con": "...", "fact_check": [...]}]
    pro_closing: str
    con_closing: str

    # 裁判结果
    judge_result: dict

    # coordinator 的过渡指令（控制下一个agent做什么）
    coordinator_instruction: str

    # 辩论记录持久化
    debate_id: str
    round_records: list[RoundRecord]

    # 错误处理
    error: str
