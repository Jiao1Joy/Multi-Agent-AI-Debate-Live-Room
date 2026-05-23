from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, delete
from app.db.database import get_db, async_session
from app.db.models import DebateTopic, Debate, DebateRound, Vote, JudgeScore, TopicStatus
from app.services.hot_topics import generate_debate_topics
import traceback

router = APIRouter(prefix="/api/topics", tags=["topics"])


@router.get("")
async def list_topics(
    status: str = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, le=100),
    db: AsyncSession = Depends(get_db),
):
    query = select(DebateTopic).order_by(DebateTopic.created_at.desc())
    if status:
        query = query.where(DebateTopic.status == TopicStatus(status))

    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar()
    offset = (page - 1) * page_size
    result = await db.execute(query.offset(offset).limit(page_size))
    topics = result.scalars().all()

    return {
        "items": [
            {
                "id": str(t.id),
                "title": t.title,
                "background": t.background,
                "pro_position": t.pro_position,
                "con_position": t.con_position,
                "source": t.source,
                "source_url": t.source_url,
                "status": t.status.value if t.status else "pending",
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in topics
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/{topic_id}")
async def get_topic(topic_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(DebateTopic).where(DebateTopic.id == topic_id))
    topic = result.scalar_one_or_none()
    if not topic:
        return {"error": "not found"}, 404
    return {
        "id": str(topic.id),
        "title": topic.title,
        "background": topic.background,
        "pro_position": topic.pro_position,
        "con_position": topic.con_position,
        "source": topic.source,
        "source_url": topic.source_url,
        "status": topic.status.value if topic.status else "pending",
        "created_at": topic.created_at.isoformat() if topic.created_at else None,
    }


@router.post("/generate")
async def generate_topic():
    print("[DEBUG] generate_topic endpoint called (v2)")
    try:
        topics_data = await generate_debate_topics()
        print(f"[DEBUG] generate_debate_topics returned {len(topics_data)} topics")
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"LLM生成失败: {str(e)}")

    if not topics_data:
        print("[DEBUG] topics_data is empty, raising HTTPException")
        raise HTTPException(status_code=500, detail="生成失败，请稍后再试")

    created = []
    try:
        async with async_session() as db:
            for t in topics_data:
                topic = DebateTopic(
                    title=t["title"],
                    background=t.get("background", ""),
                    pro_position=t.get("pro_position", ""),
                    con_position=t.get("con_position", ""),
                    source=t.get("source", "ai_generated"),
                    source_url=t.get("source_url", ""),
                )
                db.add(topic)
                await db.flush()
                created.append({
                    "id": str(topic.id),
                    "title": topic.title,
                    "background": topic.background,
                    "pro_position": topic.pro_position,
                    "con_position": topic.con_position,
                    "source": topic.source,
                    "source_url": topic.source_url,
                    "status": topic.status.value if topic.status else "pending",
                    "created_at": topic.created_at.isoformat() if topic.created_at else None,
                })
            await db.commit()
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"数据库写入失败: {str(e)}")

    return {"items": created, "total": len(created)}


@router.delete("/{topic_id}")
async def delete_topic(topic_id: str):
    async with async_session() as db:
        topic = (await db.execute(select(DebateTopic).where(DebateTopic.id == topic_id))).scalar_one_or_none()
        if not topic:
            raise HTTPException(status_code=404, detail="议题不存在")

        debate_ids = (
            await db.execute(select(Debate.id).where(Debate.topic_id == topic_id))
        ).scalars().all()

        if debate_ids:
            await db.execute(delete(JudgeScore).where(JudgeScore.debate_id.in_(debate_ids)))
            await db.execute(delete(Vote).where(Vote.debate_id.in_(debate_ids)))
            await db.execute(delete(DebateRound).where(DebateRound.debate_id.in_(debate_ids)))
            await db.execute(delete(Debate).where(Debate.topic_id == topic_id))

        await db.delete(topic)
        await db.commit()

    return {"ok": True}
