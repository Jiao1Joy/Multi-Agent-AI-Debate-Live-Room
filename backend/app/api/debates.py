from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.database import get_db
from app.db.models import Debate, DebateRound, DebateTopic, JudgeScore, DebateStatus

router = APIRouter(prefix="/api/debates", tags=["debates"])


@router.get("")
async def list_debates(
    status: str = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, le=100),
    db: AsyncSession = Depends(get_db),
):
    query = select(Debate).order_by(Debate.started_at.desc())
    if status:
        query = query.where(Debate.status == DebateStatus[status.upper()])

    result = await db.execute(query.offset((page - 1) * page_size).limit(page_size))
    debates = result.scalars().all()

    items = []
    for d in debates:
        topic_result = await db.execute(select(DebateTopic).where(DebateTopic.id == d.topic_id))
        topic = topic_result.scalar_one_or_none()
        items.append({
            "id": str(d.id),
            "topic_id": str(d.topic_id),
            "topic_title": topic.title if topic else "",
            "status": d.status.value if d.status else "finished",
            "started_at": d.started_at.isoformat() if d.started_at else None,
            "finished_at": d.finished_at.isoformat() if d.finished_at else None,
        })

    return {"items": items, "page": page, "page_size": page_size}


@router.get("/{debate_id}")
async def get_debate(debate_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Debate).where(Debate.id == debate_id))
    debate = result.scalar_one_or_none()
    if not debate:
        return {"error": "not found"}, 404

    topic_result = await db.execute(select(DebateTopic).where(DebateTopic.id == debate.topic_id))
    topic = topic_result.scalar_one_or_none()

    rounds_result = await db.execute(
        select(DebateRound).where(DebateRound.debate_id == debate_id).order_by(DebateRound.created_at)
    )
    rounds = rounds_result.scalars().all()

    scores_result = await db.execute(select(JudgeScore).where(JudgeScore.debate_id == debate_id))
    judge_score = scores_result.scalar_one_or_none()

    return {
        "id": str(debate.id),
        "topic": {
            "id": str(topic.id) if topic else "",
            "title": topic.title if topic else "",
            "background": topic.background if topic else "",
            "pro_position": topic.pro_position if topic else "",
            "con_position": topic.con_position if topic else "",
        } if topic else None,
        "status": debate.status.value if debate.status else "finished",
        "rounds": [
            {
                "id": str(r.id),
                "stage": r.stage,
                "round_number": r.round_number,
                "agent_role": r.agent_role,
                "content": r.content,
                "fact_check_result": r.fact_check_result,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rounds
        ],
        "scores": {
            "logic_score": judge_score.logic_score,
            "evidence_score": judge_score.evidence_score,
            "rebuttal_score": judge_score.rebuttal_score,
            "clarity_score": judge_score.clarity_score,
            "summary": judge_score.summary,
        } if judge_score else None,
        "started_at": debate.started_at.isoformat() if debate.started_at else None,
        "finished_at": debate.finished_at.isoformat() if debate.finished_at else None,
    }
