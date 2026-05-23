import uuid
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.db.database import get_db
from app.db.models import Vote, VoteChoice

router = APIRouter(prefix="/api/topics", tags=["votes"])


class VoteRequest(BaseModel):
    user_token: str
    pre_vote: str | None = None  # "pro" | "con" | "neutral"
    post_vote: str | None = None


@router.post("/{topic_id}/vote")
async def submit_vote(topic_id: str, req: VoteRequest, db: AsyncSession = Depends(get_db)):
    vote = Vote(
        debate_id=topic_id,
        user_token=req.user_token or str(uuid.uuid4())[:8],
        pre_vote=VoteChoice(req.pre_vote) if req.pre_vote else None,
        post_vote=VoteChoice(req.post_vote) if req.post_vote else None,
    )
    db.add(vote)
    await db.commit()

    # 返回最新投票统计
    pre_stats = await db.execute(
        select(Vote.pre_vote, func.count()).where(Vote.debate_id == topic_id, Vote.pre_vote.isnot(None)).group_by(Vote.pre_vote)
    )
    post_stats = await db.execute(
        select(Vote.post_vote, func.count()).where(Vote.debate_id == topic_id, Vote.post_vote.isnot(None)).group_by(Vote.post_vote)
    )

    return {
        "id": str(vote.id),
        "pre_stats": {row[0].value if row[0] else "unknown": row[1] for row in pre_stats},
        "post_stats": {row[0].value if row[0] else "unknown": row[1] for row in post_stats},
    }
